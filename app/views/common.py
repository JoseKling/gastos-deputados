"""Helpers shared by Streamlit views."""

import streamlit as st


def empty_warning(df, message="⚠️ Nenhum dado."):
    if df.empty:
        st.warning(message)
        return True
    return False
