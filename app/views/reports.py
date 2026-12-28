"""Downloadable text reports."""

import streamlit as st

from ..utils import format_currency, with_deputy_labels
from .common import empty_warning


def show_reports(df):
    st.header("📄 Relatórios")
    if empty_warning(df):
        return
    if "valorLiquido" not in df.columns:
        st.warning("⚠️ Dados sem valores para gerar relatórios.")
        return
    df = with_deputy_labels(df)
    col1, col2 = st.columns(2)
    with col1:
        if st.button("Relatório de Resumo", use_container_width=True):
            txt = (
                f"RESUMO\nTotal: {len(df)}\n"
                f"Valor: {format_currency(df['valorLiquido'].sum())}"
            )
            st.text_area("Relatório", txt, height=200)
            st.download_button("Baixar", txt, "relatorio.txt", "text/plain")
        if st.button("Relatório por Tipo", use_container_width=True):
            txt = "TIPOS DE GASTO\n"
            if "tipoDespesa" in df.columns:
                for tipo, valor in df.groupby("tipoDespesa")["valorLiquido"].sum().items():
                    txt += f"{tipo}: {format_currency(valor)}\n"
            st.text_area("Relatório", txt, height=200)
            st.download_button("Baixar", txt, "relatorio_tipos.txt", "text/plain")
    with col2:
        if st.button("Relatório por Deputado", use_container_width=True):
            txt = "DEPUTADOS\n"
            if "deputado_label" in df.columns:
                for deputado, valor in df.groupby("deputado_label")["valorLiquido"].sum().items():
                    txt += f"{deputado}: {format_currency(valor)}\n"
            st.text_area("Relatório", txt, height=200)
            st.download_button("Baixar", txt, "relatorio_deputados.txt", "text/plain")
