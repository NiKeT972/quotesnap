"""Read orders locally and retain uncertain source rows for human review."""
from __future__ import annotations

import re
from contextlib import closing
from functools import lru_cache
from io import BytesIO
from threading import Lock

import pypdfium2 as pdfium
from PIL import Image, ImageOps
from pydantic import BaseModel, Field

from .match.quantity import load_units


class ExtractedLine(BaseModel):
    raw: str
    item: str
    quantity: float | None = Field(gt=0, le=100000)
    unit: str | None = None
    confidence: float = Field(ge=0, le=1)


_NUMBER = r"\d{1,6}(?:\.\d{1,4})?"
_SEPARATOR = r"\s*(?:[=:;]|\s[-–—]+\s|\s+[x×]\s+|\t+|\s{2,})\s*"
_LEADING = re.compile(r"^\s*(?:\d{1,3}[.)](?:\s+|(?=\d+/\d+))|[-•]\s+)")
_METADATA = re.compile(r"^\s*(?:(?:from|to|cc|subject|sent|date|dealer|gstin|email):"
                       r"|date\s+\d|requirement\s*$|send quotation (?:please|pls)[.!]?$)", re.I)
_OCR_LOCK = Lock()


def parse_rows(rows: list[tuple[str, float]]) -> list[ExtractedLine]:
    units = load_units()["lookup"]
    unit_words = "|".join(re.escape(word) for word in sorted(units, key=len, reverse=True))
    separated = re.compile(rf"^(?P<item>.+?){_SEPARATOR}(?:qty\.?\s*)?(?P<n>{_NUMBER})"
                           r"\s*(?P<unit>[a-z.]+)?$", re.I)
    suffix = re.compile(rf"^(?P<item>.+?)(?:\s+|(?<=[a-z])[-–—])"
                        rf"(?P<n>{_NUMBER})\s*(?P<unit>{unit_words})(?!\w)\.?$", re.I)
    result = []
    for raw, confidence in rows:
        raw = raw.strip()
        if not raw or _METADATA.match(raw):
            continue
        text = _LEADING.sub("", raw)
        match = separated.fullmatch(text) or suffix.fullmatch(text)
        if match:
            number = float(match["n"])
            written_unit = (match["unit"] or "").lower()
            canonical = units.get(written_unit) or units.get(written_unit.rstrip("."))
            if 0 < number <= 100000 and (canonical or not written_unit):
                result.append(ExtractedLine(raw=raw, item=match["item"].strip(), quantity=number,
                                            unit=canonical, confidence=confidence))
                continue
        result.append(ExtractedLine(raw=raw, item=text, quantity=None, confidence=confidence))
    if len(result) > 100:
        raise ValueError("An order can contain up to 100 lines. Split the document or paste a shorter section.")
    return result


@lru_cache
def _ocr_engine():
    from rapidocr import RapidOCR

    return RapidOCR(params={"EngineConfig.onnxruntime.intra_op_num_threads": 2,
                            "EngineConfig.onnxruntime.inter_op_num_threads": 1})


def _ocr(image: Image.Image) -> list[tuple[str, float]]:
    import numpy as np

    image = ImageOps.exif_transpose(image).convert("RGB")
    image.thumbnail((2200, 2200))
    result = _ocr_engine()(np.asarray(image)[:, :, ::-1].copy())
    return list(zip(result.txts or (), result.scores or ()))


def open_photo(data: bytes) -> Image.Image:
    with Image.open(BytesIO(data), formats=["JPEG", "PNG", "WEBP"]) as image:
        if image.width * image.height > 30_000_000:
            raise ValueError("Images may contain up to 30 megapixels.")
        return ImageOps.exif_transpose(image).convert("RGB")


def read_document(data: bytes) -> list[ExtractedLine]:
    # PDFium uses a process-wide native library. Keep document processing serial.
    with _OCR_LOCK:
        rows = []
        if data.startswith(b"%PDF-"):
            with pdfium.PdfDocument(data) as document:
                if len(document) > 8:
                    raise ValueError("PDF orders may contain up to eight pages.")
                for page in document:
                    with closing(page):
                        with closing(page.get_textpage()) as text_page:
                            text = text_page.get_text_bounded().strip()
                        if text:
                            rows.extend((line, 1.0) for line in text.splitlines())
                        else:
                            scale = min(3, 2200 / max(page.get_size()))
                            with closing(page.render(scale=scale)) as bitmap:
                                rows.extend(_ocr(bitmap.to_pil()))
        else:
            with open_photo(data) as image:
                rows = _ocr(image)
    return parse_rows(rows)
