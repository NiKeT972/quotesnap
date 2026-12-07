"""Rank catalogue matches and convert written quantities for review."""
import re
import unicodedata

from rapidfuzz import fuzz
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from .config import get_settings
from .match.quantity import to_product_unit
from .models import Product

_INCH_MM = {"1/2": 15, "3/4": 20, "1": 25, "1 1/4": 32, "1 1/2": 40,
            "2": 50, "2 1/2": 65, "3": 80, "4": 110}
_FRACTIONS = str.maketrans({"½": " 1/2", "¼": " 1/4", "¾": " 3/4", "⁄": "/", "″": '"'})
_FAMILY = {"cpvc": "CP-", "upvc": "UP-", "swr": "SWR-"}


def normalize(text):
    value = unicodedata.normalize("NFKC", text.translate(_FRACTIONS)).lower()
    value = re.sub(r"(?<=\d)-(?=\d/\d)", " ", value)
    value = re.sub(r"\b1\.25\b", "1 1/4", value)
    value = re.sub(r"\b1\.5\b", "1 1/2", value)
    value = re.sub(r"\b(\d+)\s*mm\b", r"\1mm", value)
    value = re.sub(r"\bsdr\s*(\d)", r"sdr\1", value)
    value = re.sub(r"\b(?:socket|coupling|jod)\b", "coupler", value)
    value = re.sub(r"\b(?:pvc)\b", "upvc", value)
    value = re.sub(r'\s*(?:"|\binch(?:es)?\b)', " ", value)
    return " ".join(re.sub(r"[^\w./ ]", " ", value).split())


def _size(text):
    mm = re.search(r"\b(\d+)\s*mm\b", text, re.I)
    if mm:
        return int(mm[1])
    inch = re.search(r'(?<![\d/.])(\d+(?:[ -]\d/\d|[.]\d+|/\d)?)\s*(?:["″]|\binch(?:es)?\b)',
                     text.translate(_FRACTIONS), re.I)
    if inch:
        return _INCH_MM.get(normalize(inch[1]))
    fraction = re.search(r"(?<![\d/])(\d+ \d/\d|\d/\d)(?![\d/])", normalize(text))
    return _INCH_MM.get(fraction[1]) if fraction else None


def review_lines(db, lines):
    products = db.scalars(select(Product).options(selectinload(Product.aliases))).all()
    names = {p.sku: [normalize(p.description), *(normalize(a.text) for a in p.aliases)]
             for p in products}
    settings = get_settings()
    result = []
    for line in lines:
        query = normalize(line.item)
        size = _size(line.item)
        family = next((prefix for word, prefix in _FAMILY.items() if word in query.split()), None)
        pressure = re.search(r"\bsdr\d+(?:\.\d+)?\b|\b\d+(?:\.\d+)?(?=\s*kgf?\b)", query)
        rankings = []
        for product in products:
            exact_sku = line.item.strip().upper() == product.sku
            if not exact_sku:
                if family and not product.sku.startswith(family):
                    continue
                if size and product.size_mm != size:
                    continue
                if pressure and not normalize(product.pressure_class).startswith(pressure[0]):
                    continue
            score = 100.0 if exact_sku else max(fuzz.token_sort_ratio(query, name) for name in names[product.sku])
            rankings.append((score, product))
        rankings.sort(key=lambda entry: (-entry[0], entry[1].sku))
        rankings = rankings[:3]
        candidates = []
        for score, product in rankings:
            conversion = None
            if line.quantity is not None:
                conversion = to_product_unit(
                    line.quantity, line.unit, unit=product.unit, category=product.category,
                    subcategory=product.subcategory, size_mm=product.size_mm, length_m=product.length_m,
                )
            compatible = line.unit != "metre" or (product.unit == "length" and bool(product.length_m))
            compatible = compatible and (line.unit not in {"length", "bundle"} or product.unit == "length")
            candidates.append({"sku": product.sku, "description": product.description, "unit": product.unit,
                               "score": round(score, 1), "quantity": conversion.quantity if conversion else None,
                               "quantity_exact": bool(conversion and conversion.exact and compatible)})
        reasons = []
        if not rankings or rankings[0][0] < settings.match_auto_threshold:
            reasons.append("Low catalogue match confidence")
        elif len(rankings) > 1 and rankings[0][0] - rankings[1][0] < settings.match_min_margin:
            reasons.append("Several catalogue items are plausible")
        if line.quantity is None or not candidates or not candidates[0]["quantity_exact"]:
            reasons.append("Confirm the quantity in catalogue units")
        if line.confidence < 0.90:
            reasons.append("Confirm the source text")
        result.append(line.model_dump() | {"candidates": candidates, "review_reasons": reasons,
                                           "selected_sku": None if reasons else candidates[0]["sku"]})
    return result
