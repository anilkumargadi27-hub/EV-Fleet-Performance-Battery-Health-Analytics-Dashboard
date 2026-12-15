import streamlit as st
from src.ui.analytics import maintenance

maintenance(*st.session_state.context)
