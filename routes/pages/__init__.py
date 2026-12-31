# routes/pages/__init__.py
"""
Jinja2-страницы ivc_track_main: сборка APIRouter пакета.

  track — GET / (страница отслеживания уведомлений).

Страница отдаёт полный HTML (base.html); данные формы догружаются HTMX
через routes/api (partial-ответы). Маршруты собираются в общий router;
register_routes (routes/__init__.py) подключает его к приложению.
"""

from fastapi import APIRouter

from routes.pages.track import router as track_router

router = APIRouter()
router.include_router(track_router)

__all__ = ["router"]