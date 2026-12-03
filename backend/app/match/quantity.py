"""Parse quantities as dealers write them and convert to the product's own unit.

    "10 pcs" -> 10      "2 dozen" -> 24      "3 bundle" -> 30 lengths (1/2" pipe)
    "60 mtr" -> 10 lengths (6 m pipe)        "qty 40" -> 40      "5 Nos." -> 5

Unit words and conversion factors come from config/units.yaml (shared with the note generator).
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import yaml

from ..config import REPO_ROOT

UNITS_YAML = REPO_ROOT / "config" / "units.yaml"
_NUM = r"(\d+(?:\.\d+)?)"


@lru_cache
def load_units(path: Path = UNITS_YAML) -> dict:
    cfg = yaml.safe_load(path.read_text(encoding="utf-8"))
    # reverse lookup: written word -> canonical unit
    cfg["lookup"] = {str(w).lower(): canon for canon, words in cfg["unit_words"].items() for w in words}
    return cfg


@dataclass
class ParsedQty:
    number: float          # the number as written
    unit_word: str | None  # canonical unit as written: piece / dozen / bundle / length / metre / None
    quantity: float        # converted to the product's own unit
    exact: bool = True     # False when a conversion had to round (e.g. 20 mtr of a 6 m pipe)


def split_quantity(text: str) -> tuple[float, str | None] | None:
    """Find '<number> <unit>' or 'qty <number>' in a quantity string. Returns (number, canonical unit)."""
    cfg = load_units()
    t = text.strip().lower()
    m = re.search(rf"\bqty\.?\s*{_NUM}", t)
    if m:
        return float(m.group(1)), None
    m = re.search(rf"{_NUM}\s*([a-z.]+)?", t)
    if not m:
        return None
    word = (m.group(2) or "").strip()
    canon = cfg["lookup"].get(word) or cfg["lookup"].get(word.rstrip("."))
    return float(m.group(1)), canon


def bundle_lengths(category: str, subcategory: str, size_mm: int | None) -> int | None:
    if category not in ("CPVC pipe", "uPVC pipe") or subcategory != "pipe" or not size_mm:
        return None
    for row in load_units()["bundle_lengths"]:
        if size_mm <= row["max_size_mm"]:
            return row["lengths"]
    return None


def to_product_unit(number: float, unit_word: str | None, *, unit: str, category: str = "",
                    subcategory: str = "", size_mm: int | None = None, length_m: float | None = None) -> ParsedQty:
    """Convert a written quantity into the product's own unit (piece or length)."""
    cfg = load_units()
    if unit_word == "dozen":
        return ParsedQty(number, unit_word, number * cfg["dozen_size"])
    if unit_word == "bundle":
        b = bundle_lengths(category, subcategory, size_mm)
        return ParsedQty(number, unit_word, number * b) if b else ParsedQty(number, unit_word, number, exact=False)
    if unit_word == "metre" and unit == "length" and length_m:
        n = number / length_m
        return ParsedQty(number, unit_word, float(math.ceil(n - 1e-9)), exact=abs(n - round(n)) < 1e-9)
    return ParsedQty(number, unit_word, number)


def parse_quantity(text: str, **product) -> ParsedQty | None:
    """split_quantity + to_product_unit. `product` takes unit, category, subcategory, size_mm, length_m."""
    s = split_quantity(text)
    return to_product_unit(*s, **product) if s else None
