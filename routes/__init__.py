# routes/__init__.py
"""
Маршруты ivc_track_main — регистрация в приложении (паттерн ivc_pay/routes/).

Каждый набор маршрутов — отдельный модуль/пакет:
  health  — healthcheck (/healthz, /health/detailed);
  pages/  — Jinja2-страницы (track) — сессия 1;
  api/    — HTMX/JSON-эндпойнты (track) — сессия 1.

register_routes(app) подключает все роутеры к приложению (app.py).
"""

from fastapi import FastAPI

from routes import api as api_routes
from routes import pages as page_routes
from routes.health import router as health_router


def register_routes(app: FastAPI) -> None:
    """Регистрирует все маршруты в приложении."""
    app.include_router(health_router)
    app.include_router(page_routes.router)
    app.include_router(api_routes.router)