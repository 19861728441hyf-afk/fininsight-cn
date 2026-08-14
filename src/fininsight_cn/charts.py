from __future__ import annotations

import base64
from io import BytesIO
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from .models import RiskFinding


COLORS = {
    "navy": "#292725",
    "blue": "#9E2430",
    "cyan": "#D8A85D",
    "orange": "#D46A54",
    "red": "#A33B35",
    "green": "#627B68",
    "gray": "#9A938A",
}


def _setup() -> None:
    plt.rcParams.update(
        {
            "font.sans-serif": ["Microsoft YaHei", "SimHei", "Arial Unicode MS", "DejaVu Sans"],
            "axes.unicode_minus": False,
            "figure.facecolor": "white",
            "axes.facecolor": "white",
            "axes.edgecolor": "#D9D3CB",
            "axes.labelcolor": "#625D57",
            "xtick.color": "#726C66",
            "ytick.color": "#726C66",
            "grid.color": "#E9E4DD",
            "grid.linewidth": 0.8,
        }
    )


def _encode(fig: plt.Figure, target: Path | None = None) -> str:
    buffer = BytesIO()
    fig.savefig(buffer, format="png", dpi=300, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    payload = buffer.getvalue()
    if target is not None:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(payload)
    return "data:image/png;base64," + base64.b64encode(payload).decode("ascii")


def build_charts(
    metrics: list[dict],
    findings: list[RiskFinding],
    output_dir: Path | None = None,
) -> dict[str, str]:
    _setup()
    years = [str(row["year"]) for row in metrics]
    x = np.arange(len(years))

    fig1, ax1 = plt.subplots(figsize=(10.2, 4.4))
    width = 0.24
    series = [
        ("营业收入", [((r.get("revenue_value") or 0) / 1e8) for r in metrics], COLORS["blue"]),
        ("归母净利润", [((r.get("net_profit") or 0) / 1e8) for r in metrics], COLORS["orange"]),
        ("经营现金流", [((r.get("operating_cashflow") or 0) / 1e8) for r in metrics], COLORS["cyan"]),
    ]
    for offset, (label, values, color) in zip([-width, 0, width], series):
        ax1.bar(x + offset, values, width, label=label, color=color, zorder=3)
    ax1.set_title("经营规模与现金创造（亿元）", loc="left", fontsize=14, fontweight="bold", color=COLORS["navy"])
    ax1.set_xticks(x, years)
    ax1.grid(axis="y", zorder=0)
    ax1.spines[["top", "right"]].set_visible(False)
    ax1.legend(frameon=False, ncol=3, loc="upper left")

    fig2, ax2 = plt.subplots(figsize=(10.2, 4.4))
    margin_series = [
        ("毛利率", [r.get("gross_margin") for r in metrics], COLORS["blue"]),
        ("净利率", [r.get("net_margin") for r in metrics], COLORS["orange"]),
        ("资产负债率", [r.get("debt_ratio") for r in metrics], COLORS["red"]),
    ]
    for label, values, color in margin_series:
        clean = [np.nan if v is None else v * 100 for v in values]
        ax2.plot(years, clean, marker="o", linewidth=2.4, markersize=5, label=label, color=color)
    ax2.set_title("核心比率趋势（%）", loc="left", fontsize=14, fontweight="bold", color=COLORS["navy"])
    ax2.grid(axis="y")
    ax2.spines[["top", "right"]].set_visible(False)
    ax2.legend(frameon=False, ncol=3, loc="upper left")

    fig3, ax3 = plt.subplots(figsize=(10.2, 4.4))
    balance_series = [
        ("总资产", [((r.get("total_assets") or 0) / 1e8) for r in metrics], COLORS["blue"]),
        ("总负债", [((r.get("total_liabilities") or 0) / 1e8) for r in metrics], COLORS["red"]),
        ("净资产", [((r.get("equity") or 0) / 1e8) for r in metrics], COLORS["green"]),
    ]
    for label, values, color in balance_series:
        ax3.plot(years, values, marker="o", linewidth=2.5, label=label, color=color)
    ax3.set_title("资产负债结构（亿元）", loc="left", fontsize=14, fontweight="bold", color=COLORS["navy"])
    ax3.grid(axis="y")
    ax3.spines[["top", "right"]].set_visible(False)
    ax3.legend(frameon=False, ncol=3, loc="upper left")

    fig4, ax4 = plt.subplots(figsize=(10.2, 2.8))
    counts = [sum(f.severity == level for f in findings) for level in ["高", "中", "低"]]
    bars = ax4.barh(["高风险", "中风险", "低风险"], counts, color=[COLORS["red"], COLORS["orange"], COLORS["green"]], height=0.48)
    ax4.set_title("异常信号分布", loc="left", fontsize=14, fontweight="bold", color=COLORS["navy"])
    ax4.spines[["top", "right", "left", "bottom"]].set_visible(False)
    ax4.tick_params(axis="x", bottom=False, labelbottom=False)
    ax4.bar_label(bars, padding=6, color=COLORS["navy"], fontweight="bold")
    ax4.set_xlim(0, max(counts + [1]) * 1.3)

    return {
        "performance": _encode(fig1, output_dir / "performance.png" if output_dir else None),
        "ratios": _encode(fig2, output_dir / "ratios.png" if output_dir else None),
        "balance": _encode(fig3, output_dir / "balance.png" if output_dir else None),
        "risk_distribution": _encode(fig4, output_dir / "risk_distribution.png" if output_dir else None),
    }
