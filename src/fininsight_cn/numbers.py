from __future__ import annotations

import math
import re
from typing import Any


def parse_cn_number(value: Any) -> float | None:
    """Parse Chinese financial strings into base yuan or decimal ratios."""
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        if isinstance(value, float) and math.isnan(value):
            return None
        return float(value)
    text = str(value).strip().replace(",", "")
    if not text or text.lower() in {"false", "none", "nan", "--", "-"}:
        return None
    negative = text.startswith("(") and text.endswith(")")
    if negative:
        text = text[1:-1]
    multiplier = 1.0
    if text.endswith("万亿"):
        multiplier, text = 1e12, text[:-2]
    elif text.endswith("亿"):
        multiplier, text = 1e8, text[:-1]
    elif text.endswith("万"):
        multiplier, text = 1e4, text[:-1]
    elif text.endswith("元"):
        text = text[:-1]
    is_percent = text.endswith("%")
    if is_percent:
        text = text[:-1]
    match = re.search(r"[-+]?\d+(?:\.\d+)?", text)
    if not match:
        return None
    result = float(match.group()) * multiplier
    if is_percent:
        result /= 100.0
    return -result if negative else result


def safe_div(numerator: float | None, denominator: float | None) -> float | None:
    if numerator is None or denominator in (None, 0):
        return None
    return numerator / denominator


def growth(current: float | None, previous: float | None) -> float | None:
    if current is None or previous in (None, 0):
        return None
    return current / previous - 1


def fmt_money(value: float | None) -> str:
    if value is None:
        return "—"
    sign = "-" if value < 0 else ""
    absolute = abs(value)
    if absolute >= 1e8:
        return f"{sign}{absolute / 1e8:,.2f}亿元"
    if absolute >= 1e4:
        return f"{sign}{absolute / 1e4:,.2f}万元"
    return f"{value:,.2f}元"


def fmt_pct(value: float | None) -> str:
    return "—" if value is None else f"{value * 100:.1f}%"


def fmt_ratio(value: float | None) -> str:
    return "—" if value is None else f"{value:.2f}x"
