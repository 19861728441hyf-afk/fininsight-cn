from __future__ import annotations

from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape

from .models import AnalysisResult
from .numbers import fmt_money, fmt_pct, fmt_ratio


def render_report(result: AnalysisResult, template_dir: Path, output_dir: Path) -> Path:
    output_dir.mkdir(parents=True, exist_ok=True)
    env = Environment(
        loader=FileSystemLoader(template_dir),
        autoescape=select_autoescape(["html", "xml"]),
    )
    env.globals.update(fmt_money=fmt_money, fmt_pct=fmt_pct, fmt_ratio=fmt_ratio)
    template = env.get_template("report.html")
    html = template.render(result=result, latest=result.metrics[-1])
    target = output_dir / "index.html"
    target.write_text(html, encoding="utf-8")
    return target
