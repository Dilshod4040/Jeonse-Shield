"""② Document agent: registry PDF -> RegistryData.

Two methods:
  * llm   — Claude reads the (PII-masked) registry text and fills the RegistryData schema.
            Works for any layout. This is the main method.
  * rules — table parser for the standard 등기사항전부증명서 layout. Used offline
            (no API key) and as the baseline in the evaluation.
"""
from __future__ import annotations

import io
import logging
import re
from datetime import date
from typing import List, Optional, Tuple

import pdfplumber

from ..schemas import RegistryData, RegistryEntry
from ..tools.pii_mask import mask
from ..tracing import traced

logging.getLogger("pdfminer").setLevel(logging.ERROR)

SYSTEM = """You are the Document agent of Jeonse Shield. You read Korean property registries
(등기사항전부증명서) and record every entry exactly as printed.
Rules:
- 표제부: address, building type (e.g. 다세대, 오피스텔, 아파트) and 전용면적 (m²).
- 갑구 (ownership) and 을구 (other rights): one RegistryEntry per row, with section, rank (순위번호),
  entry_type (등기목적), registered_on (접수 date, ISO yyyy-mm-dd).
- For 근저당 entries, amount_krw = 채권최고액 as an integer in KRW (금120,000,000원 -> 120000000).
- A row like "3번압류등기말소" or "1번근저당권설정등기말소" cancels the earlier row with that rank in the
  same section: record the cancelling row too, and set cancelled=true on the earlier row.
- current_owner = holder of the latest 소유권이전 (or 소유권보존 if none).
- Never invent entries. If a value is not printed, leave it null."""


def extract_text(pdf_bytes: bytes) -> str:
    with pdfplumber.open(io.BytesIO(pdf_bytes)) as pdf:
        return "\n".join(page.extract_text() or "" for page in pdf.pages)


def extract_with_llm(pdf_bytes: bytes, llm) -> RegistryData:
    text = mask(extract_text(pdf_bytes))  # personal numbers never reach the model
    return llm.structured(SYSTEM, f"Registry text:\n\n{text}", RegistryData)


# ---------------------------------------------------------------- rule-based parser
_DATE = re.compile(r"(\d{4})\s*년\s*(\d{1,2})\s*월\s*(\d{1,2})\s*일")
_AMOUNT = re.compile(r"채권최고액\s*금\s*([\d,]+)\s*원")
_CANCEL = re.compile(r"^(\d+)번.*말소")


def _clean(cell: Optional[str]) -> str:
    return re.sub(r"\s+", "", cell or "")


def _date(text: str) -> Optional[date]:
    m = _DATE.search(text)
    return date(int(m.group(1)), int(m.group(2)), int(m.group(3))) if m else None


def extract_with_rules(pdf_bytes: bytes) -> RegistryData:
    entries: List[RegistryEntry] = []
    address, bld, area = "", None, None
    with pdfplumber.open(io.BytesIO(pdf_bytes)) as pdf:
        text = "\n".join(p.extract_text() or "" for p in pdf.pages)
        tables = [t for p in pdf.pages for t in p.extract_tables()]
    m = re.search(r"\[집합건물\]\s*(.+)", text)
    if m:
        address = m.group(1).strip()
    sections = ["갑구", "을구"]
    sec_i = 0
    for table in tables:
        header = [_clean(c) for c in table[0]]
        if "건물내역" in header:  # 표제부
            row = table[1]
            bld = next((b for b in ("다세대", "오피스텔", "아파트", "연립", "다가구") if b in (row[1] or "")), None)
            am = re.search(r"([\d.]+)\s*㎡", row[2] or "")
            area = float(am.group(1)) if am else None
            continue
        if not header or "순위번호" not in header[0]:
            continue
        section = sections[min(sec_i, 1)]
        sec_i += 1
        for row in table[1:]:
            if len(row) < 5 or not _clean(row[0]).isdigit():
                continue
            rank, etype = _clean(row[0]), _clean(row[1])
            detail = (row[4] or "").replace("\n", " ")
            amt = _AMOUNT.search(_clean(detail))
            entries.append(RegistryEntry(
                section=section, rank=rank, entry_type=etype, registered_on=_date(_clean(row[2])),
                amount_krw=int(amt.group(1).replace(",", "")) if amt else None,
                holder=detail.strip() or None))
    for e in entries:  # apply cancellations
        c = _CANCEL.match(e.entry_type)
        if c:
            for t in entries:
                if t.section == e.section and t.rank == c.group(1):
                    t.cancelled = True
    owners = [e for e in entries if e.section == "갑구" and "소유권" in e.entry_type and not e.cancelled]
    owner = None
    if owners and owners[-1].holder:
        owner = re.sub(r"\d{6}-[\d*]{7}", "", owners[-1].holder.replace("소유자", "")).strip()
    return RegistryData(address=address, building_type=bld, area_m2=area, current_owner=owner, entries=entries)


@traced("② Document agent")
def run(pdf_bytes: bytes, llm=None) -> Tuple[RegistryData, str]:
    """Returns (registry, method). Falls back to rules if the LLM is unavailable or fails."""
    if llm is not None:
        try:
            return extract_with_llm(pdf_bytes, llm), "llm"
        except Exception as exc:  # network / quota / schema errors -> keep the demo alive, but say so
            logging.warning("LLM extraction failed, using rule parser: %s", exc)
            return extract_with_rules(pdf_bytes), f"rules (AI failed: {str(exc)[:160]})"
    return extract_with_rules(pdf_bytes), "rules"
