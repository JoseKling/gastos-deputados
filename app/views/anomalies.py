"""Z-score anomaly dashboard."""

import plotly.express as px
import streamlit as st

from ..utils import format_currency, with_deputy_labels
from .common import empty_warning


def show_anomalies(df):
    if empty_warning(df):
        return
    st.header("🔍 Detecção de Anomalias")
    required = {"valorLiquido", "nome", "dataDocumento", "tipoDespesa"}
    if not required.issubset(df.columns):
        return
    df = with_deputy_labels(df)
    col1, col2 = st.columns(2)
    with col1:
        threshold = st.slider("Z-Score", 1.0, 5.0, 3.0, 0.1)
    with col2:
        min_val = st.number_input("Valor Mínimo (R$)", 0, 100000, 0, 1000)
    mean_val = df["valorLiquido"].mean()
    std_val = df["valorLiquido"].std()
    if std_val > 0:
        working = df.copy()
        working["z_score"] = (working["valorLiquido"] - mean_val) / std_val
        anomalies = working[working["z_score"].abs() > threshold].copy()
        anomalies = anomalies[anomalies["valorLiquido"] >= min_val].sort_values(
            "z_score", ascending=False
        )
        col1, col2, col3 = st.columns(3)
        col1.metric("Anomalias", len(anomalies))
        col2.metric("Valor Total", format_currency(anomalies["valorLiquido"].sum()))
        col3.metric("Média", format_currency(anomalies["valorLiquido"].mean()))
        fig = px.scatter(
            anomalies,
            x="deputado_label",
            y="valorLiquido",
            color="z_score",
            size="valorLiquido",
            title="Anomalias",
            labels={
                "deputado_label": "Deputado (partido-UF)",
                "valorLiquido": "Valor (R$)",
            },
        )
        fig.update_layout(xaxis_tickangle=-45)
        st.plotly_chart(fig, use_container_width=True)
        st.dataframe(
            anomalies[["dataDocumento", "deputado_label", "tipoDespesa", "valorLiquido", "z_score"]].style.format(
                {"valorLiquido": format_currency, "z_score": "{:.2f}"}
            ),
            use_container_width=True,
            height=400,
        )
