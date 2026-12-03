"""Tool: MOLIT real-transaction SALE prices (국토교통부 실거래가) from data.go.kr.

Needs DATA_GO_KR_API_KEY and approval (활용신청) for the three services below.
Status: tested against the live service on 4 Dec 2026 (Gwanak-gu officetels: 448 sales in 12 months).
Cancelled deals (cdealType set, 해제) are excluded.
"""
from __future__ import annotations

import xml.etree.ElementTree as ET
from datetime import date
from typing import Dict, List

import requests

from .. import config

BASE = "https://apis.data.go.kr/1613000"
SERVICES = {
    "아파트": "RTMSDataSvcAptTrade/getRTMSDataSvcAptTrade",
    "다세대": "RTMSDataSvcRHTrade/getRTMSDataSvcRHTrade",   # 연립·다세대
    "연립": "RTMSDataSvcRHTrade/getRTMSDataSvcRHTrade",
    "오피스텔": "RTMSDataSvcOffiTrade/getRTMSDataSvcOffiTrade",
}


def _months_back(n: int) -> List[str]:
    today = date.today()
    y, m = today.year, today.month
    out = []
    for _ in range(n):
        out.append(f"{y}{m:02d}")
        m -= 1
        if m == 0:
            y, m = y - 1, 12
    return out


def fetch_trades(lawd_cd: str, building_type: str, months: int = 12) -> List[Dict]:
    api_key = config.key("DATA_GO_KR_API_KEY")
    service = SERVICES.get(building_type or "", SERVICES["다세대"])
    if not api_key:
        return []
    trades = []
    for ym in _months_back(months):
        r = requests.get(f"{BASE}/{service}", timeout=15, params={
            "serviceKey": api_key, "LAWD_CD": lawd_cd, "DEAL_YMD": ym, "numOfRows": 1000, "pageNo": 1})
        r.raise_for_status()
        trades += parse_items(r.content)
    return trades


def parse_items(xml_bytes: bytes) -> List[Dict]:
    """Parse one data.go.kr response; skip cancelled deals and malformed rows."""
    out = []
    for item in ET.fromstring(xml_bytes).iter("item"):
        f = {c.tag: (c.text or "").strip() for c in item}
        if f.get("cdealType"):  # deal cancelled (해제) -> not a real price
            continue
        try:
            price = int(f.get("dealAmount", "0").replace(",", "")) * 10_000  # 만원 -> 원
            area = float(f.get("excluUseAr") or 0)
        except ValueError:
            continue
        if price and area:
            out.append({"dong": f.get("umdNm", ""), "area_m2": area, "price_krw": price,
                        "deal_date": f"{f.get('dealYear')}-{f.get('dealMonth')}-{f.get('dealDay')}"})
    return out
