import streamlit as st
from src.ui.analytics import vehicle

vehicle(*st.session_state.context)
