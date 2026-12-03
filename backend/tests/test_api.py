"""API smoke tests (database seeded in a temporary folder by conftest)."""


def test_health(client):
    r = client.get("/api/health")
    assert r.status_code == 200 and r.json()["status"] == "ok"


def test_config_has_no_secrets_and_demo_mode(client):
    body = client.get("/api/config").json()
    assert body["demo_mode"] is True and body["extractor"] == "local"
    assert not any("key" in k.lower() for k in body)


def test_products_search_by_alias(client):
    r = client.get("/api/products", params={"q": "pona inch"}).json()
    assert r["total"] > 0
    assert all('3/4"' in p["size"] for p in r["items"])


def test_products_filter_category(client):
    r = client.get("/api/products", params={"category": "Tank", "limit": 500}).json()
    assert r["total"] == 19 and all(p["category"] == "Tank" for p in r["items"])
    assert "cost_price" not in r["items"][0]  # internal cost is never exposed


def test_product_detail_and_404(client):
    assert client.get("/api/products/CP-ELB90-20").json()["aliases"]
    assert client.get("/api/products/NOPE").status_code == 404


def test_dealers_and_categories(client):
    assert len(client.get("/api/dealers").json()) == 50
    assert sum(c["count"] for c in client.get("/api/categories").json()) == 247


def test_cors_only_allowed_origins(client):
    ok = client.options("/api/health", headers={"Origin": "http://localhost:5173",
                                                "Access-Control-Request-Method": "GET"})
    assert ok.headers.get("access-control-allow-origin") == "http://localhost:5173"
    bad = client.options("/api/health", headers={"Origin": "https://evil.example",
                                                 "Access-Control-Request-Method": "GET"})
    assert "access-control-allow-origin" not in bad.headers


def test_unknown_api_route_is_404_not_ui(client):
    assert client.get("/api/does-not-exist").status_code == 404
