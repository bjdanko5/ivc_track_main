# tests/test_routes_api_track.py
"""Тесты POST /api/track (отслеживание отправления, сессия 1)."""

from fastapi.testclient import TestClient

from routes.api.track import TrackIdError, parse_track_id

TRACK_ID_OK = "100000000000001"
HX_HEADERS = {"HX-Request": "true"}


# ============================================================
#               parse_track_id (валидация номера)
# ============================================================


def test_parse_track_id_ok() -> None:
    assert parse_track_id(TRACK_ID_OK) == 100000000000001
    # Пробелы/разделители допускаются
    assert parse_track_id("100 000 000 000 001") == 100000000000001


def test_parse_track_id_wrong_length() -> None:
    try:
        parse_track_id("12345")
    except TrackIdError:
        pass
    else:
        raise AssertionError("ожидался TrackIdError")


def test_parse_track_id_letters() -> None:
    try:
        parse_track_id("abcdefghijklmno")
    except TrackIdError:
        pass
    else:
        raise AssertionError("ожидался TrackIdError")


# ============================================================
#                 POST /api/track (маршрут)
# ============================================================


def test_track_success_report(route_client: TestClient) -> None:
    """Успех: частичный отчёт (шапка + статусы)."""
    resp = route_client.post("/api/track", data={"track_id": TRACK_ID_OK}, headers=HX_HEADERS)
    assert resp.status_code == 200
    text = resp.text
    assert "История передвижения" in text
    assert TRACK_ID_OK in text
    assert "Иванов Иван Иванович" in text
    assert "31.12.2026 10:00:00" in text
    assert "Принято" in text


def test_track_invalid_length(route_client: TestClient) -> None:
    """Не 15 цифр: инлайн-ошибка с введённым номером."""
    resp = route_client.post("/api/track", data={"track_id": "123"}, headers=HX_HEADERS)
    assert resp.status_code == 200
    assert "15-значный" in resp.text
    assert "123" in resp.text


def test_track_not_found(route_client: TestClient) -> None:
    """Не зарегистрировано: сообщение об отсутствии отправления."""
    resp = route_client.post("/api/track", data={"track_id": "999999999999999"}, headers=HX_HEADERS)
    assert resp.status_code == 200
    assert "не зарегистрирован" in resp.text


def test_track_empty(route_client: TestClient) -> None:
    """Пустая форма: ошибка формата номера."""
    resp = route_client.post("/api/track", data={"track_id": ""}, headers=HX_HEADERS)
    assert resp.status_code == 200
    assert "15-значный" in resp.text


def test_track_gateway_error(route_client: TestClient) -> None:
    """Ошибка шлюза: инлайн-сообщение об ошибке сервиса."""
    from tests.conftest import StubSoap, set_soap_stub

    set_soap_stub(StubSoap(error="сеть недоступна"))
    resp = route_client.post("/api/track", data={"track_id": TRACK_ID_OK}, headers=HX_HEADERS)
    assert resp.status_code == 200
    assert "Ошибка сервиса отслеживания" in resp.text