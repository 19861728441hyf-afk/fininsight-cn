from __future__ import annotations

import json
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import akshare as ak
import requests


DETAIL_API = "https://www.cninfo.com.cn/new/announcement/bulletin_detail"


def fetch_annual_report(symbol: str, financial_year: int, cache_dir: Path) -> tuple[Path, dict]:
    cache_dir.mkdir(parents=True, exist_ok=True)
    pdf_path = cache_dir / f"{symbol}_{financial_year}_annual_report.pdf"
    meta_path = cache_dir / f"{symbol}_{financial_year}_annual_report.json"
    if pdf_path.exists() and meta_path.exists():
        return pdf_path, json.loads(meta_path.read_text(encoding="utf-8"))

    publication_year = financial_year + 1
    announcements = ak.stock_zh_a_disclosure_report_cninfo(
        symbol=symbol,
        category="年报",
        start_date=f"{publication_year}0101",
        end_date=f"{publication_year}1231",
    )
    if announcements is None or announcements.empty:
        raise RuntimeError(f"未找到{financial_year}年度报告公告")
    titles = announcements["公告标题"].astype(str)
    candidates = announcements[
        titles.str.contains(f"{financial_year}年年度报告", regex=False)
        & ~titles.str.contains("摘要|英文|取消|关于", regex=True)
    ]
    if candidates.empty:
        raise RuntimeError(f"公告列表中没有可下载的{financial_year}年年度报告正文")
    chosen = candidates.sort_values("公告时间", ascending=False).iloc[0]
    detail_url = str(chosen["公告链接"])
    query = parse_qs(urlparse(detail_url).query)
    response = requests.post(
        DETAIL_API,
        params={
            "announceId": query["announcementId"][0],
            "flag": "false",
            "announceTime": query["announcementTime"][0],
        },
        timeout=30,
    )
    response.raise_for_status()
    announcement = response.json()["announcement"]
    file_url = "https://static.cninfo.com.cn/" + announcement["adjunctUrl"].lstrip("/")
    pdf_response = requests.get(
        file_url,
        headers={"User-Agent": "Mozilla/5.0 FinInsight-CN/0.1"},
        timeout=90,
    )
    pdf_response.raise_for_status()
    if not pdf_response.content.startswith(b"%PDF"):
        raise RuntimeError("公告附件不是有效PDF")
    pdf_path.write_bytes(pdf_response.content)
    metadata = {
        "name": pdf_path.name,
        "title": announcement["announcementTitle"],
        "announcement_date": str(chosen["公告时间"]),
        "detail_url": detail_url,
        "file_url": file_url,
        "source": "巨潮资讯",
        "financial_year": financial_year,
        "automatic": True,
    }
    meta_path.write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8")
    return pdf_path, metadata
