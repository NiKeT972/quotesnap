"""Database tables for the catalogue, dealers and quotations."""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import JSON, DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base


def _now() -> datetime:
    return datetime.now(timezone.utc)


class Product(Base):
    __tablename__ = "products"

    sku: Mapped[str] = mapped_column(String(40), primary_key=True)
    description: Mapped[str] = mapped_column(String(200))
    category: Mapped[str] = mapped_column(String(40), index=True)
    subcategory: Mapped[str] = mapped_column(String(40))
    size: Mapped[str] = mapped_column(String(30), index=True)
    size_mm: Mapped[int | None] = mapped_column(Integer, nullable=True)
    pressure_class: Mapped[str] = mapped_column(String(30), default="")
    length_m: Mapped[float | None] = mapped_column(Float, nullable=True)
    unit: Mapped[str] = mapped_column(String(10))
    list_price: Mapped[float] = mapped_column(Float)
    cost_price: Mapped[float] = mapped_column(Float)
    hsn_code: Mapped[str] = mapped_column(String(8))
    gst_rate: Mapped[float] = mapped_column(Float)

    aliases: Mapped[list[Alias]] = relationship(back_populates="product", cascade="all, delete-orphan")


class Dealer(Base):
    __tablename__ = "dealers"

    dealer_code: Mapped[str] = mapped_column(String(10), primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    city: Mapped[str] = mapped_column(String(60))
    state: Mapped[str] = mapped_column(String(60))
    state_code: Mapped[str] = mapped_column(String(2))
    gstin: Mapped[str] = mapped_column(String(15), unique=True)
    tier: Mapped[str] = mapped_column(String(20))
    credit_terms: Mapped[str] = mapped_column(String(20))
    email: Mapped[str] = mapped_column(String(120))


class Alias(Base):
    """A way of writing a product. `source` is 'catalogue' (seeded) or 'learned' (from a salesperson's fix)."""

    __tablename__ = "aliases"
    __table_args__ = (UniqueConstraint("text_norm", "sku", name="uq_alias_text_sku"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    text: Mapped[str] = mapped_column(Text)
    text_norm: Mapped[str] = mapped_column(String(200), index=True)  # lower-cased, single-spaced
    sku: Mapped[str] = mapped_column(ForeignKey("products.sku", ondelete="CASCADE"), index=True)
    source: Mapped[str] = mapped_column(String(12), default="catalogue")
    times_used: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)

    product: Mapped[Product] = relationship(back_populates="aliases")


class Quote(Base):
    __tablename__ = "quotes"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    status: Mapped[str] = mapped_column(String(20), index=True)
    snapshot: Mapped[dict] = mapped_column(JSON)
