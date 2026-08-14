from pathlib import Path

import fininsight_cn.service as service_module
from fininsight_cn.models import CompanyProfile, FinancialDataset
from fininsight_cn.service import AnalysisService


def dataset() -> FinancialDataset:
    return FinancialDataset(
        company=CompanyProfile(symbol="600000", name="测试公司", industry="测试行业"),
        records=[
            {"year": 2023, "operating_revenue": 100.0, "net_profit": 10.0},
            {"year": 2024, "operating_revenue": 110.0, "net_profit": 11.0},
        ],
        sources={"income": "fixture"},
        fetched_at="2026-01-01T00:00:00",
    )


def prepare(monkeypatch, tmp_path: Path) -> AnalysisService:
    service = AnalysisService(tmp_path)
    monkeypatch.setattr(service.provider, "fetch", lambda *args, **kwargs: dataset())
    monkeypatch.setattr(service_module, "calculate_metrics", lambda records: [{"year": 2023}, {"year": 2024}])
    monkeypatch.setattr(service_module, "evaluate_rules", lambda metrics: [])
    monkeypatch.setattr(service_module, "risk_summary", lambda findings: (12, "低"))
    monkeypatch.setattr(
        service_module,
        "generate_narratives",
        lambda *args: ({
            "executive_summary": "摘要",
            "operating_analysis": "经营",
            "risk_analysis": "风险",
            "questions": "问题",
        }, False),
    )
    return service


def test_chart_failure_keeps_html_and_pdf(monkeypatch, tmp_path):
    service = prepare(monkeypatch, tmp_path)
    monkeypatch.setattr(service_module, "build_charts", lambda *args: (_ for _ in ()).throw(RuntimeError("chart boom")))

    def html(result, template_dir, output_dir):
        output_dir.mkdir(parents=True, exist_ok=True)
        target = output_dir / "index.html"
        target.write_text("<html>fallback-safe</html>", encoding="utf-8")
        return target

    def pdf(result, output_dir):
        output_dir.mkdir(parents=True, exist_ok=True)
        target = output_dir / f"{result.report_id}.pdf"
        target.write_bytes(b"%PDF-1.4 fixture")
        return target

    monkeypatch.setattr(service_module, "render_report", html)
    monkeypatch.setattr(service_module, "render_pdf_report", pdf)
    result = service.analyze("600000")
    assert result.artifact_status == {"charts": False, "html": True, "pdf": True}
    assert "图表生成失败" in result.artifact_warnings[0]


def test_pdf_failure_keeps_html(monkeypatch, tmp_path):
    service = prepare(monkeypatch, tmp_path)
    monkeypatch.setattr(service_module, "build_charts", lambda *args: {})

    def html(result, template_dir, output_dir):
        output_dir.mkdir(parents=True, exist_ok=True)
        target = output_dir / "index.html"
        target.write_text("<html>primary artifact</html>", encoding="utf-8")
        return target

    monkeypatch.setattr(service_module, "render_report", html)
    monkeypatch.setattr(service_module, "render_pdf_report", lambda *args: (_ for _ in ()).throw(RuntimeError("pdf boom")))
    result = service.analyze("600000")
    assert result.artifact_status == {"charts": False, "html": True, "pdf": False}
    assert result.generated_files["html"].exists()
    assert "PDF 生成失败" in result.artifact_warnings[-1]


def test_template_failure_creates_emergency_report(monkeypatch, tmp_path):
    service = prepare(monkeypatch, tmp_path)
    monkeypatch.setattr(service_module, "build_charts", lambda *args: {})
    monkeypatch.setattr(service_module, "render_report", lambda *args: (_ for _ in ()).throw(RuntimeError("template boom")))
    monkeypatch.setattr(service_module, "render_pdf_report", lambda *args: (_ for _ in ()).throw(RuntimeError("pdf boom")))
    result = service.analyze("600000")
    html = result.generated_files["html"].read_text(encoding="utf-8")
    assert "财报智评" in html
    assert "测试公司" in html
    assert result.artifact_status["html"] is True
