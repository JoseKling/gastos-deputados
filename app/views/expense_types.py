"""Expenses grouped by type."""

import plotly.express as px
import streamlit as st

from ..utils import format_currency
from .common import empty_warning


def show_expense_type(df):
    if empty_warning(df):
        return
    st.header("📈 Por Tipo de Gasto")
    if "tipoDespesa" in df.columns and "valorLiquido" in df.columns:
        by_type = df.groupby("tipoDespesa").agg(
            {"valorLiquido": ["sum", "count"]}
        ).reset_index()
        by_type.columns = ["Tipo", "Valor Total", "Quantidade"]
        st.dataframe(
            by_type.style.format({"Valor Total": format_currency}),
            use_container_width=True,
        )
        fig = px.bar(by_type, x="Tipo", y="Valor Total", title="Gastos por Tipo")
        fig.update_layout(xaxis_tickangle=-45)
        st.plotly_chart(fig, use_container_width=True)
