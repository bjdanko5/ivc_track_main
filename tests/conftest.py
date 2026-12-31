# tests/conftest.py
"""
Настройка pytest: корень проекта в sys.path + загрузка .env + интеграционные
фикстуры маршрутов (TestClient + стабы, по образцу ivc_pay/tests/conftest.py).

Тесты должны видеть ту же конфигурацию, что и приложение:
.env — источник правды (см. config.py).

Импорт app происходит ПОСЛЕ загрузки .env: config.py читает окружение
при импорте (обязательные переменные), поэтому порядок в этом файле
значим (imports внизу — noqa: E402).

Интеграционная фикстура route_client: TestClient с НАСТОЯЩИМ lifespan
приложения:
  - Redis подменяется на fakeredis (патч app.aioredis.Redis до входа
    в lifespan): тесты герметичны, рабочая DB не засоряется;
  - стабы ставятся ПОСЛЕ lifespan (startup кладёт реальный SoapGateway
    в app.state.soap — иначе заглушка перезаётся).
"""

import sys
from collections.abc import Iterator
from pathlib import Path

import pytest
from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

load_dotenv(PROJECT_ROOT / ".env")

# ============================================================
#               ИМПОРТЫ ПОСЛЕ НАСТРОЙКИ ОКРУЖЕНИЯ
# ============================================================

import fakeredis.aioredis  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

import app as app_module  # noqa: E402
from modules.soap_client import SoapGateway, SoapGatewayError, TrackReportNotFound  # noqa: E402
from modules.soap_client.gateway import StatusItem, TrackReport  # noqa: E402


# ============================================================
#                       СТАБЫ (§5)
# ============================================================


class StubSoap(SoapGateway):
    """SOAP-стаб: фиксированные данные trackReport (отправление + статусы).

    Флаги (конструктор):
      not_found — «отправление не зарегистрировано» (TrackReportNotFound);
      error     — иная ошибка шлюза (SoapGatewayError).
    """

    def __init__(self, not_found: bool = False, error: str | None = None) -> None:
        super().__init__()
        self._not_found = not_found
        self._error = error

    def track(self, track_id: int) -> TrackReport:
        if self._error is not None:
            raise SoapGatewayError(self._error)
        if self._not_found or track_id != 100000000000001:
            raise TrackReportNotFound(
                f"Отправление {track_id} не зарегистрировано в системе"
            )
        return TrackReport(
            number="100000000000001",
            account="123456",
            address="г. Тестовый, ул. Проверочная, д. 1",
            person="Иванов Иван Иванович",
            notification_type="Простое",
            delivery_branch="Основное отделение",
            internal_number="777",
            statuses=[
                StatusItem("31.12.2026 10:00:00", "Принято"),
                StatusItem("31.12.2026 12:30:00", "В доставке"),
            ],
        )


def set_soap_stub(stub: SoapGateway) -> None:
    """Ставит SOAP-стаб в app.state приложения (для тестов ошибок шлюза)."""
    app_module.app.state.soap = stub


# ============================================================
#                    ФИКСТУРЫ (TestClient)
# ============================================================


@pytest.fixture
def route_client(monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    """TestClient с fakeredis + стабом SOAP в app.state."""
    monkeypatch.setattr(app_module.aioredis, "Redis", fakeredis.aioredis.FakeRedis)
    with TestClient(app_module.app) as client:
        # Став после lifespan: startup кладёт реальный SoapGateway в app.state.
        app_module.app.state.soap = StubSoap()
        yield client