from contextlib import closing
from decimal import Decimal
from io import BytesIO

import pypdfium2 as pdfium
from openpyxl import load_workbook
from reportlab.pdfgen.canvas import Canvas

from app.config import REPO_ROOT
from app.groundtruth import GTNote
from app.quote_routes import settings


_NOTES = REPO_ROOT / "data" / "synthetic_notes"


def _review_labelled(response, label):
    assert response.status_code == 200, response.text
    extracted = response.json()["lines"]
    assert len(extracted) == len(label.lines)
    items = []
    for actual, expected in zip(extracted, label.lines):
        assert not actual["selected_sku"] or actual["selected_sku"] == expected.sku
        candidate = next((item for item in actual["candidates"] if item["sku"] == expected.sku), None)
        assert candidate, actual
        assert candidate["quantity"] == expected.quantity
        items.append({"sku": candidate["sku"], "quantity": candidate["quantity"]})
    return {"dealer_code": label.dealer_code, "items": items}


def test_labelled_photo_to_reviewed_quotation(client):
    label = GTNote.load(_NOTES / "syn_001.json")
    demo = client.get("/api/orders/sample")
    _review_labelled(demo, label)
    assert client.get(demo.json()["source_url"]).content == (_NOTES / label.image).read_bytes()

    photo = client.post("/api/orders/document", content=(_NOTES / label.image).read_bytes(),
                        headers={"Content-Type": "image/jpeg"})
    response = client.post("/api/quotes", json=_review_labelled(photo, label))
    assert response.status_code == 201, response.text
    quote = response.json()
    assert quote["status"] == "ready"
    assert [(line["sku"], Decimal(line["quantity"])) for line in quote["lines"]] == [
        (line.sku, Decimal(str(line.quantity))) for line in label.lines
    ]
    assert {key: Decimal(value) for key, value in quote["totals"].items()} == {
        "taxable": Decimal("30134.90"), "cgst": 0, "sgst": 0, "igst": Decimal("5424.28"),
        "rounding": Decimal("-0.18"), "total": Decimal("35559"),
    }
    base = f'/api/quotes/{quote["id"]}'
    assert client.get(base).json() == quote
    excel = client.get(base + "/export/xlsx")
    assert excel.status_code == 200
    assert excel.headers["content-disposition"].endswith('.xlsx"')
    with BytesIO(excel.content) as stream:
        workbook = load_workbook(stream, read_only=True)
        summary = {row[0]: row[1] for row in workbook["Quotation"].values if row[0]}
        assert (summary["Taxable value"], summary["IGST"], summary["Grand total"]) == (30134.90, 5424.28, 35559)
        assert [(row[0], row[3]) for row in list(workbook["Items"].values)[1:]] == [
            (line.sku, line.quantity) for line in label.lines
        ]
        workbook.close()
    pdf = client.get(base + "/export/pdf")
    assert pdf.status_code == 200
    assert pdf.headers["content-disposition"].endswith('.pdf"')
    with pdfium.PdfDocument(pdf.content) as document:
        with closing(document[0]) as page, closing(page.get_textpage()) as text_page:
            content = text_page.get_text_bounded()
    assert all(line.sku in content for line in label.lines)
    assert "5,424.28" in content and "35,559.00" in content


def test_review_flags_ambiguous_matches_and_preserves_missing_quantities(client):
    response = client.post("/api/orders/text", json={
        "text": "Subject: Order\nCPVC pipe 3/4 = 3 bundle\n110mm SWR bend\nCPVC ¾ SDR13.5 pipe = 20 mtr",
    })
    assert response.status_code == 200
    ambiguous, incomplete, rounded = response.json()["lines"]
    assert ambiguous["selected_sku"] is None
    assert len(ambiguous["candidates"]) > 1
    assert "Several catalogue items are plausible" in ambiguous["review_reasons"]
    assert incomplete["quantity"] is None and incomplete["selected_sku"] is None
    assert rounded["selected_sku"] is None
    assert rounded["candidates"][0]["quantity"] == 7
    assert rounded["candidates"][0]["quantity_exact"] is False


def test_pdf_text_and_scanned_pdf_take_document_path(client):
    for scanned in (False, True):
        source = BytesIO()
        note = Canvas(source)
        if scanned:
            note.drawImage(str(_NOTES / "syn_001.jpg"), 20, 20, width=555, height=780, preserveAspectRatio=True)
        else:
            note.drawString(40, 780, "110mm SWR bend = 10 dozen")
        note.save()
        response = client.post("/api/orders/document", content=source.getvalue(),
                               headers={"Content-Type": "application/pdf"})
        assert response.status_code == 200, response.text
        lines = response.json()["lines"]
        matches = [candidate for line in lines for candidate in line["candidates"]
                   if candidate["sku"] == "SWR-BEND-110" and candidate["quantity"] == 120]
        assert matches, lines


def test_manager_approval_is_required_for_discount_and_margin(client, monkeypatch):
    monkeypatch.setattr(settings, "quote_manager_code", "test-only-manager-code")
    dealers = client.get("/api/dealers").json()
    dealer = next(item for item in dealers if item["state_code"] == "27")
    res = client.post("/api/quotes", json={"dealer_code": dealer["dealer_code"], "items": [
        {"sku": "CP-BMTA-25", "quantity": 20, "extra_discount": 25},
    ]})
    assert res.status_code == 201, res.text
    quote = res.json()
    assert quote["status"] == "pending_approval"
    assert any("salesperson limit" in reason for reason in quote["approval_reasons"])
    assert any("margin" in reason for reason in quote["approval_reasons"])
    totals = quote["totals"]
    assert Decimal(totals["cgst"]) == Decimal(totals["sgst"]) > 0
    assert Decimal(totals["igst"]) == 0
    base = f'/api/quotes/{quote["id"]}'
    assert all(client.get(base + "/export/" + kind).status_code == 409 for kind in ("pdf", "xlsx"))
    assert client.get("/api/quotes/pending").status_code == 403
    assert client.post(base + "/approve").status_code == 403
    authenticated = {"X-Manager-Code": settings.quote_manager_code}
    assert quote in client.get("/api/quotes/pending", headers=authenticated).json()
    assert client.post(base + "/approve", headers=authenticated).json()["status"] == "approved"
    assert client.post(base + "/approve", headers=authenticated).json()["status"] == "approved"
    assert quote not in client.get("/api/quotes/pending", headers=authenticated).json()
    assert all(client.get(base + "/export/" + kind).status_code == 200 for kind in ("pdf", "xlsx"))
