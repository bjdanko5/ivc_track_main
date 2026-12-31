"""
Базовый SOAP-клиент сервиса ivc_track (перенос ivc_pay/modules/soap_client/client.py).

Три примитива:
  UTF8BasicAuth    — Basic Auth с поддержкой UTF-8 в username/password
                     (HTTPBasicAuth из requests кодирует latin-1 и ломает
                     учётку «Администратор» сервиса ivc_track);
  get_soap_service — создание zeep-клиента (загрузка WSDL) с авторизацией
                     и таймаутами;
  call_soap_method — вызов SOAP-метода с ретраями при сетевых ошибках.

zeep и requests не типизированы полностью (у zeep нет py.typed), поэтому
объекты zeep и сессия requests обрабатываются как Any — типизация строится
на границе модуля: примитивы возвращают кортежи (результат, ошибка),
а типизированный слой обёрток (gateway.py) превращает ошибки в исключения.
"""

import base64
import time
from collections.abc import Callable
from typing import Any, cast

import requests
from requests import Session
from requests.auth import AuthBase
from zeep import Client, Settings
from zeep.cache import InMemoryCache
from zeep.transports import Transport

from modules.logger_config import logger, log_error_with_context


class _Utf8SoapSession:
    """
    Обёртка requests.Session для SOAP-запросов с кириллицей.

    http.client кодирует str-тело и заголовки запроса как latin-1, а SOAP-тело
    сервиса ivc_track несёт кириллицу (trackID, ответ trackReport) →
    UnicodeEncodeError. Тело и не-ASCII заголовки кодируются в utf-8 до
    отправки; остальное — делегируется внутренней сессии (auth, cookies).
    """

    def __init__(self, inner: requests.Session) -> None:
        self._inner = inner

    def __getattr__(self, name: str) -> Any:
        return getattr(self._inner, name)

    def post(self, url: str, data: Any = None, **kwargs: Any) -> Any:
        if isinstance(data, str):
            data = data.encode("utf-8")
        headers = kwargs.get("headers")
        if headers is not None:
            kwargs["headers"] = {
                key: value.encode("utf-8")
                if isinstance(value, str) and not value.isascii()
                else value
                for key, value in cast(dict[str, Any], headers).items()
            }
        return self._inner.post(url, data=data, **kwargs)


class UTF8BasicAuth(AuthBase):
    """Basic Auth с поддержкой UTF-8 для username и password.

    Отличие от requests.auth.HTTPBasicAuth: тот кодирует учётные данные
    latin-1, что ломает русскоязычные логины (например, «Администратор»).
    """

    def __init__(self, username: str, password: str) -> None:
        self.username = username
        self.password = password

    def __call__(self, r: Any) -> Any:
        credentials = f"{self.username}:{self.password}"
        encoded = base64.b64encode(credentials.encode("utf-8")).decode("ascii")
        r.headers["Authorization"] = f"Basic {encoded}"
        return r


def get_soap_service(
    url: str,
    username: str,
    password: str,
    timeout: float = 60.0,
    operation_timeout: float = 30.0,
) -> tuple[Any, str | None]:
    """
    Создаёт и возвращает SOAP-сервис (zeep client.service).

    Args:
        url: адрес WSDL сервиса ivc_track;
        username/password: учётная запись (кириллица допустима);
        timeout/operation_timeout: таймауты в секундах.

    Returns:
        (service, error): при успехе error=None; при ошибке service=None.
    """
    try:
        session = Session()
        # UTF-8-марка сессии (паттерн эталона sbp_mq/ivc_pay): у requests.Session
        # нет поля encoding — устанавливаем через setattr.
        setattr(session, "encoding", "utf-8")
        session.auth = UTF8BasicAuth(username, password)
        soap_session: Any = _Utf8SoapSession(session)

        settings = Settings()

        # Сигнатуры zeep ждут целые секунды (requests принимает и float);
        # в .env значения дробные — берём целую часть.
        cache = InMemoryCache(timeout=int(timeout))
        transport = Transport(
            session=soap_session,
            timeout=int(timeout),
            operation_timeout=int(operation_timeout),
            cache=cache,
        )

        client = Client(url, settings=settings, transport=transport)
        return client.service, None

    except Exception as e:
        log_error_with_context(e, f"get_soap_service url={url}")
        return None, str(e)


def call_soap_method(
    service: Any,
    method_name: str,
    max_retries: int = 3,
    retry_delay: float = 1.0,
    **kwargs: Any,
) -> tuple[Any, str | None]:
    """
    Вызывает SOAP-метод с повторными попытками при сетевых ошибках.

    Ретраи выполняются только для requests.RequestException (обрыв связи,
    таймаут); внутренние ошибки (zeep/fault) не повторяются — прерываем
    сразу (семантика эталона sbp_mq/ivc_pay).

    Returns:
        (response, error): при успехе error=None; при ошибке response=None.
    """
    attempts = 0
    last_error: str | None = None

    while attempts < max_retries:
        try:
            method: Callable[..., Any] = getattr(service, method_name)
            response = method(**kwargs)
            return response, None

        except requests.exceptions.RequestException as e:
            last_error = str(e)
            attempts += 1
            log_error_with_context(
                e,
                f"SOAP {method_name} попытка {attempts}/{max_retries}",
            )
            if attempts < max_retries:
                time.sleep(retry_delay)

        except Exception as e:
            last_error = str(e)
            log_error_with_context(e, f"SOAP {method_name} внутренняя ошибка")
            break

    error_msg = (
        f"SOAP {method_name} не выполнен после {max_retries} попыток: {last_error}"
    )
    logger.error(error_msg)
    return None, error_msg