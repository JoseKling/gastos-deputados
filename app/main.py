import streamlit as st
import pandas as pd
import plotly.express as px
import requests
from io import StringIO
import xml.etree.ElementTree as ET
from datetime import datetime

st.set_page_config(page_title="Gastos Deputados", page_icon="💰", layout="wide")

st.title("💰 Monitoramento CEAP - Gastos Deputados")
st.markdown("Análise de gastos da Cota para o Exercício da Atividade Parlamentar")

DATA_URL = "http://www2.camara.leg.br/transparencia/cota-para-exercicio-da-atividade-parlamentar/dados-abertos-cota-parlamentar"

@st.cache_data
def load_data(year, month):
    url = f"{DATA_URL}/ceap-{year}-{month:02d}.xml"
    try:
        response = requests.get(url, timeout=30)
        if response.status_code == 200:
            root = ET.fromstring(response.content)
            data = []
            for row in root.findall('.//row'):
                row_data = {child.tag: child.text for child in row}
                data.append(row_data)
            df = pd.DataFrame(data)
            for col in ['txValorReembolso', 'txValorGlosa', 'txValorLiquido']:
                if col in df.columns:
                    df[col] = pd.to_numeric(df[col].str.replace(',', '.'), errors='coerce')
            for col in ['dtEmissao', 'dtReembolso']:
                if col in df.columns:
                    df[col] = pd.to_datetime(df[col], errors='coerce', dayfirst=True)
            return df
    except Exception as e:
        st.error(f"Erro ao carregar dados: {e}")
    return pd.DataFrame()

page = st.sidebar.radio("Navegação",
    ["📊 Visão Geral", "📈 Por Tipo", "👥 Por Deputado", "🏛️ Por Partido", "🗺️ Por Estado", "🔍 Anomalias"])

col1, col2 = st.sidebar.columns(2)
year = col1.number_input("Ano", 2015, datetime.now().year, datetime.now().year)
month = col2.number_input("Mês", 1, 12, datetime.now().month)

if st.sidebar.button("📥 Carregar Dados", use_container_width=True):
    with st.spinner("Carregando..."):
        df = load_data(year, month)
        if not df.empty:
            st.sidebar.success(f"✅ {len(df)} registros carregados!")
            st.session_state.df = df
        else:
            st.sidebar.error("❌ Nenhum dado encontrado")

df = st.session_state.get('df', pd.DataFrame())

if page == "📊 Visão Geral" and not df.empty:
    st.header("📊 Visão Geral")
    col1, col2, col3 = st.columns(3)
    col1.metric("Registros", f"{len(df):,}")
    col2.metric("Valor Total", f"R$ {df['txValorLiquido'].sum():,.2f}")
    col3.metric("Valor Médio", f"R$ {df['txValorLiquido'].mean():,.2f}")

    st.markdown("---")
    col1, col2 = st.columns(2)
    with col1:
        st.subheader("Gastos por Tipo")
        if 'txTipoDespesa' in df.columns:
            fig = px.bar(df.groupby('txTipoDespesa')['txValorLiquido'].sum().reset_index(),
                        x='txTipoDespesa', y='txValorLiquido', title="Gastos por Tipo")
            fig.update_layout(xaxis_tickangle=-45)
            st.plotly_chart(fig, use_container_width=True)
    with col2:
        st.subheader("Top 10 Deputados")
        if 'txNomeParlamentar' in df.columns:
            top = df.groupby('txNomeParlamentar')['txValorLiquido'].sum().nlargest(10).reset_index()
            fig = px.bar(top, x='txValorLiquido', y='txNomeParlamentar', orientation='h',
                        title="Top 10 Deputados por Gasto")
            st.plotly_chart(fig, use_container_width=True)

elif page == "📈 Por Tipo" and not df.empty:
    st.header("📈 Análise por Tipo de Gasto")
    if 'txTipoDespesa' in df.columns:
        by_type = df.groupby('txTipoDespesa')['txValorLiquido'].agg(['sum', 'count', 'mean']).reset_index()
        st.dataframe(by_type, use_container_width=True)
        fig = px.pie(by_type, names='txTipoDespesa', values='sum', title="Distribuição por Tipo")
        st.plotly_chart(fig, use_container_width=True)

elif page == "👥 Por Deputado" and not df.empty:
    st.header("👥 Análise por Deputado")
    if 'txNomeParlamentar' in df.columns:
        by_dep = df.groupby('txNomeParlamentar')['txValorLiquido'].agg(['sum', 'count', 'mean']).reset_index()
        st.dataframe(by_dep.sort_values('sum', ascending=False), use_container_width=True, height=400)

elif page == "🏛️ Por Partido" and not df.empty:
    st.header("🏛️ Análise por Partido")
    if 'sgPartido' in df.columns:
        by_party = df.groupby('sgPartido')['txValorLiquido'].agg(['sum', 'count', 'mean']).reset_index()
        st.dataframe(by_party.sort_values('sum', ascending=False), use_container_width=True)
        fig = px.pie(by_party, names='sgPartido', values='sum', title="Gastos por Partido")
        st.plotly_chart(fig, use_container_width=True)

elif page == "🗺️ Por Estado" and not df.empty:
    st.header("🗺️ Análise por Estado")
    if 'sgUF' in df.columns:
        by_state = df.groupby('sgUF')['txValorLiquido'].agg(['sum', 'count', 'mean']).reset_index()
        st.dataframe(by_state.sort_values('sum', ascending=False), use_container_width=True)
        fig = px.bar(by_state, x='sgUF', y='sum', title="Gastos por Estado")
        st.plotly_chart(fig, use_container_width=True)

elif page == "🔍 Anomalias" and not df.empty:
    st.header("🔍 Detecção de Anomalias")
    if 'txValorLiquido' in df.columns:
        threshold = st.slider("Limite Z-Score", 1.0, 5.0, 3.0, 0.1)
        mean_val = df['txValorLiquido'].mean()
        std_val = df['txValorLiquido'].std()
        if std_val > 0:
            df['z_score'] = (df['txValorLiquido'] - mean_val) / std_val
            anomalies = df[abs(df['z_score']) > threshold].sort_values('z_score', ascending=False)
            st.write(f"**Anomalias encontradas:** {len(anomalies)}")
            st.dataframe(anomalies[['txNomeParlamentar', 'txTipoDespesa', 'txValorLiquido', 'z_score']],
                        use_container_width=True)

st.markdown("---")
st.markdown("""
**Fontes:** [Câmara dos Deputados - CEAP](http://www2.camara.leg.br/transparencia/cota-para-exercicio-da-atividade-parlamentar)
| **Dicas:** Use o menu lateral (☰) para navegar | Gire o celular para ver melhor os gráficos
""")