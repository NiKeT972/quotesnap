# CLAUDE.md: QuoteSnap

## Project summary

QuoteSnap turns a dealer's **handwritten order note** (a photo), an order PDF or a pasted order email into a
priced, GST-compliant **quotation PDF and Excel file** in under a minute. A vision LLM (Groq, with Gemini as a
fallback, and a local OCR baseline that needs no keys) extracts line items into a strict Pydantic schema.
Each line is matched to a ~250-SKU product catalogue with rules plus fuzzy/semantic ranking. Prices come from
deterministic rules in `config/pricing.yaml` (the LLM never prices anything), and GST is split as CGST+SGST or
IGST by dealer state. A salesperson reviews uncertain lines (shown in amber) before approving. Quotes that
break the margin floor or a discount limit go to a manager approval queue. Corrections are saved as aliases so
the same handwriting matches automatically next time. The company, **Aqualine Industries**, is fictional,
and so are all dealers and GSTINs (sample data).

## Stack

- **Backend:** Python 3.11/3.12, FastAPI, Pydantic v2, SQLAlchemy + SQLite, RapidFuzz, optional
  sentence-transformers embeddings, reportlab (PDF), openpyxl (Excel), RapidOCR (local OCR baseline),
  Groq and Gemini SDKs (vision extraction).
- **Frontend:** React + Vite + Tailwind CSS. Formal look: dark blue and white.
- **Tests:** pytest.
- **Deploy:** frontend on Vercel, backend on Hugging Face Spaces (Docker SDK, free CPU).

## Folder layout (target; built up phase by phase)

```
quotesnap/
├── backend/
│   ├── app/
│   │   ├── main.py            # FastAPI app, routes, CORS, rate limit, serves frontend/dist
│   │   ├── config.py          # settings from .env
│   │   ├── db.py, models.py   # SQLAlchemy models (products, dealers, quotes, aliases)
│   │   ├── schemas.py         # Pydantic extraction + API schemas
│   │   ├── ingest/            # image/PDF/email loading, deskew, crop, contrast
│   │   ├── extract/           # groq.py, gemini.py, local_ocr.py, prompt + validation/retry
│   │   ├── match/             # normalise (fractions, inch↔mm, units), rules filter, ranking, aliases
│   │   ├── pricing/           # pricing rules engine, GST, margin floor, approval checks
│   │   └── export/            # pdf.py, excel.py, amount_in_words.py (lakh/crore)
│   ├── tests/                 # pytest
│   ├── requirements.txt       # pinned
│   └── Dockerfile             # Hugging Face Spaces (phase 8)
├── frontend/                  # React + Vite + Tailwind
├── config/pricing.yaml        # discounts, slabs, overrides, margin floor, rounding
├── data/
│   ├── products.csv           # ~250 SKUs with HSN, GST, aliases
│   ├── dealers.csv            # ~50 fictional dealers (sample GSTINs)
│   ├── synthetic_notes/       # generated images + ground-truth JSON
│   └── real_notes/            # owner's own handwritten photos (git-ignored) + labelling template
├── scripts/                   # data + synthetic-note generators
├── eval/run_eval.py           # accuracy/latency evaluation
├── docs/                      # REFERENCE_NOTES.md, screenshots
├── run.bat / run.sh           # one-command start
├── .env.example
└── CLAUDE.md
```

## Run / test commands

**Windows (cmd or PowerShell):**
```
run.bat                                   :: first run sets up the venv, installs packages, builds UI, starts on http://localhost:8000
cd backend && .venv\Scripts\python -m pytest
python eval\run_eval.py                   :: (phase 7)
```

**macOS / Linux:**
```
./run.sh
cd backend && .venv/bin/python -m pytest
python eval/run_eval.py
```

**Dev mode (hot reload):** terminal 1 `cd backend && uvicorn app.main:app --reload --port 8000`;
terminal 2 `cd frontend && npm install && npm run dev` (http://localhost:5173, proxies `/api` to :8000).

## Rules (apply to every phase)

1. **Never copy code or text from `_reference/`.** Learn the pattern, then write fresh code. Never use the
   names of the real companies in the reference material, or any real person's name, email or phone number,
   anywhere in the repo. Everything is about the fictional "Aqualine Industries".
2. Never commit secrets, `.env`, `_reference/`, real handwritten photos or personal data. Run `git status`
   before every commit and check what is staged.
3. The repo is **public**: every push is visible. Keep commit messages professional.
4. End of every phase: run tests → start the app and fix errors → update **Progress** below → commit with a
   clear message → push → tell the user exactly what to run or click on Windows to check it → wait for
   "continue".
5. Pin dependency versions (exact `==` in requirements.txt, exact versions in package.json).
   The owner's laptop runs **Python 3.11.9**: before pinning a new package, check that it installs on 3.11
   (e.g. numpy 2.5+ needs 3.12, so numpy is pinned to 2.4.6).
6. If unsure how a library works in its installed version, read its installed docs/source; don't guess.
7. The LLM never sets prices. Pricing and GST are deterministic code.
8. Below the match threshold, mark the line **needs review** and never auto-pick a candidate.
9. Cloud sessions develop on the branch named in the session instructions and push only there; it is merged
   into `main` by the owner.

## Progress

- [x] **Phase 0:** `.gitignore` (first commit), `docs/REFERENCE_NOTES.md`, `CLAUDE.md`, `.env.example`, plan
- [x] **Phase 1:** skeleton (backend + frontend), `run.bat`/`run.sh`, product/dealer/pricing data, README stub
- [x] **Phase 2:** synthetic order-note generator + ground truth + labelling template for real photos
- [ ] **Phase 3:** extraction (Groq vision, Gemini fallback, local OCR baseline), Pydantic validation + retry, CLI
- [ ] **Phase 4:** catalogue matching + pricing + GST, unit tests (fractions, inch/mm, IGST vs CGST/SGST, margin floor)
- [ ] **Phase 5:** frontend: upload, review screen, PDF/Excel generation, history
- [ ] **Phase 6:** approval queue + alias learning
- [ ] **Phase 7:** evaluation script + results table
- [ ] **Phase 8:** README (screenshots, Mermaid, eval table, limitations), Dockerfile (HF Spaces), Vercel deploy, resume bullets

### Notes for the next session

- Phase 1 state: 247 SKUs, 50 dealers (`scripts/generate_master_data.py`, seed fixed); `config/pricing.yaml` is
  loaded and validated by `backend/app/pricing/rules.py` (pricing engine itself is phase 4). API: `/api/health`,
  `/api/config`, `/api/categories`, `/api/products?q=&category=`, `/api/products/{sku}`, `/api/dealers`,
  `/api/pricing-rules`. DB is re-seeded from the CSVs on every start; learned aliases are kept.
- UI: tabs New quote (placeholder), Catalogue (search incl. aliases), Dealers. Tailwind v4 via `@tailwindcss/vite`;
  brand colours are in `frontend/src/index.css` (`brand-*`).
- `run.sh`/`run.bat` reinstall pip/npm packages only when requirements.txt / package.json change, and rebuild the UI on every start.
- Tests use `httpx` with Starlette's TestClient, which prints a deprecation warning suggesting `httpx2`. It's harmless; swapping was not done.

- Phase 2 state: `scripts/generate_notes.py synthetic` -> 25 notes in `data/synthetic_notes/` (fixed seed;
  fonts downloaded to git-ignored `scripts/.fonts_cache/` because the OFL licence files name real people).
  Ground truth format = `backend/app/groundtruth.py` (`GTNote`): per line sku, quantity in the product's
  own unit, text, qty_written, 4-point polygon; crossed-out lines in `struck_lines`. `real-sheets` wrote 15
  pre-labelled scripts + `data/real_notes/WHAT_TO_WRITE.md`; real photos are git-ignored, JSON is committed.
  `scripts/check_labels.py` validates labels. Quantity units live in `config/units.yaml` and are parsed by
  `backend/app/match/quantity.py` (dozen=12, bundle=10 lengths up to 25mm and 5 up to 50mm, mtr / length_m).
  YAML gotcha: a bare `no` is read as false, so quote it.
- `_reference/` lives only on the owner's laptop (git-ignored). Summary is in `docs/REFERENCE_NOTES.md`.
- Groq/Gemini model IDs in `.env.example` are defaults that have **not been checked yet**. The cloud session
  that wrote them could not reach the providers' docs. In Phase 3, check them against the `/models` endpoints.
