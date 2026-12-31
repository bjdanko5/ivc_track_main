# modules/logger_config/filters.py
"""
Фильтр access-лога uvicorn (паттерн ivc_pay/modules/logger_config.py).

Убирает шум от часто опрашиваемых эндпоинтов (например, /healthz
от мониторинга) из журнала uvicorn.access.
"""

import logging
from collections.abc import Sequence


class EndpointFilter(logging.Filter):
    """Отбрасывает записи access-лога uvicorn, содержащие указанные пути."""

    def __init__(self, skip_paths: Sequence[str]):
        super().__init__()
        self.skip_paths = tuple(skip_paths)

    def filter(self, record: logging.LogRecord) -> bool:
        msg = record.getMessage()
        return not any(path in msg for path in self.skip_paths)


def configure_uvicorn_access_filter(
    skip_paths: Sequence[str] = ("/healthz",),
) -> None:
    """
    Убирает шум из access-лога uvicorn для указанных путей.

    Ранее добавленные фильтры этого типа удаляются, чтобы не дублировать.
    Вызывается один раз при startup (app.py lifespan).
    """
    access_logger = logging.getLogger("uvicorn.access")
    access_logger.filters = [
        f for f in access_logger.filters if not isinstance(f, EndpointFilter)
    ]
    access_logger.addFilter(EndpointFilter(skip_paths))