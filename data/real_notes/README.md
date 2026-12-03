# Real handwritten order notes

This folder holds the 15 real photos for the test set, written by hand by the project owner.
**The photos themselves are git-ignored** (`*.jpg`, `*.png`, `*.heic`): they never leave your machine.
Only the label JSON files are committed.

## Option A: copy the pre-labelled scripts (fastest)

1. Open `WHAT_TO_WRITE.md`. It has 15 short orders (`real_001` … `real_015`), already labelled in
   `real_001.json` … `real_015.json`.
2. Write each one by hand on paper in your normal handwriting. Use any pen or paper (a notebook page, a bill pad).
   Small spelling differences are fine. If a line says "write it, then cross it out", do exactly that.
3. Photograph each note with your phone: normal room light, the way a dealer would. Don't scan it, and don't
   worry if it's a bit tilted.
4. Save the photos here as `real_001.jpg`, `real_002.jpg`, … (HEIC from an iPhone is fine too: `real_001.heic`).
5. If you changed an item or a quantity while writing, update that line in the matching JSON.
6. Check your labels:

   ```bash
   backend/.venv/bin/python scripts/check_labels.py
   ```
   On Windows: `backend\.venv\Scripts\python scripts\check_labels.py`

## Option B: write your own orders

Copy `labels_template.json` to `real_016.json` (and so on), then fill in one `{sku, quantity, unit}` per
line you wrote. Find SKUs in the app's **Catalogue** tab, which also searches by how dealers write things.

## Rules for a fair test

- `quantity` is in the product's own unit: **pieces** for fittings, valves, tanks and solvent; **lengths** for
  pipes. So `2 dozen` = 24, `1 bundle` of ½"–1" pipe = 10 lengths (1¼"–2" = 5), and `30 mtr` of a 3 m pipe = 10.
- Crossed-out lines go in `struck_lines`, not `lines`.
- Don't put any real names, phone numbers or addresses on the notes. Use the fictional dealer names from the
  scripts.
