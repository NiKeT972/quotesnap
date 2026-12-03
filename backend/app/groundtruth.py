"""Ground-truth label format for order-note images (synthetic and real). Used by the generator, tests and eval.

One JSON file per image, next to it: `syn_001.jpg` + `syn_001.json`, `real_001.jpg` + `real_001.json`.
Only `sku` and `quantity` per line are required; the rest helps debugging and the review-screen demo.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field

Point = tuple[int, int]


class GTLine(BaseModel):
    sku: str
    quantity: float = Field(gt=0, description="In the product's own unit (piece or length)")
    unit: Literal["piece", "length", "kg"] = "piece"
    text: str = Field("", description="The full line as written, e.g. '3) cpvc elbo 3/4 - 2 dozen'")
    item_text: str = ""
    qty_written: str = Field("", description="Quantity exactly as written, e.g. '2 dozen'")
    polygon: list[Point] | None = Field(None, description="4 corners of the line in image pixels")


class GTStruck(BaseModel):
    """A crossed-out line: it must NOT appear in the extracted order."""
    text: str
    polygon: list[Point] | None = None


class GTNote(BaseModel):
    id: str
    image: str
    source: Literal["synthetic", "real"]
    difficulty: Literal["easy", "medium", "hard", "real"] = "real"
    dealer_code: str | None = None
    dealer_name_written: str = ""
    font: str = ""
    effects: dict = Field(default_factory=dict)
    lines: list[GTLine]
    struck_lines: list[GTStruck] = Field(default_factory=list)
    notes: str = ""

    @classmethod
    def load(cls, path: Path) -> GTNote:
        return cls.model_validate(json.loads(Path(path).read_text(encoding="utf-8")))

    def save(self, path: Path) -> None:
        Path(path).write_text(self.model_dump_json(indent=2, exclude_none=True) + "\n", encoding="utf-8")
