import streamlit as st
from src.ui.analytics import performance

performance(*st.session_state.context)
