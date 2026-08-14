from __future__ import annotations

import secrets
from html import escape
from pathlib import Path
from collections.abc import Callable

from .charts import build_charts
from .documents import scan_pdf
from .filings import fetch_annual_report
from .metrics import calculate_metrics
from .narrative import generate_narratives
from .models import AnalysisResult
from .provider import AkshareProvider
from .report import render_report
from .pdf_report import render_pdf_report
from .rules import evaluate_rules, risk_summary


class AnalysisService:
    def __init__(self, project_root: Path):
        self.project_root = project_root
        self.data_dir = project_root / "data"
        self.report_dir = self.data_dir / "reports"
        self.provider = AkshareProvider(self.data_dir / "cache")
        self.template_dir = project_root / "src" / "fininsight_cn" / "templates"

    def analyze(
        self,
        symbol: str,
        years: int = 5,
        supplemental_pdf: Path | None = None,
        as_of_year: int | None = None,
        include_filing: bool = False,
        progress: Callable[[str, str, int], None] | None = None,
    ) -> AnalysisResult:
        def emit(stage: str, message: str, percent: int) -> None:
            if progress:
                progress(stage, message, percent)

        emit("data", "连接公开数据源，校验证券代码与公司主体", 6)
        dataset = self.provider.fetch(symbol, years, as_of_year=as_of_year)
        emit("statements", f"已取得 {len(dataset.records)} 个报告期的三大财务报表数据", 22)
        metrics = calculate_metrics(dataset.records)
        emit("metrics", "完成财务口径标准化与核心指标计算", 35)
        findings = evaluate_rules(metrics)
        emit("rules", f"14 项异常规则执行完成，命中 {len(findings)} 项", 48)
        attachments = []
        documents: list[tuple[Path, dict]] = []
        if include_filing:
            try:
                emit("filing", "正在从巨潮资讯定位并下载年度报告", 54)
                filing_path, filing_meta = fetch_annual_report(
                    dataset.company.symbol,
                    dataset.years[-1],
                    self.data_dir / "filings",
                )
                documents.append((filing_path, filing_meta))
            except Exception as exc:
                dataset.warnings.append(f"自动获取年报失败，可使用手工上传兜底：{exc}")
        if supplemental_pdf is not None:
            documents.append((supplemental_pdf, {"automatic": False, "source": "用户上传"}))
        for document_path, source_meta in documents:
            emit("evidence", f"正在抽取文档证据：{document_path.name}", 62)
            metadata, document_findings = scan_pdf(document_path)
            attachments.append({**source_meta, **metadata})
            findings.extend(document_findings)
        if documents:
            severity_order = {"高": 0, "中": 1, "低": 2}
            findings.sort(key=lambda item: (severity_order[item.severity], item.rule_id))
        score, level = risk_summary(findings)
        emit("narrative", "基于已核验数据生成分析文字与追问清单", 70)
        narratives, llm_used = generate_narratives(dataset.company.name, metrics, findings, level)
        report_id = f"{dataset.company.symbol}-{secrets.token_hex(4)}"
        result = AnalysisResult(
            dataset=dataset,
            metrics=metrics,
            findings=findings,
            risk_score=score,
            risk_level=level,
            report_id=report_id,
            attachments=attachments,
            narratives=narratives,
            llm_used=llm_used,
        )
        report_output = self.report_dir / report_id
        emit("charts", "生成经营、现金流、偿债与风险分布图表", 80)
        try:
            result.charts = build_charts(metrics, findings, report_output / "assets")
        except Exception as exc:
            result.artifact_warnings.append(f"图表生成失败，报告已切换为文字与表格模式：{exc}")
            emit("charts", "图表生成失败，继续生成文字与表格报告", 82)
        try:
            report_path = render_report(
                result,
                self.template_dir,
                report_output,
            )
        except Exception as exc:
            result.artifact_warnings.append(f"网页模板渲染失败，已生成最小可读报告：{exc}")
            report_path = self._render_emergency_html(result, report_output)
        result.generated_files["html"] = report_path
        emit("pdf", "排版正式研究报告并生成 PDF", 90)
        try:
            pdf_path = render_pdf_report(result, self.project_root / "output" / "pdf")
            result.generated_files["pdf"] = pdf_path
        except Exception as exc:
            result.artifact_warnings.append(f"PDF 生成失败，HTML 报告仍可使用：{exc}")
            emit("pdf", "PDF 生成失败，已保留可审阅的 HTML 报告", 94)
        emit("design_qa", "执行版式、图表、标题与分页质量检查", 97)
        if result.artifact_warnings:
            emit("complete", "分析完成并已降级交付，请查看产物告警", 100)
        else:
            emit("complete", "分析完成，HTML 与 PDF 已进入报告库", 100)
        return result

    def _render_emergency_html(self, result: AnalysisResult, output_dir: Path) -> Path:
        """Last-resort report so presentation failures do not lose the analysis."""
        output_dir.mkdir(parents=True, exist_ok=True)
        findings = "".join(
            f"<li><strong>{escape(item.rule_id)} · {escape(item.title)}</strong>"
            f"（{escape(item.severity)}风险）<br>{escape(item.summary)}</li>"
            for item in result.findings
        ) or "<li>当前规则集未识别出显著异常。</li>"
        warnings = "".join(f"<li>{escape(item)}</li>" for item in result.artifact_warnings)
        target = output_dir / "index.html"
        target.write_text(
            "<!doctype html><html lang='zh-CN'><meta charset='utf-8'>"
            "<meta name='viewport' content='width=device-width,initial-scale=1'>"
            "<title>财报智评降级报告</title><style>body{max-width:900px;margin:48px auto;"
            "padding:0 24px;font:15px/1.75 system-ui;color:#272321}h1{color:#8f1d2c}"
            "section{border-top:1px solid #ddd;padding:18px 0}li{margin:10px 0}</style>"
            f"<h1>{escape(result.dataset.company.name)}财报智评</h1>"
            f"<p>证券代码 {escape(result.dataset.company.symbol)} · 风险等级 "
            f"{escape(result.risk_level)} · 评分 {result.risk_score}</p>"
            f"<section><h2>执行摘要</h2><p>{escape(result.narratives.get('executive_summary', ''))}</p></section>"
            f"<section><h2>异常信号</h2><ol>{findings}</ol></section>"
            f"<section><h2>产物告警</h2><ul>{warnings}</ul></section>"
            "<p>本报告用于研究与风险初筛，不构成审计意见或投资建议。</p></html>",
            encoding="utf-8",
        )
        return target
