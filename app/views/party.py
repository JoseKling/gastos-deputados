"""Party dashboard."""

import plotly.express as px
import streamlit as st

from ..utils import (
    format_currency,
    summarize_by_party,
    summarize_expense_types,
    with_deputy_labels,
)
from .common import empty_warning


def show_party(df):
    if empty_warning(df):
        return
    df = with_deputy_labels(df)
    st.header("🏛️ Por Partido")
    required = {"partido", "nome", "valorLiquido"}
    if not required.issubset(df.columns):
        return
    by_party = summarize_by_party(df)
    col1, col2 = st.columns(2)
    with col1:
        st.dataframe(
            by_party.style.format(
                {
                    "Valor Total": format_currency,
                    "Gasto médio por parlamentar": format_currency,
                }
            ),
            use_container_width=True,
        )
    with col2:
        fig = px.pie(
            by_party,
            names="Partido",
            values="Valor Total",
            title="Por Partido",
            hole=0.4,
        )
        st.plotly_chart(fig, use_container_width=True)
    st.markdown("---")
    party = st.selectbox("Partido", sorted(by_party["Partido"].unique()))
    party_df = df[df["partido"] == party]
    if not party_df.empty:
        party_summary = by_party.loc[by_party["Partido"] == party].iloc[0]
        deputy_count = party_summary["Parlamentares"]
        col1, col2, col3 = st.columns(3)
        col1.metric("Deputados", deputy_count)
        col2.metric("Valor Total", format_currency(party_summary["Valor Total"]))
        col3.metric(
            "Gasto médio por parlamentar",
            format_currency(party_summary["Gasto médio por parlamentar"]),
        )

        st.markdown("---")
        st.subheader("Distribuição por tipo de gasto")
        st.caption(f"Partido selecionado: {party}")
        if "tipoDespesa" in party_df.columns:
            by_type = summarize_expense_types(party_df)
            if not by_type.empty:
                st.dataframe(
                    by_type.style.format({"Valor Total": format_currency}),
                    use_container_width=True,
                )
                fig = px.bar(
                    by_type,
                    x="Tipo",
                    y="Valor Total",
                    title="Gastos por tipo",
                )
                fig.update_layout(xaxis_tickangle=-45)
                st.plotly_chart(fig, use_container_width=True)
            else:
                st.info("Não há tipos de gasto para exibir.")
        else:
            st.info("Não há informação de tipo de gasto para este partido.")

        st.markdown("---")
        st.subheader("Top 10 Deputados")
        top = (
            party_df.groupby("deputado_label")["valorLiquido"]
            .sum()
            .nlargest(10)
            .reset_index()
        )
        top.columns = ["Deputado", "Valor Total"]
        st.dataframe(
            top.style.format({"Valor Total": format_currency}),
            use_container_width=True,
        )
