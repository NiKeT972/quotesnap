"""Compute quotation rates and tax with decimal arithmetic."""
from decimal import Decimal, ROUND_HALF_UP

from pydantic import BaseModel, Field

from .rules import PricingRules


class ReviewedItem(BaseModel):
    sku: str = Field(min_length=1, max_length=40)
    quantity: Decimal = Field(gt=0, le=100000, decimal_places=4)
    extra_discount: Decimal = Field(default=Decimal(0), ge=0, lt=100, decimal_places=2)


class ReviewedOrder(BaseModel):
    dealer_code: str = Field(min_length=1, max_length=10)
    items: list[ReviewedItem] = Field(min_length=1, max_length=100)


def _d(value):
    return Decimal(str(value))


def _round(value, decimals):
    return value.quantize(Decimal(1).scaleb(-decimals), rounding=ROUND_HALF_UP)


def price_order(order, dealer, products, rules: PricingRules):
    lines = []
    reasons = []
    intra_state = dealer.state_code == rules.company_state_code
    money = rules.rounding.line_total_decimals
    for number, item in enumerate(order.items, 1):
        product = products[item.sku]
        listed = _d(product.list_price)
        slab = next((row.extra_discount_pct for row in reversed(rules.quantity_slabs)
                     if item.quantity >= _d(row.min_qty)), 0)
        automatic = sum(map(_d, (rules.tier_discount_pct.get(dealer.tier, 0),
                                 rules.category_discount_pct.get(product.category, 0), slab)))
        discount = min(automatic, _d(rules.max_total_discount_pct))
        special = rules.dealer_special_prices.get(dealer.dealer_code, {}).get(item.sku)
        if special is None:
            discount += item.extra_discount
            if discount > 100:
                raise ValueError(f"Line {number}: combined discount cannot exceed 100%.")
            rate = listed * (1 - discount / 100)
        else:
            if item.extra_discount:
                raise ValueError(f"Line {number}: a fixed dealer price cannot take an extra discount.")
            rate = _d(special)
            discount = (1 - rate / listed) * 100 if listed else Decimal(0)
        rate = _round(rate, rules.rounding.rate_decimals)
        margin = (1 - _d(product.cost_price) / rate) * 100 if rate else Decimal(0)
        if item.extra_discount > _d(rules.approval.salesperson_extra_discount_limit_pct):
            reasons.append(f"Line {number}: extra discount exceeds the salesperson limit.")
        if discount > _d(rules.max_total_discount_pct):
            reasons.append(f"Line {number}: effective discount exceeds the configured ceiling.")
        if margin < _d(rules.approval.margin_floor_pct):
            reasons.append(f"Line {number}: margin is below the configured floor.")
        taxable = _round(rate * item.quantity, money)
        gst_rate = _d(product.gst_rate)
        cgst = sgst = _round(taxable * gst_rate / 200, money) if intra_state else Decimal(0)
        igst = Decimal(0) if intra_state else _round(taxable * gst_rate / 100, money)
        lines.append({
            "sku": item.sku, "description": product.description, "hsn": product.hsn_code,
            "quantity": item.quantity, "unit": product.unit, "list_price": listed, "rate": rate,
            "discount_pct": _round(discount, 2), "taxable": taxable, "gst_rate": gst_rate,
            "cgst": cgst, "sgst": sgst, "igst": igst, "total": taxable + cgst + sgst + igst,
        })
    totals = {key: sum(line[key] for line in lines) for key in ("taxable", "cgst", "sgst", "igst", "total")}
    if totals["taxable"] > _d(rules.approval.max_value_without_approval):
        reasons.append("Taxable value exceeds the quote approval limit.")
    unrounded = totals["total"]
    totals["total"] = _round(unrounded, 0) if rules.rounding.grand_total == "nearest_rupee" else unrounded
    totals["rounding"] = totals["total"] - unrounded
    return lines, totals, reasons
