"""HTTP access to official TSE files for federal candidates' assets."""

from __future__ import annotations

import io
import re
import zipfile

import pandas as pd
import requests

from ..config import (
    DEFAULT_CACHE_DIR,
    REQUEST_TIMEOUT,
    TSE_BASE_URL,
    TSE_CACHE_TTL_SECONDS,
)
from .cache import DiskCache
from .patrimony import normalize_name


class TseApiError(RuntimeError):
    """Raised when a TSE file cannot be downloaded or interpreted."""


def _text(value):
    if value is None or pd.isna(value):
        return ""
    return str(value).strip()


def _decimal(value):
    """Parse the decimal-comma values used by TSE CSV files."""
    text = _text(value).replace("R$", "").replace(" ", "")
    if not text or text.upper() in {"#NULO", "NULO", "NAN", "NONE"}:
        return None

    if "," in text:
        text = text.replace(".", "").replace(",", ".")
    elif re.fullmatch(r"-?\d{1,3}(\.\d{3})+", text):
        # Also accept files that use dots as thousands separators.
        text = text.replace(".", "")

    try:
        return float(text)
    except ValueError:
        return None


def _integer(value):
    try:
        return int(float(_text(value)))
    except (TypeError, ValueError):
        return 0


class TseApi:
    """Download and cache the federal slice of TSE candidacy/asset ZIPs."""

    def __init__(
        self,
        cache_dir=None,
        refresh: bool = False,
        session=None,
        timeout: int = REQUEST_TIMEOUT,
        base_url: str = TSE_BASE_URL,
    ):
        self.cache = DiskCache(cache_dir or DEFAULT_CACHE_DIR)
        self.refresh = refresh
        self.session = session or requests.Session()
        self.timeout = timeout
        self.base_url = base_url.rstrip("/")

    def _file_url(self, folder: str, prefix: str, year: int) -> str:
        return f"{self.base_url}/{folder}/{prefix}_{year}.zip"

    def _read_zip_csv(self, url: str, year: int, prefix: str):
        try:
            response = self.session.get(url, timeout=self.timeout)
            response.raise_for_status()
            with zipfile.ZipFile(io.BytesIO(response.content)) as archive:
                expected = f"{prefix}_{year}_BRASIL.csv".lower()
                members = [
                    name
                    for name in archive.namelist()
                    if name.lower().endswith(expected)
                ]
                if len(members) != 1:
                    raise TseApiError(
                        f"Arquivo {expected} não encontrado no pacote do TSE: {url}"
                    )
                with archive.open(members[0]) as handle:
                    return pd.read_csv(
                        handle,
                        sep=";",
                        encoding="latin1",
                        dtype=str,
                        keep_default_na=False,
                        low_memory=False,
                    )
        except TseApiError:
            raise
        except (requests.RequestException, zipfile.BadZipFile, OSError, ValueError, TypeError) as exc:
            raise TseApiError(f"Não foi possível ler o arquivo do TSE {url}: {exc}") from exc

    def _candidate_records(self, frame, year: int):
        required = {"SQ_CANDIDATO", "NM_CANDIDATO", "DS_CARGO"}
        missing = required.difference(frame.columns)
        if missing:
            raise TseApiError(
                f"Colunas ausentes no arquivo de candidaturas: {', '.join(sorted(missing))}"
            )

        cargo = frame["DS_CARGO"].map(_text).str.upper()
        frame = frame[cargo.eq("DEPUTADO FEDERAL")].copy()
        if frame.empty:
            return []

        # A candidacy ID is unique within an election. Keep the last row if a
        # source file happens to repeat it (for example, across turns).
        frame = frame.drop_duplicates(subset=["SQ_CANDIDATO"], keep="last")
        records = []
        for row in frame.to_dict("records"):
            candidate_id = _text(row.get("SQ_CANDIDATO"))
            if not candidate_id:
                continue
            name = _text(row.get("NM_CANDIDATO"))
            urna_name = _text(row.get("NM_URNA_CANDIDATO"))
            if not name:
                name = urna_name
            records.append(
                {
                    "id": candidate_id,
                    "ano": int(year),
                    "nome": name,
                    "nome_urna": urna_name,
                    "nome_normalizado": normalize_name(name or urna_name),
                    "partido": _text(row.get("SG_PARTIDO")),
                    "uf": _text(row.get("SG_UF")).upper(),
                    "cargo": "DEPUTADO FEDERAL",
                    "situacao": _text(
                        row.get("DS_SIT_TOT_TURNO")
                        or row.get("DS_SITUACAO_CANDIDATURA")
                    ),
                }
            )
        records.sort(
            key=lambda item: (
                item["nome_urna"] or item["nome"],
                item["uf"],
                item["partido"],
            )
        )
        return records

    def _asset_records(self, frame, candidate_ids):
        required = {"SQ_CANDIDATO", "VR_BEM_CANDIDATO"}
        missing = required.difference(frame.columns)
        if missing:
            raise TseApiError(
                f"Colunas ausentes no arquivo de bens: {', '.join(sorted(missing))}"
            )

        candidate_ids = set(candidate_ids)
        records = []
        for row in frame.to_dict("records"):
            candidate_id = _text(row.get("SQ_CANDIDATO"))
            if candidate_id not in candidate_ids:
                continue
            records.append(
                {
                    "candidato_id": candidate_id,
                    "ordem": _integer(row.get("NR_ORDEM_BEM_CANDIDATO")),
                    "tipo": _text(row.get("DS_TIPO_BEM_CANDIDATO")),
                    "descricao": _text(row.get("DS_BEM_CANDIDATO")),
                    "valor": _decimal(row.get("VR_BEM_CANDIDATO")),
                    "data_atualizacao": _text(
                        row.get("DT_ULT_ATUAL_BEM_CANDIDATO")
                    ),
                    "hora_atualizacao": _text(
                        row.get("HH_ULT_ATUAL_BEM_CANDIDATO")
                    ),
                }
            )
        records.sort(key=lambda item: (item["candidato_id"], item["ordem"]))
        return records

    def get_federal_election(self, year: int):
        """Return federal candidates and only their declared asset rows."""
        if not isinstance(year, int) or year < 1:
            raise ValueError("Ano da eleição inválido.")

        candidate_url = self._file_url("consulta_cand", "consulta_cand", year)
        asset_url = self._file_url("bem_candidato", "bem_candidato", year)
        cache_key = f"{candidate_url}|{asset_url}"
        if not self.refresh:
            cached = self.cache.get(cache_key, ttl_seconds=TSE_CACHE_TTL_SECONDS)
            if (
                isinstance(cached, dict)
                and "candidatos" in cached
                and "bens" in cached
            ):
                return cached

        candidate_frame = self._read_zip_csv(candidate_url, year, "consulta_cand")
        candidates = self._candidate_records(candidate_frame, year)
        candidate_ids = {candidate["id"] for candidate in candidates}

        if candidate_ids:
            asset_frame = self._read_zip_csv(asset_url, year, "bem_candidato")
            assets = self._asset_records(asset_frame, candidate_ids)
        else:
            assets = []

        payload = {"ano": int(year), "candidatos": candidates, "bens": assets}
        self.cache.set(cache_key, payload)
        return payload
