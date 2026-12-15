import streamlit as st
from src.ui.analytics import battery

battery(*st.session_state.context)
