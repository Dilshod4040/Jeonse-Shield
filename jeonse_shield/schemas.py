"""Shared data structures (structured output) used by every agent.

The Document agent must return a RegistryData object — never free text —
so that the rule engine and the other agents can rely on its fields.

Owner: Rustambek (Week 2). Extend fields as you meet real registries.
"""
from __future__ import annotations

from datetime import date
from typing import List, Literal, Optional

from pydantic import BaseModel, Field


class RegistryEntry(BaseModel):
    section: Literal["표제부", "갑구", "을구"]
    rank: Optional[str] = Field(None, description="순위번호 as printed")
    entry_type: str = Field(..., description="e.g. 소유권이전, 근저당권설정, 압류, 신탁")
    registered_on: Optional[date] = None
    amount_krw: Optional[int] = Field(None, description="채권최고액 for mortgages")
    holder: Optional[str] = Field(None, description="creditor / owner (masked if a person)")
    cancelled: bool = Field(False, description="True if struck through / 말소")


class RegistryData(BaseModel):
    address: str
    building_type: Optional[str] = None  # 다세대, 오피스텔, 아파트 ...
    area_m2: Optional[float] = None
    current_owner: Optional[str] = None
    entries: List[RegistryEntry] = []

    def active(self) -> List[RegistryEntry]:
        return [e for e in self.entries if not e.cancelled]

    def senior_debt_krw(self) -> int:
        return sum(e.amount_krw or 0 for e in self.active()
                   if e.section == "을구" and "근저당" in e.entry_type)


class LeaseTerms(BaseModel):
    deposit_krw: int
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    special_terms: List[str] = Field(default_factory=list, description="특약 clauses")


class MarketEstimate(BaseModel):
    low_krw: int
    mid_krw: int
    high_krw: int
    n_comparables: int
    confidence: Literal["low", "medium", "high"]
