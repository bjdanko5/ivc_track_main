# routes/api/__init__.py
"""
HTMX/JSON-эндпойнты ivc_track_main: сборка APIRouter пакета.

  track — POST /api/track (trackReport → partial-отчёт; сессия 1);

Маршруты собираются в общий router; register_routes (routes/__init__.py)
подключает его к приложению.

❌ Решения оператора от 31.12.2026: AI-чат (POST /api/chat) и журнал
платежей (GET /api/payments/log, POST /api/payments/reprocess) —
не переносятся (бывшие сессии 2–4 исключены из объёма).
"""

from fastapi import APIRouter

from routes.api.track import router as track_router

router = APIRouter()
router.include_router(track_router)

__all__ = ["router"]