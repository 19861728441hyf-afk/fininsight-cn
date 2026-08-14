"""Export a completed local run into a GitHub-safe example bundle."""

from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path


def export(project_root: Path, run_id: str | None = None) -> Path:
    runs_path = project_root / "data" / "runs.json"
    runs = json.loads(runs_path.read_text(encoding="utf-8"))
    completed = [
        run for run in runs
        if run.get("status") in {"completed", "completed_with_warnings"}
        and run.get("report_id")
        and (run_id is None or run["id"] == run_id)
    ]
    if not completed:
        raise SystemExit("No matching completed run was found.")
    run = max(completed, key=lambda item: item.get("completed_at") or "")
    report_id = run["report_id"]
    target = project_root / "examples" / run["symbol"]
    if target.exists():
        shutil.rmtree(target)
    target.mkdir(parents=True)
    shutil.copytree(project_root / "data" / "reports" / report_id, target / "html")
    pdf = project_root / "output" / "pdf" / f"{report_id}.pdf"
    if pdf.exists():
        shutil.copy2(pdf, target / "report.pdf")
    summary = {
        "sample": True,
        "company": run["company_name"],
        "symbol": run["symbol"],
        "period_years": run["years"],
        "risk_level": run["risk_level"],
        "risk_score": run["risk_score"],
        "finding_count": run["finding_count"],
        "artifact_status": run.get("artifact_status"),
        "delivery_qa": run.get("design_qa"),
        "note": "Generated from public data for demonstration; not investment advice.",
    }
    (target / "summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return target


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-id")
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    print(export(root, args.run_id))


if __name__ == "__main__":
    main()
