"""Smoke tests — run from the backend/ directory with `pytest`."""

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_metrics_endpoint_exposes_prometheus_format():
    response = client.get("/metrics")
    assert response.status_code == 200
    assert "http_requests_total" in response.text


def test_scan_endpoint_requires_api_key():
    response = client.post("/scan", json={})
    assert response.status_code in (401, 422)  # missing header or bad payload
