from __future__ import annotations

from collections.abc import Callable
from typing import Any

from .models import RiskFinding
from .numbers import fmt_money, fmt_pct, fmt_ratio


def _finding(
    rule_id: str,
    title: str,
    severity: str,
    category: str,
    summary: str,
    evidence: list[str],
    recommendation: str,
) -> RiskFinding:
    score_map = {"高": 18, "中": 10, "低": 5}
    return RiskFinding(
        rule_id=rule_id,
        title=title,
        severity=severity,
        category=category,
        summary=summary,
        evidence=evidence,
        recommendation=recommendation,
        score=score_map[severity],
    )


def evaluate_rules(metrics: list[dict[str, Any]]) -> list[RiskFinding]:
    if not metrics:
        return []
    current = metrics[-1]
    previous = metrics[-2] if len(metrics) > 1 else {}
    findings: list[RiskFinding] = []

    cfo_quality = current.get("cfo_to_profit")
    if cfo_quality is not None and current.get("net_profit", 0) > 0 and cfo_quality < 0.6:
        findings.append(
            _finding(
                "R01", "利润现金含量偏低", "高", "现金流质量",
                "经营活动现金流明显低于净利润，利润尚未充分转化为现金。",
                [f"{current['year']}年净利润 {fmt_money(current.get('net_profit'))}", f"经营现金流 {fmt_money(current.get('operating_cashflow'))}", f"现金含量 {fmt_ratio(cfo_quality)}"],
                "核查应收账款期后回款、收入确认时点、存货采购及其他经营性占款。",
            )
        )

    if (
        current.get("net_profit_growth") is not None
        and current["net_profit_growth"] > 0.1
        and current.get("cfo_growth") is not None
        and current["cfo_growth"] < -0.1
    ):
        findings.append(
            _finding(
                "R02", "利润增长与现金流下降背离", "高", "现金流质量",
                "净利润增长但经营现金流下降，需关注盈利质量和回款压力。",
                [f"净利润同比 {fmt_pct(current['net_profit_growth'])}", f"经营现金流同比 {fmt_pct(current['cfo_growth'])}"],
                "穿透分析客户回款、票据结算、合同资产及收入确认政策。",
            )
        )

    ar_growth, revenue_growth = current.get("receivables_growth"), current.get("revenue_growth")
    if ar_growth is not None and revenue_growth is not None and ar_growth - revenue_growth > 0.2:
        severity = "高" if (current.get("receivables_to_revenue") or 0) > 0.25 else "中"
        findings.append(
            _finding(
                "R03", "应收账款增速显著超过收入", severity, "营运质量",
                "应收类资产扩张快于收入，可能反映回款放缓或信用政策趋松。",
                [f"应收同比 {fmt_pct(ar_growth)}", f"收入同比 {fmt_pct(revenue_growth)}", f"应收/收入 {fmt_pct(current.get('receivables_to_revenue'))}"],
                "检查账龄结构、逾期比例、坏账计提和前五大客户期后回款。",
            )
        )

    inventory_growth = current.get("inventory_growth")
    if inventory_growth is not None and revenue_growth is not None and inventory_growth - revenue_growth > 0.2:
        findings.append(
            _finding(
                "R04", "存货增速显著超过收入", "中", "营运质量",
                "存货增长速度高于收入，可能存在备货过度、销售放缓或跌价风险。",
                [f"存货同比 {fmt_pct(inventory_growth)}", f"收入同比 {fmt_pct(revenue_growth)}", f"存货/收入 {fmt_pct(current.get('inventory_to_revenue'))}"],
                "核查存货库龄、跌价准备、期后销售和渠道库存。",
            )
        )

    if (
        (current.get("cash_to_assets") or 0) > 0.2
        and (current.get("debt_ratio") or 0) > 0.45
        and (current.get("interest_bearing_debt") or 0) > 0
    ):
        findings.append(
            _finding(
                "R05", "高现金与较高负债并存", "中", "资金风险",
                "账面现金占比较高但仍保持较多负债，需关注资金真实性、受限情况和融资必要性。",
                [f"现金/资产 {fmt_pct(current.get('cash_to_assets'))}", f"资产负债率 {fmt_pct(current.get('debt_ratio'))}", f"有息负债 {fmt_money(current.get('interest_bearing_debt'))}"],
                "核查受限资金、存款质押、集团资金归集和借款用途。",
            )
        )

    if (current.get("nonrecurring_share") or 0) > 0.2:
        findings.append(
            _finding(
                "R06", "非经常性损益贡献较高", "中", "利润质量",
                "净利润中非经常性损益占比较高，持续经营盈利能力可能弱于表面利润。",
                [f"非经常性损益 {fmt_money(current.get('nonrecurring_profit'))}", f"占净利润 {fmt_pct(current.get('nonrecurring_share'))}"],
                "拆解政府补助、资产处置、公允价值变动等项目并评估可持续性。",
            )
        )

    if (current.get("goodwill_to_equity") or 0) > 0.3:
        findings.append(
            _finding(
                "R07", "商誉占净资产比例较高", "高", "资产质量",
                "商誉对净资产形成较大覆盖，若并购标的业绩不及预期可能产生减值冲击。",
                [f"商誉 {fmt_money(current.get('goodwill'))}", f"商誉/净资产 {fmt_pct(current.get('goodwill_to_equity'))}"],
                "核查并购标的业绩承诺、减值测试参数和历史预测实现情况。",
            )
        )

    if current.get("gross_margin") is not None and previous.get("gross_margin") is not None:
        margin_change = current["gross_margin"] - previous["gross_margin"]
        if abs(margin_change) > 0.05:
            findings.append(
                _finding(
                    "R08", "毛利率大幅波动", "中", "盈利能力",
                    "毛利率年度变化超过5个百分点，可能反映产品结构、价格、成本或收入确认变化。",
                    [f"上期毛利率 {fmt_pct(previous.get('gross_margin'))}", f"本期毛利率 {fmt_pct(current.get('gross_margin'))}", f"变动 {fmt_pct(margin_change)}"],
                    "结合产品结构、单位售价、原材料成本和同行毛利率进行拆解。",
                )
            )

    if current.get("current_ratio") is not None and current["current_ratio"] < 1:
        findings.append(
            _finding(
                "R09", "流动资产不足以覆盖流动负债", "高", "偿债能力",
                "流动比率低于1，短期偿债安全边际偏弱。",
                [f"流动比率 {fmt_ratio(current.get('current_ratio'))}", f"流动资产 {fmt_money(current.get('current_assets'))}", f"流动负债 {fmt_money(current.get('current_liabilities'))}"],
                "核查短期借款续作、经营现金流、受限资金和一年内刚性支付安排。",
            )
        )

    if current.get("debt_ratio") is not None and previous.get("debt_ratio") is not None:
        debt_change = current["debt_ratio"] - previous["debt_ratio"]
        if current["debt_ratio"] > 0.6 and debt_change > 0.08:
            findings.append(
                _finding(
                    "R10", "杠杆水平快速上升", "高", "偿债能力",
                    "资产负债率处于较高水平且继续明显上升。",
                    [f"上期资产负债率 {fmt_pct(previous.get('debt_ratio'))}", f"本期资产负债率 {fmt_pct(current.get('debt_ratio'))}"],
                    "分析新增负债用途、利率结构、债务期限和现金流覆盖能力。",
                )
            )

    if len(metrics) >= 2 and all((row.get("free_cashflow") or 0) < 0 for row in metrics[-2:]):
        findings.append(
            _finding(
                "R11", "自由现金流连续为负", "中", "现金流质量",
                "连续两期经营现金流不足以覆盖资本开支，外部融资依赖可能上升。",
                [f"{row['year']}年自由现金流 {fmt_money(row.get('free_cashflow'))}" for row in metrics[-2:]],
                "区分扩张性资本开支与维持性资本开支，并核查未来融资计划。",
            )
        )

    if (
        current.get("revenue_growth") is not None
        and current["revenue_growth"] < 0
        and current.get("net_profit_growth") is not None
        and current["net_profit_growth"] > 0.1
    ):
        findings.append(
            _finding(
                "R12", "收入下降但利润明显增长", "中", "利润质量",
                "收入收缩时利润反向增长，需确认是否由成本压缩、投资收益或一次性项目驱动。",
                [f"收入同比 {fmt_pct(current.get('revenue_growth'))}", f"净利润同比 {fmt_pct(current.get('net_profit_growth'))}"],
                "拆解毛利、期间费用、投资收益、资产处置和非经常性损益。",
            )
        )

    if (
        current.get("asset_growth") is not None
        and current.get("revenue_growth") is not None
        and current["asset_growth"] > 0.15
        and current["asset_growth"] - current["revenue_growth"] > 0.25
    ):
        findings.append(
            _finding(
                "R13", "资产扩张未形成匹配收入", "中", "资产效率",
                "资产增速明显高于收入增速，新增资产的运营效率有待验证。",
                [f"资产同比 {fmt_pct(current.get('asset_growth'))}", f"收入同比 {fmt_pct(current.get('revenue_growth'))}"],
                "核查在建工程、固定资产利用率、并购资产和新增产能爬坡情况。",
            )
        )

    if (current.get("accrual_ratio") or 0) > 0.1:
        findings.append(
            _finding(
                "R14", "应计利润比例偏高", "中", "利润质量",
                "净利润与经营现金流的差额相对资产规模偏高，应计项目对利润贡献较大。",
                [f"应计比率 {fmt_pct(current.get('accrual_ratio'))}", f"净利润 {fmt_money(current.get('net_profit'))}", f"经营现金流 {fmt_money(current.get('operating_cashflow'))}"],
                "重点核查应收、存货、合同资产、减值准备和收入截止性。",
            )
        )

    severity_order = {"高": 0, "中": 1, "低": 2}
    return sorted(findings, key=lambda finding: (severity_order[finding.severity], finding.rule_id))


def risk_summary(findings: list[RiskFinding]) -> tuple[int, str]:
    score = min(100, sum(item.score for item in findings))
    if any(item.severity == "高" for item in findings) or score >= 55:
        return score, "高"
    if score >= 20:
        return score, "中"
    return score, "低"
