from __future__ import annotations

import re
from pathlib import Path

from pypdf import PdfReader

from .models import RiskFinding


DOCUMENT_RULES = [
    (
        "D01",
        "出现非标准审计意见表述",
        "高",
        re.compile(r"(?<!无)保留意见|否定意见|无法表示意见"),
        "审计意见",
        "阅读全文确认审计意见类型、形成基础及涉及科目的影响范围。",
    ),
    (
        "D02",
        "持续经营存在重大不确定性",
        "高",
        re.compile(r"与持续经营相关的重大不确定性|持续经营能力存在重大不确定性"),
        "持续经营",
        "核查现金流预测、到期债务、融资承诺和管理层改善计划的可实现性。",
    ),
    (
        "D03",
        "会计师事务所发生变更",
        "中",
        re.compile(r"变更会计师事务所|更换会计师事务所|改聘会计师事务所"),
        "治理与审计",
        "核查变更原因、前后任会计师沟通和是否存在审计分歧。",
    ),
    (
        "D04",
        "出现监管调查或行政处罚表述",
        "高",
        re.compile(r"立案调查|行政处罚决定书|涉嫌信息披露违法违规"),
        "监管风险",
        "核查事项进展、责任主体、潜在赔偿以及对财务报表的影响。",
    ),
]

NEGATION_PATTERNS = {
    "D01": re.compile(r"无保留意见"),
    "D02": re.compile(r"不存在.{0,20}重大不确定性|未发现.{0,20}重大不确定性"),
    "D03": re.compile(r"不适用|未改聘|未变更"),
    "D04": re.compile(r"未被立案调查|未受到行政处罚|不存在.{0,20}立案调查"),
}


def _excerpt(text: str, match: re.Match, width: int = 70) -> str:
    start = max(0, match.start() - width)
    end = min(len(text), match.end() + width)
    return re.sub(r"\s+", " ", text[start:end]).strip()


def find_document_signals(pages: list[str], filename: str) -> list[RiskFinding]:
    hits: dict[str, tuple[int, str]] = {}
    for page_number, text in enumerate(pages, start=1):
        for rule_id, _, _, pattern, _, _ in DOCUMENT_RULES:
            if rule_id in hits:
                continue
            match = pattern.search(text)
            if match:
                excerpt = _excerpt(text, match, width=100)
                negation = NEGATION_PATTERNS.get(rule_id)
                if negation and negation.search(excerpt):
                    continue
                hits[rule_id] = (page_number, excerpt)

    findings: list[RiskFinding] = []
    score_map = {"高": 18, "中": 10, "低": 5}
    for rule_id, title, severity, _, category, recommendation in DOCUMENT_RULES:
        if rule_id not in hits:
            continue
        page_number, excerpt = hits[rule_id]
        findings.append(
            RiskFinding(
                rule_id=rule_id,
                title=title,
                severity=severity,
                category=category,
                summary="补充PDF材料中命中了需要人工复核的关键表述。",
                evidence=[f"文件 {filename} 第{page_number}页", f"原文片段：{excerpt}"],
                recommendation=recommendation,
                score=score_map[severity],
            )
        )
    return findings


def scan_pdf(path: Path) -> tuple[dict, list[RiskFinding]]:
    reader = PdfReader(str(path))
    pages: list[str] = []
    for page in reader.pages:
        try:
            pages.append(page.extract_text() or "")
        except Exception:
            pages.append("")
    extracted_chars = sum(len(text) for text in pages)
    findings = find_document_signals(pages, path.name)
    metadata = {
        "name": path.name,
        "pages": len(reader.pages),
        "extracted_chars": extracted_chars,
        "signals": len(findings),
    }
    return metadata, findings
