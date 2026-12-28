"""State dashboard."""

import plotly.express as px
import streamlit as st

from ..utils import format_currency, with_deputy_labels
from .common import empty_warning


def show_state(df):
    if empty_warning(df):
        return
    df = with_deputy_labels(df)
    st.header("🗺️ Por Estado")
    required = {"uf", "nome", "valorLiquido"}
    if not required.issubset(df.columns):
        return
    by_state = df.groupby("uf").agg(
        {"valorLiquido": ["sum", "count"]}
    ).reset_index()
    by_state.columns = ["UF", "Valor Total", "Quantidade"]
    col1, col2 = st.columns(2)
    with col1:
        st.dataframe(
            by_state.style.format({"Valor Total": format_currency}),
            use_container_width=True,
        )
    with col2:
        fig = px.bar(by_state, x="UF", y="Valor Total", title="Por Estado")
        st.plotly_chart(fig, use_container_width=True)
    st.markdown("---")
    state = st.selectbox("Estado", sorted(by_state["UF"].unique()))
    state_df = df[df["uf"] == state]
    if not state_df.empty:
        deputy_count = state_df["deputado_label"].nunique()
        col1, col2, col3 = st.columns(3)
        col1.metric("Deputados", deputy_count)
        col2.metric("Valor Total", format_currency(state_df["valorLiquido"].sum()))
        col3.metric(
            "Média",
            format_currency(state_df["valorLiquido"].sum() / deputy_count)
            if deputy_count
            else "R$ 0,00",
        )
        top = (
            state_df.groupby("deputado_label")["valorLiquido"]
            .sum()
            .nlargest(10)
            .reset_index()
        )
        top.columns = ["Deputado", "Valor Total"]
        st.dataframe(
            top.style.format({"Valor Total": format_currency}),
            use_container_width=True,
        )
