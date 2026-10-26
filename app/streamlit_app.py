"""Jeonse Shield web app. Run:  streamlit run app/streamlit_app.py

Owner: Rustambek (Week 4). Planned screens:
1. Upload registry PDF + contract, enter address and deposit, choose language
2. Confirm the extracted registry data (user can correct OCR mistakes)
3. Traffic-light risk report with cited findings + download PDF
4. Follow-up chat ("Why is 신탁 dangerous for me?")
"""
import streamlit as st

st.set_page_config(page_title="Jeonse Shield", page_icon="🛡️")
st.title("🛡️ Jeonse Shield")
st.caption("Pre-signing jeonse safety check — decision support, not legal advice.")
st.info("Prototype under construction. See docs/PLAN.md.")
