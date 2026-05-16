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

# ── CSS (Enhanced Tooltip UI) ────────────────────────────────────────────────
import sys, os;

sys.path.append(os.path.dirname(os.path.dirname(__file__)))
from style import inject_custom_css

inject_custom_css(st.session_state.get('is_dark', True))

st.markdown("""
    <style>
    /* Card Styles */
    .feature-card, .kpi-box { 
        background: var(--card-bg, rgba(255,255,255,0.03)); 
        padding: 20px; 
        border-radius: 15px; 
        border-right: 4px solid #8b5cf6; 
        margin-bottom: 15px; 
        box-shadow: 0 8px 32px 0 rgba(0, 0, 0, 0.3);
        position: relative;
        cursor: help;
    }
    .feature-card h4 { color: #8b5cf6 !important; margin: 0 0 5px 0; }

    /* Tooltip logic */
    .feature-card::after, .kpi-box::after {
        content: attr(data-description);
        position: absolute;
        bottom: 115%;
        left: 50%;
        transform: translateX(-50%);
        background: #1e1e2e;
        color: #ffffff;
        padding: 12px 16px;
        border-radius: 10px;
        font-size: 13px;
        line-height: 1.4;
        width: 280px;
        text-align: center;
        visibility: hidden;
        opacity: 0;
        transition: opacity 0.3s;
        z-index: 999;
        border: 1px solid #8b5cf6;
    }
    .feature-card:hover::after, .kpi-box:hover::after { visibility: visible; opacity: 1; }

    .main-header { font-size: 38px; font-weight: 800; text-align: center; text-shadow: 0 0 15px rgba(139, 92, 246, 0.5); margin-bottom: 30px; }
    header { visibility: hidden; }
    </style>
""", unsafe_allow_html=True)

# ── Session state defaults ────────────────────────────────────────────────────
for k, v in [
    ("intel_report", None),
    ("intel_last_key", None),
    ("intel_trigger_metric_id", None),
    ("intel_upload_idem_key", str(uuid.uuid4())),
]:
    if k not in st.session_state:
        st.session_state[k] = v

# ── Header ────────────────────────────────────────────────────────────────────
client_name = st.session_state.get("client_name", "—")
st.markdown('<div class="main-header">🎯 AD-AGENCY INTELLIGENCE DASHBOARD</div>', unsafe_allow_html=True)
st.caption(f"Client: **{client_name}**")

# ── Sidebar & Logic ──
with st.sidebar:
    st.header("📂 Data Source")
    existing_resp = requests.get(f"{API_BASE}/metrics/client/{st.session_state['client_id']}", headers=_auth_headers(),
                                 timeout=10)
    existing_files = existing_resp.json() if existing_resp.status_code == 200 else []
    source_mode = st.radio("Choose file", ["📁 Use existing upload", "⬆️ Upload new file"], key="intel_source_mode")

    if source_mode == "📁 Use existing upload":
        if not existing_files:
            st.info("No files uploaded yet.")
            st.stop()
        file_options = {f"{f['name']} ({f['uploaded_at'][:10]})": f["id"] for f in existing_files}
        chosen_label = st.selectbox("Select file", list(file_options.keys()), key="intel_file_sel")
        selected_metric_id = file_options[chosen_label]
        if st.button("▶️ Run Analysis", type="primary", width="stretch"):
            if selected_metric_id != st.session_state.get("intel_last_key"):
                st.session_state["intel_report"] = None
                st.session_state["intel_trigger_metric_id"] = selected_metric_id
    else:
        new_upload = st.file_uploader("Upload XLSX/CSV", type=["xlsx", "xls", "csv"], key="intel_new_upload")
        upload_label = st.text_input("Label", key="intel_upload_label")
        if st.button("⬆️ Upload & Analyze", type="primary", width="stretch"):
            if new_upload:
                up_resp = requests.post(f"{API_BASE}/metrics/upload",
                                        headers=_auth_headers(st.session_state["intel_upload_idem_key"]),
                                        data={"client_id": st.session_state["client_id"],
                                              "name": upload_label.strip() or new_upload.name},
                                        files={"file": (new_upload.name, new_upload.getvalue(),
                                                        "application/octet-stream")}, timeout=30)
                if up_resp.status_code in (200, 201):
                    saved = up_resp.json()
                    st.session_state["intel_report"] = None
                    st.session_state["intel_trigger_metric_id"] = saved["id"]
                    st.session_state["intel_upload_idem_key"] = str(uuid.uuid4())

# ── Engine Trigger ──
trigger_id = st.session_state.get("intel_trigger_metric_id")
if trigger_id and trigger_id != st.session_state.get("intel_last_key"):
    with st.spinner("⚙️ Running Intelligence Engine..."):
        resp = requests.post(f"{API_BASE}/engine/analyze-by-metric", headers=_auth_headers(),
                             json={"metric_id": str(trigger_id)}, timeout=120)
        if resp.status_code == 200:
            st.session_state["intel_report"] = resp.json()
            st.session_state["intel_last_key"] = trigger_id

if st.session_state.get("intel_report") is None:
    st.info("👈 Select a file to start.")
    st.stop()

report = st.session_state["intel_report"]

# ── TOP KPI BAR (f7, f9, f11, f12) ──
pulse = report.get("12_periodic_pulse", {})
score = report.get("11_holistic_score", {})
social = report.get("7_social_proof", {})
gap = report.get("9_click_gap", {})

# Adding tooltips to KPI Metrics using HTML wrappers
col1, col2, col3, col4 = st.columns(4)
with col1:
    st.markdown(f'''<div class="kpi-box" data-description="Checks Clicks and Impressions to measure account health. Good CTR is 2% or higher. Green means your ads are healthy, Yellow means you need to improve your ad design">
        <small>Live Account Status (f12)</small><h4>{pulse.get("status", "N/A")}</h4></div>''', unsafe_allow_html=True)
with col2:
    st.markdown(f'''<div class="kpi-box" data-description="A 1-10 rating using CTR,clicks, Conversion Rate:messages,results,">
        <small>Overall Account Grade(f11)</small><h4>{score.get('score_out_of_10', 'N/A')}/10</h4></div>''',
                unsafe_allow_html=True)
with col3:
    st.markdown(f'''<div class="kpi-box" data-description="Counts Shares to determine it's a good brand.">
        <small>Total Shares (f7)</small><h4>{social.get('total_shares', 0):,}</h4></div>''', unsafe_allow_html=True)
with col4:
    st.markdown(f'''<div class="kpi-box" data-description="Measures the loss between Clicks and Messages to find technical issues in your funnel.">
        <small>Lost Potential (f9)</small><h4>{gap.get("lost_leads", "N/A")}</h4></div>''', unsafe_allow_html=True)

st.markdown("---")

# ── TABS ──
t1, t2, t3, t4 = st.tabs(["📊 Performance Strategy", "👥 Audience & Content", "🛡️ Audit & Quality", "🔮 Simulation"])

with t1:
    col_a, col_b = st.columns([2, 1])
    with col_a:
        st.markdown("#### (f11) Rating out of 10")
        bd = score.get("breakdown", {})
        if bd:
            source_df = pd.DataFrame({"Metric": ["Attraction", "Quality", "Efficiency"],
                                      "Value": [float(bd.get("attraction_ctr", 0)),
                                                float(bd.get("conversion_quality", 0)),
                                                float(bd.get("cost_efficiency", 0))]})
            chart = alt.Chart(source_df).mark_bar(size=40, color="#8b5cf6").encode(x="Metric:N", y="Value:Q")
            st.altair_chart(chart, use_container_width=True)
    with col_b:
        f1 = report.get("1_golden_seasons", {})
        st.markdown(f'''<div class="feature-card" data-description="Finds your best-performing months,based on date and clicks,Helps you plan when to spend more money for maximum profit.">
            <h4>(f1) best month</h4><b>Month {f1.get("best_month", "N/A")}</b><br><small>{f1.get("insight", "")}</small></div>''',
                    unsafe_allow_html=True)

        f10 = report.get("10_sector_bench", {})
        st.markdown(f'''<div class="feature-card" data-description="choose best campaign,based on ctr,Tells you ad is good or you need to fix it">
            <h4>(f10) Best Campaign</h4><p>Top: {f10.get("top_performer", "N/A")}</p></div>''', unsafe_allow_html=True)

with t2:
    c1, c2, c3 = st.columns(3)
    with c1:
        f2 = report.get("2_golden_profile", {})
        st.markdown(f'''<div class="feature-card" data-description="Analyzes Age and Gender,based on clicks,messages and engages,Helps you stop wasting money on people who aren't interested.">
            <h4>(f2) Best Audience</h4><p>{f2.get("gender", "N/A")} | {f2.get("age", "N/A")}</p></div>''',
                    unsafe_allow_html=True)
    with c2:
        f6 = report.get("6_ad_intent", {})
        intent_val = str(f6.get("intent_type", "N/A"))
        insight_val = str(f6.get("insight", ""))

        # استخدم النص مباشرة بدون متغيرات داخل الـ f-string لضمان عدم الكسر
        st.markdown(f'''
            <div class="feature-card" data-description="Compares Clicks to Messages to find if users are serious buyers.">
                <h4>(f6) Buyer or Browser</h4>
                <b>{intent_val}</b><br>
                <small>{insight_val}</small>
            </div>
        ''', unsafe_allow_html=True)
    with c3:
        f5 = report.get("5_visual_funnel", {})
        st.markdown(f'''<div class="feature-card" data-description="Uses Video Plays to see if people stop watching at the start (Hook) or middle (Content),based on impressions,video_3s and video_100,Rate is 25%+. If lower, you need a more exciting start to stop people from scrolling">
            <h4>(f5) Video Hook Power</h4><p>Hook: {f5.get("hook_rate", "N/A")}</p></div>''', unsafe_allow_html=True)

with t3:
    c_a, c_b, c_c = st.columns(3)
    with c_a:
        f4 = report.get("4_waste_detector", {})
        bad_list = ", ".join(f4.get("bad_campaigns", []))  # تحويل القائمة لنص

        st.markdown(f'''
                <div class="feature-card" data-description="Failing campaigns: {bad_list if bad_list else 'None'}">
                    <h4>(f4) Money Saver</h4>
                    <p>Waste Count: {f4.get("waste_incidents", 0)}</p>
                    <small style="color:#ff4b4b;">{bad_list}...</small> 
                </div>
            ''', unsafe_allow_html=True)
    with c_b:
        gap_data = report.get("9_click_gap", {})
        lost_val = gap_data.get("lost_leads", 0)
        total_val = gap_data.get("total_clicks", 0)

        # تنسيق الأرقام بفاصلة الألوف
        result_text = f"{lost_val:,}  /  {total_val:,}"

        # عرض الميزة بنفس الكارد والستاينق والوصوفات المعتمدة عندك
        st.markdown(
            f'''
            <div class="feature-card" data-description="Measures the loss between Clicks and Messages to find technical issues in your funnel.">
                <h4>(f9) Click Gap</h4>
                <p style="font-size: 1.8rem; font-weight: 700; margin-top: 10px;">{result_text}</p>
            </div>
            ''',
            unsafe_allow_html=True
        )



    with c_c:
        f8 = report.get("8_ad_fatigue", {})
        st.markdown(f'''<div class="feature-card" data-description="Alerts you when people get bored of seeing the same ad,based on cts and unique_ctr,Tells you exactly when to change your photo or video before it becomes too expensive.">
            <h4>(f8) Ad Fatigue</h4><p>{"🔥 Burned" if f8.get("is_burned") else "✅ Stable"}</p></div>''',
                    unsafe_allow_html=True)

with t4:
    st.markdown("### (f3) Future Predictor")

    # السلايدر الذي يغير الميزانية
    budget_val = st.slider("Target Budget ($)", 100, 50000, 2000, step=100)

    # الحصول على ملف الداتا الحالي لإعادة المحاكاة بناءً عليه
    active_id = st.session_state.get("intel_trigger_metric_id")

    if active_id:
        try:
            # من الضروري إرسال الـ budget_val الجديد للـ API في كل مرة يتحرك فيها السلايدر
            sim_resp = requests.post(
                f"{API_BASE}/engine/simulate",
                headers=_auth_headers(),
                json={
                    "metric_id": str(active_id),
                    "budget": budget_val  # نرسل القيمة المختارة من السلايدر
                },
                timeout=10
            )

            if sim_resp.status_code == 200:
                f3_data = sim_resp.json()
                expected_messages = f3_data.get('forecast', {}).get('expected_messages', 'N/A')
                insight = f3_data.get('insight', '')
            else:
                expected_messages = "Error"
                insight = "API failed to calculate."
        except:
            expected_messages = "Connection Error"
            insight = "Check backend server."

    # عرض النتيجة
    st.markdown(f"""
        <div class="feature-card" data-description="Uses Budget and Avg CPL to predict future results and help you scale safely." style="text-align:center; padding:40px;">
            <h1 style="color:#ffffff;">{expected_messages}</h1>
            <p style="color:#d946ef; font-size:20px;">Expected Messages</p>
            <p>💡 {insight}</p>
        </div>""", unsafe_allow_html=True)

st.markdown("<br><hr><p style='text-align:center;color:#94a3b8;'>SYSTEM VERSION 5.0 | AD-AGENCY ANALYZER</p>",
            unsafe_allow_html=True)