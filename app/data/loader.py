"""Turn selected deputy/month API responses into the app's DataFrame."""

from __future__ import annotations

import pandas as pd


def iter_months(start_year, start_month, end_year, end_month):
    """Yield every (year, month) in an inclusive period."""
    if not 1 <= start_month <= 12 or not 1 <= end_month <= 12:
        raise ValueError("Mês inválido.")
    if (start_year, start_month) > (end_year, end_month):
        raise ValueError("O período inicial deve ser anterior ao período final.")

    year, month = start_year, start_month
    while (year, month) <= (end_year, end_month):
        yield year, month
        if month == 12:
            year += 1
            month = 1
        else:
            month += 1


def load_despesas(api, deputado, start_year, start_month, end_year, end_month):
    """Load only the requested months and add deputy metadata to each row."""
    records = []
    for year, month in iter_months(start_year, start_month, end_year, end_month):
        for record in api.get_despesas(deputado["id"], year, month):
            item = dict(record)
            item.update(
                {
                    "ano": year,
                    "mes": month,
                    "deputado_id": deputado["id"],
                    "nome": deputado["nome"],
                    "partido": deputado.get("siglaPartido", ""),
                    "uf": deputado.get("siglaUf", ""),
                }
            )
            records.append(item)
    return records


def _normalize_liquid_value(df):
    """Apply the official CEAP liquid-value formula when it is needed."""
    original = pd.to_numeric(df["valorLiquido"], errors="coerce")
    if "valorDocumento" not in df.columns or "valorGlosa" not in df.columns:
        return original

    document = pd.to_numeric(df["valorDocumento"], errors="coerce")
    glosa = pd.to_numeric(df["valorGlosa"], errors="coerce")
    calculated = document - glosa

    # The official CEAP documentation defines liquid value as document minus
    # glosa. Recalculate missing values and clear sign inversions where a
    # positive document has a negative liquid value. Do not take absolute
    # values: negative documents can be genuine compensation records.
    recalculate = calculated.notna() & (
        original.isna() | ((original < 0) & (document > 0))
    )
    return original.mask(recalculate, calculated)


def build_dataframe(records):
    """Create and normalize the DataFrame used by all views."""
    df = pd.DataFrame(records)
    if df.empty:
        return df

    if "valorLiquido" in df.columns:
        df["valorLiquido"] = _normalize_liquid_value(df)
    if "dataDocumento" in df.columns:
        df["dataDocumento"] = pd.to_datetime(df["dataDocumento"], errors="coerce")
    if "ano" in df.columns and "mes" in df.columns:
        df["data"] = pd.to_datetime(
            df["ano"].astype(str)
            + "-"
            + df["mes"].astype(str).str.zfill(2)
            + "-01",
            errors="coerce",
        )
    return df
