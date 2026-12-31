# routes/pages/track.py
"""
GET / — страница отслеживания уведомлений (сессия 1).

Форма «Номер отправления (15 знаков)» отправляется HTMX-запросом
POST /api/track (routes/api/track.py): при успехе частичный ответ
partials/_report.html подставляется в #report-area вместо формы-подсказки,
при ошибке — сообщение об ошибке (partials/_error.html).

Страница не обращается к SOAP: запрос выполняет api-эндпойнт (этот маршрут —
только начальный HTML-каркас).
"""

from fastapi import APIRouter, Depends, Request
from fastapi.responses import Response
from fastapi.templating import Jinja2Templates

from routes.deps import get_templates

router = APIRouter()


@router.get("/")
async def track_page(
    request: Request,
    templates: Jinja2Templates = Depends(get_templates),
) -> Response:
    """Начальная страница: форма «Номер отправления»."""
    return templates.TemplateResponse(request, "track.html", {})