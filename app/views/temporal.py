"""Monthly temporal dashboard."""

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from ..utils import format_currency
from .common import empty_warning


def show_temporal(df):
    if empty_warning(df):
        return
    st.header("📅 Análise Temporal")
    if "data" in df.columns and "valorLiquido" in df.columns:
        temporal = df.groupby(pd.Grouper(key="data", freq="ME")).agg(
            {"valorLiquido": ["sum", "count"]}
        ).reset_index()
        temporal.columns = ["Mês", "Valor Total", "Número"]
        fig = go.Figure()
        fig.add_trace(
            go.Scatter(
                x=temporal["Mês"],
                y=temporal["Valor Total"],
                name="Valor Total",
                line=dict(color="blue"),
            )
        )
        fig.add_trace(
            go.Scatter(
                x=temporal["Mês"],
                y=temporal["Número"],
                name="Número",
                line=dict(color="green"),
                yaxis="y2",
            )
        )
        fig.update_layout(
            title="Evolução",
            xaxis_title="Data",
            yaxis_title="Valor (R$)",
            yaxis2=dict(title="Número", overlaying="y", side="right"),
            height=500,
        )
        st.plotly_chart(fig, use_container_width=True)
        temporal["Mês"] = temporal["Mês"].dt.strftime("%m/%Y")
        st.dataframe(
            temporal.style.format({"Valor Total": format_currency}),
            use_container_width=True,
        )
