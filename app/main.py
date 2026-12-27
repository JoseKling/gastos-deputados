import streamlit as st
import pandas as pd
import plotly.express as px
import requests
import xml.etree.ElementTree as ET
from datetime import datetime

st.set_page_config(page_title="Gastos Deputados", page_icon="💰", layout="wide")

st.title("💰 Monitoramento CEAP - Gastos Deputados")
st.markdown("Análise de gastos da Cota para o Exercício da Atividade Parlamentar")

API_BASE = "https://dadosabertos.camara.leg.br/api/v2"

@st.cache_data(ttl=3600)
def get_deputados():
    """Busca lista de deputados"""
    url = f"{API_BASE}/deputados?itens=50"
    response = requests.get(url, timeout=30)
    if response.status_code == 200:
        root = ET.fromstring(response.content)
        deputados = []
        for dep in root.findall('.//deputado'):
            deputados.append({
                'id': dep.find('id').text,
                'nome': dep.find('nome').text,
                'partido': dep.find('siglaPartido').text,
                'uf': dep.find('siglaUf').text
            })
        return deputados
    return []

@st.cache_data(ttl=3600)
def get_despesas(deputado_id, year, month):
    """Busca despesas de um deputado"""
    url = f"{API_BASE}/deputados/{deputado_id}/despesas?ano={year}&mes={month}&itens=100"
    response = requests.get(url, timeout=30)
    if response.status_code == 200:
        root = ET.fromstring(response.content)
        despesas = []
        for reg in root.findall('.//registroCotas'):
            despesas.append({
                'ano': reg.find('ano').text,
                'mes': reg.find('mes').text,
                'tipoDespesa': reg.find('tipoDespesa').text,
                'valorLiquido': float(reg.find('valorLiquido').text.replace('-', '')),
                'dataDocumento': reg.find('dataDocumento').text,
                'nomeFornecedor': reg.find('nomeFornecedor').text
            })
        return despesas
    return []

st.sidebar.markdown("## ⚙️ Configurações")

col1, col2 = st.sidebar.columns(2)
year = col1.number_input("Ano", 2015, datetime.now().year, datetime.now().year)
month = col2.number_input("Mês", 1, 12, datetime.now().month)

deputados = get_deputados()

if deputados:
    st.sidebar.markdown("### Selecione Deputados")
    selected_deps = st.sidebar.multiselect(
        "Deputados",
        [f"{d['nome']} ({d['partido']}-{d['uf']})" for d in deputados[:50]],
        default=[f"{deputados[0]['nome']} ({deputados[0]['partido']}-{deputados[0]['uf']})"]
    )

    if st.sidebar.button("📥 Carregar Dados", use_container_width=True):
        with st.spinner("Carregando dados da API..."):
            all_data = []
            for selection in selected_deps:
                nome = selection.split('(')[0].strip()
                dep = next((d for d in deputados if d['nome'] == nome), None)
                if dep:
                    despesas = get_despesas(dep['id'], year, month)
                    for d in despesas:
                        d.update({
                            'nome': dep['nome'],
                            'partido': dep['partido'],
                            'uf': dep['uf']
                        })
                        all_data.append(d)

            if all_data:
                df = pd.DataFrame(all_data)
                st.session_state.df = df
                st.sidebar.success(f"✅ {len(df)} registros carregados!")
            else:
                st.sidebar.warning("⚠️ Nenhum dado encontrado para os deputados selecionados")

df = st.session_state.get('df', pd.DataFrame())

if not df.empty:
    st.header("📊 Dados Carregados")
    col1, col2, col3 = st.columns(3)
    col1.metric("Registros", f"{len(df):,}")
    col2.metric("Valor Total", f"R$ {df['valorLiquido'].sum():,.2f}")
    col3.metric("Valor Médio", f"R$ {df['valorLiquido'].mean():,.2f}")

    st.markdown("---")

    col1, col2 = st.columns(2)
    with col1:
        st.subheader("Gastos por Tipo")
        if 'tipoDespesa' in df.columns:
            fig = px.bar(
                df.groupby('tipoDespesa')['valorLiquido'].sum().reset_index(),
                x='tipoDespesa', y='valorLiquido',
                title="Gastos por Tipo de Despesa",
                labels={'tipoDespesa': 'Tipo', 'valorLiquido': 'Valor (R$)'}
            )
            fig.update_layout(xaxis_tickangle=-45)
            st.plotly_chart(fig, use_container_width=True)

    with col2:
        st.subheader("Top Deputados")
        if 'nome' in df.columns:
            top = df.groupby('nome')['valorLiquido'].sum().nlargest(10).reset_index()
            fig = px.bar(
                top, x='valorLiquido', y='nome',
                orientation='h',
                title="Top 10 Deputados por Gasto",
                labels={'nome': 'Deputado', 'valorLiquido': 'Valor (R$)'}
            )
            st.plotly_chart(fig, use_container_width=True)

    st.markdown("---")
    st.subheader("📋 Dados Brutos")
    st.dataframe(df, use_container_width=True)
else:
    st.info("👆 Selecione deputados e clique em 'Carregar Dados' para começar")

st.markdown("---")
st.markdown("""
**Fontes:** [Dados Abertos Câmara](https://dadosabertos.camara.leg.br/)
| **Dicas:** Use o menu lateral (☰) | Gire o celular para ver melhor
""")