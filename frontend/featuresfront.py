"""
featuresfront.py — Redirect notice
====================================
The Intelligence Dashboard has been moved into the Streamlit multi-page
app flow. Please run the app via:

    streamlit run app.py

Then navigate to "📊 Intelligence Dashboard" in the sidebar after signing in.

This file is kept only as a pointer and is NOT run directly.
"""

import streamlit as st

st.set_page_config(page_title="Moved", page_icon="📊")
st.warning(
    "⚠️ This page has moved.\n\n"
    "Run **`streamlit run app.py`** from the `frontend/` directory, "
    "sign in, and then select **📊 Intelligence Dashboard** from the sidebar."
)