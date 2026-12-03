# Synthetic order notes

25 generated photos of handwritten order notes (`syn_001.jpg` … `syn_025.jpg`), each with ground truth
(`syn_XXX.json`, format in `backend/app/groundtruth.py`).

| | easy (001–008) | medium (009–017) | hard (018–025) |
|---|---|---|---|
| Lines per note | 4–6 | 6–9 | 8–12 |
| Spelling mistakes | none | some | many |
| Trade slang / Hindi words | rare | some | often |
| Crossed-out line | no | ~1 in 3 | ~2 in 3 |
| Tilt / rotation | small | medium | strong, sometimes sideways |
| Blur / noise / JPEG quality | light | medium | heavy |

Regenerate (same images every time):

```bash
backend/.venv/bin/python scripts/generate_notes.py synthetic
```

Fonts: Caveat, Kalam, Patrick Hand, Indie Flower, Shadows Into Light, Architects Daughter and Nanum Pen Script,
all from Google Fonts under the SIL Open Font License. They are downloaded on first run into
`scripts/.fonts_cache/` and are not redistributed in this repo.
