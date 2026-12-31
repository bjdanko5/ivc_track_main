# routes/api/track.py
"""
POST /api/track — отслеживание отправления (§5 PLAN.md) → HTMX partial-ответ.

Успех: частичный ответ partials/_report.html (шапка отправления + таблица
«Период / Статус») — HTMX подставляет его в #report-area страницы.

Ошибки (не-15-значный номер — TrackIdError; не зарегистрировано —
TrackReportNotFound; иная ошибка шлюза — SoapGatewayError): частичный ответ
partials/_error.html с сообщением и введённым номером — пользователь исправляет
и повторяет.

Статус ответа всегда 200: HTMX по умолчанию не подменяет 4xx/5xx-тела,
поэтому ошибка формы показывается инлайн (паттерн HTMX-форм, как в ivc_pay).

SOAP-вызов синхронный (zeep) — выполняется в отдельном потоке пула
(run_in_executor), чтобы не блокировать event loop.
"""

import asyncio
import functools
from typing import Any

from fastapi import APIRouter, Depends, Request
from fastapi.responses import Response
from fastapi.templating import Jinja2Templates

from modules.logger_config import logger
from modules.soap_client import SoapGateway, SoapGatewayError, TrackReportNotFound
from routes.deps import get_soap, get_templates

router = APIRouter()

# Количество знаков номера отправления (источник: «15-значный Номер отправления»)
TRACK_ID_LENGTH = 15


class TrackIdError(ValueError):
    """Номер отправления не соответствует формату (не 15 цифр)."""


def parse_track_id(raw: str) -> int:
    """
    Разбирает номер отправления из формы (текст поля).

    Допускаются пробелы и разделители («100 000 000 000 001»); требуется
    ровно 15 цифр (источник: «Введите 15-значный Номер отправления»).
    """
    digits = "".join(ch for ch in raw if ch.isdigit())
    if len(digits) != TRACK_ID_LENGTH:
        raise TrackIdError(
            "Введите 15-значный Номер отправления (например 100000000000001). "
            f"Введено цифр: {len(digits)}"
        )
    return int(digits)


async def _run_track(soap: SoapGateway, track_id: int) -> Any:
    """SOAP-вызов в пуле потоков (zeep синхронный)."""
    return await asyncio.to_thread(functools.partial(soap.track, track_id))


@router.post("/api/track")
async def track_lookup(
    request: Request,
    templates: Jinja2Templates = Depends(get_templates),
    soap: SoapGateway = Depends(get_soap),
) -> Response:
    """Отслеживание отправления; partial отчёта либо сообщение об ошибке."""
    form = await request.form()
    raw = form.get("track_id")
    raw_str = raw if isinstance(raw, str) else ""

    try:
        track_id = parse_track_id(raw_str)
    except TrackIdError as e:
        return templates.TemplateResponse(
            request,
            "partials/_error.html",
            {"error": str(e), "track_id": raw_str.strip()},
        )

    try:
        report = await _run_track(soap, track_id)
    except TrackReportNotFound:
        logger.info("track: отправление %s не найдено", track_id)
        return templates.TemplateResponse(
            request,
            "partials/_error.html",
            {
                "error": f"Номер отправления {track_id} не зарегистрирован в системе",
                "track_id": raw_str.strip(),
            },
        )
    except SoapGatewayError as e:
        logger.warning("track: ошибка шлюза (track_id=%s): %s", track_id, e)
        return templates.TemplateResponse(
            request,
            "partials/_error.html",
            {"error": f"Ошибка сервиса отслеживания: {e}", "track_id": raw_str.strip()},
        )

    return templates.TemplateResponse(
        request,
        "partials/_report.html",
        {"report": report, "track_id": track_id},
    )