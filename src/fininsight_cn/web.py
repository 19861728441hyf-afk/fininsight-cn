from __future__ import annotations

import os
import secrets
from pathlib import Path

import uvicorn
from dotenv import load_dotenv
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from jinja2 import Environment, FileSystemLoader, select_autoescape
from pydantic import BaseModel, Field

from .service import AnalysisService
from .run_manager import EXECUTION_NODES, RunManager, STAGES


PROJECT_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(PROJECT_ROOT / ".env")
TEMPLATE_DIR = PROJECT_ROOT / "src" / "fininsight_cn" / "templates"
STATIC_DIR = PROJECT_ROOT / "src" / "fininsight_cn" / "static"
REPORT_DIR = PROJECT_ROOT / "data" / "reports"
PDF_DIR = PROJECT_ROOT / "output" / "pdf"
REPORT_DIR.mkdir(parents=True, exist_ok=True)

app = FastAPI(title="财报智评 FinInsight-CN", version="0.2.0")
service = AnalysisService(PROJECT_ROOT)
run_manager = RunManager(PROJECT_ROOT, service)
templates = Environment(
    loader=FileSystemLoader(TEMPLATE_DIR),
    autoescape=select_autoescape(["html", "xml"]),
)
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


class AnalysisRequest(BaseModel):
    symbol: str = Field(pattern=r"^\d{6}$")
    years: int = Field(default=5, ge=3, le=8)
    as_of_year: int | None = Field(default=None, ge=2000, le=2100)
    include_filing: bool = False


def landing(error: str | None = None, symbol: str | None = None) -> HTMLResponse:
    html = templates.get_template("app.html").render(error=error, symbol=symbol)
    return HTMLResponse(html)


def store_supplemental_pdf(upload: UploadFile | None, symbol: str) -> Path | None:
    if not upload or not upload.filename:
        return None
    if not upload.filename.lower().endswith(".pdf"):
        raise ValueError("补充材料目前仅支持PDF文件。")
    content = upload.file.read(25 * 1024 * 1024 + 1)
    if len(content) > 25 * 1024 * 1024:
        raise ValueError("PDF文件不能超过25MB。")
    if not content.startswith(b"%PDF"):
        raise ValueError("文件扩展名为PDF，但内容不是有效PDF。")
    upload_dir = PROJECT_ROOT / "data" / "uploads"
    upload_dir.mkdir(parents=True, exist_ok=True)
    safe_name = "".join(ch for ch in upload.filename if ch.isalnum() or ch in "-_.") or "upload.pdf"
    saved_pdf = upload_dir / f"{symbol}-{secrets.token_hex(4)}-{safe_name}"
    saved_pdf.write_bytes(content)
    return saved_pdf


@app.get("/", response_class=HTMLResponse)
def index() -> HTMLResponse:
    return landing()


@app.get("/report/{report_id}")
def report(report_id: str):
    safe_id = "".join(ch for ch in report_id if ch.isalnum() or ch in "-_")
    target = REPORT_DIR / safe_id / "index.html"
    if not target.exists():
        return landing("报告不存在或已被清理。")
    return FileResponse(target, media_type="text/html; charset=utf-8")


@app.get("/reports/{report_id}/pdf")
def report_pdf(report_id: str):
    safe_id = "".join(ch for ch in report_id if ch.isalnum() or ch in "-_")
    target = PDF_DIR / f"{safe_id}.pdf"
    if not target.exists():
        raise HTTPException(status_code=404, detail="PDF 报告不存在")
    return FileResponse(target, media_type="application/pdf", filename=f"{safe_id}-财务质量诊断.pdf")


@app.get("/api/v2/dashboard")
def dashboard_api():
    runs = run_manager.list()
    completed = [item for item in runs if item["status"] in {"completed", "completed_with_warnings"}]
    cache_files = list((PROJECT_ROOT / "data" / "cache").glob("*.json"))
    return {
        "runs": runs[:6],
        "stats": {
            "total": len(runs),
            "running": sum(item["status"] in {"queued", "running"} for item in runs),
            "reports": len(completed),
            "high_risk": sum(item.get("risk_level") == "高" for item in completed),
        },
        "data_sources": [
            {"name": "A股财务报表", "provider": "AKShare / 公开接口", "status": "ready", "detail": f"本地缓存 {len(cache_files)} 份"},
            {"name": "上市公司年报", "provider": "巨潮资讯", "status": "on_demand", "detail": "按任务启用，失败时可手工上传"},
            {"name": "本地报告库", "provider": "本机私有存储", "status": "ready", "detail": f"已归档 {len(completed)} 份"},
        ],
    }


@app.get("/api/v2/runs")
def runs_api():
    return {"runs": run_manager.list(), "stages": [{"id": key, "name": name} for key, name in STAGES], "nodes": EXECUTION_NODES}


@app.post("/api/v2/runs")
def create_run_api(payload: AnalysisRequest):
    return run_manager.create(payload.symbol, payload.years, payload.as_of_year, payload.include_filing)


@app.post("/api/v2/runs/upload")
def create_run_upload(
    symbol: str = Form(...),
    years: int = Form(5),
    as_of_year: str = Form(""),
    include_filing: bool = Form(False),
    supplemental_pdf: UploadFile | None = File(None),
):
    clean_symbol = "".join(ch for ch in symbol if ch.isdigit()).zfill(6)
    if len(clean_symbol) != 6:
        raise HTTPException(status_code=422, detail="请输入6位A股股票代码")
    cutoff = None
    if as_of_year.strip():
        try:
            cutoff = int(as_of_year)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail="历史回测截止年度不合法") from exc
        if cutoff < 2000 or cutoff > 2100:
            raise HTTPException(status_code=422, detail="历史回测截止年度不合法")
    try:
        saved_pdf = store_supplemental_pdf(supplemental_pdf, clean_symbol)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return run_manager.create(
        clean_symbol,
        max(3, min(years, 8)),
        cutoff,
        include_filing,
        saved_pdf,
    )


@app.get("/api/v2/runs/{run_id}")
def run_api(run_id: str):
    try:
        run = run_manager.get(run_id)
    except KeyError:
        raise HTTPException(status_code=404, detail="分析任务不存在") from None
    return {"run": run, "stages": [{"id": key, "name": name} for key, name in STAGES], "nodes": EXECUTION_NODES}


@app.get("/api/v2/reports")
def reports_api():
    reports = []
    for item in run_manager.list():
        if item["status"] not in {"completed", "completed_with_warnings"} or not item.get("report_id"):
            continue
        pdf = PDF_DIR / f"{item['report_id']}.pdf"
        reports.append({
            "id": item["report_id"],
            "company_name": item["company_name"],
            "symbol": item["symbol"],
            "industry": item.get("industry", ""),
            "risk_level": item.get("risk_level"),
            "risk_score": item.get("risk_score"),
            "created_at": item.get("completed_at"),
            "html_url": item["report_url"],
            "pdf_url": item["pdf_url"],
            "pdf_size": pdf.stat().st_size if pdf.exists() else 0,
            "pages": (item.get("design_qa") or {}).get("pages"),
            "qa_score": (item.get("design_qa") or {}).get("score"),
        })
    return {"reports": reports}


@app.get("/health")
def health():
    return {
        "status": "ok",
        "version": app.version,
        "engine": "ready",
        "storage": REPORT_DIR.exists() and PDF_DIR.parent.exists(),
        "llm_mode": "configured" if os.getenv("LLM_API_KEY", "").strip() else "deterministic_fallback",
    }


@app.post("/api/v1/analyze")
def analyze_api(payload: AnalysisRequest):
    result = service.analyze(
        payload.symbol,
        years=payload.years,
        as_of_year=payload.as_of_year,
        include_filing=payload.include_filing,
    )
    return {
        "report_id": result.report_id,
        "report_url": f"/report/{result.report_id}",
        "company": {
            "symbol": result.dataset.company.symbol,
            "name": result.dataset.company.name,
            "industry": result.dataset.company.industry,
        },
        "period": result.dataset.years,
        "risk_score": result.risk_score,
        "risk_level": result.risk_level,
        "findings": [
            {
                "id": item.rule_id,
                "title": item.title,
                "severity": item.severity,
                "category": item.category,
                "evidence": item.evidence,
                "recommendation": item.recommendation,
            }
            for item in result.findings
        ],
        "llm_used": result.llm_used,
        "warnings": [*result.dataset.warnings, *result.artifact_warnings],
        "artifacts": result.artifact_status,
    }


def main() -> None:
    uvicorn.run("fininsight_cn.web:app", host="127.0.0.1", port=8790, reload=False)


if __name__ == "__main__":
    main()
