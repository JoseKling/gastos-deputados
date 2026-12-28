"""Deputy dashboard."""

import plotly.express as px
import streamlit as st

from ..utils import format_currency, with_deputy_labels
from .common import empty_warning


def show_deputy(df):
    if empty_warning(df):
        return
    df = with_deputy_labels(df)
    st.header("👥 Por Deputado")
    if "deputado_label" in df.columns and "valorLiquido" in df.columns:
        by_dep = df.groupby("deputado_label").agg(
            {"valorLiquido": ["sum", "count"]}
        ).reset_index()
        by_dep.columns = ["Deputado", "Valor Total", "Quantidade"]
        st.dataframe(
            by_dep.style.format({"Valor Total": format_currency}),
            use_container_width=True,
            height=400,
        )
        st.markdown("---")
        top = by_dep.sort_values("Valor Total", ascending=False).head(20)
        fig = px.bar(top, x="Valor Total", y="Deputado", orientation="h", title="Top 20")
        fig.update_layout(yaxis={"categoryorder": "total ascending"})
        st.plotly_chart(fig, use_container_width=True)
        st.markdown("---")
        st.subheader("Buscar Deputado")
        search = st.text_input("Nome, partido ou UF do deputado")
        if search:
            filtered = df[
                df["deputado_label"].str.contains(search, case=False, na=False)
            ]
            if not filtered.empty:
                st.write(
                    f"Registros: {len(filtered)}, Total: "
                    f"{format_currency(filtered['valorLiquido'].sum())}"
                )
                if "tipoDespesa" in filtered.columns:
                    by_type = (
                        filtered.groupby("tipoDespesa")["valorLiquido"]
                        .sum()
                        .reset_index()
                    )
                    fig = px.bar(
                        by_type,
                        x="tipoDespesa",
                        y="valorLiquido",
                        title=f"Gastos - {search}",
                    )
                    fig.update_layout(xaxis_tickangle=-45)
                    st.plotly_chart(fig, use_container_width=True)
