from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from pathlib import Path
from typing import Callable

import akshare as ak
import pandas as pd

from .models import CompanyProfile, FinancialDataset
from .numbers import parse_cn_number


SOURCES = {
    "income": "同花顺公开财务数据（利润表） https://basic.10jqka.com.cn/new/{symbol}/finance.html",
    "balance": "同花顺公开财务数据（资产负债表） https://basic.10jqka.com.cn/new/{symbol}/finance.html",
    "cashflow": "同花顺公开财务数据（现金流量表） https://basic.10jqka.com.cn/new/{symbol}/finance.html",
    "abstract": "同花顺公开财务摘要 https://basic.10jqka.com.cn/new/{symbol}/finance.html",
}


class AkshareProvider:
    def __init__(self, cache_dir: Path):
        self.cache_dir = cache_dir
        self.cache_dir.mkdir(parents=True, exist_ok=True)

    def _cache_path(self, symbol: str, dataset: str) -> Path:
        return self.cache_dir / f"{symbol}_{dataset}.json"

    def _save_frame(self, symbol: str, dataset: str, frame: pd.DataFrame) -> None:
        payload = {
            "saved_at": datetime.now().isoformat(timespec="seconds"),
            "data": json.loads(frame.to_json(orient="split", force_ascii=False)),
        }
        self._cache_path(symbol, dataset).write_text(
            json.dumps(payload, ensure_ascii=False), encoding="utf-8"
        )

    def _load_frame(self, symbol: str, dataset: str) -> pd.DataFrame | None:
        path = self._cache_path(symbol, dataset)
        if not path.exists():
            return None
        payload = json.loads(path.read_text(encoding="utf-8"))
        data = payload["data"]
        return pd.DataFrame(data=data["data"], columns=data["columns"], index=data["index"])

    def _fetch_one(
        self, symbol: str, dataset: str, fetcher: Callable[[], pd.DataFrame]
    ) -> tuple[pd.DataFrame, bool, str | None]:
        try:
            frame = fetcher()
            if frame is None or frame.empty:
                raise ValueError("数据源返回空表")
            self._save_frame(symbol, dataset, frame)
            return frame, False, None
        except Exception as exc:
            cached = self._load_frame(symbol, dataset)
            if cached is not None and not cached.empty:
                return cached, True, f"{dataset} 实时获取失败，已使用本地缓存：{exc}"
            raise RuntimeError(f"{dataset} 获取失败且没有可用缓存：{exc}") from exc

    def _company_profile(self, symbol: str) -> CompanyProfile:
        name = symbol
        business = ""
        industry = ""
        website = ""
        profile_path = self.cache_dir / f"{symbol}_profile.json"
        try:
            if profile_path.exists():
                profile_data = json.loads(profile_path.read_text(encoding="utf-8"))
            else:
                profile_frame = ak.stock_profile_cninfo(symbol=symbol)
                profile_data = profile_frame.iloc[0].where(pd.notna(profile_frame.iloc[0]), None).to_dict()
                profile_path.write_text(json.dumps(profile_data, ensure_ascii=False), encoding="utf-8")
            name = str(profile_data.get("A股简称") or name).strip()
            business = str(profile_data.get("主营业务") or "").strip()
            industry = str(profile_data.get("所属行业") or "").strip()
            website = str(profile_data.get("官方网站") or "").strip()
        except Exception:
            pass
        names_path = self.cache_dir / "a_share_names.json"
        try:
            if names_path.exists():
                names = pd.DataFrame(json.loads(names_path.read_text(encoding="utf-8")))
            else:
                names = ak.stock_info_a_code_name()
                names_path.write_text(
                    json.dumps(names.to_dict("records"), ensure_ascii=False), encoding="utf-8"
                )
            match = names[names["code"].astype(str).str.zfill(6) == symbol]
            if not match.empty:
                name = str(match.iloc[0]["name"]).strip()
        except Exception:
            pass
        try:
            overview = ak.stock_zyjs_ths(symbol=symbol)
            if not business and overview is not None and not overview.empty and "主营业务" in overview:
                business = str(overview.iloc[0]["主营业务"]).strip()
        except Exception:
            pass
        return CompanyProfile(
            symbol=symbol,
            name=name,
            business=business,
            industry=industry,
            website=website,
        )

    def fetch(self, symbol: str, years: int = 5, as_of_year: int | None = None) -> FinancialDataset:
        symbol = symbol.strip().zfill(6)
        jobs: dict[str, Callable[[], pd.DataFrame]] = {
            "income": lambda: ak.stock_financial_benefit_ths(symbol=symbol, indicator="按年度"),
            "balance": lambda: ak.stock_financial_debt_ths(symbol=symbol, indicator="按年度"),
            "cashflow": lambda: ak.stock_financial_cash_ths(symbol=symbol, indicator="按年度"),
            "abstract": lambda: ak.stock_financial_abstract_ths(symbol=symbol, indicator="按年度"),
        }
        frames: dict[str, pd.DataFrame] = {}
        warnings: list[str] = []
        cache_used = False
        with ThreadPoolExecutor(max_workers=4) as executor:
            futures = {
                executor.submit(self._fetch_one, symbol, key, fn): key
                for key, fn in jobs.items()
            }
            for future in as_completed(futures):
                key = futures[future]
                frame, used_cache, warning = future.result()
                frames[key] = frame
                cache_used = cache_used or used_cache
                if warning:
                    warnings.append(warning)

        records = self._normalize(frames, years, as_of_year)
        if len(records) < 2:
            raise ValueError("至少需要两期年度财务数据才能完成趋势分析")
        return FinancialDataset(
            company=self._company_profile(symbol),
            records=records,
            sources={k: v.format(symbol=symbol) for k, v in SOURCES.items()},
            fetched_at=datetime.now().isoformat(timespec="seconds"),
            cache_used=cache_used,
            warnings=warnings,
        )

    @staticmethod
    def _rows_by_year(frame: pd.DataFrame) -> dict[int, pd.Series]:
        result: dict[int, pd.Series] = {}
        if "报告期" not in frame.columns:
            return result
        for _, row in frame.iterrows():
            try:
                year = int(str(row["报告期"])[:4])
            except (TypeError, ValueError):
                continue
            if 1990 <= year <= 2100:
                result[year] = row
        return result

    @staticmethod
    def _pick(row: pd.Series | None, *names: str) -> float | None:
        if row is None:
            return None
        for name in names:
            if name in row.index:
                value = parse_cn_number(row[name])
                if value is not None:
                    return value
        return None

    def _normalize(
        self, frames: dict[str, pd.DataFrame], years: int, as_of_year: int | None = None
    ) -> list[dict]:
        tables = {key: self._rows_by_year(frame) for key, frame in frames.items()}
        shared_years = sorted(set().union(*(table.keys() for table in tables.values())))
        if as_of_year is not None:
            shared_years = [year for year in shared_years if year <= as_of_year]
        selected_years = shared_years[-max(2, min(years, 10)) :]
        records: list[dict] = []
        for year in selected_years:
            inc = tables["income"].get(year)
            bal = tables["balance"].get(year)
            cash = tables["cashflow"].get(year)
            abstract = tables["abstract"].get(year)
            short_debt = self._pick(bal, "短期借款") or 0.0
            current_long_debt = self._pick(bal, "一年内到期的非流动负债") or 0.0
            long_debt = self._pick(bal, "长期借款") or 0.0
            bonds = self._pick(bal, "应付债券") or 0.0
            records.append(
                {
                    "year": year,
                    "revenue": self._pick(inc, "*营业总收入", "一、营业总收入", "其中：营业收入"),
                    "operating_revenue": self._pick(inc, "其中：营业收入", "*营业总收入"),
                    "cost_of_revenue": self._pick(inc, "其中：营业成本"),
                    "net_profit": self._pick(
                        inc,
                        "*归属于母公司所有者的净利润",
                        "归属于母公司所有者的净利润",
                        "*净利润",
                        "五、净利润",
                    ),
                    "deducted_profit": self._pick(
                        inc, "*扣除非经常性损益后的净利润", "扣除非经常性损益后的净利润"
                    ),
                    "interest_expense": self._pick(inc, "其中：利息费用"),
                    "finance_expense": self._pick(inc, "财务费用"),
                    "investment_income": self._pick(inc, "投资收益"),
                    "total_assets": self._pick(bal, "*资产合计", "资产合计"),
                    "total_liabilities": self._pick(bal, "*负债合计", "负债合计"),
                    "equity": self._pick(
                        bal, "*所有者权益（或股东权益）合计", "所有者权益（或股东权益）合计"
                    ),
                    "cash": self._pick(bal, "总现金", "货币资金"),
                    "receivables": self._pick(bal, "应收票据及应收账款", "应收账款"),
                    "inventory": self._pick(bal, "存货"),
                    "current_assets": self._pick(bal, "流动资产合计"),
                    "current_liabilities": self._pick(bal, "流动负债合计"),
                    "goodwill": self._pick(bal, "商誉"),
                    "interest_bearing_debt": short_debt + current_long_debt + long_debt + bonds,
                    "short_term_debt": short_debt + current_long_debt,
                    "operating_cashflow": self._pick(
                        cash, "*经营活动产生的现金流量净额", "经营活动产生的现金流量净额"
                    ),
                    "capex": self._pick(cash, "购建固定资产、无形资产和其他长期资产支付的现金"),
                    "ending_cash": self._pick(cash, "*期末现金及现金等价物余额", "六、期末现金及现金等价物余额"),
                    "gross_margin_reported": self._pick(abstract, "销售毛利率"),
                    "net_margin_reported": self._pick(abstract, "销售净利率"),
                    "roe_reported": self._pick(abstract, "净资产收益率", "净资产收益率-摊薄"),
                    "current_ratio_reported": self._pick(abstract, "流动比率"),
                    "quick_ratio_reported": self._pick(abstract, "速动比率"),
                    "debt_ratio_reported": self._pick(abstract, "资产负债率"),
                }
            )
        return records
