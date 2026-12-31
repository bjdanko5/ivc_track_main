# app.py
"""
Точка входа FastAPI-приложения ivc_track_main.

Lifespan (паттерн ivc_pay/app.py):
  startup  — подключение Redis (healthcheck/кэш — сессия 2), SOAP-шлюз
             отслеживания, фильтр access-лога uvicorn, лог конфигурации;
  shutdown — остановка фоновых задач, закрытие Redis.

Маршруты регистрируются из routes/ (register_routes), статика монтируется
из static/, шаблоны Jinja2 — из templates/.
"""

from __future__ import annotations

import hashlib
from collections.abc import Awaitable, Callable
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

import redis.asyncio as aioredis
from fastapi import FastAPI, Request, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

import config
from modules.logger_config import configure_uvicorn_access_filter, logger
from modules.soap_client import SoapGateway
from routes import register_routes

BASE_DIR = Path(__file__).resolve().parent

# Шаблоны Jinja2 (base.html + страницы; partials — для HTMX-ответов)
templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))


def _asset_version() -> str:
    """Контент-хэш собранных ассетов (app.css + app.js) для cache-busting."""
    h = hashlib.sha256()
    for rel in ("static/css/app.css", "static/js/app.js"):
        f = BASE_DIR / rel
        if f.is_file():
            h.update(f.read_bytes())
        h.update(rel.encode())
    return h.hexdigest()[:12]


# Jinja2-стубы типизируют Environment.globals узким union дефолтных глобалов;
# в рантайме это свободный dict. Any-алиас снимает ложное ругательство pyright.
_jinja_globals: dict[str, Any] = templates.env.globals
_jinja_globals["ASSET_VERSION"] = _asset_version()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Управление жизненным циклом приложения: startup → yield → shutdown."""

    # ============================================================
    # STARTUP
    # ============================================================
    try:
        # Подключение Redis (healthcheck/кэш отчётов; сессии таймера
        # исключены решением оператора от 31.12.2026).
        app.state.redis = aioredis.Redis(
            host=config.REDIS_HOST,
            port=config.REDIS_PORT,
            db=config.REDIS_DB,
            decode_responses=True,
        )

        # SOAP-шлюз отслеживания: один экземпляр на приложение — внутри
        # кэшируется zeep-клиент (WSDL грузится лениво при первом вызове).
        app.state.soap = SoapGateway()

        configure_uvicorn_access_filter(("/healthz", "/health/detailed"))

        logger.info(
            "✅ ivc_track_main запущен: окружение=%s, порт=%s, Redis=%s:%s/%s (TTL=%sс)",
            "DEV" if config.IS_DEV else "PROD",
            config.PORT,
            config.REDIS_HOST,
            config.REDIS_PORT,
            config.REDIS_DB,
            config.REDIS_TTL,
        )
    except Exception as e:
        logger.error("❌ Ошибка при инициализации: %s", e)
        raise  # startup упал — приложение не стартует

    yield  # ← приложение работает

    # ============================================================
    # SHUTDOWN
    # ============================================================
    try:
        await app.state.redis.aclose()
        logger.info("✅ Ресурсы очищены (Redis закрыт)")
    except Exception as e:
        logger.error("❌ Ошибка при очистке: %s", e)


# ============================================================
#                       ПРИЛОЖЕНИЕ
# ============================================================

app = FastAPI(
    title="ivc_track_main",
    description="Отслеживание уведомлений АО «ИВЦ ЖКХ»",
    lifespan=lifespan,
    docs_url="/api/docs",
)


# Динамический контент не должен залипать в кэше клиента: HTML-страницы и
# собранные ассеты (app.js/app.css) отдаём с Cache-Control: no-cache — кэш
# допустим, но каждая повторная загрузка ревалидируется с сервера.
_NO_CACHE_STATIC_PATHS = frozenset({"/static/js/app.js", "/static/css/app.css"})


@app.middleware("http")
async def cache_control_middleware(
    request: Request,
    call_next: Callable[[Request], Awaitable[Response]],
) -> Response:
    """Проставить Cache-Control: no-cache на HTML и собранные ассеты."""
    response = await call_next(request)
    content_type = response.headers.get("content-type", "")
    if content_type.startswith("text/html") or request.url.path in _NO_CACHE_STATIC_PATHS:
        response.headers["Cache-Control"] = "no-cache"
    return response


# Статика: css (сборка Tailwind), js (htmx, flowbite)
app.mount("/static", StaticFiles(directory=str(BASE_DIR / "static")), name="static")

# Шаблоны Jinja2 кладутся в app.state: маршруты pages/ берут их через
# dependency get_templates(request) (routes/deps.py) — без Circular-import.
app.state.templates = templates

# Маршруты из routes/ (health, pages/, api/)
register_routes(app)

if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host=config.HOST, port=config.PORT)
