"""
Competitor Analysis page – shared session with app.py login.
"""

import streamlit as st
import time
import random
import pandas as pd
import requests

API_BASE = "http://localhost:8000"


def _auth_headers():
    return {"Authorization": f"Bearer {st.session_state.get('token', '')}"}


# ── Guard ─────────────────────────────────────────────────────────────────────
if not st.session_state.get("token"):
    st.warning("⚠️ Please sign in first — use the **Home** page in the sidebar.")
    st.stop()

if not st.session_state.get("client_id"):
    st.warning("⚠️ No client selected — go to the **Home** page in the sidebar and select a client.")
    st.stop()

# ── Page config ───────────────────────────────────────────────────────────────
st.set_page_config(page_title="Competitor Analysis", page_icon="🔬", layout="wide")
import sys, os; sys.path.append(os.path.dirname(os.path.dirname(__file__)))
from style import inject_custom_css
inject_custom_css(st.session_state.get('is_dark', True))


# ── Session defaults ──────────────────────────────────────────────────────────
for k, v in [("analysis_done", False), ("analysis_data", None)]:
    if k not in st.session_state:
        st.session_state[k] = v

# ── Page ──────────────────────────────────────────────────────────────────────
st.markdown('<div class="main-header">🔬 COMPETITOR AI ANALYSIS</div>', unsafe_allow_html=True)
st.markdown(f"<p style='text-align: center; color: #a1a1aa; font-size: 1.2rem; margin-bottom: 2rem;'>Client: <b>{st.session_state.get('client_name', '—')}</b></p>", unsafe_allow_html=True)
st.divider()

# ── Input card ────────────────────────────────────────────────────────────────
with st.container(border=True):
    st.markdown("##### Step 1 — Competitor Facebook page URL")
    comp_url = st.text_input(
        "URL", placeholder="https://www.facebook.com/competitorpage",
        label_visibility="collapsed",
    )

    st.caption("Quick examples:")
    c1, c2, c3, _ = st.columns([1, 1, 1, 3])
    with c1:
        if st.button("Nike"):   comp_url = "https://www.facebook.com/nike"
    with c2:
        if st.button("Adidas"): comp_url = "https://www.facebook.com/adidas"
    with c3:
        if st.button("Apple"):  comp_url = "https://www.facebook.com/apple"

    col_a, col_c = st.columns([4, 1])
    with col_a:
        analyze = st.button("Analyze competitor →", width="stretch", type="primary")
    with col_c:
        if st.button("Clear", width="stretch"):
            st.session_state.analysis_done = False
            st.session_state.analysis_data = None
            st.rerun()

# ── Pipeline ──────────────────────────────────────────────────────────────────
if analyze:
    if not comp_url or not comp_url.startswith("https://www.facebook.com"):
        st.warning("Please enter a valid Facebook URL starting with https://www.facebook.com")
    else:
        st.session_state.analysis_done = False
        st.session_state.analysis_data = None

        steps = [
            "Triggering Apify actor to scrape Meta Ad Library...",
            "Extracting ad & post JSON — downloading media URLs...",
            "Sending ad text to Gemini AI model...",
            "Generating pitch strategy & competitor weaknesses...",
            "Saving analysis directly to database..."
        ]
        with st.status("Running analysis pipeline...", expanded=True) as status:
            # We don't sleep anymore, we just show a generic spinner while the API runs
            st.write("✓ Initiating backend pipeline...")
            
            resp = requests.post(
                f"{API_BASE}/competitors/analyze",
                headers=_auth_headers(),
                json={
                    "client_id": st.session_state.get("client_id"),
                    "platform_url": comp_url,
                    "platform_type": "facebook"
                },
                timeout=120
            )
            
            if resp.status_code == 200:
                for step in steps:
                    st.write(f"✓ {step}")
                status.update(label="Analysis complete & saved!", state="complete", expanded=False)
                st.session_state.analysis_data = resp.json()
                st.session_state.analysis_done = True
                st.rerun()
            else:
                status.update(label="Analysis failed", state="error", expanded=True)
                try:
                    detail = resp.json().get("detail", resp.text)
                except:
                    detail = resp.text
                st.error(f"Error: {detail}")

# ── Results ───────────────────────────────────────────────────────────────────
if st.session_state.analysis_done and st.session_state.analysis_data:
    data = st.session_state.analysis_data

    st.divider()

    st.markdown("### 🎯 AI-Detected Competitor Weaknesses")
    cols = st.columns(2)
    for i, w in enumerate(data.get("weaknesses", [])):
        with cols[i % 2]:
            st.markdown(
                f'<div class="feature-card">'
                f'<h4>{w.get("icon", "⚠️")} {w.get("title", "Weakness")}</h4>'
                f'<p>{w.get("desc", "")}</p>'
                f'</div>',
                unsafe_allow_html=True
            )

    st.markdown("<br>### 🚀 AI Pitch Strategy", unsafe_allow_html=True)
    st.markdown(
        f'<div style="background:rgba(139, 92, 246, 0.1);padding:30px;border-radius:20px;border:1px solid #8b5cf6;margin-bottom:30px;">'
        f'<p style="font-size:1.1rem;line-height:1.6;">{data.get("pitch", "No pitch generated.")}</p>'
        f'</div>',
        unsafe_allow_html=True
    )

    col_d, col_n = st.columns([2, 1])

    with col_d:
        report_txt = (
            f"Competitor: {data.get('brand', 'Unknown')}\n\n"
            f"--- WEAKNESSES ---\n"
            + "\n".join(f"• {w.get('title', 'W')}: {w.get('desc', '')}" for w in data.get("weaknesses", []))
            + f"\n\n--- PITCH STRATEGY ---\n{data.get('pitch', '')}"
        )
        st.download_button(
            "⬇ Download Report", data=report_txt,
            file_name=f"{data.get('brand', 'brand')}_analysis.txt",
            width="stretch",
        )

    with col_n:
        if st.button("New Analysis", width="stretch"):
            st.session_state.analysis_done = False
            st.session_state.analysis_data = None
            st.rerun()

    raw_ads = data.get("raw_ads", [])
    if raw_ads:
        with st.expander(f"🔍 View Raw Scraped Ads ({len(raw_ads)} ads)"):
            st.json(raw_ads)
    else:
        with st.expander("🔍 View Raw Scraped Ads (0 ads)"):
            st.info("No raw ads were returned by the scraper. The AI generated the strategy using its general knowledge.")

    st.success("✅ This analysis was automatically saved to the AIAnalysis DB.")

