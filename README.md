# QuoteSnap

**Turn dealer order photos, PDFs and pasted emails into reviewed quotations with GST and HSN details.**

A dealer sends a photo of a handwritten order (or an order email / PDF). QuoteSnap:

1. reads photos and scans with local OCR or optional cloud vision, and reads text PDFs and pasted emails directly;
2. ranks up to three candidates per line against the 247-SKU catalogue, with size normalization and seeded aliases;
3. prices it with deterministic rules (dealer tier, category, quantity slabs, special prices, margin floor);
4. works out GST (CGST + SGST within the state, IGST across states) with HSN codes;
5. lets a salesperson correct the SKU or quantity and add or remove lines before pricing;
6. queues quotes outside configured discount, margin or taxable value limits for approval before releasing PDF and Excel exports.

*Aqualine Industries is a fictional company. All products, prices, dealers and GSTINs are sample data.*

## Run it locally

Needs **Python 3.11 or 3.12** and **Node.js 22.12+**. No API keys are needed.

Windows: double-click `run.bat` (or run it from a terminal).
macOS / Linux:

```bash
./run.sh
```

Then open http://localhost:8000. The first run takes a few minutes to install packages.

### Create a quotation

1. Open **New quote** and choose **Load sample order**, upload a JPEG, PNG, WebP or PDF, or paste the email order.
2. Select the dealer. Compare the original with the review rows, pick the correct SKU and confirm quantities in catalogue units.
3. Select **Price reviewed order**. Download the PDF and Excel files if the quotation is ready.
4. To enable the **Approvals** tab, set a long random `QUOTE_MANAGER_CODE` in the server environment and restart the backend. A manager enters that code, reviews the pending quote and approves it. The salesperson can then refresh the approval status and download both files.

The sample screen uses a prepared transcript alongside the synthetic image. The regression test also uploads the actual image through OCR. Compare each extracted line with the original because handwritten text, crossed-out rows and PDF reading order can require corrections. Hosted demos should use fictional orders. The app stores priced quote snapshots in SQLite and keeps source documents in memory during extraction. Automatic alias learning is planned.

### Optional vision for photos and scans

To enable cloud vision, set `GROQ_API_KEY` or `GEMINI_API_KEY` in the backend environment and restart. In `auto` mode, an opted-in photo or image-only PDF of up to three pages can go to Groq first, then Gemini if configured, then local OCR. Select `EXTRACTOR=groq` or `EXTRACTOR=gemini` to use a single cloud provider, or `EXTRACTOR=local` to disable cloud processing.

The opt-in applies to each upload. For image-only PDFs, the app sends rendered page images in page order. PDFs with embedded text, PDFs longer than three pages, pasted emails and the built-in sample stay local.

The backend validates each cloud response before catalogue matching. Prices, discounts, approval limits and GST come from the same deterministic code used by local OCR. Provider requests may consume account quota.

## Deployment

The repository's Docker image serves both the React app and FastAPI on port `7860`. It can run the synthetic demo on its own without API keys.

```bash
docker build -t quotesnap .
docker run --rm -p 7860:7860 quotesnap
```

For Hugging Face, create a Docker Space using CPU Basic and place the repository files at the Space root. The Space README needs YAML front matter with `title: QuoteSnap`, `sdk: docker`, and `app_port: 7860`. The Docker build includes only the labelled synthetic sample needed by the demo. Keep cloud provider keys and `QUOTE_MANAGER_CODE` in the backend host's secrets. Configure persistent storage if quotations should survive container replacement.

For a separate Vercel frontend, set the root directory to `frontend`, use the Vite preset, and set `VITE_API_BASE_URL` to the backend's HTTPS origin. Set the backend's `ALLOWED_ORIGINS` to the exact Vercel origins that should call it. Verify the backend with `/api/health` before testing a sample quotation from the frontend.

## Test data

- `data/synthetic_notes/`: 25 generated handwritten-order photos (7 open-licence handwriting fonts, typos,
  Hindi/Marathi trade words, crossed-out lines, tilt/shadow/blur/JPEG noise) with line-level ground truth.
- `data/real_notes/`: labels for 15 real handwritten photos (the photos stay on the owner's machine).

## Tests

```bash
cd backend && .venv/bin/python -m pytest
```

On Windows: `cd backend` then `.venv\Scripts\python -m pytest`.

The labelled `syn_001` regression checks six SKU and quantity pairs, INR 30,134.90 taxable value, INR 5,424.28 IGST and INR 35,559.00 after rounding. It opens both exports and checks their contents. The workflow tests also cover text and scanned PDFs, uncertain matches, intrastate GST and approval-gated exports.

## Stack

FastAPI · Pydantic v2 · SQLAlchemy + SQLite · RapidOCR · RapidFuzz · ReportLab · openpyxl · React + Vite + Tailwind · pytest

## Project layout

```
backend/app/       FastAPI order intake, catalogue matching, pricing, approval and exports
backend/tests/     pytest
frontend/          React + Vite + Tailwind UI
data/              products.csv, dealers.csv (generated by scripts/generate_master_data.py)
config/            pricing.yaml (discounts, slabs, special prices, margin floor)
docs/              notes
```
