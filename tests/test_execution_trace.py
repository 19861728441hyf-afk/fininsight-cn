from types import SimpleNamespace

from fininsight_cn.models import AnalysisResult, CompanyProfile, FinancialDataset
from fininsight_cn.run_manager import EXECUTION_NODES, RunManager, node_for_stage
from fininsight_cn.web import health


def test_every_public_stage_maps_to_an_honest_execution_node():
    expected = {stage for node in EXECUTION_NODES for stage in node["stages"]}
    assert node_for_stage("metrics") == "metrics"
    assert node_for_stage("narrative") == "narrative"
    assert {"data", "rules", "charts", "design_qa", "complete"}.issubset(expected)
    assert any(node["kind"] == "可选 LLM / 模板降级" for node in EXECUTION_NODES)


def test_health_discloses_fallback_mode_without_secrets(monkeypatch):
    monkeypatch.delenv("LLM_API_KEY", raising=False)
    payload = health()
    assert payload["status"] == "ok"
    assert payload["version"] == "0.2.0"
    assert payload["llm_mode"] == "deterministic_fallback"
    assert "key" not in str(payload).lower()


def test_run_manager_archives_html_only_delivery_with_warning(tmp_path):
    html = tmp_path / "data" / "reports" / "600000-demo" / "index.html"
    html.parent.mkdir(parents=True)
    html.write_text("<html>" + "report" * 1000 + "</html>", encoding="utf-8")
    dataset = FinancialDataset(
        company=CompanyProfile(symbol="600000", name="测试公司"),
        records=[{"year": 2023}, {"year": 2024}],
        sources={},
        fetched_at="2026-01-01T00:00:00",
    )
    result = AnalysisResult(
        dataset=dataset,
        metrics=[{"year": 2023}, {"year": 2024}],
        findings=[],
        risk_score=0,
        risk_level="低",
        report_id="600000-demo",
        generated_files={"html": html},
        artifact_warnings=["PDF 生成失败，HTML 报告仍可使用"],
    )
    service = SimpleNamespace(analyze=lambda *args, **kwargs: result)
    manager = RunManager(tmp_path, service)
    manager.executor.shutdown(wait=True)
    manager.executor = SimpleNamespace(submit=lambda *args, **kwargs: None)
    upload = tmp_path / "data" / "uploads" / "evidence.pdf"
    upload.parent.mkdir(parents=True)
    upload.write_bytes(b"%PDF fixture")
    run = manager.create("600000", 5, None, False, upload)
    manager._execute(run["id"])
    archived = manager.get(run["id"])
    assert archived["status"] == "completed_with_warnings"
    assert archived["report_url"] == "/report/600000-demo"
    assert archived["pdf_url"] is None
    assert archived["artifact_status"]["html"] is True
    assert not upload.exists()
