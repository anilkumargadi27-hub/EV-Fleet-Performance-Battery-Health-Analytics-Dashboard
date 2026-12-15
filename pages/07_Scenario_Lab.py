import streamlit as st
from src.ui.workspace import lab

lab(*st.session_state.context)
