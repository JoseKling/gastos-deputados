"""Pure helpers for matching candidates and building patrimony history."""

from __future__ import annotations

import math
import re
import unicodedata


STATUS_LABELS = {
    "ok": "Correspondido",
    "uf_alterada": "UF diferente; revise",
    "nao_localizado": "Não localizado",
    "ambiguo": "Correspondência ambígua",
}


def _text(value):
    if value is None:
        return ""
    return str(value).strip()


def normalize_name(value):
    """Normalize a name for comparisons without using personal identifiers."""
    text = unicodedata.normalize("NFKD", _text(value))
    text = "".join(char for char in text if not unicodedata.combining(char))
    return re.sub(r"[^A-Z0-9]+", " ", text.upper()).strip()


def candidate_label(candidate):
    """Return a compact label suitable for Streamlit selectors."""
    name = candidate.get("nome_urna") or candidate.get("nome") or "Nome não informado"
    party = candidate.get("partido") or "Sem partido"
    uf = candidate.get("uf") or "Sem UF"
    return f"{name} ({party}-{uf})"


def _name_key(candidate):
    return candidate.get("nome_normalizado") or normalize_name(
        candidate.get("nome") or candidate.get("nome_urna")
    )


def match_candidate(source, candidates, election_year=None):
    """Find the most likely candidacy for the same person in another election.

    TSE sequential candidate IDs are specific to a candidacy. We therefore use
    the normalized full name, UF and, when needed, party to disambiguate rows.
    The returned status tells the UI when a manual review is advisable.
    """
    if not candidates:
        return None, "nao_localizado"

    # The source election is known exactly, so prefer its stable row ID.
    if election_year is not None and source.get("ano") == election_year:
        same_id = [
            candidate
            for candidate in candidates
            if _text(candidate.get("id")) == _text(source.get("id"))
        ]
        if len(same_id) == 1:
            return same_id[0], "ok"

    source_key = _name_key(source)
    if not source_key:
        return None, "nao_localizado"

    same_name = [candidate for candidate in candidates if _name_key(candidate) == source_key]
    if not same_name:
        return None, "nao_localizado"

    source_uf = _text(source.get("uf")).upper()
    same_uf = [
        candidate
        for candidate in same_name
        if _text(candidate.get("uf")).upper() == source_uf
    ]
    source_party = _text(source.get("partido")).upper()

    if len(same_uf) == 1:
        return same_uf[0], "ok"

    if len(same_uf) > 1 and source_party:
        same_uf_party = [
            candidate
            for candidate in same_uf
            if _text(candidate.get("partido")).upper() == source_party
        ]
        if len(same_uf_party) == 1:
            return same_uf_party[0], "ok"
        return None, "ambiguo"

    if not same_uf:
        if len(same_name) == 1:
            return same_name[0], "uf_alterada"
        if source_party:
            same_name_party = [
                candidate
                for candidate in same_name
                if _text(candidate.get("partido")).upper() == source_party
            ]
            if len(same_name_party) == 1:
                return same_name_party[0], "uf_alterada"

    return None, "ambiguo"


def _number(value):
    if value is None:
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def build_evolution(source, elections):
    """Build one row per election for a selected candidate.

    Each row contains the matched candidacy, its total declared assets and the
    asset rows needed by the single-candidate detail view. Unmatched elections
    retain a row with a null total instead of being treated as zero assets.
    """
    rows = []
    for election in sorted(elections, key=lambda item: item.get("ano", 0)):
        year = election.get("ano")
        match, status = match_candidate(
            source,
            election.get("candidatos", []),
            election_year=year,
        )

        assets = []
        if match is not None:
            match_id = _text(match.get("id"))
            assets = [
                asset
                for asset in election.get("bens", [])
                if _text(asset.get("candidato_id")) == match_id
            ]

        values = [_number(asset.get("valor")) for asset in assets]
        valid_values = [value for value in values if value is not None]
        if match is None:
            total = None
        elif valid_values:
            total = sum(valid_values)
        elif not assets:
            total = 0.0
        else:
            total = None

        rows.append(
            {
                "selecao_id": source.get("id"),
                "candidato": candidate_label(source),
                "candidato_id": match.get("id") if match else None,
                "ano": year,
                "nome_declarado": match.get("nome", "") if match else "",
                "partido": match.get("partido", "") if match else "",
                "uf": (match.get("uf", "") if match else source.get("uf", "")),
                "situacao": match.get("situacao", "") if match else "",
                "patrimonio": total,
                "quantidade_bens": len(assets) if match else None,
                "status": status,
                "bens": assets,
            }
        )
    return rows
