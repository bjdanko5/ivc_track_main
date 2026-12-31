"""Базовый тест: /healthz отвечает 200."""

from fastapi.testclient import TestClient

from app import app

client = TestClient(app)


def test_healthz() -> None:
    resp = client.get("/healthz")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}
