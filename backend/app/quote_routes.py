"""Review extracted orders, save immutable prices, and control quote release."""
from collections import deque
from datetime import date, timedelta
from decimal import Decimal
from secrets import compare_digest
from threading import Lock
from time import monotonic
from typing import Literal
from uuid import uuid4

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from fastapi.encoders import jsonable_encoder
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel, Field
from sqlalchemy import select, update
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from .config import REPO_ROOT, get_settings
from .db import get_db
from .groundtruth import GTNote
from .models import Dealer, Product, Quote
from .pricing.quote import ReviewedOrder, price_order
from .pricing.rules import get_rules
from .quote_exports import write_excel, write_pdf
from .quote_input import parse_rows
from .quote_matching import review_lines
from .quote_vision import read_upload

router = APIRouter(prefix="/api")
settings = get_settings()
_SAMPLES = REPO_ROOT / "data" / "synthetic_notes"
_uploads: deque[float] = deque()
_upload_lock = Lock()


class PastedOrder(BaseModel):
    text: str = Field(min_length=1, max_length=20000)


def _review(db, extracted, mode):
    return {"mode": mode, "lines": review_lines(db, extracted),
            "warning": "Check the source for missed or crossed-out items before pricing."}


@router.get("/orders/sample")
def sample_order(db: Session = Depends(get_db)):
    sample = GTNote.load(_SAMPLES / "syn_001.json")
    # Pass only the visible transcript into the matcher, without expected SKUs or converted quantities.
    extracted = parse_rows([(line.text, 1.0) for line in sample.lines])
    return _review(db, extracted, "sample transcript") | {
        "dealer_code": sample.dealer_code, "source_url": "/api/orders/sample/image",
    }


@router.get("/orders/sample/image")
def sample_image():
    return FileResponse(_SAMPLES / "syn_001.jpg", media_type="image/jpeg")


@router.post("/orders/text")
def extract_text(order: PastedOrder, db: Session = Depends(get_db)):
    try:
        extracted = parse_rows([(line, 1.0) for line in order.text.splitlines()])
    except ValueError as error:
        raise HTTPException(422, str(error)) from error
    return _review(db, extracted, "pasted text")


def _admit_upload():
    with _upload_lock:
        now = monotonic()
        while _uploads and _uploads[0] <= now - 3600:
            _uploads.popleft()
        if len(_uploads) >= settings.rate_limit_per_hour:
            raise HTTPException(429, "Document processing limit reached. Try again later or paste order text.")
        _uploads.append(now)


@router.post("/orders/document")
async def extract_document(request: Request, vision: bool = False, db: Session = Depends(get_db)):
    from PIL import Image
    from pypdfium2 import PdfiumError

    payload = bytearray()
    async for chunk in request.stream():
        if len(payload) + len(chunk) > settings.max_upload_mb * 1024 * 1024:
            raise HTTPException(413, f"Uploads may be up to {settings.max_upload_mb} MB.")
        payload.extend(chunk)
    if not payload:
        raise HTTPException(422, "Choose an order photo or PDF.")
    _admit_upload()
    try:
        extracted, extractor, fallback = await run_in_threadpool(
            read_upload, bytes(payload), use_vision=vision, settings=settings,
        )
    except ValueError as error:
        raise HTTPException(422, str(error)) from error
    except (OSError, Image.DecompressionBombError, PdfiumError) as error:
        raise HTTPException(422, "The document could not be opened. Use an unlocked PDF, JPEG, PNG or WebP.") from error
    reviewed = await run_in_threadpool(_review, db, extracted, "document")
    return reviewed | {"extractor": extractor, "vision_fallback": fallback}


def _quote_out(quote):
    return {"id": quote.id, "status": quote.status, **quote.snapshot}


def _get_quote(db, quote_id):
    quote = db.get(Quote, quote_id)
    if quote is None:
        raise HTTPException(404, "Quotation not found.")
    return quote


@router.post("/quotes", status_code=201)
def submit_quote(order: ReviewedOrder, db: Session = Depends(get_db)):
    dealer = db.get(Dealer, order.dealer_code)
    if dealer is None:
        raise HTTPException(422, "Choose a dealer from the dealer records.")
    requested = {item.sku for item in order.items}
    products = {p.sku: p for p in db.scalars(select(Product).where(Product.sku.in_(requested)))}
    if requested - products.keys():
        raise HTTPException(422, "Choose catalogue SKUs for all reviewed lines.")
    rules = get_rules()
    try:
        lines, totals, reasons = price_order(order, dealer, products, rules)
    except ValueError as error:
        raise HTTPException(422, str(error)) from error
    issued = date.today()
    quote_id = uuid4().hex
    quote = Quote(id=quote_id, status="pending_approval" if reasons else "ready",
                  snapshot=jsonable_encoder({
                      "number": f"QS-{issued:%Y%m%d}-{quote_id[:10].upper()}",
                      "issued": issued, "valid_through": issued + timedelta(days=settings.quote_validity_days),
                      "company": settings.company_name, "currency": rules.currency,
                      "dealer": {key: getattr(dealer, key) for key in
                                 ("dealer_code", "name", "city", "state", "gstin", "credit_terms")},
                      "lines": lines, "totals": totals, "approval_reasons": reasons,
                  }, custom_encoder={Decimal: str}))
    db.add(quote)
    db.commit()
    return _quote_out(quote)


def _require_manager(code: str = Header(default="", alias="X-Manager-Code")):
    if not settings.quote_manager_code:
        raise HTTPException(503, "Manager access has not been configured.")
    if not compare_digest(code.encode(), settings.quote_manager_code.encode()):
        raise HTTPException(403, "Manager code is invalid.")


@router.get("/quotes/pending", dependencies=[Depends(_require_manager)])
def pending_quotes(db: Session = Depends(get_db)):
    quotes = db.scalars(select(Quote).where(Quote.status == "pending_approval").limit(100))
    return sorted((_quote_out(q) for q in quotes), key=lambda q: (q["issued"], q["number"]), reverse=True)


@router.get("/quotes/{quote_id}")
def quotation(quote_id: str, db: Session = Depends(get_db)):
    return _quote_out(_get_quote(db, quote_id))


@router.post("/quotes/{quote_id}/approve", dependencies=[Depends(_require_manager)])
def approve_quote(quote_id: str, db: Session = Depends(get_db)):
    result = db.execute(update(Quote).where(Quote.id == quote_id, Quote.status == "pending_approval")
                        .values(status="approved"))
    db.commit()
    quote = _get_quote(db, quote_id)
    if result.rowcount != 1 and quote.status != "approved":
        raise HTTPException(409, "Only pending quotations can be approved.")
    return _quote_out(quote)


@router.get("/quotes/{quote_id}/export/{kind}")
def export_quote(quote_id: str, kind: Literal["pdf", "xlsx"], db: Session = Depends(get_db)):
    quote = _get_quote(db, quote_id)
    if quote.status == "pending_approval":
        raise HTTPException(409, "Manager approval is required before export.")
    renderer, content_type = (write_pdf, "application/pdf") if kind == "pdf" else (
        write_excel, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    return Response(renderer(quote.snapshot), media_type=content_type, headers={
        "Content-Disposition": f'attachment; filename="{quote.snapshot["number"]}.{kind}"',
        "Cache-Control": "no-store",
    })
