"""Cliente HTTP compartido."""

from __future__ import annotations

import logging
import re
import time
from typing import Any

import requests

from src.config import settings

logger = logging.getLogger(__name__)

DEFAULT_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "es-VE,es;q=0.9",
}


class HttpClient:
    def __init__(self, delay_seconds: float | None = None) -> None:
        self.delay_seconds = delay_seconds if delay_seconds is not None else settings.request_delay_seconds
        self.session = requests.Session()
        self.session.headers.update(DEFAULT_HEADERS)

    def get_json(self, url: str, **kwargs: Any) -> dict[str, Any]:
        time.sleep(self.delay_seconds)
        response = self.session.get(url, timeout=60, **kwargs)
        response.raise_for_status()
        return response.json()

    def post_json(self, url: str, payload: dict[str, Any], headers: dict[str, str] | None = None) -> dict[str, Any]:
        time.sleep(self.delay_seconds)
        merged_headers = {**DEFAULT_HEADERS, **(headers or {})}
        response = self.session.post(url, json=payload, headers=merged_headers, timeout=60)
        response.raise_for_status()
        return response.json()


def discover_bazaarvoice_passkey(client: HttpClient, product_url: str | None = None) -> str:
    """Obtiene el passkey de Bazaarvoice desde una página de producto."""
    if settings.bazaarvoice_passkey:
        return settings.bazaarvoice_passkey

    url = product_url or f"{settings.farmatodo_base_url}/producto/111875891-vitamina-c-letisan-tiras-500-mg-x-10-tabletas-masticables"
    time.sleep(client.delay_seconds)
    response = client.session.get(url, timeout=60)
    response.raise_for_status()
    match = re.search(r"passkey=([A-Za-z0-9]+)", response.text)
    if not match:
        raise RuntimeError("No se pudo encontrar el passkey de Bazaarvoice en la página del producto")
    return match.group(1)
