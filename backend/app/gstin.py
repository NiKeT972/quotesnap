"""GSTIN format + check-digit validation (used to validate dealer data and manual entry in the UI)."""
from __future__ import annotations

import re

_CHARS = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"
# 2-digit state, 5 letters + 4 digits + 1 letter (PAN), entity number, 'Z', check character
_PATTERN = re.compile(r"^(\d{2})([A-Z]{5}\d{4}[A-Z])([1-9A-Z])Z([0-9A-Z])$")


def check_char(first14: str) -> str:
    total = 0
    for i, ch in enumerate(first14):
        v = _CHARS.index(ch) * (2 if i % 2 else 1)
        total += v // 36 + v % 36
    return _CHARS[-total % 36]


def is_valid_gstin(gstin: str) -> bool:
    g = gstin.strip().upper()
    m = _PATTERN.match(g)
    return bool(m) and 1 <= int(m.group(1)) <= 38 and check_char(g[:14]) == g[14]


def state_code(gstin: str) -> str:
    return gstin.strip()[:2]
