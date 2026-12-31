# modules/logger_config/logger.py
"""
Логгеры ivc_track_main (паттерн ivc_pay/modules/logger_config/logger.py).

Три логгера:
  logger            — основной (logs/{LOG_NAME}.log, ротация 1 МБ × 2);
  error_logger      — ошибки (logs/{LOG_NAME}_errors.log, только ERROR);
  aggregated_logger — агрегированный (logs/all.log), ключевые события
                      с указанием, где смотреть детали.

Уровень DEBUG/INFO управляется DEBUG_VERBOSE из .env.
Каталог логов: LOG_DIR из .env (относительный путь разрешается от папки проекта).
"""

import inspect
import logging
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import Optional, TextIO

import config

_FILE_FORMAT = "%(asctime)s - %(levelname)s - %(message)s"
_CONSOLE_FORMAT = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
_DATE_FORMAT = "%Y-%m-%d %H:%M:%S"

_MAX_BYTES = 1024 * 1024  # 1 МБ на файл
_BACKUP_COUNT = 2         # храним 2 ротационных файла


def _resolve_log_dir() -> Path:
    """Каталог логов: абсолютный путь как есть, относительный — от папки проекта."""
    log_dir = Path(config.LOG_DIR)
    if not log_dir.is_absolute():
        log_dir = config.BASE_DIR / log_dir
    log_dir.mkdir(parents=True, exist_ok=True)
    return log_dir


def _file_handler(log_file: Path, level: int) -> RotatingFileHandler:
    """RotatingFileHandler (1 МБ × 2 файла) с utf-8."""
    handler = RotatingFileHandler(
        log_file,
        maxBytes=_MAX_BYTES,
        backupCount=_BACKUP_COUNT,
        encoding="utf-8",
    )
    handler.setLevel(level)
    handler.setFormatter(logging.Formatter(_FILE_FORMAT, datefmt=_DATE_FORMAT))
    return handler


def _console_handler(level: int) -> logging.StreamHandler[TextIO]:
    """Консольный вывод с именем логгера."""
    handler: logging.StreamHandler[TextIO] = logging.StreamHandler[TextIO](sys.stdout)
    handler.setLevel(level)
    handler.setFormatter(logging.Formatter(_CONSOLE_FORMAT, datefmt=_DATE_FORMAT))
    return handler


def setup_logger() -> logging.Logger:
    """Основной логгер приложения."""
    logger = logging.getLogger("ivc_track_main")
    logger.setLevel(logging.DEBUG if config.DEBUG_VERBOSE else logging.INFO)
    logger.propagate = False
    if logger.handlers:
        logger.handlers.clear()

    log_file = _resolve_log_dir() / f"{config.LOG_NAME}.log"
    logger.addHandler(_file_handler(log_file, logging.DEBUG))
    logger.addHandler(_console_handler(logging.DEBUG))
    return logger


def setup_error_logger() -> logging.Logger:
    """Логгер ошибок: только ERROR, отдельный файл."""
    error_logger = logging.getLogger("ivc_track_main.error")
    error_logger.setLevel(logging.ERROR)
    error_logger.propagate = False
    if error_logger.handlers:
        error_logger.handlers.clear()

    log_file = _resolve_log_dir() / f"{config.LOG_NAME}_errors.log"
    error_logger.addHandler(_file_handler(log_file, logging.ERROR))
    if config.DEBUG_VERBOSE:
        error_logger.addHandler(_console_handler(logging.ERROR))
    return error_logger


def setup_aggregated_logger() -> logging.Logger:
    """
    Агрегированный логгер (logs/all.log).

    Сюда пишут ключевые события всех компонентов (старт/стоп, ошибки),
    в каждой записи указывается, где смотреть детали.
    """
    agg_logger = logging.getLogger("ivc_track_main.aggregated")
    agg_logger.setLevel(logging.INFO)
    agg_logger.propagate = False
    if agg_logger.handlers:
        agg_logger.handlers.clear()

    log_file = _resolve_log_dir() / "all.log"
    agg_logger.addHandler(_file_handler(log_file, logging.INFO))
    return agg_logger


def configure_third_party_loggers() -> None:
    """Сторонние библиотеки — только WARNING, без propagate в наш root."""
    for lib in ("zeep", "httpcore", "urllib3", "httpx", "redis"):
        lib_logger = logging.getLogger(lib)
        lib_logger.setLevel(logging.WARNING)
        lib_logger.propagate = False


def get_function_stack(depth: int = 3) -> str:
    """Стек вызовов в формате func1->func2->func3 (без модульных фреймворков)."""
    stack = inspect.stack()
    result: list[str] = []
    for frame in stack[1 : depth + 1]:
        func_name = frame.function
        if func_name in ("<module>", "wrapper", "decorator"):
            continue
        result.append(func_name)
    return "->".join(result) if result else "<unknown>"


# Экземпляры логгеров (создаются при импорте модуля)
logger = setup_logger()
error_logger = setup_error_logger()
aggregated_logger = setup_aggregated_logger()
configure_third_party_loggers()


def log_error_with_context(
    error: Exception,
    context: str = "",
    logger_instance: Optional[logging.Logger] = None,
) -> None:
    """Логирует ошибку с полным стеком вызовов (основной + error-логгер)."""
    stack = get_function_stack()
    error_type = type(error).__name__
    error_msg = str(error)

    main_log = logger_instance or logger
    main_log.error("[%s] %s %s: %s", stack, context, error_type, error_msg)

    error_logger.error("=== ERROR IN %s ===", stack)
    error_logger.error("Context: %s", context)
    error_logger.error("Exception: %s: %s", error_type, error_msg)
    error_logger.error("Full traceback:", exc_info=True)