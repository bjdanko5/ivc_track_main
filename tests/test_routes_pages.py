# tests/test_routes_pages.py
"""Тесты страниц (GET / — форма отслеживания)."""

from fastapi.testclient import TestClient

NEEDLE_FORM = 'id="track_id"'


def test_track_page(route_client: TestClient) -> None:
    """GET / отдаёт страницу с формой номера отправления."""
    resp = route_client.get("/")
    assert resp.status_code == 200
    assert NEEDLE_FORM in resp.text
    assert "Отследить" in resp.text
    # HTMX-эндпойнт формы
    assert 'hx-post="/api/track"' in resp.text