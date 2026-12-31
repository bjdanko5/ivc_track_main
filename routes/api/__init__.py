# routes/api/__init__.py
"""
HTMX/JSON-эндпойнты ivc_track_main: сборка APIRouter пакета.

  track — POST /api/track (trackReport → partial-отчёт; сессия 1);
  chat  — POST /api/chat  (Mistral → partial; сессия 3);
  payments — журнал и обработка незавершённых платежей (сессия 2).

Маршруты собираются в общий router; register_routes (routes/__init__.py)
подключает его к приложению.
"""

from fastapi import APIRouter

from routes.api.track import router as track_router

router = APIRouter()
router.include_router(track_router)

__all__ = ["router"]