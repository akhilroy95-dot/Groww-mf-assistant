"""Streamlit entry point (Streamlit Cloud main file). Routes between the two apps:

  • Weekly Pulse   — Milestone 5: reviews → themes → weekly pulse → fee explainer → approval → MCP actions
  • FAQ Assistant  — Milestone 4: facts-only RAG assistant for HDFC MF schemes on Groww

Run: streamlit run streamlit_app.py
"""
from pathlib import Path

import streamlit as st

HERE = Path(__file__).resolve().parent
PAGES = HERE / "app_pages"

st.set_page_config(page_title="Groww Review Pulse", page_icon="📈", layout="centered",
                   initial_sidebar_state="collapsed")

missing = [f for f in ("weekly_pulse.py", "faq_assistant.py") if not (PAGES / f).exists()]
if missing:
    st.error(f"Missing files in the repo: {', '.join('app_pages/' + m for m in missing)}. "
             "Upload the whole app_pages folder to GitHub, then reboot the app.")
    st.stop()

nav = st.navigation(
    [st.Page(PAGES / "weekly_pulse.py", title="Weekly Pulse", icon="📈", default=True),
     st.Page(PAGES / "faq_assistant.py", title="FAQ Assistant", icon="📘")],
    position="top",
)
nav.run()
