"""Check ground-truth labels for real (and synthetic) notes before running the evaluation.

    python scripts/check_labels.py              # real notes
    python scripts/check_labels.py --synthetic  # synthetic notes

Reports: missing photos, unknown SKUs, quantities that don't agree with the written quantity.
"""
from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))
from app.groundtruth import GTNote  # noqa: E402
from app.match.quantity import parse_quantity  # noqa: E402

PHOTO_EXT = (".jpg", ".jpeg", ".png", ".heic", ".JPG", ".JPEG", ".PNG", ".HEIC")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--synthetic", action="store_true")
    args = ap.parse_args()
    folder = ROOT / "data" / ("synthetic_notes" if args.synthetic else "real_notes")
    prefix = "syn" if args.synthetic else "real"
    with (ROOT / "data" / "products.csv").open(encoding="utf-8") as f:
        cat = {r["sku"]: r for r in csv.DictReader(f)}

    problems = photos = 0
    files = sorted(folder.glob(f"{prefix}_*.json"))
    for path in files:
        try:
            note = GTNote.load(path)
        except Exception as e:  # noqa: BLE001 - report any parse/validation error
            print(f"  {path.name}: INVALID JSON/SCHEMA - {e}")
            problems += 1
            continue
        photo = next((path.with_suffix(ext) for ext in PHOTO_EXT if path.with_suffix(ext).exists()), None)
        photos += bool(photo)
        issues = []
        for ln in note.lines:
            p = cat.get(ln.sku)
            if not p:
                issues.append(f"unknown SKU {ln.sku}")
                continue
            if ln.unit != p["unit"]:
                issues.append(f"{ln.sku}: unit should be '{p['unit']}'")
            if ln.qty_written:
                q = parse_quantity(ln.qty_written, unit=p["unit"], category=p["category"],
                                   subcategory=p["subcategory"], size_mm=int(p["size_mm"] or 0) or None,
                                   length_m=float(p["length_m"]) if p["length_m"] else None)
                if not q or q.quantity != ln.quantity:
                    issues.append(f"{ln.sku}: '{ln.qty_written}' means {q.quantity if q else '?'}, "
                                  f"label says {ln.quantity}")
        status = "photo OK " if photo else "NO PHOTO "
        print(f"  {path.stem}: {status} {len(note.lines):>2} lines" + (f"  <- {'; '.join(issues)}" if issues else ""))
        problems += len(issues)
    print(f"\n{len(files)} label files, {photos} photos, {problems} problems")
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
