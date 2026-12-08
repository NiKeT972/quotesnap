import json
from base64 import b64decode
from io import BytesIO

import httpx
from PIL import Image
from reportlab.pdfgen.canvas import Canvas

from app import quote_vision
from app.config import REPO_ROOT
from app.quote_routes import settings


_PHOTO = REPO_ROOT / "data" / "synthetic_notes" / "syn_001.jpg"
_ROW = {"raw": "110mm SWR bend = 10 dozen", "item": "110mm SWR bend",
        "quantity": 10, "unit": "dozen", "uncertain": False}


def _mock_providers(monkeypatch, handler):
    monkeypatch.setattr(settings, "extractor", "auto")
    monkeypatch.setattr(settings, "groq_api_key", "groq-test-token")
    monkeypatch.setattr(settings, "gemini_api_key", "gemini-test-token")
    client_type = httpx.Client
    monkeypatch.setattr(quote_vision.httpx, "Client",
                        lambda **options: client_type(transport=httpx.MockTransport(handler), **options))


def _groq_reply(row):
    return httpx.Response(200, json={"choices": [{"finish_reason": "stop", "message": {
        "content": json.dumps({"lines": [row]}),
    }}]})


def test_vision_validates_then_retries_and_keeps_pricing_deterministic(client, monkeypatch):
    prompts = []

    def groq(request):
        assert request.url.host == "api.groq.com"
        assert request.headers["Authorization"] == "Bearer groq-test-token"
        body = json.loads(request.content)
        assert body["model"] == settings.groq_vision_model
        assert body["response_format"] == {"type": "json_object"}
        parts = body["messages"][0]["content"]
        prompts.append(parts[0]["text"])
        with Image.open(BytesIO(b64decode(parts[1]["image_url"]["url"].split(",")[1]))) as image:
            assert image.format == "JPEG"
            assert max(image.size) <= 2000
        return _groq_reply(_ROW | {"price": 0} if len(prompts) == 1 else _ROW)

    _mock_providers(monkeypatch, groq)
    response = client.post("/api/orders/document?vision=true", content=_PHOTO.read_bytes())
    assert response.status_code == 200
    assert len(prompts) == 2 and prompts[0] != prompts[1] and "price\": 0" not in prompts[1]
    data = response.json()
    assert data["extractor"] == "groq" and data["vision_fallback"] is False
    line = data["lines"][0]
    assert line["selected_sku"] == "SWR-BEND-110"
    assert line["candidates"][0]["quantity"] == 120
    quote = client.post("/api/quotes", json={"dealer_code": "DLR-036", "items": [
        {"sku": line["selected_sku"], "quantity": line["candidates"][0]["quantity"]},
    ]}).json()
    assert quote["lines"][0]["rate"] == "71.72"
    assert quote["totals"]["igst"] == "1549.15"


def test_groq_failure_falls_back_to_gemini_and_flags_uncertain_row(client, monkeypatch):
    calls = []

    def providers(request):
        calls.append(request.url.host)
        if len(calls) == 1:
            return httpx.Response(429)
        assert request.url.host == "generativelanguage.googleapis.com"
        assert request.headers["x-goog-api-key"] == "gemini-test-token"
        assert request.url.query == b""
        body = json.loads(request.content)
        assert body["contents"][0]["parts"][1]["inline_data"]["mime_type"] == "image/jpeg"
        return httpx.Response(200, json={"candidates": [{"finishReason": "STOP", "content": {"parts": [
            {"text": json.dumps({"lines": [_ROW | {"uncertain": True}]}), "thought": False},
        ]}}]})

    _mock_providers(monkeypatch, providers)
    data = client.post("/api/orders/document?vision=true", content=_PHOTO.read_bytes()).json()
    assert calls == ["api.groq.com", "generativelanguage.googleapis.com"]
    assert data["extractor"] == "gemini" and data["vision_fallback"] is False
    assert data["lines"][0]["selected_sku"] is None
    assert "Confirm the source text" in data["lines"][0]["review_reasons"]


def test_local_default_and_provider_failure_with_actual_photo(client, monkeypatch):
    calls = []

    def unavailable(request):
        calls.append(request.url.host)
        return httpx.Response(503)

    _mock_providers(monkeypatch, unavailable)
    assert client.get("/api/config").json()["vision_providers"] == ["groq", "gemini"]
    photo = _PHOTO.read_bytes()
    local = client.post("/api/orders/document", content=photo).json()
    assert calls == []
    assert local["extractor"] == "local" and local["vision_fallback"] is False
    fallback = client.post("/api/orders/document?vision=true", content=photo).json()
    assert calls == ["api.groq.com", "generativelanguage.googleapis.com"]
    assert len(fallback["lines"]) == 6 and fallback == local | {"vision_fallback": True}


def test_searchable_pdf_stays_local_even_with_cloud_requested(client, monkeypatch):
    def unexpected_request(request):
        raise AssertionError(f"Unexpected provider request to {request.url.host}")

    _mock_providers(monkeypatch, unexpected_request)
    stream = BytesIO()
    page = Canvas(stream)
    page.drawImage(str(_PHOTO), 20, 20, width=555, height=650, preserveAspectRatio=True)
    page.showPage()
    page.drawString(20, 700, _ROW["raw"])
    page.save()
    data = client.post("/api/orders/document?vision=true", content=stream.getvalue()).json()
    assert data["extractor"] == "local"
    assert data["lines"][-1]["candidates"][0]["quantity"] == 120


def test_scanned_pdf_sends_page_images_in_order_after_opt_in(client, monkeypatch):
    requests = []

    def groq(request):
        parts = json.loads(request.content)["messages"][0]["content"]
        assert [part["type"] for part in parts] == ["text", "image_url", "image_url"]
        colors = []
        for part in parts[1:]:
            url = part["image_url"]["url"]
            assert url.startswith("data:image/jpeg;base64,")
            with Image.open(BytesIO(b64decode(url.split(",")[1]))) as image:
                colors.append(image.getpixel((image.width // 2, image.height // 2)))
                assert max(image.size) <= 1601
        assert colors[0][0] > 200 and colors[0][2] < 30
        assert colors[1][2] > 200 and colors[1][0] < 30
        requests.append(request.url.host)
        return _groq_reply(_ROW)

    _mock_providers(monkeypatch, groq)
    stream = BytesIO()
    page = Canvas(stream, pagesize=(200, 200))
    for color in [(1, 0, 0), (0, 0, 1)]:
        page.setFillColorRGB(*color)
        page.rect(0, 0, 200, 200, stroke=0, fill=1)
        page.showPage()
    page.save()

    default = client.post("/api/orders/document", content=stream.getvalue())
    assert default.status_code == 200
    assert default.json()["extractor"] == "local" and not requests
    response = client.post("/api/orders/document?vision=true", content=stream.getvalue())
    assert response.status_code == 200
    assert requests == ["api.groq.com"]
    data = response.json()
    assert data["extractor"] == "groq" and data["vision_fallback"] is False
    assert data["lines"][0]["selected_sku"] == "SWR-BEND-110"


def test_scanned_pdf_falls_back_to_local_ocr_if_providers_fail(client, monkeypatch):
    calls = []

    def unavailable(request):
        calls.append(request.url.host)
        return httpx.Response(503)

    _mock_providers(monkeypatch, unavailable)
    stream = BytesIO()
    page = Canvas(stream)
    page.drawImage(str(_PHOTO), 20, 20, width=555, height=780, preserveAspectRatio=True)
    page.save()
    response = client.post("/api/orders/document?vision=true", content=stream.getvalue())
    assert response.status_code == 200
    assert calls == ["api.groq.com", "generativelanguage.googleapis.com"]
    data = response.json()
    assert data["extractor"] == "local" and data["vision_fallback"] is True
    assert any(item["sku"] == "SWR-BEND-110" and item["quantity"] == 120
               for line in data["lines"] for item in line["candidates"])
