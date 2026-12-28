"""Overview dashboard."""

import plotly.express as px
import streamlit as st

from ..utils import format_currency, with_deputy_labels
from .common import empty_warning


def show_overview(df):
    if empty_warning(df, "⚠️ Nenhum dado. Carregue primeiro."):
        return
    df = with_deputy_labels(df)
    st.header("📊 Visão Geral")
    has_values = "valorLiquido" in df.columns
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Registros", f"{len(df):,}")
    col2.metric(
        "Valor Total",
        format_currency(df["valorLiquido"].sum()) if has_values else "R$ 0,00",
    )
    col3.metric(
        "Valor Médio",
        format_currency(df["valorLiquido"].mean()) if has_values else "R$ 0,00",
    )
    col4.metric(
        "Valor Máximo",
        format_currency(df["valorLiquido"].max()) if has_values else "R$ 0,00",
    )
    st.markdown("---")
    col1, col2 = st.columns(2)
    with col1:
        st.subheader("Por Tipo")
        if has_values and "tipoDespesa" in df.columns:
            by_type = (
                df.groupby("tipoDespesa")["valorLiquido"]
                .sum()
                .nlargest(10)
                .reset_index()
            )
            fig = px.bar(by_type, x="tipoDespesa", y="valorLiquido", title="Top 10 Tipos")
            fig.update_layout(xaxis_tickangle=-45)
            st.plotly_chart(fig, use_container_width=True)
    with col2:
        st.subheader("Distribuição")
        if has_values:
            fig = px.histogram(df, x="valorLiquido", nbins=50, title="Distribuição")
            st.plotly_chart(fig, use_container_width=True)
    st.markdown("---")
    st.subheader("Top 20 Deputados")
    if has_values and "deputado_label" in df.columns:
        top = (
            df.groupby("deputado_label")["valorLiquido"]
            .sum()
            .nlargest(20)
            .reset_index()
        )
        top.columns = ["Deputado", "Valor Total"]
        fig = px.bar(top, x="Valor Total", y="Deputado", orientation="h", title="Top 20")
        fig.update_layout(yaxis={"categoryorder": "total ascending"})
        st.plotly_chart(fig, use_container_width=True)
