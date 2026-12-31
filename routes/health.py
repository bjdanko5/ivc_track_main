# routes/health.py
"""
Healthcheck-эндпоинты для мониторинга состояния сервиса.

  - GET /healthz          — быстрый (только HTTP-ответ, без внешних проверок);
  - GET /health/detailed  — полный (Redis: ping + параметры подключения),
                           200 при OK, 503 при ошибке.
"""

from collections.abc import Awaitable, Callable
from datetime import datetime
from typing import Any

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

import config

router = APIRouter()

# Время старта приложения (для uptime)
START_TIME = datetime.now()


@router.get("/healthz")
async def healthz() -> dict[str, str]:
    """Быстрый healthcheck — отвечает моментально, для мониторинга."""
    return {"status": "ok", "timestamp": datetime.now().isoformat()}


@router.get("/health/detailed")
async def health_detailed(request: Request) -> JSONResponse:
    """Полный healthcheck: проверяет Redis (сессии таймера — сессия 2)."""
    from routes.deps import get_redis

    result: dict[str, Any] = {
        "status": "ok",
        "environment": "dev" if config.IS_DEV else "prod",
        "port": config.PORT,
        "timestamp": datetime.now().isoformat(),
        "uptime_seconds": int((datetime.now() - START_TIME).total_seconds()),
        "components": {},
    }

    try:
        redis_client = get_redis(request)
        # Метод ping объявлен в redis-py через **kwargs без аннотаций —
        # типизируем через getattr + Callable (паттерн ivc_pay/ping_redis).
        ping: Callable[..., Awaitable[bool]] = getattr(redis_client, "ping")
        pong: bool = await ping()
        result["components"]["redis"] = {
            "status": "ok" if pong else "error",
            "host": config.REDIS_HOST,
            "port": config.REDIS_PORT,
            "db": config.REDIS_DB,
        }
    except Exception as e:
        result["status"] = "degraded"
        result["components"]["redis"] = {"status": "error", "error": str(e)}

    status_code = 200 if result["status"] == "ok" else 503
    return JSONResponse(status_code=status_code, content=result)