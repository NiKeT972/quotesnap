"""FastAPI application: JSON API under /api, and the built React UI at /."""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from . import __version__
from .config import get_settings
from .db import SessionLocal, get_db
from .models import Alias, Dealer, Product
from .pricing.rules import get_rules
from .quote_routes import router as quote_router
from .seed import init_db

settings = get_settings()
logging.basicConfig(level=settings.log_level, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("quotesnap")


@asynccontextmanager
async def lifespan(app: FastAPI):
    get_rules()  # validate pricing.yaml early
    with SessionLocal() as db:
        app.state.seed_counts = init_db(db)
    log.info("QuoteSnap %s ready (local OCR, sample catalogue)", __version__)
    yield


app = FastAPI(title="QuoteSnap API", version=__version__, lifespan=lifespan)
app.include_router(quote_router)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    allow_headers=["*"],
)


# --------------------------------------------------------------------------- meta
@app.get("/api/health")
def health():
    return {"status": "ok", "version": __version__}


@app.get("/api/config")
def public_config():
    """Non-secret settings the UI needs (never returns keys)."""
    return {
        "company_name": settings.company_name,
        "company_state_code": get_rules().company_state_code,
        "extractor": settings.active_extractor,
        "vision_providers": settings.vision_providers,
        "demo_mode": settings.demo_mode,
        "groq_configured": bool(settings.groq_api_key),
        "gemini_configured": bool(settings.gemini_api_key),
        "max_upload_mb": settings.max_upload_mb,
        "quote_validity_days": settings.quote_validity_days,
    }


# --------------------------------------------------------------------------- catalogue
def _product_out(p: Product) -> dict:
    return {c: getattr(p, c) for c in (
        "sku", "description", "category", "subcategory", "size", "size_mm", "pressure_class", "length_m",
        "unit", "list_price", "hsn_code", "gst_rate")}


@app.get("/api/categories")
def categories(db: Session = Depends(get_db)):
    rows = db.execute(select(Product.category, func.count()).group_by(Product.category).order_by(Product.category))
    return [{"category": c, "count": n} for c, n in rows]


@app.get("/api/products")
def list_products(
    q: str = Query("", max_length=100, description="Search SKU, description or alias"),
    category: str = Query("", max_length=40),
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
):
    stmt = select(Product)
    if category:
        stmt = stmt.where(Product.category == category)
    if q.strip():
        like = f"%{q.strip().lower()}%"
        alias_skus = select(Alias.sku).where(Alias.text_norm.like(like))
        stmt = stmt.where(or_(func.lower(Product.sku).like(like), func.lower(Product.description).like(like),
                              Product.sku.in_(alias_skus)))
    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    items = db.scalars(stmt.order_by(Product.category, Product.sku).limit(limit).offset(offset)).all()
    return {"total": total, "items": [_product_out(p) for p in items]}


@app.get("/api/products/{sku}")
def get_product(sku: str, db: Session = Depends(get_db)):
    p = db.get(Product, sku)
    if not p:
        raise HTTPException(404, f"Unknown SKU {sku}")
    return {**_product_out(p), "aliases": [{"text": a.text, "source": a.source} for a in p.aliases]}


@app.get("/api/dealers")
def list_dealers(db: Session = Depends(get_db)):
    rows = db.scalars(select(Dealer).order_by(Dealer.dealer_code)).all()
    return [{c: getattr(d, c) for c in ("dealer_code", "name", "city", "state", "state_code", "gstin", "tier",
                                        "credit_terms")} | {"sample": True} for d in rows]


@app.get("/api/pricing-rules")
def pricing_rules():
    return get_rules().model_dump()


# --------------------------------------------------------------------------- UI
# Serve the built React app if it exists (run.bat / run.sh build it). In dev, Vite serves the UI instead.
_dist = settings.frontend_dist
if (_dist / "index.html").exists():
    app.mount("/assets", StaticFiles(directory=_dist / "assets"), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    def spa(path: str):
        if path.startswith("api/"):
            raise HTTPException(404, "Unknown API route")
        f = (_dist / path).resolve()
        if path and f.is_file() and _dist.resolve() in f.parents:
            return FileResponse(f)
        return FileResponse(_dist / "index.html")
