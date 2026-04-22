"""API tests using FastAPI TestClient + mocked transport."""
from __future__ import annotations


def test_stats_returns_expected_keys(client):
    resp = client.get("/stats")
    assert resp.status_code == 200
    data = resp.json()
    for key in ("total_crawled", "total_accepted", "total_rejected", "per_filter_rejections", "per_language"):
        assert key in data


def test_docs_returns_list(client):
    resp = client.get("/docs")
    assert resp.status_code == 200
    assert isinstance(resp.json(), list)


def test_post_crawl_enqueues_and_document_visible(client):
    resp = client.post("/crawl", json={"url": "http://example.test/clean"})
    assert resp.status_code == 200
    body = resp.json()
    assert "job_id" in body

    docs_resp = client.get("/docs")
    assert docs_resp.status_code == 200
    docs = docs_resp.json()
    assert any(d["url"] == "http://example.test/clean" for d in docs), docs


def test_metrics_returns_prometheus_exposition(client):
    # Fire one crawl to populate metrics.
    client.post("/crawl", json={"url": "http://example.test/clean"})
    resp = client.get("/metrics")
    assert resp.status_code == 200
    body = resp.text
    assert "docs_accepted_total" in body


def test_dashboard_returns_html(client):
    resp = client.get("/")
    assert resp.status_code == 200
    assert "DataForge" in resp.text
