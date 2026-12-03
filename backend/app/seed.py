"""Load the CSV master data into SQLite on start-up.

Products and dealers are re-synced from the CSVs on every start (so CSV edits show up).
Learned aliases are kept unless RESET_ON_START=true.
"""
from __future__ import annotations

import csv
import logging
from pathlib import Path

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from .config import get_settings
from .db import Base, engine
from .models import Alias, Dealer, Product

log = logging.getLogger(__name__)


def norm_text(s: str) -> str:
    """Lower-case and collapse whitespace (full normalisation for matching comes in phase 4)."""
    return " ".join(s.lower().split())


def _num(v: str) -> float | None:
    return float(v) if v not in ("", None) else None


def _read(path: Path) -> list[dict]:
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def init_db(session: Session, reset: bool | None = None) -> dict[str, int]:
    """Create tables and (re)load products, dealers and catalogue aliases. Returns row counts."""
    s = get_settings()
    reset = s.reset_on_start if reset is None else reset
    if reset:
        Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)

    products = _read(s.products_csv)
    dealers = _read(s.dealers_csv)

    # Catalogue aliases are rebuilt from the CSV; learned ones are untouched.
    session.execute(delete(Alias).where(Alias.source == "catalogue"))
    for row in products:
        session.merge(Product(
            sku=row["sku"], description=row["description"], category=row["category"],
            subcategory=row["subcategory"], size=row["size"],
            size_mm=int(row["size_mm"]) if row["size_mm"] else None,
            pressure_class=row["pressure_class"], length_m=_num(row["length_m"]), unit=row["unit"],
            list_price=float(row["list_price"]), cost_price=float(row["cost_price"]),
            hsn_code=row["hsn_code"], gst_rate=float(row["gst_rate"]),
        ))
    session.flush()
    learned = {(a.text_norm, a.sku) for a in session.scalars(select(Alias))}
    for row in products:
        for text in filter(None, row["aliases"].split("|")):
            key = (norm_text(text), row["sku"])
            if key not in learned:
                learned.add(key)
                session.add(Alias(text=text, text_norm=key[0], sku=row["sku"], source="catalogue"))
    for row in dealers:
        session.merge(Dealer(**{k: row[k] for k in (
            "dealer_code", "name", "city", "state", "state_code", "gstin", "tier", "credit_terms", "email")}))
    session.commit()

    counts = {
        "products": len(products),
        "dealers": len(dealers),
        "aliases": session.query(Alias).count(),
    }
    log.info("Seeded %s", counts)
    return counts
