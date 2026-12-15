import streamlit as st
from src.ui.workspace import questions

questions(*st.session_state.context)
