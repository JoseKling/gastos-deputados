"""Streamlit entry point for the Gastos Deputados dashboard."""

from __future__ import annotations

import sys
from datetime import datetime
from pathlib import Path

import pandas as pd
import streamlit as st

# Streamlit executes this file as a script, so make the repository package
# importable both with `streamlit run app/main.py` and `python -m app.main`.
if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.data import (  # noqa: E402
    ApiError,
    CamaraApi,
    build_dataframe,
    load_despesas,
)
from app.utils import format_deputy_label  # noqa: E402
from app.views import (  # noqa: E402
    show_anomalies,
    show_deputy,
    show_expense_type,
    show_overview,
    show_patrimony,
    show_party,
    show_reports,
    show_state,
    show_suppliers,
    show_temporal,
)

st.set_page_config(
    page_title="Gastos Deputados - CEAP",
    page_icon="💰",
    layout="wide",
)


def main():
    st.title("💰 Monitoramento de Gastos - CEAP")
    st.markdown("Análise de gastos dos deputados federais brasileiros.")

    st.sidebar.title("⚙️ Configurações")
    st.sidebar.subheader("📅 Período")
    now = datetime.now()
    col1, col2 = st.sidebar.columns(2)
    start_year = col1.number_input("Ano Inicial", 2015, now.year, now.year)
    start_month = col2.number_input("Mês Inicial", 1, 12, 1)
    col1, col2 = st.sidebar.columns(2)
    end_year = col1.number_input("Ano Final", 2015, now.year, now.year)
    end_month = col2.number_input("Mês Final", 1, 12, now.month)

    page = st.sidebar.radio(
        "Navegação",
        [
            "📊 Visão Geral",
            "📈 Por Tipo",
            "👥 Por Deputado",
            "🏛️ Por Partido",
            "🗺️ Por Estado",
            "🔍 Anomalias",
            "📅 Temporal",
            "💼 Patrimônio",
            "🏢 Fornecedores",
            "📄 Relatórios",
        ],
    )

    st.sidebar.markdown("---")
    st.sidebar.subheader("📥 Carregar Dados")
    refresh = st.sidebar.checkbox(
        "Forçar download (ignorar cache)",
        value=False,
        help="Baixa novamente as páginas da API em vez de usar o cache local.",
    )
    api = CamaraApi(refresh=refresh)
    try:
        deputados = api.get_deputados()
    except ApiError as exc:
        # Keep the UI usable when the API is offline.
        deputados = []
        st.sidebar.error(f"Erro ao buscar deputados: {exc}")

    period_valid = (start_year, start_month) <= (end_year, end_month)
    if not period_valid:
        st.sidebar.error("O período inicial deve ser anterior ao período final.")

    if deputados:
        labels = {
            deputy["id"]: format_deputy_label(
                deputy.get("nome"),
                deputy.get("siglaPartido"),
                deputy.get("siglaUf"),
            )
            for deputy in deputados
        }
        selected_ids = st.sidebar.multiselect(
            "Deputados",
            options=list(labels),
            format_func=lambda deputy_id: labels[deputy_id],
            default=[deputados[0]["id"]],
            key="deputados_selecionados",
        )
        selected_set = set(selected_ids)
        selected_deps = [
            deputy for deputy in deputados if deputy["id"] in selected_set
        ]

        if st.sidebar.button("📥 Carregar", use_container_width=True):
            if not selected_deps:
                st.sidebar.warning("Selecione pelo menos um deputado.")
            elif not period_valid:
                st.sidebar.error("Revise o período antes de carregar.")
            else:
                with st.spinner("Carregando..."):
                    all_data = []
                    errors = []
                    progress_bar = st.progress(0)
                    total_deps = len(selected_deps)
                    for index, deputy in enumerate(selected_deps):
                        deputy_label = format_deputy_label(
                            deputy.get("nome"),
                            deputy.get("siglaPartido"),
                            deputy.get("siglaUf"),
                        )
                        try:
                            records = load_despesas(
                                api,
                                deputy,
                                start_year,
                                start_month,
                                end_year,
                                end_month,
                            )
                            all_data.extend(records)
                        except (ApiError, ValueError) as exc:
                            errors.append(f"{deputy_label}: {exc}")
                        progress_bar.progress((index + 1) / total_deps)

                    if all_data:
                        df = build_dataframe(all_data)
                        st.session_state.df = df
                        st.session_state.periodo = (
                            f"{start_month}/{start_year} a "
                            f"{end_month}/{end_year}"
                        )
                        st.sidebar.success(f"✅ {len(df)} registros!")
                    else:
                        st.session_state.df = pd.DataFrame()
                        st.sidebar.warning("⚠️ Nenhum dado")
                    for error in errors:
                        st.sidebar.error(error)

        st.sidebar.caption("Cache local ativado; apenas os meses selecionados são baixados.")
    else:
        st.sidebar.info("Não foi possível carregar a lista de deputados.")

    df = st.session_state.get("df", pd.DataFrame())
    periodo = st.session_state.get("periodo", "")
    pages = {
        "📊 Visão Geral": show_overview,
        "📈 Por Tipo": show_expense_type,
        "👥 Por Deputado": show_deputy,
        "🏛️ Por Partido": show_party,
        "🗺️ Por Estado": show_state,
        "🔍 Anomalias": show_anomalies,
        "📅 Temporal": show_temporal,
        "💼 Patrimônio": show_patrimony,
        "🏢 Fornecedores": show_suppliers,
        "📄 Relatórios": show_reports,
    }
    if page == "💼 Patrimônio":
        pages[page](refresh=refresh)
    else:
        pages[page](df)

    st.markdown("---")
    st.markdown(
        f"**Período:** {periodo if periodo else 'Selecione'} | "
        "[Dados Abertos](https://dadosabertos.camara.leg.br/)"
    )


if __name__ == "__main__":
    main()
