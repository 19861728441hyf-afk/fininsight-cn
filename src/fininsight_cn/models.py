from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass
class CompanyProfile:
    symbol: str
    name: str
    business: str = ""
    market: str = "A股"
    industry: str = ""
    website: str = ""


@dataclass
class FinancialDataset:
    company: CompanyProfile
    records: list[dict[str, Any]]
    sources: dict[str, str]
    fetched_at: str
    cache_used: bool = False
    warnings: list[str] = field(default_factory=list)

    @property
    def years(self) -> list[int]:
        return [int(row["year"]) for row in self.records]

    @property
    def latest(self) -> dict[str, Any]:
        return self.records[-1]


@dataclass
class RiskFinding:
    rule_id: str
    title: str
    severity: str
    category: str
    summary: str
    evidence: list[str]
    recommendation: str
    score: int


@dataclass
class AnalysisResult:
    dataset: FinancialDataset
    metrics: list[dict[str, Any]]
    findings: list[RiskFinding]
    risk_score: int
    risk_level: str
    report_id: str
    charts: dict[str, str] = field(default_factory=dict)
    generated_files: dict[str, Path] = field(default_factory=dict)
    attachments: list[dict[str, Any]] = field(default_factory=list)
    narratives: dict[str, str] = field(default_factory=dict)
    llm_used: bool = False
    artifact_warnings: list[str] = field(default_factory=list)

    @property
    def artifact_status(self) -> dict[str, bool]:
        """Expose artifact availability without leaking local filesystem paths."""
        return {
            "charts": bool(self.charts),
            "html": "html" in self.generated_files,
            "pdf": "pdf" in self.generated_files,
        }
