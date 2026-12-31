# tests/test_health.py
"""Тесты healthcheck-эндпоинтов (/healthz, /health/detailed)."""

from fastapi.testclient import TestClient

from app import app

client = TestClient(app)


def test_healthz() -> None:
    resp = client.get("/healthz")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"


def test_health_detailed_ok(route_client: TestClient) -> None:
    """Полный healthcheck: Redis-стаб отвечает PONG → 200."""
    resp = route_client.get("/health/detailed")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["components"]["redis"]["status"] == "ok"