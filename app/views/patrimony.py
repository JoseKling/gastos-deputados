"""Federal candidates' patrimony comparison and asset inspection."""

from __future__ import annotations

from datetime import datetime

import pandas as pd
import plotly.express as px
import streamlit as st

from ..data.patrimony import STATUS_LABELS, build_evolution, candidate_label, normalize_name
from ..data.tse import TseApi, TseApiError
from ..utils import format_currency


def _federal_years():
    current_year = datetime.now().year
    years = [
        year
        for year in range(2010, current_year + 1)
        if year % 4 == 2
    ]
    return years or [2014, 2018, 2022]


def _optional_currency(value):
    if value is None or pd.isna(value):
        return "—"
    return format_currency(value)


def _status_label(status):
    return STATUS_LABELS.get(status, status)


def show_patrimony(refresh: bool = False):
    st.header("💼 Evolução Patrimonial")
    st.markdown(
        "Compare o patrimônio declarado por deputados federais e inspecione "
        "os bens de um único candidato, eleição por eleição."
    )

    api = TseApi(refresh=refresh)
    years = _federal_years()
    default_year = 2022 if 2022 in years else years[-1]
    list_year = st.selectbox(
        "Eleição da lista de candidatos",
        options=years,
        index=years.index(default_year),
        key="patrimony_list_year",
    )

    if st.button("Carregar candidatos", key="patrimony_load_candidates"):
        try:
            with st.spinner("Baixando candidatos e bens do TSE..."):
                election = api.get_federal_election(list_year)
            st.session_state["_patrimony_list_year"] = list_year
            st.session_state["_patrimony_elections"] = {list_year: election}
        except (TseApiError, ValueError) as exc:
            st.error(f"Não foi possível carregar a lista: {exc}")

    loaded_list_year = st.session_state.get("_patrimony_list_year")
    elections_by_year = st.session_state.get("_patrimony_elections", {})
    if loaded_list_year != list_year:
        st.info("Clique em **Carregar candidatos** para abrir a lista da eleição.")
        return

    election = elections_by_year.get(list_year)
    if not election:
        st.warning("A lista da eleição selecionada não está disponível.")
        return

    candidates = election.get("candidatos", [])
    if not candidates:
        st.warning("Nenhum deputado federal foi encontrado nessa eleição.")
        return

    candidates_by_id = {candidate["id"]: candidate for candidate in candidates}
    labels = {candidate_id: candidate_label(candidate) for candidate_id, candidate in candidates_by_id.items()}

    search = st.text_input(
        "Filtrar lista por nome ou partido",
        key="patrimony_search",
        placeholder="Ex.: Maria ou ABC",
    )
    ufs = sorted({candidate.get("uf", "") for candidate in candidates if candidate.get("uf")})
    selected_uf = st.selectbox(
        "Filtrar por UF",
        options=["Todas"] + ufs,
        key="patrimony_uf",
    )

    filtered = candidates
    if selected_uf != "Todas":
        filtered = [candidate for candidate in filtered if candidate.get("uf") == selected_uf]
    search_key = normalize_name(search)
    if search_key:
        filtered = [
            candidate
            for candidate in filtered
            if search_key
            in normalize_name(
                " ".join(
                    [
                        candidate.get("nome", ""),
                        candidate.get("nome_urna", ""),
                        candidate.get("partido", ""),
                    ]
                )
            )
        ]
    filtered.sort(key=lambda candidate: labels[candidate["id"]])
    options = [candidate["id"] for candidate in filtered]

    st.subheader("Gráfico comparativo")
    chart_ids = st.multiselect(
        "Candidatos para o gráfico (seleção múltipla)",
        options=options,
        format_func=lambda candidate_id: labels.get(candidate_id, candidate_id),
        key="patrimony_chart_candidates",
    )

    st.subheader("Inspeção individual")
    detail_id = st.selectbox(
        "Candidato para inspecionar os bens",
        options=[None] + options,
        format_func=lambda candidate_id: (
            "Selecione um candidato" if candidate_id is None else labels.get(candidate_id, candidate_id)
        ),
        key="patrimony_detail_candidate",
    )

    default_years = [year for year in years if year <= list_year][-2:]
    selected_years = st.multiselect(
        "Eleições para comparar",
        options=years,
        default=default_years,
        format_func=lambda year: str(year),
        key="patrimony_years",
    )

    if st.button("Carregar/Atualizar evolução", key="patrimony_load_evolution"):
        if not selected_years:
            st.warning("Selecione pelo menos uma eleição para comparar.")
        else:
            updated = dict(elections_by_year)
            for year in selected_years:
                if year in updated and not refresh:
                    continue
                try:
                    with st.spinner(f"Carregando patrimônio de {year}..."):
                        updated[year] = api.get_federal_election(year)
                except (TseApiError, ValueError) as exc:
                    updated.pop(year, None)
                    st.error(f"{year}: {exc}")
            st.session_state["_patrimony_elections"] = updated
            elections_by_year = updated

    if not selected_years:
        st.info("Selecione as eleições para incluir no gráfico e na inspeção.")
        return

    missing_years = [year for year in selected_years if year not in elections_by_year]
    if missing_years:
        st.warning(
            "Clique em **Carregar/Atualizar evolução** para carregar: "
            + ", ".join(str(year) for year in missing_years)
            + "."
        )
        return

    elections = [elections_by_year[year] for year in selected_years]

    if chart_ids:
        sources = [
            candidates_by_id[candidate_id]
            for candidate_id in chart_ids
            if candidate_id in candidates_by_id
        ]
        chart_rows = []
        for source in sources:
            chart_rows.extend(build_evolution(source, elections))
        if chart_rows:
            chart_df = pd.DataFrame(chart_rows)
            plot_df = chart_df.dropna(subset=["patrimonio"])
        else:
            plot_df = pd.DataFrame()
        if not plot_df.empty:
            fig = px.line(
                plot_df,
                x="ano",
                y="patrimonio",
                color="candidato",
                markers=True,
                labels={
                    "ano": "Eleição",
                    "patrimonio": "Patrimônio declarado (R$)",
                    "candidato": "Candidato",
                },
            )
            fig.update_layout(hovermode="x unified", height=500)
            st.plotly_chart(fig, use_container_width=True)
        else:
            st.warning("Nenhuma correspondência com valor patrimonial foi encontrada.")
    else:
        st.info("Selecione um ou mais candidatos para gerar o gráfico comparativo.")

    st.markdown("---")
    if detail_id is None:
        st.info("Selecione **um único candidato** para ver a lista de bens ano a ano.")
        return

    source = candidates_by_id.get(detail_id)
    if source is None:
        st.warning("O candidato selecionado não está mais na lista.")
        return

    detail_rows = build_evolution(source, elections)
    st.subheader(f"Bens de {candidate_label(source)}")
    st.caption(f"Nome completo declarado: {source.get('nome', 'não informado')}")

    summary = pd.DataFrame(detail_rows)
    summary = summary[
        [
            "ano",
            "nome_declarado",
            "partido",
            "uf",
            "patrimonio",
            "quantidade_bens",
            "status",
        ]
    ].rename(
        columns={
            "ano": "Eleição",
            "nome_declarado": "Nome declarado",
            "partido": "Partido",
            "uf": "UF",
            "patrimonio": "Patrimônio",
            "quantidade_bens": "Bens",
            "status": "Correspondência",
        }
    )
    summary["Correspondência"] = summary["Correspondência"].map(_status_label)
    st.dataframe(
        summary.style.format({"Patrimônio": _optional_currency}),
        use_container_width=True,
        hide_index=True,
    )

    for index, row in enumerate(detail_rows):
        if row["status"] in {"nao_localizado", "ambiguo"}:
            title = f"{row['ano']} — {_status_label(row['status'])}"
        else:
            title = (
                f"{row['ano']} — {row['quantidade_bens']} bem(ns) — "
                f"{_optional_currency(row['patrimonio'])}"
            )
        with st.expander(title, expanded=index == 0 and row["status"] in {"ok", "uf_alterada"}):
            if row["status"] in {"nao_localizado", "ambiguo"}:
                st.warning(_status_label(row["status"]))
            elif row["status"] == "uf_alterada":
                st.warning("A UF difere entre as eleições; revise a correspondência antes de interpretar a série.")
            elif not row["bens"]:
                st.info("Nenhum bem declarado nesta eleição.")
            else:
                assets = pd.DataFrame(row["bens"]).rename(
                    columns={
                        "tipo": "Tipo",
                        "descricao": "Bem",
                        "valor": "Valor",
                        "data_atualizacao": "Data da atualização",
                        "hora_atualizacao": "Hora da atualização",
                    }
                )
                assets = assets[
                    ["Tipo", "Bem", "Valor", "Data da atualização", "Hora da atualização"]
                ]
                st.dataframe(
                    assets.style.format({"Valor": _optional_currency}),
                    use_container_width=True,
                    hide_index=True,
                )

    st.markdown("---")
    st.caption(
        "Fonte: [TSE — Repositório de dados eleitorais](https://www.tse.jus.br/eleicoes/estatisticas/repositorio-de-dados-eleitorais-1/repositorio-de-dados-eleitorais). "
        "Os valores são os bens declarados em cada eleição, não uma série anual contínua. "
        "A correspondência entre eleições usa nome normalizado, UF e partido quando necessário; revise os alertas de correspondência."
    )
