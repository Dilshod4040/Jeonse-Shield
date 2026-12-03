"""Tool: MOLIT real-transaction SALE prices (국토교통부 실거래가) from data.go.kr.

Needs DATA_GO_KR_API_KEY (the "Decoding" key) and approval for the three services below.
Status: implemented, not yet tested against the live service — verify field names on the
first real call (print one raw item) because data.go.kr occasionally renames fields.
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
        for item in ET.fromstring(r.content).iter("item"):
            f = {c.tag: (c.text or "").strip() for c in item}
            try:
                price = int(f.get("dealAmount", "0").replace(",", "")) * 10_000  # 만원 -> 원
                area = float(f.get("excluUseAr") or 0)
            except ValueError:
                continue
            if price and area:
                trades.append({"dong": f.get("umdNm", ""), "area_m2": area, "price_krw": price,
                               "deal_date": f"{f.get('dealYear')}-{f.get('dealMonth')}-{f.get('dealDay')}"})
    return trades
