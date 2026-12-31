# modules/soap_client/__init__.py
"""
SOAP-клиент сервиса отслеживания ivc_track: регистрация публичного API модуля.

Использование:
    from modules.soap_client import SoapGateway, SoapGatewayError

Примитивы нижнего уровня (перенос ivc_pay/modules/soap_client/client.py) —
UTF8BasicAuth, get_soap_service, call_soap_method — тоже доступны;
рабочим API страниц отслеживания является типизированный SoapGateway.
"""

from modules.soap_client.client import UTF8BasicAuth, call_soap_method, get_soap_service
from modules.soap_client.gateway import (
    SoapGateway,
    SoapGatewayError,
    TrackReportNotFound,
)

__all__ = [
    # примитивы (низкий уровень)
    "UTF8BasicAuth",
    "get_soap_service",
    "call_soap_method",
    # шлюз и ошибки
    "SoapGateway",
    "SoapGatewayError",
    "TrackReportNotFound",
]