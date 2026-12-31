# routes/deps.py
"""
Типизированные зависимости маршрутов (FastAPI Depends).

Состояние приложения лежит в app.state (app.py / lifespan):
  templates — Jinja2Templates (создаётся в app.py, кладётся в app.state);
  soap      — SoapGateway сервиса отслеживания (lifespan, ленивая загрузка WSDL);
  redis     — клиент Redis (lifespan, сессии таймера — сессия 2).

app.state — динамический (Any), поэтому доступ через getattr + isinstance-сужение
(паттерн проекта: pyright strict без # type: ignore). Тесты подменяют значения
app.state (например, app.state.soap — заглушкой шлюза) — зависимости читают
актуальное значение на каждый запрос.
"""

import redis.asyncio as aioredis
from fastapi import Request
from fastapi.templating import Jinja2Templates

from modules.soap_client import SoapGateway


def get_templates(request: Request) -> Jinja2Templates:
    """Шаблоны Jinja2 из app.state (установлены в app.py)."""
    value = getattr(request.app.state, "templates", None)
    assert isinstance(value, Jinja2Templates)
    return value


def get_soap(request: Request) -> SoapGateway:
    """SOAP-шлюз отслеживания из app.state (lifespan)."""
    value = getattr(request.app.state, "soap", None)
    assert isinstance(value, SoapGateway)
    return value


def get_redis(request: Request) -> aioredis.Redis:
    """Клиент Redis из app.state (lifespan: decode_responses=True)."""
    value = getattr(request.app.state, "redis", None)
    assert isinstance(value, aioredis.Redis)
    return value