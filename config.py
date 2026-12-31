"""Конфигурация ivc_track_main (переменные окружения / .env)."""

from __future__ import annotations

import os

from dotenv import load_dotenv

load_dotenv()

HOST: str = os.getenv("IVC_TRACK_HOST", "127.0.0.1")
PORT: int = int(os.getenv("IVC_TRACK_PORT", "8520"))
REDIS_URL: str = os.getenv("REDIS_URL", "redis://localhost:6379/0")
