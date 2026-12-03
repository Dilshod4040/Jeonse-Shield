"""Shared data structures (structured output) used by every agent."""
from __future__ import annotations

from datetime import date
from typing import List, Literal, Optional

from pydantic import BaseModel, Field

# Entry types that are critical red flags when active (order matters: longest match first)
CRITICAL_KEYS = ["경매개시결정", "가압류", "가처분", "신탁", "압류"]


def critical_key(entry_type: str) -> Optional[str]:
    if "말소" in entry_type:
        return None
    for k in CRITICAL_KEYS:
        if k in entry_type:
            return k
    return None


class RegistryEntry(BaseModel):
    section: Literal["표제부", "갑구", "을구"]
    rank: Optional[str] = Field(None, description="순위번호 as printed, e.g. '2'")
    entry_type: str = Field(..., description="등기목적, e.g. 소유권이전, 근저당권설정, 압류, 신탁, 1번근저당권설정등기말소")
    registered_on: Optional[date] = Field(None, description="접수 date, ISO format")
    amount_krw: Optional[int] = Field(None, description="채권최고액 in KRW for 근저당 entries, as an integer")
    holder: Optional[str] = Field(None, description="creditor / owner / authority")
    cancelled: bool = Field(False, description="True if a later entry cancels it (e.g. '1번근저당권설정등기말소')")


class RegistryData(BaseModel):
    address: str
    building_type: Optional[str] = Field(None, description="다세대, 오피스텔, 아파트 ...")
    area_m2: Optional[float] = Field(None, description="전용면적 in m²")
    current_owner: Optional[str] = None
    entries: List[RegistryEntry] = Field(default_factory=list)

    def active(self) -> List[RegistryEntry]:
        return [e for e in self.entries if not e.cancelled and "말소" not in e.entry_type]

    def mortgages(self) -> List[RegistryEntry]:
        return [e for e in self.active() if e.section == "을구" and "근저당" in e.entry_type]

    def senior_debt_krw(self) -> int:
        return sum(e.amount_krw or 0 for e in self.mortgages())

    def critical_flags(self) -> List[str]:
        return [k for e in self.active() if e.section == "갑구" and (k := critical_key(e.entry_type))]

    def last_owner_change(self) -> Optional[date]:
        dates = [e.registered_on for e in self.active()
                 if e.section == "갑구" and "소유권이전" in e.entry_type and e.registered_on]
        return max(dates) if dates else None


class MarketEstimate(BaseModel):
    low_krw: int
    mid_krw: int
    high_krw: int
    n_comparables: int
    confidence: Literal["low", "medium", "high"]
    source: str = Field(..., description="live_api | sample_data | user_input")
