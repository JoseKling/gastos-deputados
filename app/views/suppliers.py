"""Supplier dashboard."""

import plotly.express as px
import streamlit as st

from ..utils import format_currency
from .common import empty_warning


def show_suppliers(df):
    if empty_warning(df):
        return
    st.header("🏢 Fornecedores")
    if "nomeFornecedor" in df.columns and "valorLiquido" in df.columns:
        suppliers = df.groupby("nomeFornecedor").agg(
            {"valorLiquido": ["sum", "count"]}
        ).reset_index()
        suppliers.columns = ["Fornecedor", "Valor Total", "Número"]
        suppliers = suppliers.sort_values("Valor Total", ascending=False).head(20)
        fig = px.bar(
            suppliers,
            x="Valor Total",
            y="Fornecedor",
            orientation="h",
            title="Top 20 Fornecedores",
        )
        fig.update_layout(yaxis={"categoryorder": "total ascending"})
        st.plotly_chart(fig, use_container_width=True)
        st.dataframe(
            suppliers.style.format({"Valor Total": format_currency}),
            use_container_width=True,
        )
