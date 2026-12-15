import streamlit as st
from src.ui.analytics import costs

costs(*st.session_state.context)
