"""Every ground-truth file must be valid, refer to real SKUs, and its quantities must agree with the
quantity text (checked with the app's own parser, independently of the generator)."""
import csv
from pathlib import Path

import pytest

from app.config import REPO_ROOT, get_settings
from app.groundtruth import GTNote
from app.match.quantity import parse_quantity

SYN = REPO_ROOT / "data" / "synthetic_notes"
REAL = REPO_ROOT / "data" / "real_notes"


@pytest.fixture(scope="module")
def catalogue():
    with get_settings().products_csv.open(encoding="utf-8") as f:
        return {r["sku"]: r for r in csv.DictReader(f)}


def _files(folder: Path, prefix: str):
    return sorted(folder.glob(f"{prefix}_*.json"))


def test_synthetic_set_complete():
    files = _files(SYN, "syn")
    assert len(files) >= 25
    notes = [GTNote.load(f) for f in files]
    assert {n.difficulty for n in notes} == {"easy", "medium", "hard"}
    assert sum(len(n.struck_lines) for n in notes) >= 5  # crossed-out lines are covered
    assert any(n.effects.get("quarter_turns") for n in notes)  # a sideways photo is covered
    assert len({n.font for n in notes}) >= 5


@pytest.mark.parametrize("path", _files(SYN, "syn") + _files(REAL, "real"), ids=lambda p: p.stem)
def test_note_is_consistent(path, catalogue):
    note = GTNote.load(path)
    assert note.id == path.stem and note.image == f"{path.stem}.jpg"
    if note.source == "synthetic":
        assert (path.parent / note.image).exists()
    assert note.lines, "a note needs at least one line"
    skus = [ln.sku for ln in note.lines]
    assert len(skus) == len(set(skus)), "duplicate SKU in one note"
    for ln in note.lines:
        p = catalogue.get(ln.sku)
        assert p, f"unknown SKU {ln.sku}"
        assert ln.unit == p["unit"]
        if ln.qty_written:
            q = parse_quantity(ln.qty_written, unit=p["unit"], category=p["category"],
                               subcategory=p["subcategory"], size_mm=int(p["size_mm"]) if p["size_mm"] else None,
                               length_m=float(p["length_m"]) if p["length_m"] else None)
            assert q and q.exact and q.quantity == ln.quantity, (ln.qty_written, ln.quantity)
        if ln.polygon:
            assert len(ln.polygon) == 4
