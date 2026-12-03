# Reference notes

These notes summarise the private reference material used while planning QuoteSnap.
The material itself is **not** in this repository (it is git-ignored). Everything here is
written in my own words; no text or code was copied.

## 1. Requirement descriptions (no code was provided)

Four short, one-paragraph descriptions of internal tools at a plumbing-products maker set the
problem for this project:

| # | Idea in the brief | What QuoteSnap takes from it |
|---|---|---|
| Pipes quotation | A dealer's handwritten order is read by OCR, mapped to the product master, priced with pressure-class (SDR) based rules, and turned into a branded PDF with GST and HSN columns. Turnaround goes from hours to minutes. | The core pipeline: image → line items → catalogue match → rule-based price → GST-compliant PDF. |
| Custom tank quotation | Tanks with no fixed SKU are quoted from a configuration (dimensions) into a BOQ and a PDF. | Tanks are a catalogue category; the pricing engine is rule-driven so a configured item could be added later. |
| Order-email automation | Orders arrive as emails, PDFs, images or free text and are converted into a fixed spreadsheet layout for the ERP. | Multiple ingest formats (image, PDF, pasted email text) and a structured Excel export. |
| Discount approval | A salesperson gets an instant quote; larger discounts go through multi-level approval, and contribution margin is calculated automatically. | Margin-floor and discount-limit checks, with a manager approval queue. |

The briefs give outcomes (time saved, error reduction) but no accuracy numbers, no data and
no design. QuoteSnap fills those gaps and **measures** its own accuracy.

## 2. Sample full-stack app (FastAPI + React)

A travel-planning app written by someone else. Patterns worth reusing, re-implemented from scratch:

- **Layout:** `backend/app/` (FastAPI, `config.py`, `models.py`, `services/`) and `frontend/` (Vite + React);
  FastAPI serves the built `frontend/dist` so one process runs everything locally.
- **Settings:** a single settings object read from environment variables / `.env`, with safe defaults,
  so the app starts with no configuration at all.
- **Run scripts:** `run.bat` / `run.sh` create a virtualenv on first run, install pinned packages once
  (marker file), copy `.env.example` to `.env` if missing, build the UI if not built, then start uvicorn
  and open the browser.
- **Demo mode:** deterministic synthetic data (seeded RNG) so the app is usable offline and without keys,
  always clearly labelled as demo data.
- **Human-in-the-loop:** a pipeline that pauses for a person to review and approve before the final step.
- **Exports (Excel + PDF):**
  - Excel via openpyxl: a coloured header row, fixed column widths, frozen header panes, alternating fills,
    and a summary sheet plus detail sheets.
  - PDF via reportlab platypus: `BaseDocTemplate` with page templates whose `onPage` callback draws the
    header band / footer / page number on the canvas, `LongTable` with `repeatRows=1` so table headers
    repeat across pages, a registered TTF font (DejaVu) so the ₹ symbol renders, with an ASCII fallback.
  - One `build_all()` function that writes every export into a per-job folder and returns the paths.
- **Tests:** pytest unit tests for the core logic, plus local mock servers for external services.

## 3. What QuoteSnap does differently / better

- **Tighter CORS and abuse limits.** The sample allows every origin. QuoteSnap allows only the deployed
  frontend and localhost, caps upload size, and rate-limits the public demo.
- **Structured, validated LLM output.** Extraction uses a Pydantic v2 schema, retries once with the
  validation error, and the LLM never sets prices. Pricing is deterministic code driven by `config/pricing.yaml`.
- **Never guesses silently.** Catalogue matching returns the top-3 candidates with scores; anything under
  the threshold is marked *needs review* instead of being auto-picked.
- **Learns from corrections.** Salesperson fixes become aliases, and the evaluation reports accuracy before
  and after learning.
- **Measured, not claimed.** A labelled test set (synthetic + real handwriting) and `eval/run_eval.py`
  report line recall/precision, top-1/top-3 SKU accuracy, quantity accuracy, fully-correct-quote rate and
  latency for three extractors (local OCR, Groq vision, Gemini vision).
- **Indian tax correctness built in.** HSN per SKU, CGST+SGST vs IGST by dealer state, amounts in words in
  lakh/crore format.
- **Smaller modules.** The sample's export file is one ~800-line module. QuoteSnap splits the PDF, Excel and
  number-to-words code into small, separately tested modules.
- **Pinned versions everywhere** (Python and npm), not `>=` ranges.
