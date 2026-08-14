from __future__ import annotations

import json
import threading
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
from typing import Any

from pypdf import PdfReader

from .service import AnalysisService


STAGES = [
    ("data", "公司与数据源"),
    ("statements", "财务报表采集"),
    ("metrics", "指标口径计算"),
    ("rules", "异常规则诊断"),
    ("filing", "年报与公告"),
    ("evidence", "文档证据抽取"),
    ("narrative", "研究叙述生成"),
    ("charts", "图表与数据表达"),
    ("pdf", "正式报告排版"),
    ("design_qa", "设计质量审核"),
]

EXECUTION_NODES = [
    {"id": "collector", "name": "数据采集器", "kind": "确定性组件", "stages": ["data", "statements", "filing"]},
    {"id": "metrics", "name": "指标计算器", "kind": "确定性组件", "stages": ["metrics"]},
    {"id": "auditor", "name": "异常规则审计器", "kind": "确定性组件", "stages": ["rules"]},
    {"id": "evidence", "name": "文档证据阅读器", "kind": "确定性组件", "stages": ["evidence"]},
    {"id": "narrative", "name": "研究叙述器", "kind": "可选 LLM / 模板降级", "stages": ["narrative"]},
    {"id": "composer", "name": "报告编排器", "kind": "确定性组件", "stages": ["charts", "pdf"]},
    {"id": "quality", "name": "交付质量门禁", "kind": "确定性组件", "stages": ["design_qa", "complete"]},
]


def node_for_stage(stage: str) -> str:
    for node in EXECUTION_NODES:
        if stage in node["stages"]:
            return node["id"]
    return "system"


class RunManager:
    def __init__(self, project_root: Path, service: AnalysisService):
        self.project_root = project_root
        self.service = service
        self.state_file = project_root / "data" / "runs.json"
        self.lock = threading.RLock()
        self.executor = ThreadPoolExecutor(max_workers=2, thread_name_prefix="fininsight")
        self.runs: dict[str, dict[str, Any]] = {}
        self._supplemental: dict[str, Path] = {}
        self._load()

    def _now(self) -> str:
        return datetime.now().astimezone().isoformat(timespec="seconds")

    def _load(self) -> None:
        if not self.state_file.exists():
            return
        try:
            items = json.loads(self.state_file.read_text(encoding="utf-8"))
            self.runs = {item["id"]: item for item in items}
            for item in self.runs.values():
                if item["status"] in {"queued", "running"}:
                    item["status"] = "interrupted"
                    item["message"] = "应用重启，任务已中断，可重新发起分析"
        except Exception:
            self.runs = {}

    def _save(self) -> None:
        self.state_file.parent.mkdir(parents=True, exist_ok=True)
        payload = sorted(self.runs.values(), key=lambda item: item["created_at"], reverse=True)
        temporary = self.state_file.with_suffix(".json.tmp")
        temporary.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        temporary.replace(self.state_file)

    def create(
        self,
        symbol: str,
        years: int,
        as_of_year: int | None,
        include_filing: bool,
        supplemental_pdf: Path | None = None,
    ) -> dict[str, Any]:
        run_id = uuid.uuid4().hex[:12]
        now = self._now()
        run = {
            "id": run_id,
            "symbol": symbol,
            "company_name": "待识别",
            "industry": "",
            "years": years,
            "as_of_year": as_of_year,
            "include_filing": include_filing,
            "upload_name": supplemental_pdf.name if supplemental_pdf else None,
            "status": "queued",
            "stage": "data",
            "progress": 2,
            "message": "任务已创建，等待研究引擎调度",
            "created_at": now,
            "updated_at": now,
            "started_at": None,
            "completed_at": None,
            "report_id": None,
            "report_url": None,
            "pdf_url": None,
            "risk_level": None,
            "risk_score": None,
            "finding_count": 0,
            "high_count": 0,
            "events": [{"time": now, "stage": "system", "node": "system", "level": "info", "message": "任务配置已写入运行队列"}],
            "design_qa": None,
            "artifact_status": {"charts": False, "html": False, "pdf": False},
            "artifact_warnings": [],
            "error": None,
        }
        with self.lock:
            self.runs[run_id] = run
            if supplemental_pdf:
                self._supplemental[run_id] = supplemental_pdf
            self._save()
        self.executor.submit(self._execute, run_id)
        return self.get(run_id)

    def _event(self, run_id: str, stage: str, message: str, percent: int) -> None:
        with self.lock:
            run = self.runs[run_id]
            now = self._now()
            run.update({"status": "running", "stage": stage, "progress": percent, "message": message, "updated_at": now})
            level = "warning" if "失败" in message or "降级" in message else "success" if percent == 100 else "info"
            run["events"].append({"time": now, "stage": stage, "node": node_for_stage(stage), "level": level, "message": message})
            run["events"] = run["events"][-300:]
            self._save()

    def _design_qa(self, result) -> dict[str, Any]:
        html_path = Path(result.generated_files["html"])
        pdf_path = Path(result.generated_files["pdf"]) if "pdf" in result.generated_files else None
        pages = 0
        extracted = ""
        if pdf_path and pdf_path.exists():
            reader = PdfReader(str(pdf_path))
            pages = len(reader.pages)
            extracted = "\n".join((page.extract_text() or "") for page in reader.pages)
        chart_dir = html_path.parent / "assets"
        checks = [
            {"label": "真实 PDF 文件", "passed": bool(pdf_path and pdf_path.exists() and pdf_path.stat().st_size > 25_000)},
            {"label": "正式多页版式", "passed": pages >= 4},
            {"label": "图表资源完整", "passed": len(list(chart_dir.glob("*.png"))) >= 4},
            {"label": "网页报告可用", "passed": html_path.exists() and html_path.stat().st_size > 5_000},
            {"label": "图题与来源规范", "passed": "图1" in extracted and "来源" in extracted},
            {"label": "页眉页脚与页码", "passed": extracted.count("FININSIGHT") >= max(1, pages - 1)},
        ]
        score = round(sum(1 for item in checks if item["passed"]) / len(checks) * 100)
        return {"score": score, "passed": score >= 88, "pages": pages, "checks": checks}

    def _execute(self, run_id: str) -> None:
        with self.lock:
            run = self.runs[run_id]
            run["status"] = "running"
            run["started_at"] = self._now()
            self._save()
        try:
            result = self.service.analyze(
                run["symbol"], years=run["years"], as_of_year=run["as_of_year"],
                include_filing=run["include_filing"],
                supplemental_pdf=self._supplemental.get(run_id),
                progress=lambda stage, message, percent: self._event(run_id, stage, message, percent),
            )
            qa = self._design_qa(result)
            with self.lock:
                run = self.runs[run_id]
                now = self._now()
                run.update({
                    "company_name": result.dataset.company.name,
                    "industry": result.dataset.company.industry,
                    "status": "completed" if qa["passed"] and not result.artifact_warnings else "completed_with_warnings",
                    "stage": "complete",
                    "progress": 100,
                    "message": "研究任务完成，报告已归档",
                    "updated_at": now,
                    "completed_at": now,
                    "report_id": result.report_id,
                    "report_url": f"/report/{result.report_id}",
                    "pdf_url": f"/reports/{result.report_id}/pdf" if result.artifact_status["pdf"] else None,
                    "risk_level": result.risk_level,
                    "risk_score": result.risk_score,
                    "finding_count": len(result.findings),
                    "high_count": sum(item.severity == "高" for item in result.findings),
                    "design_qa": qa,
                    "artifact_status": result.artifact_status,
                    "artifact_warnings": result.artifact_warnings,
                })
                qa_message = f"交付质量检查 {qa['score']}/100，{'通过' if qa['passed'] else '未完全通过'}质量门禁"
                run["events"].append({"time": now, "stage": "design_qa", "node": "quality", "level": "success" if qa["passed"] else "warning", "message": qa_message})
                for warning in result.artifact_warnings:
                    run["events"].append({"time": now, "stage": "complete", "node": "quality", "level": "warning", "message": warning})
                self._save()
        except Exception as exc:
            with self.lock:
                run = self.runs[run_id]
                now = self._now()
                run.update({"status": "failed", "message": "任务失败", "error": str(exc), "updated_at": now, "completed_at": now})
                run["events"].append({"time": now, "stage": run.get("stage", "system"), "node": node_for_stage(run.get("stage", "system")), "level": "error", "message": str(exc)})
                self._save()
        finally:
            with self.lock:
                supplemental = self._supplemental.pop(run_id, None)
            if supplemental:
                try:
                    supplemental.unlink(missing_ok=True)
                except OSError:
                    pass

    def get(self, run_id: str) -> dict[str, Any]:
        with self.lock:
            if run_id not in self.runs:
                raise KeyError(run_id)
            return json.loads(json.dumps(self.runs[run_id], ensure_ascii=False))

    def list(self) -> list[dict[str, Any]]:
        with self.lock:
            return sorted((json.loads(json.dumps(item, ensure_ascii=False)) for item in self.runs.values()), key=lambda item: item["created_at"], reverse=True)
