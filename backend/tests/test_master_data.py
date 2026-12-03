"""Integrity checks on data/products.csv, data/dealers.csv and config/pricing.yaml."""
import csv
import hashlib
import re

import pytest

from app.config import get_settings
from app.gstin import is_valid_gstin, state_code
from app.pricing.rules import load_rules

S = get_settings()
# SHA-256 of words that must never appear in the data (real company names). Stored as hashes so the
# names themselves are not written anywhere in this public repo.
FORBIDDEN_SHA256 = {
    "64f7c28eca1102f239c3db43519db9e2c8693e37e10623ed77fbc15e7c7e75c3",
    "d6d016858850d8bfa3b49edf9d29be0d6f0b1dad482f2a922ee65114f3ad1523",
}


@pytest.fixture(scope="module")
def products():
    with S.products_csv.open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


@pytest.fixture(scope="module")
def dealers():
    with S.dealers_csv.open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def test_product_count_and_unique_skus(products):
    assert 230 <= len(products) <= 280
    skus = [p["sku"] for p in products]
    assert len(skus) == len(set(skus))


def test_every_category_present(products):
    cats = {p["category"] for p in products}
    assert {"CPVC pipe", "uPVC pipe", "SWR pipe", "CPVC fitting", "uPVC fitting", "SWR fitting", "Valve", "Tank",
            "Solvent cement"} <= cats


def test_prices_hsn_gst(products):
    for p in products:
        lp, cp = float(p["list_price"]), float(p["cost_price"])
        assert lp > 0 and 0 < cp < lp, p["sku"]
        assert re.fullmatch(r"\d{8}", p["hsn_code"]), p["sku"]
        assert float(p["gst_rate"]) in (5, 12, 18, 28), p["sku"]
        assert p["unit"] in ("piece", "length", "kg")


def test_every_product_has_aliases(products):
    for p in products:
        assert len(p["aliases"].split("|")) >= 3, p["sku"]
    all_aliases = " ".join(p["aliases"] for p in products)
    for word in ("nali", "tanki", "dhakkan", "¾", "L-bow", "solution"):
        assert word in all_aliases


def test_dealers_have_valid_sample_gstins(dealers):
    assert len(dealers) == 50
    for d in dealers:
        assert is_valid_gstin(d["gstin"]), d["gstin"]
        assert state_code(d["gstin"]) == d["state_code"]
        assert "SAMPLE" in d["note"]
        assert d["email"].endswith(".example.com")
    assert len({d["gstin"] for d in dealers}) == 50
    # need both intra-state (CGST+SGST) and inter-state (IGST) dealers for the demo
    assert {d["state_code"] == "27" for d in dealers} == {True, False}


def test_gstin_validator_rejects_bad_input():
    good = "27AAPFU0939F1ZV"
    assert is_valid_gstin(good)
    assert not is_valid_gstin(good[:-1] + "X")  # wrong check digit
    assert not is_valid_gstin("27AAPFU0939F1Z")  # too short
    assert not is_valid_gstin("99AAPFU0939F1ZV")  # no such state


def test_no_real_company_names(products, dealers):
    for row in products + dealers:
        for word in re.findall(r"[a-z]+", " ".join(row.values()).lower()):
            assert hashlib.sha256(word.encode()).hexdigest() not in FORBIDDEN_SHA256, row


def test_pricing_yaml_valid_and_consistent(products, dealers):
    rules = load_rules()
    cats = {p["category"] for p in products}
    assert set(rules.category_discount_pct) == cats
    assert set(rules.tier_discount_pct) == {d["tier"] for d in dealers}
    skus = {p["sku"] for p in products}
    codes = {d["dealer_code"] for d in dealers}
    for code, prices in rules.dealer_special_prices.items():
        assert code in codes
        assert set(prices) <= skus
    assert rules.company_state_code == S.company_state_code
    assert [s.min_qty for s in rules.quantity_slabs] == sorted(s.min_qty for s in rules.quantity_slabs)
