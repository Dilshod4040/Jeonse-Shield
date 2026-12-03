"""Deterministic risk rules for Jeonse Shield.

Design principle: the LLM never does arithmetic. Every number in the final
report is computed here, in plain Python, so it can be unit-tested.

Owner: Dilshodbek (Week 3). Thresholds below are PLACEHOLDERS — finalise them
in Week 1 from the official HUG / MOLIT criteria and record the source of each
value in docs/risk_rules_table.md.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from typing import List, Optional

# --- Thresholds (placeholders, to be confirmed in Week 1) -------------------
SAFE_MAX_RATIO = 0.70      # (senior debt + deposit) / market value <= 70%  -> safe
CAUTION_MAX_RATIO = 0.80   # 70% < ratio <= 80% -> caution;  > 80% -> danger
RECENT_OWNER_CHANGE_DAYS = 90

# Registry entries that are always critical red flags (갑구)
CRITICAL_ENTRY_TYPES = {
    "압류": "Seizure (압류) registered on the property",
    "가압류": "Provisional seizure (가압류) registered on the property",
    "가처분": "Injunction (가처분) registered on the property",
    "신탁": "Trust registration (신탁): the trustee, not the named owner, controls leasing",
    "경매개시결정": "Auction proceedings (경매개시결정) have started",
}

SAFE, CAUTION, DANGER = "safe", "caution", "danger"
_LEVEL_ORDER = {SAFE: 0, CAUTION: 1, DANGER: 2}


@dataclass
class Finding:
    code: str
    level: str
    message: str
    evidence: str = ""  # e.g. "을구 순위번호 1" or "comparable sales, n=12"


@dataclass
class RiskResult:
    level: str
    ratio: Optional[float]
    findings: List[Finding] = field(default_factory=list)


def debt_to_value_ratio(senior_debt_krw: int, deposit_krw: int, market_value_krw: int) -> float:
    """(senior debt + deposit) / market value. Raises on a non-positive value."""
    if market_value_krw <= 0:
        raise ValueError("market value must be positive")
    if senior_debt_krw < 0 or deposit_krw < 0:
        raise ValueError("debt and deposit cannot be negative")
    return (senior_debt_krw + deposit_krw) / market_value_krw


def ratio_level(ratio: float) -> str:
    if ratio <= SAFE_MAX_RATIO:
        return SAFE
    if ratio <= CAUTION_MAX_RATIO:
        return CAUTION
    return DANGER


def assess(
    deposit_krw: int,
    market_value_krw: int,
    senior_debt_krw: int = 0,
    entry_types: Optional[List[str]] = None,
    last_owner_change: Optional[date] = None,
    today: Optional[date] = None,
) -> RiskResult:
    """Combine the ratio rule with registry red flags into one rating.

    The overall level is the worst level among all findings.
    """
    today = today or date.today()
    findings: List[Finding] = []

    ratio = debt_to_value_ratio(senior_debt_krw, deposit_krw, market_value_krw)
    findings.append(Finding(
        code="RATIO",
        level=ratio_level(ratio),
        message=f"(senior debt + deposit) / market value = {ratio:.0%}",
        evidence="을구 mortgages + estimated market value",
    ))

    for t in entry_types or []:
        if t in CRITICAL_ENTRY_TYPES:
            findings.append(Finding(code=f"FLAG_{t}", level=DANGER,
                                    message=CRITICAL_ENTRY_TYPES[t], evidence="갑구"))

    if last_owner_change is not None:
        days = (today - last_owner_change).days
        if 0 <= days <= RECENT_OWNER_CHANGE_DAYS:
            findings.append(Finding(
                code="RECENT_OWNER_CHANGE", level=CAUTION,
                message=f"Ownership changed {days} days ago — a common pattern in jeonse fraud",
                evidence="갑구 소유권이전",
            ))

    overall = max((f.level for f in findings), key=_LEVEL_ORDER.__getitem__)
    return RiskResult(level=overall, ratio=ratio, findings=findings)


# --- Registry-level assessment (used by the agents) --------------------------
from ..tracing import traced  # noqa: E402


@traced("⑤ Risk rules (Python, no LLM)", run_type="tool")
def assess_registry(registry, deposit_krw: int, market_value_krw: Optional[int],
                    today: Optional[date] = None) -> RiskResult:
    """Same rules as assess(), but reads the structured registry and records evidence lines."""
    from ..schemas import critical_key

    today = today or date.today()
    findings: List[Finding] = []
    ratio = None
    debt = registry.senior_debt_krw()
    if market_value_krw:
        ratio = debt_to_value_ratio(debt, deposit_krw, market_value_krw)
        ranks = ", ".join(f"을구 {e.rank}" for e in registry.mortgages()) or "no active 근저당"
        findings.append(Finding(
            code="RATIO", level=ratio_level(ratio),
            message=(f"(senior debt ₩{debt:,} + deposit ₩{deposit_krw:,}) / market value "
                     f"₩{market_value_krw:,} = {ratio:.0%}"),
            evidence=f"{ranks}; market value from comparable sales"))
    else:
        findings.append(Finding(code="NO_MARKET_VALUE", level=CAUTION,
                                message="Market value unknown — the debt ratio could not be calculated",
                                evidence="market agent"))
    for e in registry.active():
        k = critical_key(e.entry_type) if e.section == "갑구" else None
        if k:
            findings.append(Finding(code=f"FLAG_{k}", level=DANGER, message=CRITICAL_ENTRY_TYPES[k],
                                    evidence=f"갑구 {e.rank} {e.entry_type} ({e.registered_on or 'date n/a'})"))
    last = registry.last_owner_change()
    if last is not None:
        days = (today - last).days
        if 0 <= days <= RECENT_OWNER_CHANGE_DAYS:
            findings.append(Finding(
                code="RECENT_OWNER_CHANGE", level=CAUTION,
                message=f"Ownership changed {days} days ago — a common pattern in jeonse fraud",
                evidence=f"갑구 소유권이전 ({last})"))
    overall = max((f.level for f in findings), key=_LEVEL_ORDER.__getitem__)
    return RiskResult(level=overall, ratio=ratio, findings=findings)


ACTIONS = {
    ("RATIO", SAFE): "Double-check the market value with recent nearby sales before signing.",
    ("RATIO", CAUTION): "Negotiate a lower deposit, or ask the landlord to repay part of the mortgage; confirm HUG guarantee eligibility first.",
    ("RATIO", DANGER): "Do not sign at this deposit unless earlier mortgages are cancelled; consider a lower deposit or monthly rent (월세).",
    ("NO_MARKET_VALUE", CAUTION): "Find the market value (e.g. 국토교통부 실거래가 공개시스템) before deciding.",
    "FLAG_신탁": "Obtain the trust deed (신탁원부) and the trustee's written consent to the lease — otherwise do not sign.",
    "FLAG_압류": "Require the seizure to be cancelled (말소) before paying anything.",
    "FLAG_가압류": "Require the provisional seizure to be cancelled (말소) before paying anything.",
    "FLAG_가처분": "Do not sign while an injunction is registered; ask a lawyer.",
    "FLAG_경매개시결정": "Do not sign: the property is already in auction proceedings.",
    "RECENT_OWNER_CHANGE": "Verify the new owner's ID and tax payment certificate, and re-check the registry on the balance payment day.",
}


def actions_for(findings: List[Finding]) -> List[str]:
    out = []
    for f in findings:
        a = ACTIONS.get((f.code, f.level)) or ACTIONS.get(f.code)
        if a and a not in out:
            out.append(a)
    out += ["On the balance payment day: re-check the registry, pay only to the registered owner's account.",
            "On move-in day: report 전입신고 and get 확정일자 the same day, then apply for a deposit guarantee."]
    return out


def clause_ids_for(registry) -> List[str]:
    ids = ["CLAUSE-NO-NEW-RIGHTS", "CLAUSE-TAX", "CLAUSE-GUARANTEE"]
    if registry.mortgages():
        ids.insert(1, "CLAUSE-CANCEL-MORTGAGE")
    return ids
