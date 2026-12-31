# config.py
"""
Конфигурация ivc_track_main (паттерн ivc_pay/config.py).

Философия: `.env` — источник правды. Все параметры SOAP/Redis обязательны;
дефолты только для HOST/PORT (开发-каркас, уже был в проекте).

Переменные приходят из:
  - systemd EnvironmentFile=.env        (prod-сервис)
  - .venv/bin/python app.py             (dotenv в этом модуле)
  - dotenv в tests/conftest.py          (тесты)
"""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

# ============================================================
#                   УТИЛИТЫ ПЕРЕМЕННЫХ ОКРУЖЕНИЯ
# ============================================================


def _require_env(var_name: str) -> str:
    """Возвращает непустую переменную окружения или падает с понятной ошибкой."""
    value = os.getenv(var_name)
    if value is None or value.strip() == "":
        raise ValueError(
            f"Переменная окружения '{var_name}' не задана. "
            f"Проверь .env — он должен загружаться через systemd EnvironmentFile "
            f"или dotenv в тестах."
        )
    return value.strip()


def _require_env_allow_empty(var_name: str) -> str:
    """Переменная обязательна к объявлению, но пустое значение допустимо."""
    value = os.getenv(var_name)
    if value is None:
        raise ValueError(
            f"Переменная окружения '{var_name}' не задана. "
            f"Проверь .env — пустое значение допустимо, но объявить переменную нужно."
        )
    return value.strip()


def parse_bool_env(var_name: str) -> bool:
    """Парсит обязательную булеву переменную (true/false, 1/0, yes/no, on/off)."""
    value = _require_env(var_name).lower()
    if value in ("true", "1", "yes", "on", "y", "t"):
        return True
    if value in ("false", "0", "no", "off", "n", "f"):
        return False
    raise ValueError(
        f"{var_name}='{value}' не распознано как bool. "
        f"Ожидается: true/false, 1/0, yes/no, on/off"
    )


def parse_int_env(var_name: str) -> int:
    """Парсит обязательную целочисленную переменную."""
    value = _require_env(var_name)
    try:
        return int(value)
    except ValueError as e:
        raise ValueError(f"{var_name}='{value}' не является целым числом") from e


def parse_float_env(var_name: str) -> float:
    """Парсит обязательную дробную переменную."""
    value = _require_env(var_name)
    try:
        return float(value)
    except ValueError as e:
        raise ValueError(f"{var_name}='{value}' не является числом") from e


# ============================================================
#                   ПУТИ И ОКРУЖЕНИЕ
# ============================================================

BASE_DIR = Path(__file__).resolve().parent
PROJECT_NAME = BASE_DIR.name

IS_DEV = "_dev" in PROJECT_NAME
IS_PROD = not IS_DEV

SERVICE_PREFIX = "ivc_track_main-dev" if IS_DEV else "ivc_track_main"

# ============================================================
#                  ПОРТ, ХОСТ, ЛОГИРОВАНИЕ
# ============================================================

HOST: str = os.getenv("IVC_TRACK_HOST", "127.0.0.1")
PORT: int = int(os.getenv("IVC_TRACK_PORT", "8520"))

DEBUG_VERBOSE = parse_bool_env("DEBUG_VERBOSE")

LOG_NAME = _require_env("LOG_NAME")
LOG_DIR = _require_env("LOG_DIR")

# ============================================================
#                    REDIS (сессии таймера, кэш отчётов)
# ============================================================

REDIS_HOST = _require_env("REDIS_HOST")
REDIS_PORT = parse_int_env("REDIS_PORT")
REDIS_DB = parse_int_env("REDIS_DB")

# TTL ключей отслеживания/сессий в секундах
REDIS_TTL = parse_int_env("REDIS_TTL")

# Префиксы ключей
TRACK_STATE_PREFIX = "track:state:"

# ============================================================
#                  ТАЙМАУТ СЕССИИ ОТСЛЕЖИВАНИЯ
# ============================================================
# Источник ivc_track: session_timeout = 90 секунд.

SESSION_TIMEOUT = parse_int_env("SESSION_TIMEOUT")

# ============================================================
#              SOAP-СЕРВИС ОТСЛЕЖИВАНИЯ (ivc_track ws)
# ============================================================
# Учётка «Администратор» с паролем (проверено: без Basic Auth — 401).
# Метод: trackReport(trackID) → JSON-строка (§5 PLAN.md).

SOAP_URL = _require_env("SOAP_URL")
SOAP_USERNAME = _require_env("SOAP_USERNAME")
SOAP_PASSWORD = _require_env_allow_empty("SOAP_PASSWORD")

# Ретраи SOAP-клиента (паттерн sbp_mq/ivc_pay)
SOAP_MAX_RETRIES = parse_int_env("SOAP_MAX_RETRIES")
SOAP_RETRY_DELAY = parse_float_env("SOAP_RETRY_DELAY")
SOAP_TIMEOUT = parse_float_env("SOAP_TIMEOUT")
SOAP_OPERATION_TIMEOUT = parse_float_env("SOAP_OPERATION_TIMEOUT")

# ============================================================
#                  ФОРМАТЫ ДАТ ОТЧЁТА (§5 PLAN.md)
# ============================================================

ENG_DATE_FORMAT = "%m/%d/%Y %I:%M:%S %p"
RUS_DATE_FORMAT = "%d.%m.%Y %H:%M:%S"

# ============================================================
#                  AI-ЧАТ (Mistral, сессия 3)
# ============================================================
# Пустая строка = чат недоступен (инлайн-сообщение); ключ не хардкодится.

MISTRAL_API_KEY = _require_env_allow_empty("MISTRAL_API_KEY")
MISTRAL_MODEL = os.getenv("MISTRAL_MODEL", "ministral-3b-latest")