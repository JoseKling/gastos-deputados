"""Configuration for the Câmara dos Deputados API and local cache."""

import os
from pathlib import Path

API_BASE = "https://dadosabertos.camara.leg.br/api/v2"
TSE_BASE_URL = "https://cdn.tse.jus.br/estatistica/sead/odsele"
PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CACHE_DIR = Path(
    os.environ.get(
        "GASTOS_CACHE_DIR",
        str(PROJECT_ROOT / ".cache" / "gastos-deputados"),
    )
)

PAGE_SIZE = 100
REQUEST_TIMEOUT = 60
DEPUTADOS_CACHE_TTL_SECONDS = 6 * 60 * 60
CURRENT_MONTH_CACHE_TTL_SECONDS = 15 * 60
TSE_CACHE_TTL_SECONDS = 24 * 60 * 60
