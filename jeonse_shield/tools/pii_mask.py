"""Privacy guard: mask personal data BEFORE any text is sent to an LLM.

Owner: Dilshodbek (Week 4). Extend with name masking once real registries are seen.
"""
import re

# 주민등록번호 / 외국인등록번호: 6 digits - 7 digits (often partly starred on registries)
_RRN = re.compile(r"(?<!\d)\d{6}\s*-\s*[\d*]{7}(?![\d*])")
_PHONE = re.compile(r"\b01[016789]-?\d{3,4}-?\d{4}\b")


def mask(text: str) -> str:
    text = _RRN.sub("******-*******", text)
    text = _PHONE.sub("010-****-****", text)
    return text
