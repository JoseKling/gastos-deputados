"""Z-score analysis for CEAP expense types."""

import pandas as pd


def _select_expense_type(df, expense_type):
    selected = df.loc[df["tipoDespesa"] == expense_type].copy()
    selected["valorLiquido"] = pd.to_numeric(
        selected["valorLiquido"], errors="coerce"
    )
    return selected.dropna(subset=["valorLiquido"])


def _analyze_rows(selected, threshold):
    """Add z-scores and return the upper tail of a prepared DataFrame."""
    mean = selected["valorLiquido"].mean()
    std = selected["valorLiquido"].std()
    if pd.notna(std) and std > 0:
        selected["z_score"] = (selected["valorLiquido"] - mean) / std
    else:
        selected["z_score"] = float("nan")

    anomalies = selected.loc[selected["z_score"] > threshold].sort_values(
        "z_score", ascending=False
    )
    return selected, anomalies, mean, std


def analyze_expense_type(df, expense_type, threshold):
    """Return individual spends, upper-tail anomalies, and statistics.

    Z-scores use the sample standard deviation, matching pandas' ``std()``.
    Rows without a numeric liquid value cannot be part of the distribution.
    """
    selected = _select_expense_type(df, expense_type)
    return _analyze_rows(selected, threshold)


def analyze_deputy_totals(df, expense_type, threshold):
    """Return one total per deputy, upper-tail anomalies, and statistics.

    The z-scores are calculated across deputies' total spends in the selected
    expense type, rather than across the individual spend records.
    """
    selected = _select_expense_type(df, expense_type)
    if selected.empty:
        return _analyze_rows(selected, threshold)

    if (
        "deputado_id" in selected.columns
        and selected["deputado_id"].notna().all()
    ):
        group_column = "deputado_id"
    elif "deputado_label" in selected.columns:
        group_column = "deputado_label"
    elif "nome" in selected.columns:
        group_column = "nome"
    else:
        raise ValueError(
            "É necessário identificar o deputado para agregar os gastos."
        )

    aggregations = {
        "valorLiquido": ("valorLiquido", "sum"),
        "quantidade": ("valorLiquido", "size"),
    }
    for column in ("deputado_label", "nome", "partido", "uf"):
        if column in selected.columns and column != group_column:
            aggregations[column] = (column, "first")

    totals = selected.groupby(
        group_column, as_index=False, dropna=False
    ).agg(**aggregations)
    totals["tipoDespesa"] = expense_type
    return _analyze_rows(totals, threshold)
