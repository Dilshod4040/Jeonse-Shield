"""Test the live price tools (Kakao geocoding + data.go.kr real transactions).

Run:  python scripts/test_live_api.py          (keys come from .env; they are never printed)
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import requests  # noqa: E402

from jeonse_shield import config  # noqa: E402
from jeonse_shield.agents import market_agent  # noqa: E402
from jeonse_shield.tools import geocode, real_transaction_api  # noqa: E402

ADDRESS = "서울특별시 관악구 신림동"   # a real neighbourhood (the synthetic test addresses are invented)
AREA_M2, BUILDING = 26.4, "오피스텔"


def hide(text: str) -> str:
    for k in ("DATA_GO_KR_API_KEY", "KAKAO_REST_API_KEY"):
        v = config.key(k)
        if v:
            text = text.replace(v, "[KEY]")
    return text


print("1) Keys:", {k: bool(config.key(k)) for k in ("DATA_GO_KR_API_KEY", "KAKAO_REST_API_KEY")})

print("\n2) Kakao geocoding:", ADDRESS)
try:
    g = geocode.geocode(ADDRESS)
    print("   ->", g)
except requests.HTTPError as e:
    print("   ERROR", e.response.status_code, hide(e.response.text[:300]))
    g = None

if not g:  # still test data.go.kr with Gwanak-gu's known district code
    print("   (Kakao failed: testing data.go.kr with Gwanak-gu LAWD_CD 11620 instead)")
    g = {"lawd_cd": "11620", "dong": "신림동", "fallback": True}

if g:
    ym = real_transaction_api._months_back(2)[1]   # last full month
    service = real_transaction_api.SERVICES[BUILDING]
    print(f"\n3) data.go.kr raw response ({service.split('/')[0]}, {g['lawd_cd']}, {ym}):")
    r = requests.get(f"{real_transaction_api.BASE}/{service}", timeout=15, params={
        "serviceKey": config.key("DATA_GO_KR_API_KEY"), "LAWD_CD": g["lawd_cd"], "DEAL_YMD": ym,
        "numOfRows": 3, "pageNo": 1})
    print("   HTTP", r.status_code)
    print("  ", hide(r.text[:700]).replace("\n", " "))

    print("\n4) 12 months of trades (tool):")
    try:
        trades = real_transaction_api.fetch_trades(g["lawd_cd"], BUILDING)
        same_dong = [t for t in trades if t["dong"] == g["dong"]]
        print(f"   {len(trades)} trades in the district, {len(same_dong)} in {g['dong']}")
        print("   sample:", same_dong[:2] or trades[:2])
    except Exception as e:
        print("   ERROR", type(e).__name__, hide(str(e))[:300])

    if g.get("fallback"):
        print("\n5) Market agent end to end: skipped until Kakao works")
        sys.exit(0)
    print("\n5) Market agent end to end:")
    est, note = market_agent.estimate(ADDRESS, AREA_M2, BUILDING)
    print("   note:", note)
    print("   estimate:", est.model_dump() if est else None)
