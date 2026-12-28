"""Small formatting and aggregation helpers shared by the app and views."""

import pandas as pd


def format_currency(value):
    """Format a numeric value for the report and metric displays."""
    if pd.isna(value):
        return "R$ 0,00"
    return f"R$ {value:,.2f}"


def _text_or(value, fallback):
    if value is None or pd.isna(value):
        return fallback
    text = str(value).strip()
    return text if text else fallback


def format_deputy_label(nome, partido=None, uf=None):
    """Return a deputy label that always identifies party and state."""
    return (
        f"{_text_or(nome, 'Nome não informado')} "
        f"({_text_or(partido, 'Sem partido')}-"
        f"{_text_or(uf, 'Sem UF')})"
    )


def with_deputy_labels(df):
    """Add a display label without changing the source DataFrame."""
    if "nome" not in df.columns:
        return df
    result = df.copy()
    parties = result.get("partido", pd.Series(None, index=result.index))
    states = result.get("uf", pd.Series(None, index=result.index))
    result["deputado_label"] = [
        format_deputy_label(nome, party, state)
        for nome, party, state in zip(result["nome"], parties, states)
    ]
    return result


def summarize_by_party(df):
    """Return party totals and average spending per distinct parliamentarian."""
    if "deputado_id" in df.columns:
        deputy_column = "deputado_id"
    elif "deputado_label" in df.columns:
        deputy_column = "deputado_label"
    else:
        deputy_column = "nome"

    summary = (
        df.groupby("partido")
        .agg(
            valor_total=("valorLiquido", "sum"),
            quantidade=("valorLiquido", "count"),
            parlamentares=(deputy_column, "nunique"),
        )
        .reset_index()
        .rename(
            columns={
                "partido": "Partido",
                "valor_total": "Valor Total",
                "quantidade": "Quantidade",
                "parlamentares": "Parlamentares",
            }
        )
    )
    nonzero_parliamentarians = summary["Parlamentares"].where(
        summary["Parlamentares"] != 0
    )
    summary["Gasto médio por parlamentar"] = (
        summary["Valor Total"] / nonzero_parliamentarians
    )
    return summary[
        [
            "Partido",
            "Parlamentares",
            "Valor Total",
            "Gasto médio por parlamentar",
            "Quantidade",
        ]
    ]


def summarize_expense_types(df):
    """Return spending totals and record counts grouped by expense type."""
    return (
        df.groupby("tipoDespesa")
        .agg(
            valor_total=("valorLiquido", "sum"),
            quantidade=("valorLiquido", "count"),
        )
        .reset_index()
        .rename(
            columns={
                "tipoDespesa": "Tipo",
                "valor_total": "Valor Total",
                "quantidade": "Quantidade",
            }
        )
        .sort_values("Valor Total", ascending=False)
        .reset_index(drop=True)
    )
