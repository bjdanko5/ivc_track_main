"""
Типизированные обёртки SOAP-метода trackReport сервиса ivc_track (§5 PLAN.md).

Шлюз отвечает JSON-строкой:
  trackReport(trackID=<int>) → JSON: {"Отправление": {...}, "Статусы": [...]}.

Обёртка парсит ответ и возвращает типизированный TrackReport; ошибки шлюза
превращает в SoapGatewayError (потомок TrackReportNotFound — «отправление
не зарегистрировано» для маршрутов).

JSON-ответы шлюза — динамические данные: проверка типов выполняется
isinstance-ассертами на границе разбора, внутри модуля значения носятся
через cast — без # type: ignore.

SoapGateway кэширует zeep-клиент: WSDL загружается лениво при первом вызове.
Вызовы синхронные (как в эталонах sbp_mq/ivc_pay); асинхронная интеграция
(run_in_executor) — на стороне маршрутов.
"""

import json
from dataclasses import dataclass
from typing import Any, cast

import config
from modules.logger_config import logger
from modules.soap_client.client import call_soap_method, get_soap_service


class SoapGatewayError(RuntimeError):
    """Ошибка SOAP-взаимодействия с сервисом отслеживания."""


class TrackReportNotFound(SoapGatewayError):
    """Отправление с заданным номером не зарегистрировано в системе (§5)."""


# ============================================================
#                   ТИПИЗИРОВАННЫЙ ОТВЕТ ШЛЮЗА
# ============================================================


@dataclass(frozen=True)
class StatusItem:
    """Один статус отправления: период (русский формат) и текст статуса."""

    period: str
    status: str


@dataclass(frozen=True)
class TrackReport:
    """Отчёт trackReport: шапка отправления + список статусов (§5 PLAN.md)."""

    number: str
    account: str
    address: str
    person: str
    notification_type: str
    delivery_branch: str
    internal_number: str
    statuses: list[StatusItem]


def _as_str(value: Any) -> str:
    """Значение из JSON как строка (None → пустая строка)."""
    if value is None:
        return ""
    if isinstance(value, str):
        return value
    return str(value)


def _format_period(value: str) -> str:
    """
    Дата статуса из формата источника в русский формат (§5 PLAN.md).

    Формат входа: config.ENG_DATE_FORMAT («%m/%d/%Y %I:%M:%S %p»),
    выход: config.RUS_DATE_FORMAT («%d.%m.%Y %H:%M:%S»). При разборe ошибки
    (пустая/битая дата) — исходная строка как есть: страница не должна падать
    из-за одного некорректного статуса.
    """
    from datetime import datetime

    try:
        parsed = datetime.strptime(value, config.ENG_DATE_FORMAT)
    except ValueError:
        return value
    return parsed.strftime(config.RUS_DATE_FORMAT)


class SoapGateway:
    """
    Типизированный доступ к SOAP-сервису отслеживания ivc_track.

    Кэширует zeep-клиент (ленивая загрузка WSDL при первом вызове).
    Параметры подключения — из config (SOAP_URL/USERNAME/PASSWORD,
    таймауты и ретраи — как в эталоне ivc_pay).
    """

    def __init__(self) -> None:
        self._service: Any | None = None
        self._lock_service: bool = False

    def _get_service(self) -> Any:
        """Возвращает zeep client.service (кэш; ленивая загрузка WSDL)."""
        if self._service is not None:
            return self._service

        service, error = get_soap_service(
            config.SOAP_URL,
            config.SOAP_USERNAME,
            config.SOAP_PASSWORD,
            timeout=config.SOAP_TIMEOUT,
            operation_timeout=config.SOAP_OPERATION_TIMEOUT,
        )
        if service is None:
            raise SoapGatewayError(f"SOAP-сервис недоступен: {error}")
        self._service = service
        return service

    def track(self, track_id: int) -> TrackReport:
        """
        Вызывает trackReport(trackID) и разбирает отчёт (§5 PLAN.md).

        Raises:
            TrackReportNotFound: отправление не зарегистрировано
                (Отправление.НомерОтправления пуст);
            SoapGatewayError: сеть/fault/не-JSON.
        """
        service = self._get_service()
        response, error = call_soap_method(
            service,
            "trackReport",
            max_retries=config.SOAP_MAX_RETRIES,
            retry_delay=config.SOAP_RETRY_DELAY,
            trackID=track_id,
        )
        if error is not None:
            raise SoapGatewayError(error)
        if not isinstance(response, str):
            raise SoapGatewayError(
                f"trackReport вернул не-JSON: {type(response).__name__}"
            )

        try:
            payload: Any = json.loads(response)
        except json.JSONDecodeError as e:
            raise SoapGatewayError(f"trackReport: не-JSON ответ: {e}") from e

        if not isinstance(payload, dict):
            raise SoapGatewayError("trackReport: ответ не объект JSON")
        payload = cast(dict[str, Any], payload)

        shipment_raw = payload.get("Отправление")
        if not isinstance(shipment_raw, dict):
            raise SoapGatewayError("trackReport: в ответе нет объекта Отправление")
        shipment = cast(dict[str, Any], shipment_raw)

        number = _as_str(shipment.get("НомерОтправления"))
        if not number:
            raise TrackReportNotFound(
                f"Отправление {track_id} не зарегистрировано в системе"
            )

        statuses_raw = payload.get("Статусы")
        statuses: list[StatusItem] = []
        if isinstance(statuses_raw, list):
            for item_raw in cast(list[Any], statuses_raw):
                if not isinstance(item_raw, dict):
                    continue
                item = cast(dict[str, Any], item_raw)
                statuses.append(
                    StatusItem(
                        period=_format_period(_as_str(item.get("Период"))),
                        status=_as_str(item.get("Статус")),
                    )
                )

        report = TrackReport(
            number=number,
            account=_as_str(shipment.get("ЛицевойСчет")),
            address=_as_str(shipment.get("Адрес")),
            person=_as_str(shipment.get("ФИО")),
            notification_type="Простое",
            delivery_branch=_as_str(shipment.get("ОтделениеДляОтправки")),
            internal_number=_as_str(shipment.get("ВнутреннийНомерУведомления")),
            statuses=statuses,
        )
        logger.info(
            "track: отправление %s найдено (статусов: %d)", report.number, len(report.statuses)
        )
        return report