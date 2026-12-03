"""Typed loader for config/pricing.yaml. A typo in the YAML fails loudly at start-up, not mid-quote."""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, Field, field_validator

from ..config import get_settings


class QuantitySlab(BaseModel):
    min_qty: float = Field(gt=0)
    extra_discount_pct: float = Field(ge=0, le=100)


class ApprovalRules(BaseModel):
    margin_floor_pct: float = Field(ge=0, lt=100)
    salesperson_extra_discount_limit_pct: float = Field(ge=0, le=100)
    max_value_without_approval: float = Field(gt=0)


class Rounding(BaseModel):
    rate_decimals: int = Field(ge=0, le=4)
    line_total_decimals: int = Field(ge=0, le=4)
    grand_total: Literal["nearest_rupee", "none"]


class PricingRules(BaseModel):
    currency: str
    company_state_code: str = Field(pattern=r"^\d{2}$")
    tier_discount_pct: dict[str, float]
    category_discount_pct: dict[str, float]
    quantity_slabs: list[QuantitySlab]
    max_total_discount_pct: float = Field(ge=0, le=100)
    dealer_special_prices: dict[str, dict[str, float]] = Field(default_factory=dict)
    approval: ApprovalRules
    rounding: Rounding

    @field_validator("quantity_slabs")
    @classmethod
    def _sorted(cls, v: list[QuantitySlab]) -> list[QuantitySlab]:
        return sorted(v, key=lambda s: s.min_qty)

    @field_validator("tier_discount_pct", "category_discount_pct")
    @classmethod
    def _pct_range(cls, v: dict[str, float]) -> dict[str, float]:
        bad = {k: x for k, x in v.items() if not 0 <= x <= 100}
        if bad:
            raise ValueError(f"discounts must be between 0 and 100: {bad}")
        return v


def load_rules(path: Path | None = None) -> PricingRules:
    path = path or get_settings().pricing_yaml
    with path.open(encoding="utf-8") as f:
        return PricingRules.model_validate(yaml.safe_load(f))


@lru_cache
def get_rules() -> PricingRules:
    return load_rules()
