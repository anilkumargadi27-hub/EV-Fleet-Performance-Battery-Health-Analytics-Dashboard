import streamlit as st
from src.ui.workspace import report

report(*st.session_state.context)
