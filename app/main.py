import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import requests
from datetime import datetime
import numpy as np

st.set_page_config(page_title="Gastos Deputados - CEAP", page_icon="💰", layout="wide")

# Custom CSS for mobile
st.markdown("""
<style>
    .main { padding: 0.5rem !important; }
    .stButton>button { width: 100%; padding: 0.5rem; }
    @media (max-width: 768px) {
        .main { padding: 0.25rem !important; }
        h1 { font-size: 1.5rem !important; }
        h2 { font-size: 1.25rem !important; }
    }
</style>
""", unsafe_allow_html=True)

API_BASE = "https://dadosabertos.camara.leg.br/api/v2"

@st.cache_data(ttl=3600)
def get_deputados():
    """Busca lista de todos os deputados"""
    url = f"{API_BASE}/deputados?itens=500&formato=json"
    try:
        response = requests.get(url, timeout=60)
        if response.status_code == 200:
            data = response.json()
            return data.get('dados', [])
    except Exception as e:
        st.error(f"Erro ao buscar deputados: {e}")
    return []

@st.cache_data(ttl=3600)
def get_despesas_by_deputado(deputado_id, year, month):
    """Busca despesas de um deputado para um mês específico"""
    url = f"{API_BASE}/deputados/{deputado_id}/despesas?ano={year}&mes={month}&itens=500&formato=json"
    try:
        response = requests.get(url, timeout=60)
        if response.status_code == 200:
            data = response.json()
            return data.get('dados', [])
    except Exception as e:
        st.error(f"Erro ao buscar despesas para {deputado_id}: {e}")
    return []

@st.cache_data(ttl=3600)
def get_despesas_multiplos(deputado_id, start_year, start_month, end_year, end_month):
    """Busca despesas para múltiplos meses"""
    all_despesas = []
    for year in range(start_year, end_year + 1):
        start_m = start_month if year == start_year else 1
        end_m = end_month if year == end_year else 12
        for month in range(start_m, end_m + 1):
            despesas = get_despesas_by_deputado(deputado_id, year, month)
            for d in despesas:
                d['ano'] = year
                d['mes'] = month
            all_despesas.extend(despesas)
    return all_despesas

def format_currency(value):
    """Formata valor como moeda brasileira"""
    if pd.isna(value):
        return "R$ 0,00"
    return f"R$ {value:,.2f}"

def main():
    st.title("💰 Monitoramento de Gastos - CEAP")
    st.markdown("""
    **Cota para o Exercício da Atividade Parlamentar**
    Análise de gastos dos deputados federais brasileiros com dados abertos da Câmara dos Deputados.
    """)

    # Sidebar
    st.sidebar.title("⚙️ Configurações")

    # Period selection
    st.sidebar.subheader("📅 Período de Análise")
    col1, col2 = st.sidebar.columns(2)
    start_year = col1.number_input("Ano Inicial", 2015, datetime.now().year, datetime.now().year)
    start_month = col2.number_input("Mês Inicial", 1, 12, 1)

    col1, col2 = st.sidebar.columns(2)
    end_year = col1.number_input("Ano Final", 2015, datetime.now().year, datetime.now().year)
    end_month = col2.number_input("Mês Final", 1, 12, datetime.now().month)

    # Navigation
    page = st.sidebar.radio(
        "Navegação",
        ["📊 Visão Geral", "📈 Por Tipo de Gasto", "👥 Por Deputado", 
         "🏛️ Por Partido", "🗺️ Por Estado", "🔍 Detecção de Anomalias",
         "📅 Análise Temporal", "🏢 Fornecedores", "📄 Relatórios"]
    )

    # Data loading
    st.sidebar.markdown("---\")
    st.sidebar.subheader("📥 Carregar Dados")

    deputados = get_deputados()

    if deputados:
        st.sidebar.markdown("### Selecione Deputados")
        selected_deps = st.sidebar.multiselect(
            "Deputados",
            [f"{d['nome']} ({d['siglaPartido']}-{d['siglaUf']})" for d in deputados],
            default=[f"{deputados[0]['nome']} ({deputados[0]['siglaPartido']}-{deputados[0]['siglaUf']})"]
        )

        if st.sidebar.button("📥 Carregar Dados", use_container_width=True):
            with st.spinner("Carregando dados da API..."):
                all_data = []
                progress_bar = st.progress(0)
                total_deps = len(selected_deps)

                for i, selection in enumerate(selected_deps):
                    nome = selection.split('(')[0].strip()
                    dep = next((d for d in deputados if d['nome'] == nome), None)
                    if dep:
                        despesas = get_despesas_multiplos(dep['id'], start_year, start_month, end_year, end_month)
                        for d in despesas:
                            d.update({
                                'nome': dep['nome'],
                                'partido': dep['siglaPartido'],
                                'uf': dep['siglaUf'],
                                'idDeputado': dep['id']
                            })
                            all_data.append(d)
                    progress_bar.progress((i + 1) / total_deps)

                if all_data:
                    df = pd.DataFrame(all_data)
                    # Process data
                    if 'valorLiquido' in df.columns:
                        df['valorLiquido'] = pd.to_numeric(df['valorLiquido'].astype(str).str.replace('-', ''), errors='coerce')
                    if 'dataDocumento' in df.columns:
                        df['dataDocumento'] = pd.to_datetime(df['dataDocumento'], errors='coerce')
                    if 'ano' in df.columns and 'mes' in df.columns:
                        df['data'] = pd.to_datetime(df['ano'].astype(str) + '-' + df['mes'].astype(str) + '-01')
                    st.session_state.df = df
                    st.session_state.periodo = f"{start_month}/{start_year} a {end_month}/{end_year}"
                    st.sidebar.success(f"✅ {len(df)} registros carregados!")
                else:
                    st.sidebar.warning("⚠️ Nenhum dado encontrado para os deputados selecionados")

    df = st.session_state.get('df', pd.DataFrame())
    periodo = st.session_state.get('periodo', '')

    # Display selected page
    if page == "📊 Visão Geral":
        show_overview(df, periodo)
    elif page == "📈 Por Tipo de Gasto":
        show_expense_type(df, periodo)
    elif page == "👥 Por Deputado":
        show_deputy(df, periodo)
    elif page == "🏛️ Por Partido":
        show_party(df, periodo)
    elif page == "🗺️ Por Estado":
        show_state(df, periodo)
    elif page == "🔍 Detecção de Anomalias":
        show_anomalies(df, periodo)
    elif page == "📅 Análise Temporal":
        show_temporal(df, periodo)
    elif page == "🏢 Fornecedores":
        show_suppliers(df, periodo)
    elif page == "📄 Relatórios":
        show_reports(df, periodo)

    # Footer
    st.markdown("---")
    st.markdown("""
    **Fontes:** [Dados Abertos Câmara](https://dadosabertos.camara.leg.br/)
    | **Dicas:** Use o menu lateral (☰) | Gire o celular para ver melhor
    | **Período:** {} 
    """.format(periodo if periodo else "Selecione um período"))

def show_overview(df, periodo):
    if df.empty:
        st.warning("⚠️ Nenhum dado disponível. Carregue os dados primeiro.")
        return

    st.header("📊 Visão Geral")

    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.metric("Total de Registros", f"{len(df):,}")
    with col2:
        st.metric("Valor Total", format_currency(df['valorLiquido'].sum()))
    with col3:
        st.metric("Valor Médio", format_currency(df['valorLiquido'].mean()))
    with col4:
        st.metric("Valor Máximo", format_currency(df['valorLiquido'].max()))

    st.markdown("---")

    col1, col2 = st.columns(2)
    with col1:
        st.subheader("Gastos por Tipo")
        if 'tipoDespesa' in df.columns:
            by_type = df.groupby('tipoDespesa')['valorLiquido'].sum().nlargest(10).reset_index()
            fig = px.bar(by_type, x='tipoDespesa', y='valorLiquido',
                        title="Top 10 Tipos de Despesa",
                        labels={'tipoDespesa': 'Tipo', 'valorLiquido': 'Valor (R$)'},
                        color='valorLiquido', color_continuous_scale='Viridis')
            fig.update_layout(xaxis_tickangle=-45, height=400)
            st.plotly_chart(fig, use_container_width=True)

    with col2:
        st.subheader("Distribuição de Valores")
        if 'valorLiquido' in df.columns:
            fig = px.histogram(df, x='valorLiquido', nbins=50,
                              title="Distribuição de Valores de Gastos",
                              labels={'valorLiquido': 'Valor (R$)'})
            fig.update_layout(height=400)
            st.plotly_chart(fig, use_container_width=True)

    st.markdown("---")
    st.subheader("Top 20 Deputados por Gasto Total")
    if 'nome' in df.columns:
        top_deps = df.groupby('nome')['valorLiquido'].sum().nlargest(20).reset_index()
        fig = px.bar(top_deps, x='valorLiquido', y='nome', orientation='h',
                    title="Top 20 Deputados",
                    labels={'nome': 'Deputado', 'valorLiquido': 'Valor Total (R$)'},
                    color='valorLiquido', color_continuous_scale='Reds')
        fig.update_layout(height=500, yaxis={'categoryorder': 'total ascending'})
        st.plotly_chart(fig, use_container_width=True)

def show_expense_type(df, periodo):
    if df.empty:
        st.warning("⚠️ Nenhum dado disponível.")
        return

    st.header("📈 Análise por Tipo de Gasto")

    if 'tipoDespesa' in df.columns:
        by_type = df.groupby('tipoDespesa').agg({
            'valorLiquido': ['sum', 'count', 'mean']
        }).reset_index()
        by_type.columns = ['Tipo de Gasto', 'Valor Total', 'Quantidade', 'Valor Médio']

        st.subheader("Resumo por Tipo")
        st.dataframe(by_type.style.format({
            'Valor Total': format_currency,
            'Valor Médio': format_currency
        }), use_container_width=True, height=400)

        st.markdown("---")
        st.subheader("Gráfico de Gastos por Tipo")

        fig = px.bar(by_type, x='Tipo de Gasto', y='Valor Total',
                    title="Gastos por Tipo de Despesa",
                    labels={'Tipo de Gasto': 'Tipo', 'Valor Total': 'Valor (R$)'},
                    color='Valor Total', color_continuous_scale='Blues')
        fig.update_layout(xaxis_tickangle=-45, height=500)
        st.plotly_chart(fig, use_container_width=True)

        st.markdown("---")
        st.subheader("🔍 Filtrar por Tipo de Gasto")
        selected_type = st.selectbox(
            "Selecione o tipo de gasto",
            ["Todos"] + sorted(by_type['Tipo de Gasto'].unique().tolist())
        )

        if selected_type != "Todos":
            filtered_df = df[df['tipoDespesa'] == selected_type]
            st.write(f"**Registros:** {len(filtered_df):,}")
            st.write(f"**Valor Total:** {format_currency(filtered_df['valorLiquido'].sum())}")

            if 'nome' in filtered_df.columns:
                top_for_type = filtered_df.groupby('nome')['valorLiquido'].sum().nlargest(10).reset_index()
                top_for_type.columns = ['Deputado', 'Valor Total']
                st.subheader(f"Top 10 Deputados - {selected_type}")
                st.dataframe(top_for_type.style.format({'Valor Total': format_currency}), use_container_width=True)

def show_deputy(df, periodo):
    if df.empty:
        st.warning("⚠️ Nenhum dado disponível.")
        return

    st.header("👥 Análise por Deputado")

    if 'nome' in df.columns:
        by_dep = df.groupby('nome').agg({
            'valorLiquido': ['sum', 'count', 'mean']
        }).reset_index()
        by_dep.columns = ['Deputado', 'Valor Total', 'Quantidade', 'Valor Médio']

        st.subheader("Resumo por Deputado")
        sort_by = st.selectbox(
            "Ordenar por",
            ["Valor Total (Maior)", "Valor Total (Menor)", "Quantidade (Maior)", "Quantidade (Menor)"]
        )

        if sort_by == "Valor Total (Maior)":
            by_dep_sorted = by_dep.sort_values('Valor Total', ascending=False)
        elif sort_by == "Valor Total (Menor)":
            by_dep_sorted = by_dep.sort_values('Valor Total', ascending=True)
        elif sort_by == "Quantidade (Maior)":
            by_dep_sorted = by_dep.sort_values('Quantidade', ascending=False)
        else:
            by_dep_sorted = by_dep.sort_values('Quantidade', ascending=True)

        st.dataframe(by_dep_sorted.style.format({
            'Valor Total': format_currency,
            'Valor Médio': format_currency
        }), use_container_width=True, height=400)

        st.markdown("---")
        st.subheader("Top 20 Deputados")
        top_20 = by_dep.sort_values('Valor Total', ascending=False).head(20)
        fig = px.bar(top_20, x='Valor Total', y='Deputado', orientation='h',
                    title="Top 20 Deputados por Gasto Total",
                    labels={'Deputado': 'Deputado', 'Valor Total': 'Valor (R$)'},
                    color='Valor Total', color_continuous_scale='Oranges')
        fig.update_layout(height=500, yaxis={'categoryorder': 'total ascending'})
        st.plotly_chart(fig, use_container_width=True)

        st.markdown("---")
        st.subheader("🔍 Buscar Deputado")
        deputy_name = st.text_input("Digite o nome do deputado", "")

        if deputy_name:
            filtered_df = df[df['nome'].str.contains(deputy_name, case=False, na=False)]
            if not filtered_df.empty:
                st.write(f"**Encontrados {len(filtered_df)} registros para '{deputy_name}'**")
                st.write(f"**Valor Total:** {format_currency(filtered_df['valorLiquido'].sum())}")

                if 'tipoDespesa' in filtered_df.columns:
                    deputy_by_type = filtered_df.groupby('tipoDespesa')['valorLiquido'].sum().reset_index()
                    deputy_by_type.columns = ['Tipo de Gasto', 'Valor Total']
                    fig = px.bar(deputy_by_type, x='Tipo de Gasto', y='Valor Total',
                                title=f"Gastos por Tipo - {deputy_name}",
                                labels={'Tipo de Gasto': 'Tipo', 'Valor Total': 'Valor (R$)'})
                    fig.update_layout(xaxis_tickangle=-45, height=400)
                    st.plotly_chart(fig, use_container_width=True)
            else:
                st.warning(f"Nenhum deputado encontrado com o nome '{deputy_name}'")

def show_party(df, periodo):
    if df.empty:
        st.warning("⚠️ Nenhum dado disponível.")
        return

    st.header("🏛️ Análise por Partido")

    if 'partido' in df.columns:
        by_party = df.groupby('partido').agg({
            'valorLiquido': ['sum', 'count', 'mean']
        }).reset_index()
        by_party.columns = ['Partido', 'Valor Total', 'Quantidade', 'Valor Médio']

        col1, col2 = st.columns(2)
        with col1:
            st.subheader("Resumo por Partido")
            st.dataframe(by_party.style.format({
                'Valor Total': format_currency,
                'Valor Médio': format_currency
            }), use_container_width=True, height=400)

        with col2:
            st.subheader("Gráfico de Gastos por Partido")
            fig = px.pie(by_party, names='Partido', values='Valor Total',
                        title="Distribuição por Partido",
                        hole=0.4)
            fig.update_traces(textposition='inside', textinfo='percent+label')
            fig.update_layout(height=400)
            st.plotly_chart(fig, use_container_width=True)

        st.markdown("---")
        st.subheader("🔍 Analisar Partido Específico")
        selected_party = st.selectbox(
            "Selecione o partido",
            sorted(by_party['Partido'].unique().tolist())
        )

        party_df = df[df['partido'] == selected_party]
        if not party_df.empty:
            col1, col2, col3 = st.columns(3)
            with col1:
                st.metric("Total de Deputados", party_df['nome'].nunique())
            with col2:
                st.metric("Valor Total", format_currency(party_df['valorLiquido'].sum()))
            with col3:
                st.metric("Média por Deputado",
                         format_currency(party_df['valorLiquido'].sum() / party_df['nome'].nunique()))

            st.subheader(f"Top 10 Deputados - {selected_party}")
            party_by_deputy = party_df.groupby('nome')['valorLiquido'].sum().nlargest(10).reset_index()
            party_by_deputy.columns = ['Deputado', 'Valor Total']
            st.dataframe(party_by_deputy.style.format({'Valor Total': format_currency}), use_container_width=True)

def show_state(df, periodo):
    if df.empty:
        st.warning("⚠️ Nenhum dado disponível.")
        return

    st.header("🗺️ Análise por Estado")

    if 'uf' in df.columns:
        by_state = df.groupby('uf').agg({
            'valorLiquido': ['sum', 'count', 'mean']
        }).reset_index()
        by_state.columns = ['UF', 'Valor Total', 'Quantidade', 'Valor Médio']

        col1, col2 = st.columns(2)
        with col1:
            st.subheader("Resumo por Estado")
            st.dataframe(by_state.style.format({
                'Valor Total': format_currency,
                'Valor Médio': format_currency
            }), use_container_width=True, height=400)

        with col2:
            st.subheader("Gastos por Estado")
            fig = px.bar(by_state, x='UF', y='Valor Total',
                        title="Gastos por UF",
                        labels={'UF': 'Estado', 'Valor Total': 'Valor (R$)'},
                        color='Valor Total', color_continuous_scale='Blues')
            fig.update_layout(height=400)
            st.plotly_chart(fig, use_container_width=True)

        st.markdown("---")
        st.subheader("🔍 Analisar Estado Específico")
        selected_state = st.selectbox(
            "Selecione o estado",
            sorted(by_state['UF'].unique().tolist())
        )

        state_df = df[df['uf'] == selected_state]
        if not state_df.empty:
            col1, col2, col3 = st.columns(3)
            with col1:
                st.metric("Total de Deputados", state_df['nome'].nunique())
            with col2:
                st.metric("Valor Total", format_currency(state_df['valorLiquido'].sum()))
            with col3:
                st.metric("Média por Deputado",
                         format_currency(state_df['valorLiquido'].sum() / state_df['nome'].nunique()))

            st.subheader(f"Top 10 Deputados - {selected_state}")
            state_by_deputy = state_df.groupby('nome')['valorLiquido'].sum().nlargest(10).reset_index()
            state_by_deputy.columns = ['Deputado', 'Valor Total']
            st.dataframe(state_by_deputy.style.format({'Valor Total': format_currency}), use_container_width=True)

def show_anomalies(df, periodo):
    if df.empty:
        st.warning("⚠️ Nenhum dado disponível.")
        return

    st.header("🔍 Detecção de Anomalias")

    st.markdown("""
    Esta página identifica gastos que se desviam significativamente da média,
    podendo indicar comportamentos anômalos ou merecedores de investigação.
    **Metodologia:** Anomalias são detectadas usando o método de Z-Score.
    """)

    if 'valorLiquido' in df.columns:
        col1, col2 = st.columns(2)
        with col1:
            threshold = st.slider(
                "Limite de Z-Score",
                min_value=1.0,
                max_value=5.0,
                value=3.0,
                step=0.1,
                help="Valores com Z-Score acima deste limite são considerados anômalos"
            )
        with col2:
            min_value_filter = st.number_input(
                "Valor Mínimo (R$)",
                min_value=0,
                value=0,
                step=1000,
                help="Filtrar anomalias com valor mínimo"
            )

        mean_val = df['valorLiquido'].mean()
        std_val = df['valorLiquido'].std()

        if std_val > 0:
            df['z_score'] = (df['valorLiquido'] - mean_val) / std_val
            anomalies = df[abs(df['z_score']) > threshold].copy()
            anomalies = anomalies[anomalies['valorLiquido'] >= min_value_filter]
            anomalies = anomalies.sort_values('z_score', ascending=False)

            col1, col2, col3 = st.columns(3)
            with col1:
                st.metric("Total de Anomalias", len(anomalies))
            with col2:
                st.metric("Valor Total Anômalo", format_currency(anomalies['valorLiquido'].sum()))
            with col3:
                st.metric("Média das Anomalias", format_currency(anomalies['valorLiquido'].mean()))

            st.markdown("---")
            st.subheader("Visualização de Anomalias")
            fig = px.scatter(
                anomalies,
                x='nome',
                y='valorLiquido',
                color='z_score',
                size='valorLiquido',
                title="Gastos Anômalos",
                labels={'nome': 'Deputado', 'valorLiquido': 'Valor (R$)', 'z_score': 'Z-Score'},
                color_continuous_scale='RdYlGn_r'
            )
            fig.update_layout(xaxis_tickangle=-45, height=500, showlegend=True)
            st.plotly_chart(fig, use_container_width=True)

            st.markdown("---")
            st.subheader("Lista de Anomalias")
            display_cols = ['dataDocumento', 'nome', 'partido', 'uf', 'tipoDespesa', 'valorLiquido', 'z_score']
            available_cols = [col for col in display_cols if col in anomalies.columns]
            anomaly_display = anomalies[available_cols].copy()
            anomaly_display = anomaly_display.sort_values('z_score', ascending=False)
            st.dataframe(anomaly_display.style.format({
                'valorLiquido': format_currency,
                'z_score': '{:.2f}'
            }), use_container_width=True, height=400)

            st.markdown("---")
            st.subheader("📥 Exportar Anomalias")
            csv = anomalies.to_csv(index=False)
            st.download_button(
                label="Baixar CSV das Anomalias",
                data=csv,
                file_name=f"anomalias_ceap_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv",
                mime="text/csv"
            )
        else:
            st.warning("⚠️ Não foi possível calcular o Z-Score (desvio padrão = 0)")

def show_temporal(df, periodo):
    if df.empty:
        st.warning("⚠️ Nenhum dado disponível.")
        return

    st.header("📅 Análise Temporal")

    if 'data' in df.columns:
        st.subheader("Evolução dos Gastos ao Longo do Tempo")

        temporal_df = df.groupby(pd.Grouper(key='data', freq='M')).agg({
            'valorLiquido': ['sum', 'mean', 'count']
        }).reset_index()
        temporal_df.columns = ['Mês', 'Valor Total', 'Valor Médio', 'Número de Documentos']

        fig = go.Figure()
        fig.add_trace(go.Scatter(
            x=temporal_df['Mês'],
            y=temporal_df['Valor Total'],
            name='Valor Total',
            line=dict(color='blue')
        ))
        fig.add_trace(go.Scatter(
            x=temporal_df['Mês'],
            y=temporal_df['Número de Documentos'],
            name='Número de Documentos',
            line=dict(color='green'),
            yaxis='y2'
        ))
        fig.update_layout(
            title="Evolução de Gastos e Documentos",
            xaxis_title="Data",
            yaxis_title="Valor Total (R$)",
            yaxis2=dict(
                title="Número de Documentos",
                overlaying='y',
                side='right'
            ),
            height=500,
            hovermode='x unified'
        )
        st.plotly_chart(fig, use_container_width=True)

        st.markdown("---")
        st.subheader("Resumo Mensal")
        temporal_df['Mês'] = temporal_df['Mês'].dt.strftime('%m/%Y')
        st.dataframe(temporal_df.style.format({
            'Valor Total': format_currency,
            'Valor Médio': format_currency
        }), use_container_width=True, height=400)

        st.markdown("---")
        st.subheader("Análise por Ano")
        if 'ano' in df.columns:
            by_year = df.groupby('ano').agg({
                'valorLiquido': ['sum', 'count', 'mean']
            }).reset_index()
            by_year.columns = ['Ano', 'Valor Total', 'Quantidade', 'Valor Médio']
            fig = px.bar(by_year, x='Ano', y='Valor Total',
                        title="Gastos por Ano",
                        labels={'Ano': 'Ano', 'Valor Total': 'Valor (R$)'},
                        color='Valor Total', color_continuous_scale='Viridis')
            st.plotly_chart(fig, use_container_width=True)

def show_suppliers(df, periodo):
    if df.empty:
        st.warning("⚠️ Nenhum dado disponível.")
        return

    st.header("🏢 Análise de Fornecedores")

    if 'nomeFornecedor' in df.columns:
        st.subheader("Top Fornecedores")
        supplier_df = df.groupby('nomeFornecedor').agg({
            'valorLiquido': ['sum', 'count']
        }).reset_index()
        supplier_df.columns = ['Fornecedor', 'Valor Total', 'Número de Documentos']
        supplier_df = supplier_df.sort_values('Valor Total', ascending=False).head(20)

        fig = px.bar(
            supplier_df,
            x='Valor Total',
            y='Fornecedor',
            orientation='h',
            title="Top 20 Fornecedores por Valor Total",
            labels={'Fornecedor': 'Fornecedor', 'Valor Total': 'Valor (R$)'},
            color='Valor Total',
            color_continuous_scale='Oranges'
        )
        fig.update_layout(height=500, yaxis={'categoryorder': 'total ascending'})
        st.plotly_chart(fig, use_container_width=True)

        st.markdown("---")
        st.subheader("Resumo por Fornecedor")
        st.dataframe(supplier_df.style.format({
            'Valor Total': format_currency
        }), use_container_width=True, height=400)

        st.markdown("---")
        st.subheader("🔍 Buscar Fornecedor")
        supplier_name = st.text_input("Digite o nome do fornecedor", "")

        if supplier_name:
            supplier_data = df[df['nomeFornecedor'].str.contains(supplier_name, case=False, na=False)]
            if not supplier_data.empty:
                st.write(f"**Encontrados {len(supplier_data)} registros para '{supplier_name}'**")
                st.write(f"**Valor Total:** {format_currency(supplier_data['valorLiquido'].sum())}")

                if 'nome' in supplier_data.columns:
                    deputies_using = supplier_data.groupby('nome')['valorLiquido'].sum().nlargest(10).reset_index()
                    deputies_using.columns = ['Deputado', 'Valor Total']
                    st.subheader(f"Top 10 Deputados que usaram este fornecedor")
                    st.dataframe(deputies_using.style.format({'Valor Total': format_currency}), use_container_width=True)
            else:
                st.warning(f"Nenhum fornecedor encontrado com o nome '{supplier_name}'")

def show_reports(df, periodo):
    st.header("📄 Relatórios")

    st.markdown("""
    Gerar relatórios personalizados com base nos dados analisados.
    """)

    if df.empty:
        st.warning("⚠️ Nenhum dado disponível para gerar relatórios.")
        return

    st.subheader("📊 Relatórios Rápidos")

    col1, col2 = st.columns(2)
    with col1:
        if st.button("📥 Relatório de Resumo", use_container_width=True):
            generate_summary_report(df)
        if st.button("📥 Relatório por Deputado", use_container_width=True):
            generate_deputy_report(df)
    with col2:
        if st.button("📥 Relatório de Anomalias", use_container_width=True):
            generate_anomaly_report(df)
        if st.button("📥 Relatório por Tipo", use_container_width=True):
            generate_type_report(df)

    st.markdown("---")
    st.subheader("🎨 Relatório Personalizado")
    report_type = st.selectbox(
        "Tipo de Relatório",
        ["Por Deputado", "Por Partido", "Por Estado", "Por Tipo de Gasto"]
    )
    if st.button("📥 Gerar Relatório Personalizado", use_container_width=True):
        generate_custom_report(df, report_type)

def generate_summary_report(df):
    summary = {
        'total_records': len(df),
        'total_value': df['valorLiquido'].sum(),
        'avg_value': df['valorLiquido'].mean(),
        'min_value': df['valorLiquido'].min(),
        'max_value': df['valorLiquido'].max()
    }

    report_text = f"""RELATÓRIO DE RESUMO - CEAP
=========================

Data: {datetime.now().strftime('%d/%m/%Y %H:%M:%S')}

ESTATÍSTICAS GERAIS
-------------------
Total de Registros: {summary['total_records']:,}
Valor Total: {format_currency(summary['total_value'])}
Valor Médio: {format_currency(summary['avg_value'])}
Valor Mínimo: {format_currency(summary['min_value'])}
Valor Máximo: {format_currency(summary['max_value'])}

TOP 10 DEPUTADOS POR GASTO
---------------------------
"""

    if 'nome' in df.columns:
        top_10 = df.groupby('nome')['valorLiquido'].sum().nlargest(10).reset_index()
        for idx, row in top_10.iterrows():
            report_text += f"{idx+1}. {row['nome']}: {format_currency(row['valorLiquido'])}\n"

    report_text += f"\nTOP 10 TIPOS DE GASTO\n---------------------\n"
    if 'tipoDespesa' in df.columns:
        top_10_types = df.groupby('tipoDespesa')['valorLiquido'].sum().nlargest(10).reset_index()
        for idx, row in top_10_types.iterrows():
            report_text += f"{idx+1}. {row['tipoDespesa']}: {format_currency(row['valorLiquido'])}\n"

    st.text_area("Relatório", report_text, height=400)
    st.download_button(
        label="Baixar Relatório",
        data=report_text,
        file_name=f"relatorio_resumo_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt",
        mime="text/plain"
    )

def generate_deputy_report(df):
    if 'nome' in df.columns:
        report_text = f"""RELATÓRIO POR DEPUTADO - CEAP
===========================

Data: {datetime.now().strftime('%d/%m/%Y %H:%M:%S')}

TOP 50 DEPUTADOS POR GASTO TOTAL
--------------------------------
"""
        top_50 = df.groupby('nome')['valorLiquido'].sum().nlargest(50).reset_index()
        for idx, row in top_50.iterrows():
            count = len(df[df['nome'] == row['nome']])
            report_text += f"{idx+1}. {row['nome']}: {format_currency(row['valorLiquido'])} ({count} documentos)\n"

        st.text_area("Relatório", report_text, height=400)
        st.download_button(
            label="Baixar Relatório",
            data=report_text,
            file_name=f"relatorio_deputados_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt",
            mime="text/plain"
        )

def generate_anomaly_report(df):
    if 'valorLiquido' in df.columns:
        mean_val = df['valorLiquido'].mean()
        std_val = df['valorLiquido'].std()
        if std_val > 0:
            df['z_score'] = (df['valorLiquido'] - mean_val) / std_val
            anomalies = df[abs(df['z_score']) > 3.0].sort_values('z_score', ascending=False)

            report_text = f"""RELATÓRIO DE ANOMALIAS - CEAP
===========================

Data: {datetime.now().strftime('%d/%m/%Y %H:%M:%S')}

TOTAL DE ANOMALIAS: {len(anomalies)}
VALOR TOTAL: {format_currency(anomalies['valorLiquido'].sum())}

LISTA DE ANOMALIAS (Z-Score > 3.0)
-------------------------------
"""
            for idx, row in anomalies.head(20).iterrows():
                report_text += f"\n{idx+1}. {row.get('nome', 'N/A')} - {row.get('tipoDespesa', 'N/A')}\n"
                report_text += f"   Data: {row.get('dataDocumento', 'N/A')} | Valor: {format_currency(row.get('valorLiquido', 0))} | Z-Score: {row.get('z_score', 0):.2f}\n"

            st.text_area("Relatório", report_text, height=400)
            st.download_button(
                label="Baixar Relatório",
                data=report_text,
                file_name=f"relatorio_anomalias_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt",
                mime="text/plain"
            )

def generate_type_report(df):
    if 'tipoDespesa' in df.columns:
        report_text = f"""RELATÓRIO POR TIPO DE GASTO - CEAP
=================================

Data: {datetime.now().strftime('%d/%m/%Y %H:%M:%S')}

GASTOS POR TIPO
----------------
"""
        by_type = df.groupby('tipoDespesa')['valorLiquido'].sum().reset_index()
        for idx, row in by_type.iterrows():
            count = len(df[df['tipoDespesa'] == row['tipoDespesa']])
            mean_val = df[df['tipoDespesa'] == row['tipoDespesa']]['valorLiquido'].mean()
            report_text += f"{row['tipoDespesa']}: {format_currency(row['valorLiquido'])} ({count} documentos, média: {format_currency(mean_val)})\n"

        st.text_area("Relatório", report_text, height=400)
        st.download_button(
            label="Baixar Relatório",
            data=report_text,
            file_name=f"relatorio_tipos_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt",
            mime="text/plain"
        )

def generate_custom_report(df, report_type):
    report_text = f"""RELATÓRIO PERSONALIZADO - CEAP
============================

Data: {datetime.now().strftime('%d/%m/%Y %H:%M:%S')}
Tipo: {report_type}

"""

    if report_type == "Por Deputado" and 'nome' in df.columns:
        by_dep = df.groupby('nome')['valorLiquido'].sum().reset_index()
        report_text += "GASTOS POR DEPUTADO\n--------------------\n"
        for idx, row in by_dep.head(50).iterrows():
            report_text += f"{row['nome']}: {format_currency(row['valorLiquido'])}\n"

    elif report_type == "Por Partido" and 'partido' in df.columns:
        by_party = df.groupby('partido')['valorLiquido'].sum().reset_index()
        report_text += "GASTOS POR PARTIDO\n------------------\n"
        for idx, row in by_party.iterrows():
            report_text += f"{row['partido']}: {format_currency(row['valorLiquido'])}\n"

    elif report_type == "Por Estado" and 'uf' in df.columns:
        by_state = df.groupby('uf')['valorLiquido'].sum().reset_index()
        report_text += "GASTOS POR ESTADO\n-----------------\n"
        for idx, row in by_state.iterrows():
            report_text += f"{row['uf']}: {format_currency(row['valorLiquido'])}\n"

    elif report_type == "Por Tipo de Gasto" and 'tipoDespesa' in df.columns:
        by_type = df.groupby('tipoDespesa')['valorLiquido'].sum().reset_index()
        report_text += "GASTOS POR TIPO\n----------------\n"
        for idx, row in by_type.iterrows():
            report_text += f"{row['tipoDespesa']}: {format_currency(row['valorLiquido'])}\n"

    st.text_area("Relatório", report_text, height=400)
    st.download_button(
        label="Baixar Relatório",
        data=report_text,
        file_name=f"relatorio_personalizado_{report_type.lower().replace(' ', '_')}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt",
        mime="text/plain"
    )

if __name__ == "__main__":
    main()