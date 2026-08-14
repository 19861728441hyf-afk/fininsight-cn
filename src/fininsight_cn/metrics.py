from __future__ import annotations

from typing import Any

from .numbers import growth, safe_div


def calculate_metrics(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    metrics: list[dict[str, Any]] = []
    for index, row in enumerate(records):
        previous = records[index - 1] if index else None
        revenue = row.get("operating_revenue") or row.get("revenue")
        net_profit = row.get("net_profit")
        cfo = row.get("operating_cashflow")
        gross_margin = row.get("gross_margin_reported")
        if gross_margin is None:
            gross_margin = safe_div(
                None if revenue is None or row.get("cost_of_revenue") is None else revenue - row["cost_of_revenue"],
                revenue,
            )
        net_margin = row.get("net_margin_reported") or safe_div(net_profit, revenue)
        debt_ratio = row.get("debt_ratio_reported") or safe_div(
            row.get("total_liabilities"), row.get("total_assets")
        )
        current_ratio = row.get("current_ratio_reported") or safe_div(
            row.get("current_assets"), row.get("current_liabilities")
        )
        quick_ratio = row.get("quick_ratio_reported")
        if quick_ratio is None:
            current_assets = row.get("current_assets")
            inventory = row.get("inventory") or 0
            quick_ratio = safe_div(
                None if current_assets is None else current_assets - inventory,
                row.get("current_liabilities"),
            )
        fcf = None if cfo is None else cfo - (row.get("capex") or 0)
        nonrecurring = None
        if net_profit is not None and row.get("deducted_profit") is not None:
            nonrecurring = net_profit - row["deducted_profit"]
        item = {
            **row,
            "revenue_value": revenue,
            "revenue_growth": growth(revenue, (previous or {}).get("operating_revenue") or (previous or {}).get("revenue")),
            "net_profit_growth": growth(net_profit, (previous or {}).get("net_profit")),
            "cfo_growth": growth(cfo, (previous or {}).get("operating_cashflow")),
            "asset_growth": growth(row.get("total_assets"), (previous or {}).get("total_assets")),
            "receivables_growth": growth(row.get("receivables"), (previous or {}).get("receivables")),
            "inventory_growth": growth(row.get("inventory"), (previous or {}).get("inventory")),
            "gross_margin": gross_margin,
            "net_margin": net_margin,
            "debt_ratio": debt_ratio,
            "current_ratio": current_ratio,
            "quick_ratio": quick_ratio,
            "roe": row.get("roe_reported") or safe_div(net_profit, row.get("equity")),
            "roa": safe_div(net_profit, row.get("total_assets")),
            "cfo_to_profit": safe_div(cfo, net_profit),
            "receivables_to_revenue": safe_div(row.get("receivables"), revenue),
            "inventory_to_revenue": safe_div(row.get("inventory"), revenue),
            "cash_to_assets": safe_div(row.get("cash"), row.get("total_assets")),
            "debt_to_cash": safe_div(row.get("interest_bearing_debt"), row.get("cash")),
            "goodwill_to_equity": safe_div(row.get("goodwill"), row.get("equity")),
            "capex_to_revenue": safe_div(row.get("capex"), revenue),
            "free_cashflow": fcf,
            "free_cashflow_margin": safe_div(fcf, revenue),
            "nonrecurring_profit": nonrecurring,
            "nonrecurring_share": safe_div(nonrecurring, abs(net_profit) if net_profit else None),
            "accrual_ratio": safe_div(
                None if net_profit is None or cfo is None else net_profit - cfo,
                row.get("total_assets"),
            ),
        }
        metrics.append(item)
    return metrics
