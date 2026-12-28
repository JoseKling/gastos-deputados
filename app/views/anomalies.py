"""Z-score anomaly dashboard grouped by expense type."""

import pandas as pd
import plotly.express as px
import streamlit as st

from ..data.anomalies import analyze_deputy_totals, analyze_expense_type
from ..utils import format_currency, with_deputy_labels
from .common import empty_warning


def show_anomalies(df):
    if empty_warning(df):
        return
    st.header("🔍 Detecção de Anomalias")
    required = {"valorLiquido", "nome", "dataDocumento", "tipoDespesa"}
    if not required.issubset(df.columns):
        st.warning("⚠️ Dados insuficientes para análise de anomalias.")
        return
    df = with_deputy_labels(df)

    expense_types = sorted(df["tipoDespesa"].dropna().unique().tolist())
    if not expense_types:
        st.warning("⚠️ Nenhum tipo de despesa disponível.")
        return

    mode = st.radio(
        "Analisar anomalias por",
        ["Gasto individual", "Total por deputado"],
        horizontal=True,
    )
    selected_type = st.selectbox("Tipo de Despesa", expense_types)
    threshold = st.slider("Limite de Z-Score", 1.0, 5.0, 3.0, 0.1)
    per_deputy = mode == "Total por deputado"

    if per_deputy:
        working, anomalies, mean_val, std_val = analyze_deputy_totals(
            df, selected_type, threshold
        )
        st.caption(
            "Cada deputado é representado pelo total de gastos na categoria "
            "selecionada."
        )
    else:
        working, anomalies, mean_val, std_val = analyze_expense_type(
            df, selected_type, threshold
        )

    if working.empty:
        st.warning("⚠️ Nenhum gasto válido para o tipo selecionado.")
        return

    if per_deputy:
        title = f"Distribuição do total por deputado — {selected_type}"
        value_label = "Total gasto (R$)"
        quantity_label = "Número de deputados"
    else:
        title = f"Distribuição de gastos — {selected_type}"
        value_label = "Valor líquido (R$)"
        quantity_label = "Número de gastos"

    fig = px.histogram(
        working,
        x="valorLiquido",
        nbins=50,
        title=title,
        labels={"valorLiquido": value_label},
    )
    if pd.notna(std_val) and std_val > 0:
        threshold_value = mean_val + threshold * std_val
        fig.add_vline(
            x=threshold_value,
            line_dash="dash",
            line_color="red",
            annotation_text=f"Limite z = {threshold:.1f}",
            annotation_position="top right",
        )
    else:
        st.info("Não há variação suficiente para calcular o limite de z-score.")
    fig.update_layout(yaxis_title=quantity_label)
    st.plotly_chart(fig, use_container_width=True)

    if per_deputy:
        st.subheader(
            f"Deputados acima do limite (z-score > {threshold:.1f})"
        )
        deputy_column = (
            "deputado_label"
            if "deputado_label" in working.columns
            else "nome"
        )
        table = anomalies[
            [
                deputy_column,
                "tipoDespesa",
                "quantidade",
                "valorLiquido",
                "z_score",
            ]
        ].rename(
            columns={
                "quantidade": "Nº de gastos",
                "valorLiquido": "Total na categoria",
            }
        )
        formats = {
            "Total na categoria": format_currency,
            "z_score": "{:.2f}",
        }
    else:
        st.subheader(f"Gastos acima do limite (z-score > {threshold:.1f})")
        table = anomalies[
            [
                "dataDocumento",
                "deputado_label",
                "tipoDespesa",
                "valorLiquido",
                "z_score",
            ]
        ]
        formats = {
            "valorLiquido": format_currency,
            "z_score": "{:.2f}",
        }

    col1, col2, col3 = st.columns(3)
    col1.metric(
        "Deputados acima do limite"
        if per_deputy
        else "Gastos acima do limite",
        len(anomalies),
    )
    col2.metric("Valor Total", format_currency(anomalies["valorLiquido"].sum()))
    col3.metric("Média", format_currency(anomalies["valorLiquido"].mean()))
    st.dataframe(
        table.style.format(formats),
        use_container_width=True,
        height=400,
    )
