from __future__ import annotations

import json
import os
from typing import Any

import requests

from .models import RiskFinding
from .numbers import fmt_money, fmt_pct, fmt_ratio


def _deterministic_narrative(company: str, metrics: list[dict], findings: list[RiskFinding], risk_level: str) -> dict[str, str]:
    latest = metrics[-1]
    high_count = sum(item.severity == "高" for item in findings)
    finding_names = "、".join(item.title for item in findings[:4]) or "当前规则集未识别出显著异常"
    revenue_direction = "增长" if (latest.get("revenue_growth") or 0) >= 0 else "下降"
    profit_direction = "增长" if (latest.get("net_profit_growth") or 0) >= 0 else "下降"
    return {
        "executive_summary": (
            f"{company}本期营业收入为{fmt_money(latest.get('revenue_value'))}，同比{revenue_direction}"
            f"{fmt_pct(abs(latest.get('revenue_growth') or 0))}；归母净利润为{fmt_money(latest.get('net_profit'))}，"
            f"同比{profit_direction}{fmt_pct(abs(latest.get('net_profit_growth') or 0))}。"
            f"规则引擎给出的综合风险等级为{risk_level}，共识别{len(findings)}项异常信号，其中高风险{high_count}项。"
        ),
        "operating_analysis": (
            f"最新毛利率为{fmt_pct(latest.get('gross_margin'))}，净利率为{fmt_pct(latest.get('net_margin'))}，"
            f"经营现金流为{fmt_money(latest.get('operating_cashflow'))}，利润现金含量为{fmt_ratio(latest.get('cfo_to_profit'))}。"
            "建议将收入和利润变化与现金回款、应收账款及存货变化结合判断，避免仅依据利润表评价经营质量。"
        ),
        "risk_analysis": f"本期重点关注：{finding_names}。所有信号均需结合年报附注、审计报告和期后事项进一步核查，不应直接等同于财务舞弊结论。",
        "questions": "建议管理层或分析人员优先回答：利润增长能否被现金流支持？应收和存货变化是否符合业务节奏？重大资产、融资及非经常性项目是否具有可持续性？",
    }


def _payload(company: str, metrics: list[dict], findings: list[RiskFinding]) -> dict[str, Any]:
    metric_fields = [
        "year", "revenue_value", "revenue_growth", "net_profit", "net_profit_growth",
        "operating_cashflow", "cfo_to_profit", "gross_margin", "net_margin", "debt_ratio",
        "current_ratio", "receivables_to_revenue", "inventory_to_revenue", "free_cashflow",
    ]
    return {
        "company": company,
        "metrics": [{key: row.get(key) for key in metric_fields} for row in metrics],
        "findings": [
            {"id": item.rule_id, "title": item.title, "severity": item.severity, "evidence": item.evidence}
            for item in findings
        ],
    }


def generate_narratives(company: str, metrics: list[dict], findings: list[RiskFinding], risk_level: str) -> tuple[dict[str, str], bool]:
    fallback = _deterministic_narrative(company, metrics, findings, risk_level)
    api_key = os.getenv("LLM_API_KEY", "").strip()
    if not api_key:
        return fallback, False
    base_url = os.getenv("LLM_BASE_URL", "https://api.deepseek.com/v1").rstrip("/")
    model = os.getenv("LLM_MODEL", "deepseek-chat")
    timeout = int(os.getenv("LLM_TIMEOUT_SECONDS", "90"))
    prompt = (
        "你是严谨的中国上市公司财务分析师。只允许使用下方JSON中的已核验数据，不得补充不存在的数字、新闻或结论。"
        "请输出严格JSON对象，字段为executive_summary、operating_analysis、risk_analysis、questions。"
        "每个字段150至280字；区分事实、推断和待核查事项；不得给出买卖建议。\n"
        + json.dumps(_payload(company, metrics, findings), ensure_ascii=False)
    )
    try:
        response = requests.post(
            f"{base_url}/chat/completions",
            headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
            json={
                "model": model,
                "messages": [
                    {"role": "system", "content": "你负责基于确定性财务计算生成可审阅的分析文字。"},
                    {"role": "user", "content": prompt},
                ],
                "temperature": 0.2,
                "response_format": {"type": "json_object"},
            },
            timeout=timeout,
        )
        response.raise_for_status()
        content = response.json()["choices"][0]["message"]["content"].strip()
        if content.startswith("```"):
            content = content.strip("`").removeprefix("json").strip()
        parsed = json.loads(content)
        required = {"executive_summary", "operating_analysis", "risk_analysis", "questions"}
        if not required.issubset(parsed):
            raise ValueError("模型返回字段不完整")
        return {key: str(parsed[key]) for key in required}, True
    except Exception:
        return fallback, False
