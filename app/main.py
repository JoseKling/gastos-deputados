import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import requests
from datetime import datetime
import numpy as np

st.set_page_config(page_title="Gastos Deputados - CEAP", page_icon="💰", layout="wide")

API_BASE = "https://dadosabertos.camara.leg.br/api/v2"

@st.cache_data(ttl=3600)
def get_deputados():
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
def get_despesas_multiplos(deputado_id, start_year, start_month, end_year, end_month):
    all_despesas = []
    for year in range(start_year, end_year + 1):
        start_m = start_month if year == start_year else 1
        end_m = end_month if year == end_year else 12
        for month in range(start_m, end_m + 1):
            url = f"{API_BASE}/deputados/{deputado_id}/despesas?ano={year}&mes={month}&itens=500&formato=json"
            try:
                response = requests.get(url, timeout=60)
                if response.status_code == 200:
                    data = response.json()
                    for d in data.get('dados', []):
                        d['ano'] = year
                        d['mes'] = month
                    all_despesas.extend(data.get('dados', []))
            except Exception as e:
                st.error(f"Erro ao buscar despesas: {e}")
    return all_despesas

def format_currency(value):
    if pd.isna(value):
        return "R$ 0,00"
    return f"R$ {value:,.2f}"

def main():
    st.title("💰 Monitoramento de Gastos - CEAP")
    st.markdown("Análise de gastos dos deputados federais brasileiros.")

    st.sidebar.title("⚙️ Configurações")
    st.sidebar.subheader("📅 Período")
    col1, col2 = st.sidebar.columns(2)
    start_year = col1.number_input("Ano Inicial", 2015, datetime.now().year, datetime.now().year)
    start_month = col2.number_input("Mês Inicial", 1, 12, 1)
    col1, col2 = st.sidebar.columns(2)
    end_year = col1.number_input("Ano Final", 2015, datetime.now().year, datetime.now().year)
    end_month = col2.number_input("Mês Final", 1, 12, datetime.now().month)

    page = st.sidebar.radio("Navegação",
        ["📊 Visão Geral", "📈 Por Tipo", "👥 Por Deputado", "🏛️ Por Partido",
         "🗺️ Por Estado", "🔍 Anomalias", "📅 Temporal", "🏢 Fornecedores", "📄 Relatórios"])

    st.sidebar.markdown("---")
    st.sidebar.subheader("📥 Carregar Dados")
    deputados = get_deputados()

    if deputados:
        st.sidebar.markdown("### Deputados")
        selected_deps = st.sidebar.multiselect(
            "Deputados",
            [f"{d['nome']} ({d['siglaPartido']}-{d['siglaUf']})" for d in deputados],
            default=[f"{deputados[0]['nome']} ({deputados[0]['siglaPartido']}-{deputados[0]['siglaUf']})"]
        )

        if st.sidebar.button("📥 Carregar", use_container_width=True):
            with st.spinner("Carregando..."):
                all_data = []
                progress_bar = st.progress(0)
                total_deps = len(selected_deps)
                for i, selection in enumerate(selected_deps):
                    nome = selection.split('(')[0].strip()
                    dep = next((d for d in deputados if d['nome'] == nome), None)
                    if dep:
                        despesas = get_despesas_multiplos(dep['id'], start_year, start_month, end_year, end_month)
                        for d in despesas:
                            d.update({'nome': dep['nome'], 'partido': dep['siglaPartido'], 'uf': dep['siglaUf']})
                            all_data.append(d)
                    progress_bar.progress((i + 1) / total_deps)
                if all_data:
                    df = pd.DataFrame(all_data)
                    if 'valorLiquido' in df.columns:
                        df['valorLiquido'] = pd.to_numeric(df['valorLiquido'].astype(str).str.replace('-', ''), errors='coerce')
                    if 'dataDocumento' in df.columns:
                        df['dataDocumento'] = pd.to_datetime(df['dataDocumento'], errors='coerce')
                    if 'ano' in df.columns and 'mes' in df.columns:
                        df['data'] = pd.to_datetime(df['ano'].astype(str) + '-' + df['mes'].astype(str) + '-01')
                    st.session_state.df = df
                    st.session_state.periodo = f"{start_month}/{start_year} a {end_month}/{end_year}"
                    st.sidebar.success(f"✅ {len(df)} registros!")
                else:
                    st.sidebar.warning("⚠️ Nenhum dado")

    df = st.session_state.get('df', pd.DataFrame())
    periodo = st.session_state.get('periodo', '')

    if page == "📊 Visão Geral":
        show_overview(df)
    elif page == "📈 Por Tipo":
        show_expense_type(df)
    elif page == "👥 Por Deputado":
        show_deputy(df)
    elif page == "🏛️ Por Partido":
        show_party(df)
    elif page == "🗺️ Por Estado":
        show_state(df)
    elif page == "🔍 Anomalias":
        show_anomalies(df)
    elif page == "📅 Temporal":
        show_temporal(df)
    elif page == "🏢 Fornecedores":
        show_suppliers(df)
    elif page == "📄 Relatórios":
        show_reports(df)

    st.markdown("---")
    st.markdown(f"**Período:** {periodo if periodo else 'Selecione'} | [Dados Abertos](https://dadosabertos.camara.leg.br/)")

def show_overview(df):
    if df.empty:
        st.warning("⚠️ Nenhum dado. Carregue primeiro.")
        return
    st.header("📊 Visão Geral")
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Registros", f"{len(df):,}")
    col2.metric("Valor Total", format_currency(df['valorLiquido'].sum()))
    col3.metric("Valor Médio", format_currency(df['valorLiquido'].mean()))
    col4.metric("Valor Máximo", format_currency(df['valorLiquido'].max()))
    st.markdown("---")
    col1, col2 = st.columns(2)
    with col1:
        st.subheader("Por Tipo")
        if 'tipoDespesa' in df.columns:
            by_type = df.groupby('tipoDespesa')['valorLiquido'].sum().nlargest(10).reset_index()
            fig = px.bar(by_type, x='tipoDespesa', y='valorLiquido', title="Top 10 Tipos")
            fig.update_layout(xaxis_tickangle=-45)
            st.plotly_chart(fig, use_container_width=True)
    with col2:
        st.subheader("Distribuição")
        if 'valorLiquido' in df.columns:
            fig = px.histogram(df, x='valorLiquido', nbins=50, title="Distribuição")
            st.plotly_chart(fig, use_container_width=True)
    st.markdown("---")
    st.subheader("Top 20 Deputados")
    if 'nome' in df.columns:
        top = df.groupby('nome')['valorLiquido'].sum().nlargest(20).reset_index()
        fig = px.bar(top, x='valorLiquido', y='nome', orientation='h', title="Top 20")
        fig.update_layout(yaxis={'categoryorder': 'total ascending'})
        st.plotly_chart(fig, use_container_width=True)

def show_expense_type(df):
    if df.empty:
        st.warning("⚠️ Nenhum dado.")
        return
    st.header("📈 Por Tipo de Gasto")
    if 'tipoDespesa' in df.columns:
        by_type = df.groupby('tipoDespesa').agg({'valorLiquido': ['sum', 'count']}).reset_index()
        by_type.columns = ['Tipo', 'Valor Total', 'Quantidade']
        st.dataframe(by_type.style.format({'Valor Total': format_currency}), use_container_width=True)
        fig = px.bar(by_type, x='Tipo', y='Valor Total', title="Gastos por Tipo")
        fig.update_layout(xaxis_tickangle=-45)
        st.plotly_chart(fig, use_container_width=True)

def show_deputy(df):
    if df.empty:
        st.warning("⚠️ Nenhum dado.")
        return
    st.header("👥 Por Deputado")
    if 'nome' in df.columns:
        by_dep = df.groupby('nome').agg({'valorLiquido': ['sum', 'count']}).reset_index()
        by_dep.columns = ['Deputado', 'Valor Total', 'Quantidade']
        st.dataframe(by_dep.style.format({'Valor Total': format_currency}), use_container_width=True, height=400)
        st.markdown("---")
        top = by_dep.sort_values('Valor Total', ascending=False).head(20)
        fig = px.bar(top, x='Valor Total', y='Deputado', orientation='h', title="Top 20")
        fig.update_layout(yaxis={'categoryorder': 'total ascending'})
        st.plotly_chart(fig, use_container_width=True)
        st.markdown("---")
        st.subheader("Buscar Deputado")
        name = st.text_input("Nome do deputado")
        if name:
            filtered = df[df['nome'].str.contains(name, case=False, na=False)]
            if not filtered.empty:
                st.write(f"Registros: {len(filtered)}, Total: {format_currency(filtered['valorLiquido'].sum())}")
                if 'tipoDespesa' in filtered.columns:
                    by_type = filtered.groupby('tipoDespesa')['valorLiquido'].sum().reset_index()
                    fig = px.bar(by_type, x='tipoDespesa', y='valorLiquido', title=f"Gastos - {name}")
                    fig.update_layout(xaxis_tickangle=-45)
                    st.plotly_chart(fig, use_container_width=True)

def show_party(df):
    if df.empty:
        st.warning("⚠️ Nenhum dado.")
        return
    st.header("🏛️ Por Partido")
    if 'partido' in df.columns:
        by_party = df.groupby('partido').agg({'valorLiquido': ['sum', 'count']}).reset_index()
        by_party.columns = ['Partido', 'Valor Total', 'Quantidade']
        col1, col2 = st.columns(2)
        with col1:
            st.dataframe(by_party.style.format({'Valor Total': format_currency}), use_container_width=True)
        with col2:
            fig = px.pie(by_party, names='Partido', values='Valor Total', title="Por Partido", hole=0.4)
            st.plotly_chart(fig, use_container_width=True)
        st.markdown("---")
        party = st.selectbox("Partido", sorted(by_party['Partido'].unique()))
        party_df = df[df['partido'] == party]
        if not party_df.empty:
            col1, col2, col3 = st.columns(3)
            col1.metric("Deputados", party_df['nome'].nunique())
            col2.metric("Valor Total", format_currency(party_df['valorLiquido'].sum()))
            col3.metric("Média", format_currency(party_df['valorLiquido'].sum() / party_df['nome'].nunique()))
            top = party_df.groupby('nome')['valorLiquido'].sum().nlargest(10).reset_index()
            st.dataframe(top.style.format({'valorLiquido': format_currency}), use_container_width=True)

def show_state(df):
    if df.empty:
        st.warning("⚠️ Nenhum dado.")
        return
    st.header("🗺️ Por Estado")
    if 'uf' in df.columns:
        by_state = df.groupby('uf').agg({'valorLiquido': ['sum', 'count']}).reset_index()
        by_state.columns = ['UF', 'Valor Total', 'Quantidade']
        col1, col2 = st.columns(2)
        with col1:
            st.dataframe(by_state.style.format({'Valor Total': format_currency}), use_container_width=True)
        with col2:
            fig = px.bar(by_state, x='UF', y='Valor Total', title="Por Estado")
            st.plotly_chart(fig, use_container_width=True)
        st.markdown("---")
        state = st.selectbox("Estado", sorted(by_state['UF'].unique()))
        state_df = df[df['uf'] == state]
        if not state_df.empty:
            col1, col2, col3 = st.columns(3)
            col1.metric("Deputados", state_df['nome'].nunique())
            col2.metric("Valor Total", format_currency(state_df['valorLiquido'].sum()))
            col3.metric("Média", format_currency(state_df['valorLiquido'].sum() / state_df['nome'].nunique()))
            top = state_df.groupby('nome')['valorLiquido'].sum().nlargest(10).reset_index()
            st.dataframe(top.style.format({'valorLiquido': format_currency}), use_container_width=True)

def show_anomalies(df):
    if df.empty:
        st.warning("⚠️ Nenhum dado.")
        return
    st.header("🔍 Detecção de Anomalias")
    if 'valorLiquido' in df.columns:
        col1, col2 = st.columns(2)
        with col1:
            threshold = st.slider("Z-Score", 1.0, 5.0, 3.0, 0.1)
        with col2:
            min_val = st.number_input("Valor Mínimo (R$)", 0, 100000, 0, 1000)
        mean_val = df['valorLiquido'].mean()
        std_val = df['valorLiquido'].std()
        if std_val > 0:
            df['z_score'] = (df['valorLiquido'] - mean_val) / std_val
            anomalies = df[abs(df['z_score']) > threshold].copy()
            anomalies = anomalies[anomalies['valorLiquido'] >= min_val].sort_values('z_score', ascending=False)
            col1, col2, col3 = st.columns(3)
            col1.metric("Anomalias", len(anomalies))
            col2.metric("Valor Total", format_currency(anomalies['valorLiquido'].sum()))
            col3.metric("Média", format_currency(anomalies['valorLiquido'].mean()))
            fig = px.scatter(anomalies, x='nome', y='valorLiquido', color='z_score', size='valorLiquido',
                           title="Anomalias", labels={'nome': 'Deputado', 'valorLiquido': 'Valor (R$)'})
            fig.update_layout(xaxis_tickangle=-45)
            st.plotly_chart(fig, use_container_width=True)
            st.dataframe(anomalies[['dataDocumento', 'nome', 'tipoDespesa', 'valorLiquido', 'z_score']].style.format({
                'valorLiquido': format_currency, 'z_score': '{:.2f}'
            }), use_container_width=True, height=400)

def show_temporal(df):
    if df.empty:
        st.warning("⚠️ Nenhum dado.")
        return
    st.header("📅 Análise Temporal")
    if 'data' in df.columns:
        temporal = df.groupby(pd.Grouper(key='data', freq='M')).agg({'valorLiquido': ['sum', 'count']}).reset_index()
        temporal.columns = ['Mês', 'Valor Total', 'Número']
        fig = go.Figure()
        fig.add_trace(go.Scatter(x=temporal['Mês'], y=temporal['Valor Total'], name='Valor Total', line=dict(color='blue')))
        fig.add_trace(go.Scatter(x=temporal['Mês'], y=temporal['Número'], name='Número', line=dict(color='green'), yaxis='y2'))
        fig.update_layout(title="Evolução", xaxis_title="Data", yaxis_title="Valor (R$)",
                         yaxis2=dict(title="Número", overlaying='y', side='right'), height=500)
        st.plotly_chart(fig, use_container_width=True)
        temporal['Mês'] = temporal['Mês'].dt.strftime('%m/%Y')
        st.dataframe(temporal.style.format({'Valor Total': format_currency}), use_container_width=True)

def show_suppliers(df):
    if df.empty:
        st.warning("⚠️ Nenhum dado.")
        return
    st.header("🏢 Fornecedores")
    if 'nomeFornecedor' in df.columns:
        suppliers = df.groupby('nomeFornecedor').agg({'valorLiquido': ['sum', 'count']}).reset_index()
        suppliers.columns = ['Fornecedor', 'Valor Total', 'Número']
        suppliers = suppliers.sort_values('Valor Total', ascending=False).head(20)
        fig = px.bar(suppliers, x='Valor Total', y='Fornecedor', orientation='h', title="Top 20 Fornecedores")
        fig.update_layout(yaxis={'categoryorder': 'total ascending'})
        st.plotly_chart(fig, use_container_width=True)
        st.dataframe(suppliers.style.format({'Valor Total': format_currency}), use_container_width=True)

def show_reports(df):
    st.header("📄 Relatórios")
    if df.empty:
        st.warning("⚠️ Nenhum dado.")
        return
    col1, col2 = st.columns(2)
    with col1:
        if st.button("Relatório de Resumo", use_container_width=True):
            txt = f"RESUMO\nTotal: {len(df)}\nValor: {format_currency(df['valorLiquido'].sum())}"
            st.text_area("Relatório", txt, height=200)
            st.download_button("Baixar", txt, "relatorio.txt", "text/plain")
        if st.button("Relatório por Tipo", use_container_width=True):
            txt = f"TIPOS DE GASTO\n"
            if 'tipoDespesa' in df.columns:
                for tipo, valor in df.groupby('tipoDespesa')['valorLiquido'].sum().items():
                    txt += f"{tipo}: {format_currency(valor)}\n"
            st.text_area("Relatório", txt, height=200)
            st.download_button("Baixar", txt, "relatorio_tipos.txt", "text/plain")
    with col2:
        if st.button("Relatório por Deputado", use_container_width=True):
            txt = f"DEPUTADOS\n"
            if 'nome' in df.columns:
                for nome, valor in df.groupby('nome')['valorLiquido'].sum().items():
                    txt += f"{nome}: {format_currency(valor)}\n"
            st.text_area("Relatório", txt, height=200)
            st.download_button("Baixar", txt, "relatorio_deputados.txt", "text/plain")

if __name__ == "__main__":
    main()