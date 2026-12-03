"""Tool: Kakao Local API, address -> legal-dong code (법정동코드) and dong name.

The first 5 digits of the 10-digit b_code are the LAWD_CD used by the
real-transaction API. Needs KAKAO_REST_API_KEY in .env.
"""
from __future__ import annotations

from typing import Optional

import requests

from .. import config

URL = "https://dapi.kakao.com/v2/local/search/address.json"


def geocode(address: str) -> Optional[dict]:
    api_key = config.key("KAKAO_REST_API_KEY")
    if not api_key:
        return None
    r = requests.get(URL, params={"query": address}, headers={"Authorization": f"KakaoAK {api_key}"}, timeout=10)
    r.raise_for_status()
    docs = r.json().get("documents", [])
    if not docs or not docs[0].get("address"):
        return None
    a = docs[0]["address"]
    return {"b_code": a.get("b_code"), "lawd_cd": (a.get("b_code") or "")[:5],
            "dong": a.get("region_3depth_name"), "x": docs[0].get("x"), "y": docs[0].get("y")}
