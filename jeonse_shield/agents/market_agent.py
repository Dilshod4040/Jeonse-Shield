"""③ Market agent: estimate the property's market value from comparable sales.

Source priority:
  1. sample_data — the synthetic test addresses always use their simulated transactions,
                   so the demo and the evaluation stay reproducible
  2. live_api    — real addresses: data.go.kr real-transaction API (+ Kakao geocoding)
  3. user_input  — value typed by the user (low confidence)

Method: price per m² of comparables (same dong, area ±20%), median × area; the
25th/75th percentiles give the low/high range.
"""
from __future__ import annotations

import json
import statistics
from typing import Dict, List, Optional

from .. import config
from ..schemas import MarketEstimate
from ..tools import geocode, real_transaction_api
from ..tracing import traced


def _from_comparables(comps: List[Dict], area: float, source: str) -> Optional[MarketEstimate]:
    ppm = sorted(c["price_krw"] / c["area_m2"] for c in comps if c.get("area_m2"))
    if not ppm:
        return None
    mid = statistics.median(ppm)
    q = statistics.quantiles(ppm, n=4) if len(ppm) >= 2 else [mid, mid, mid]
    spread = (q[2] - q[0]) / mid
    conf = "high" if len(ppm) >= 5 and spread < 0.10 else ("medium" if len(ppm) >= 3 else "low")
    return MarketEstimate(low_krw=int(q[0] * area), mid_krw=int(mid * area), high_krw=int(q[2] * area),
                          n_comparables=len(ppm), confidence=conf, source=source)


def _sample(address: str) -> Optional[List[Dict]]:
    path = config.SYNTHETIC / "comparables.json"
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8")).get(address)
    return None


@traced("③ Market agent", run_type="tool")
def estimate(address: str, area_m2: Optional[float], building_type: Optional[str],
             manual_value_krw: Optional[int] = None) -> tuple[Optional[MarketEstimate], str]:
    """Returns (estimate, note for the agent trace)."""
    comps = _sample(address)
    if comps and area_m2:
        est = _from_comparables(comps, area_m2, "sample_data")
        if est:
            return est, f"synthetic test address: {est.n_comparables} simulated comparable sales"
    if area_m2 and config.key("DATA_GO_KR_API_KEY") and config.key("KAKAO_REST_API_KEY"):
        try:
            g = geocode.geocode(address)
            if g:
                trades = real_transaction_api.fetch_trades(g["lawd_cd"], building_type or "다세대")
                comps = [t for t in trades if t["dong"] == g["dong"] and 0.8 <= t["area_m2"] / area_m2 <= 1.2]
                est = _from_comparables(comps, area_m2, "live_api")
                if est:
                    return est, f"live API: {est.n_comparables} comparable sales in {g['dong']}"
        except Exception as exc:
            note = f"live API failed ({exc.__class__.__name__}); "
        else:
            note = "live API returned no comparables; "
    else:
        note = ""
    if manual_value_krw:
        v = int(manual_value_krw)
        return (MarketEstimate(low_krw=int(v * 0.9), mid_krw=v, high_krw=int(v * 1.1), n_comparables=0,
                               confidence="low", source="user_input"),
                note + "no transaction data; using the value entered by the user (low confidence)")
    return None, note + "no market value available — please enter an estimated value"
