"""
Intelligence Dashboard page
============================
Runs the 12-feature MarketingIntelligenceEngine via the backend API.
Shares session state (token, client_id, client_name) with app.py.

File source:
- Primary  → files already uploaded via the Dynamic Dashboard (shared storage)
- Fallback → upload a new file here (also saved to shared storage)
"""

import uuid
import streamlit as st
import pandas as pd
import altair as alt
import requests

API_BASE = "http://localhost:8000"


def _auth_headers(idem_key: str | None = None) -> dict:
    h = {"Authorization": f"Bearer {st.session_state.get('token', '')}"}
    if idem_key:
        h["Idempotency-Key"] = idem_key
    return h


def _safe_detail(resp) -> str:
    try:
        return resp.json().get("detail", resp.text)
    except Exception:
        return resp.text or f"HTTP {resp.status_code}"


# ── Auth guard ────────────────────────────────────────────────────────────────
if not st.session_state.get("token"):
    st.warning("⚠️ Please sign in first — use the **Home** page in the sidebar.")
    st.stop()

if not st.session_state.get("client_id"):
    st.warning("⚠️ No client selected — go to the **Home** page and select a client.")
    st.stop()

# ── CSS ───────────────────────────────────────────────────────────────────────
import sys, os; sys.path.append(os.path.dirname(os.path.dirname(__file__)))
from style import inject_custom_css
inject_custom_css(st.session_state.get('is_dark', True))

st.markdown("""
    <style>
    .feature-card { background: var(--card-bg, rgba(255,255,255,0.03)); padding: 20px; border-radius: 15px; border-right: 4px solid #8b5cf6; margin-bottom: 15px; box-shadow: 0 8px 32px 0 rgba(0, 0, 0, 0.3); }
    .feature-card h4 { color: #8b5cf6 !important; margin-bottom: 5px; }
    .main-header { font-size: 38px; font-weight: 800; text-align: center; text-shadow: 0 0 15px rgba(139, 92, 246, 0.5); margin-bottom: 30px; }
    header { visibility: hidden; }
    </style>
""", unsafe_allow_html=True)

# ── Session state defaults ────────────────────────────────────────────────────
for k, v in [
    ("intel_report", None),
    ("intel_last_key", None),
    ("intel_trigger_metric_id", None),
    ("intel_upload_idem_key", str(uuid.uuid4())),  # fresh key per session
]:
    if k not in st.session_state:
        st.session_state[k] = v

# ── Header ────────────────────────────────────────────────────────────────────
client_id   = st.session_state["client_id"]
client_name = st.session_state.get("client_name", "—")

st.markdown('<div class="main-header">🎯 AD-AGENCY INTELLIGENCE DASHBOARD</div>', unsafe_allow_html=True)
st.caption(f"Client: **{client_name}**")

# ── Sidebar: data source ───────────────────────────────────────────────────────
with st.sidebar:
    st.header("📂 Data Source")

    existing_resp  = requests.get(
        f"{API_BASE}/metrics/client/{client_id}",
        headers=_auth_headers(),
        timeout=10,
    )
    existing_files = existing_resp.json() if existing_resp.status_code == 200 else []

    source_mode = st.radio(
        "Choose file",
        ["📁 Use existing upload", "⬆️ Upload new file"],
        key="intel_source_mode",
    )

    if source_mode == "📁 Use existing upload":
        if not existing_files:
            st.info("No files uploaded yet.\nGo to 🌌 Dashboard to upload one, or switch to 'Upload new file'.")
            st.stop()

        file_options = {
            f"{f['name']} ({f['uploaded_at'][:10]})": f["id"]
            for f in existing_files
        }
        chosen_label       = st.selectbox("Select file", list(file_options.keys()), key="intel_file_sel")
        selected_metric_id = file_options[chosen_label]

        if st.button("▶️ Run Analysis", type="primary", width="stretch"):
            # Clear cache only when a DIFFERENT file is selected
            if selected_metric_id != st.session_state.get("intel_last_key"):
                st.session_state["intel_report"]            = None
                st.session_state["intel_trigger_metric_id"] = selected_metric_id
            # If same file, just reuse the cached report (no re-run needed)

    else:
        new_upload   = st.file_uploader(
            "Upload XLSX or CSV",
            type=["xlsx", "xls", "csv"],
            key="intel_new_upload",
        )
        upload_label = st.text_input(
            "Label for this upload",
            placeholder="e.g. May 2025 Meta Ads",
            key="intel_upload_label",
        )

        if st.button("⬆️ Upload & Analyze", type="primary", width="stretch"):
            if not new_upload:
                st.warning("Choose a file first.")
            else:
                # Save file to shared backend storage (idempotency key prevents duplicate uploads)
                with st.spinner("Uploading file to shared storage…"):
                    up_resp = requests.post(
                        f"{API_BASE}/metrics/upload",
                        headers=_auth_headers(st.session_state["intel_upload_idem_key"]),
                        data={"client_id": client_id,
                              "name": upload_label.strip() or new_upload.name},
                        files={"file": (new_upload.name, new_upload.getvalue(),
                                        "application/octet-stream")},
                        timeout=30,
                    )
                if up_resp.status_code in (200, 201):
                    saved = up_resp.json()
                    replayed = up_resp.headers.get("X-Idempotency-Replayed") == "true"
                    if replayed:
                        st.info("ℹ️ File already uploaded — reusing existing record.")
                    else:
                        st.success("✅ File saved to shared storage!")
                        # Generate fresh key so the next upload doesn't collide
                        st.session_state["intel_upload_idem_key"] = str(uuid.uuid4())

                    st.session_state["intel_report"]            = None
                    st.session_state["intel_trigger_metric_id"] = saved["id"]
                    st.session_state["intel_last_key"]          = None
                else:
                    st.error(f"Upload failed: {_safe_detail(up_resp)}")

# ── Engine: trigger analysis when metric_id changes ───────────────────────────
trigger_id = st.session_state.get("intel_trigger_metric_id")

if trigger_id and trigger_id != st.session_state.get("intel_last_key"):
    with st.spinner("⚙️ Running 12-feature intelligence engine…"):
        try:
            # Use analyze-by-metric — reads file from storage, no re-upload needed
            resp = requests.post(
                f"{API_BASE}/engine/analyze-by-metric",
                headers=_auth_headers(),
                json={"metric_id": str(trigger_id)},
                timeout=120,
            )
            if resp.status_code == 200:
                st.session_state["intel_report"]   = resp.json()
                st.session_state["intel_last_key"] = trigger_id
            else:
                st.error(f"Engine error {resp.status_code}: {_safe_detail(resp)}")
                st.stop()
        except requests.exceptions.ConnectionError:
            st.error(f"❌ Cannot connect to `{API_BASE}`. Is the FastAPI backend running?")
            st.stop()

if st.session_state.get("intel_report") is None:
    st.info("👈 Select an existing file or upload a new one in the sidebar, then click **Run Analysis**.")
    st.stop()

report = st.session_state["intel_report"]

# ── Top KPI bar ───────────────────────────────────────────────────────────────
pulse  = report.get("12_periodic_pulse", {})
score  = report.get("11_holistic_score", {})
social = report.get("7_social_proof", {})
gap    = report.get("9_click_gap", {})

m1, m2, m3, m4 = st.columns(4)
with m1:
    st.metric("System Health (f12)", pulse.get("status", "N/A"))
with m2:
    st.metric("Total Score (f11)", f"{score.get('score_out_of_10', 'N/A')}/10")
with m3:
    st.metric("Total Shares (f7)", f"{social.get('total_shares', 0):,}")
with m4:
    st.metric("Lost Potential / Gap (f9)", gap.get("lost_leads", "N/A"))

st.markdown("---")

# ── Tabs ──────────────────────────────────────────────────────────────────────
t1, t2, t3, t4 = st.tabs([
    "📊 Performance Strategy",
    "👥 Audience & Content",
    "🛡️ Audit & Quality",
    "🔮 Simulation",
])

with t1:
    col_a, col_b = st.columns([2, 1])
    with col_a:
        st.markdown("#### (f11) Holistic Score Breakdown")
        bd = score.get("breakdown", {})
        if bd:
            source_df = pd.DataFrame({
                "Metric": ["Attraction", "Quality", "Efficiency"],
                "Value":  [float(bd.get("attraction_ctr", 0)),
                           float(bd.get("conversion_quality", 0)),
                           float(bd.get("cost_efficiency", 0))],
            })
            chart = (
                alt.Chart(source_df)
                .mark_bar(size=40, color="#00BFFF", cornerRadiusTopLeft=5, cornerRadiusTopRight=5)
                .encode(
                    x=alt.X("Metric:N", title=None, axis=alt.Axis(labelAngle=0, labelFontSize=12)),
                    y=alt.Y("Value:Q", title="Score", axis=alt.Axis(grid=True)),
                    tooltip=["Metric", "Value"],
                )
                .properties(width=150, height=250)
                .configure_view(strokeWidth=0)
            )
            st.altair_chart(chart, use_container_width=True)
        else:
            st.warning("Holistic score unavailable — missing required columns.")

    with col_b:
        f1 = report.get("1_golden_seasons", {})
        if f1:
            st.markdown(
                f'<div class="feature-card"><h4>(f1) Golden Season</h4>'
                f'<b>Month {f1.get("best_month")}</b><br><small>{f1.get("insight")}</small></div>',
                unsafe_allow_html=True)
        else:
            st.markdown('<div class="feature-card"><h4>(f1) Golden Season</h4><p>N/A</p></div>', unsafe_allow_html=True)

        f10 = report.get("10_sector_bench", {})
        st.markdown(
            f'<div class="feature-card"><h4>(f10) Best Campaign</h4>'
            f'<p>Top: {f10.get("top_performer", "N/A")}</p>'
            f'<small>{f10.get("insight", "")}</small></div>',
            unsafe_allow_html=True)

with t2:
    c1, c2, c3 = st.columns(3)
    with c1:
        f2 = report.get("2_golden_profile", {})
        st.markdown(
            f'<div class="feature-card"><h4>(f2) Best Audience</h4>'
            f'<p>{f2.get("gender","N/A")} | {f2.get("age","N/A")}</p>'
            f'<b>Score: {f2.get("quality_score","—")}</b></div>'
            if f2 else
            '<div class="feature-card"><h4>(f2) Best Audience</h4><p>N/A — missing gender/age.</p></div>',
            unsafe_allow_html=True)
    with c2:
        f6 = report.get("6_ad_intent", {})
        st.markdown(
            f'<div class="feature-card"><h4>(f6) Ad Intent</h4>'
            f'<b>{f6.get("intent_type","N/A")}</b><br><small>{f6.get("insight","")}</small></div>'
            if f6 else
            '<div class="feature-card"><h4>(f6) Ad Intent</h4><p>N/A</p></div>',
            unsafe_allow_html=True)
    with c3:
        f5 = report.get("5_visual_funnel", {})
        st.markdown(
            f'<div class="feature-card"><h4>(f5) Visual Funnel</h4>'
            f'<p>Hook: {f5.get("hook_rate","N/A")}</p>'
            f'<small>Retention: {f5.get("retention_rate","N/A")}</small></div>'
            if f5 else
            '<div class="feature-card"><h4>(f5) Visual Funnel</h4><p>N/A — missing video columns.</p></div>',
            unsafe_allow_html=True)

with t3:
    c_a, c_b, c_c = st.columns(3)
    with c_a:
        f4 = report.get("4_waste_detector", {})
        st.markdown(
            f'<div class="feature-card"><h4>(f4) Waste Detector</h4>'
            f'<p>Incidents: {f4.get("waste_incidents","N/A")}</p>'
            f'<small>{f4.get("insight","")}</small></div>'
            if f4 else
            '<div class="feature-card"><h4>(f4) Waste Detector</h4><p>N/A</p></div>',
            unsafe_allow_html=True)
    with c_b:
        st.markdown(
            f'<div class="feature-card"><h4>(f9) Click Gap</h4>'
            f'<p>Lost: {gap.get("lost_leads","N/A")}</p>'
            f'<small>{gap.get("insight","")}</small></div>'
            if gap else
            '<div class="feature-card"><h4>(f9) Click Gap</h4><p>N/A</p></div>',
            unsafe_allow_html=True)
    with c_c:
        f8 = report.get("8_ad_fatigue", {})
        burned    = f8.get("is_burned", False)
        campaigns = f8.get("fatigued_campaigns", [])
        st.markdown(
            f'<div class="feature-card"><h4>(f8) Ad Fatigue</h4>'
            f'<p>{"🔥 Burned" if burned else "✅ Stable"}</p>'
            f'{"<small>" + ", ".join(campaigns) + "</small>" if campaigns else ""}'
            f'</div>',
            unsafe_allow_html=True)

with t4:
    st.markdown("### (f3) Custom Growth Simulator")
    budget_val = st.slider("Target Budget ($)", 100, 50_000, 2_000, step=100, key="intel_budget")

    # f3 comes directly from the cached full report (already computed by analyze-by-metric)
    f3_cached = report.get("3_custom_simulator", {})

    # Re-run simulator with new budget using the stored metric_id (no re-upload)
    active_id = st.session_state.get("intel_last_key")
    if active_id:
        with st.spinner("Recalculating for this budget…"):
            try:
                # Download bytes from storage then simulate
                dl = requests.get(
                    f"{API_BASE}/metrics/{active_id}/download",
                    headers=_auth_headers(),
                    timeout=60,
                )
                if dl.status_code == 200:
                    # Get filename from the metrics metadata
                    meta_r = requests.get(
                        f"{API_BASE}/metrics/{active_id}",
                        headers=_auth_headers(),
                        timeout=10,
                    )
                    fname = meta_r.json().get("original_filename", "upload.xlsx") if meta_r.status_code == 200 else "upload.xlsx"

                    sim_resp = requests.post(
                        f"{API_BASE}/engine/simulate",
                        headers=_auth_headers(),
                        files={"file": (fname, dl.content, "application/octet-stream")},
                        data={"budget": budget_val},
                        timeout=120,
                    )
                    f3 = sim_resp.json() if sim_resp.status_code == 200 else f3_cached
                else:
                    f3 = f3_cached
            except Exception:
                f3 = f3_cached
    else:
        f3 = f3_cached

    if f3:
        st.markdown(f"""
            <div style="background:rgba(217,70,239,0.1);padding:30px;border-radius:20px;
                        border:1px solid #d946ef;text-align:center;">
                <h1 style="color:#ffffff;margin:0;">
                    {f3.get('forecast', {}).get('expected_messages', 'N/A')}
                </h1>
                <p style="color:#d946ef;font-size:20px;">(f3) Expected Messages</p>
                <p style="color:#ffffff;margin-top:15px;">💡 {f3.get('insight', '')}</p>
            </div>
        """, unsafe_allow_html=True)
        with st.expander("📋 Simulation details"):
            m = f3.get("metrics", {})
            col1, col2 = st.columns(2)
            with col1:
                st.metric("Avg. Cost per Lead", f"${m.get('historical_avg_cpl', 0):.2f}")
            with col2:
                st.metric("Top Performer", m.get("top_performer_campaign", "N/A"))
    else:
        st.info("Simulation unavailable — required columns not found in this file.")

st.markdown(
    "<br><hr><p style='text-align:center;color:#94a3b8;'>SYSTEM VERSION 5.0 | AD-AGENCY ANALYZER</p>",
    unsafe_allow_html=True,
)