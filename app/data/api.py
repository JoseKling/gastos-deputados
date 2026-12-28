"""HTTP access to the Câmara dos Deputados open-data API."""

from __future__ import annotations

from datetime import datetime
from urllib.parse import urlencode, urljoin

import requests

from ..config import (
    API_BASE,
    CURRENT_MONTH_CACHE_TTL_SECONDS,
    DEFAULT_CACHE_DIR,
    DEPUTADOS_CACHE_TTL_SECONDS,
    PAGE_SIZE,
    REQUEST_TIMEOUT,
)
from .cache import DiskCache


class ApiError(RuntimeError):
    """Raised when the API cannot provide a valid response."""


class CamaraApi:
    """Fetch API pages through a persistent, per-URL disk cache."""

    def __init__(
        self,
        cache_dir=None,
        refresh: bool = False,
        session=None,
        timeout: int = REQUEST_TIMEOUT,
        api_base: str = API_BASE,
    ):
        self.cache = DiskCache(cache_dir or DEFAULT_CACHE_DIR)
        self.refresh = refresh
        self.session = session or requests.Session()
        self.timeout = timeout
        self.api_base = api_base.rstrip("/")

    def _url(self, path: str, params: dict) -> str:
        return f"{self.api_base}{path}?{urlencode(params)}"

    def _get_json(self, url: str, ttl_seconds: float | None) -> dict:
        if not self.refresh:
            cached = self.cache.get(url, ttl_seconds=ttl_seconds)
            if cached is not None:
                return cached

        try:
            response = self.session.get(url, timeout=self.timeout)
            response.raise_for_status()
            payload = response.json()
        except (requests.RequestException, ValueError) as exc:
            raise ApiError(f"Falha ao acessar {url}: {exc}") from exc

        if not isinstance(payload, dict):
            raise ApiError(f"Resposta inválida da API: {url}")
        self.cache.set(url, payload)
        return payload

    def _get_paginated(
        self,
        path: str,
        params: dict,
        ttl_seconds: float | None,
    ) -> list:
        url = self._url(path, params)
        visited = set()
        records = []

        while url is not None:
            if url in visited:
                raise ApiError(f"Link de paginação repetido: {url}")
            visited.add(url)

            payload = self._get_json(url, ttl_seconds)
            data = payload.get("dados", [])
            if not isinstance(data, list):
                raise ApiError(f"Resposta sem uma lista de dados: {url}")
            records.extend(data)

            next_url = None
            for link in payload.get("links") or []:
                if (
                    isinstance(link, dict)
                    and link.get("rel") == "next"
                    and link.get("href")
                ):
                    next_url = urljoin(url, link["href"])
                    break
            url = next_url

        return records

    def get_deputados(self) -> list:
        """Return deputies, using the short-lived shared cache entry."""
        return self._get_paginated(
            "/deputados",
            {"itens": PAGE_SIZE, "formato": "json"},
            DEPUTADOS_CACHE_TTL_SECONDS,
        )

    def get_despesas(self, deputado_id: int, year: int, month: int) -> list:
        """Return one deputy/month, fetching only pages not already cached."""
        if not 1 <= month <= 12:
            raise ValueError("Mês inválido.")

        now = datetime.now()
        is_historical = (year, month) < (now.year, now.month)
        ttl_seconds = (
            None if is_historical else CURRENT_MONTH_CACHE_TTL_SECONDS
        )
        return self._get_paginated(
            f"/deputados/{deputado_id}/despesas",
            {"ano": year, "mes": month, "itens": PAGE_SIZE, "formato": "json"},
            ttl_seconds,
        )
