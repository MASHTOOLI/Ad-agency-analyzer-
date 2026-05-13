"""
Dashboard page – shares session state with the main app.py login.
All API calls use the JWT stored in st.session_state.token.
"""

import uuid
import streamlit as st
import plotly.express as px
import pandas as pd
import requests

API_BASE = "http://localhost:8000"


def _auth_headers(idem_key: str | None = None) -> dict:
    h = {"Authorization": f"Bearer {st.session_state.get('token', '')}"}
    if idem_key:
        h["Idempotency-Key"] = idem_key
    return h


# ── Guard ─────────────────────────────────────────────────────────────────────
if not st.session_state.get("token"):
    st.warning("⚠️ Please sign in first — use the **Home** page in the sidebar.")
    st.stop()

if not st.session_state.get("client_id"):
    st.warning("⚠️ No client selected — go to the **Home** page in the sidebar and select a client.")
    st.stop()

# Idempotency key for file uploads (prevents duplicate metric records)
if "dash_upload_idem_key" not in st.session_state:
    st.session_state["dash_upload_idem_key"] = str(uuid.uuid4())

# ── API helpers ───────────────────────────────────────────────────────────────

def api_upload_file(client_id, name, file):
    resp = requests.post(
        f"{API_BASE}/metrics/upload",
        headers=_auth_headers(st.session_state["dash_upload_idem_key"]),
        data={"client_id": client_id, "name": name},
        files={"file": (file.name, file.getvalue(), "application/octet-stream")},
        timeout=30,
    )
    if resp.status_code == 201:
        # Rotate key on a genuine new upload so next upload gets a fresh key
        if resp.headers.get("X-Idempotency-Replayed") != "true":
            st.session_state["dash_upload_idem_key"] = str(uuid.uuid4())
        return resp.json()
    try:
        detail = resp.json().get("detail", resp.text)
    except Exception:
        detail = resp.text or f"HTTP {resp.status_code}"
    st.error(f"Upload failed: {detail}")
    return None


def api_list_metrics(client_id):
    resp = requests.get(f"{API_BASE}/metrics/client/{client_id}", headers=_auth_headers(), timeout=10)
    return resp.json() if resp.status_code == 200 else []


def api_get_schema(metric_id):
    resp = requests.get(f"{API_BASE}/metrics/{metric_id}/schema", headers=_auth_headers(), timeout=15)
    if resp.status_code == 200:
        return resp.json()
    try:
        detail = resp.json().get("detail", resp.text)
    except Exception:
        detail = resp.text
    st.error(f"Schema detection failed: {detail}")
    return None


def api_query_cube(metric_id, dimensions, metric):
    resp = requests.post(
        f"{API_BASE}/metrics/{metric_id}/query/cube",
        headers=_auth_headers(),
        json={"dimensions": dimensions, "metric": metric},
        timeout=20,
    )
    if resp.status_code == 200:
        return resp.json()
    try:
        detail = resp.json().get("detail", resp.text)
    except Exception:
        detail = resp.text
    st.error(f"Cube query failed: {detail}")
    return None


def api_query_trends(metric_id, metric, dimensions=None, date_col=None):
    body = {"metric": metric}
    if dimensions:
        body["dimensions"] = dimensions
    if date_col:
        body["date_col"] = date_col
    resp = requests.post(
        f"{API_BASE}/metrics/{metric_id}/query/trends",
        headers=_auth_headers(),
        json=body,
        timeout=20,
    )
    if resp.status_code == 200:
        return resp.json()
    try:
        detail = resp.json().get("detail", resp.text)
    except Exception:
        detail = resp.text
    st.error(f"Trend query failed: {detail}")
    return None


def api_delete_metric(metric_id):
    resp = requests.delete(f"{API_BASE}/metrics/{metric_id}", headers=_auth_headers(), timeout=10)
    return resp.status_code == 204


# ── Page ──────────────────────────────────────────────────────────────────────
st.set_page_config(page_title="AD Deep-Dive Matrix", layout="wide")
import sys, os; sys.path.append(os.path.dirname(os.path.dirname(__file__)))
from style import inject_custom_css
inject_custom_css(st.session_state.get('is_dark', True))
st.markdown("<h1 style='text-align: center; font-size: 3rem; margin-bottom: 0;'>🌌 AD Deep-Dive Matrix</h1>", unsafe_allow_html=True)
st.markdown(f"<p style='text-align: center; color: #a1a1aa; font-size: 1.2rem; margin-bottom: 2rem;'>Client: <b>{st.session_state.get('client_name', '—')}</b></p>", unsafe_allow_html=True)
st.divider()

# ── Sidebar: upload + file selector ──────────────────────────────────────────
client_id = st.session_state["client_id"]

with st.sidebar:
    st.header("📂 Data Files")

    with st.expander("➕ Upload new file", expanded=True):
        uploaded_file = st.file_uploader("Meta Ads Report (CSV / XLSX)", type=["csv", "xlsx"])
        upload_label  = st.text_input("Label", placeholder="e.g. Q1 2025 Meta Ads")
        if st.button("Upload →", type="primary", width="stretch"):
            if not uploaded_file:
                st.warning("Choose a file first.")
            elif not upload_label.strip():
                st.warning("Give this upload a name.")
            else:
                with st.spinner("Uploading…"):
                    result = api_upload_file(client_id, upload_label.strip(), uploaded_file)
                if result:
                    st.success("Uploaded!")
                    st.session_state["selected_metric_id"] = result["id"]
                    st.session_state.pop("cached_schema", None)
                    st.rerun()

    st.divider()
    metric_files = api_list_metrics(client_id)

    if not metric_files:
        st.info("No files uploaded yet for this client.")
    else:
        file_options = {f"{r['name']} ({r['uploaded_at'][:10]})": r["id"] for r in metric_files}
        selected_label = st.selectbox("Select file", list(file_options.keys()))
        selected_metric_id = file_options[selected_label]

        if st.button("Use this file →", width="stretch"):
            st.session_state["selected_metric_id"] = selected_metric_id
            st.session_state.pop("cached_schema", None)
            st.rerun()

        if st.button("🗑 Delete selected", width="stretch"):
            if api_delete_metric(selected_metric_id):
                st.success("Deleted.")
                st.session_state.pop("selected_metric_id", None)
                st.session_state.pop("cached_schema", None)
                st.rerun()

# ── Main panel ────────────────────────────────────────────────────────────────
active_metric_id = st.session_state.get("selected_metric_id")

if not active_metric_id:
    st.info("⬅ Upload or select a file from the sidebar to begin.")
    st.stop()

# Cache schema per file
if "cached_schema" not in st.session_state or st.session_state.get("schema_for") != active_metric_id:
    with st.spinner("Detecting column schema…"):
        schema = api_get_schema(active_metric_id)
    if not schema:
        st.stop()
    st.session_state["cached_schema"] = schema
    st.session_state["schema_for"]    = active_metric_id
else:
    schema = st.session_state["cached_schema"]

dimensions_available = schema.get("dimensions", [])
metrics_available    = schema.get("metrics", [])
dates_available      = schema.get("dates", [])

if not metrics_available or not dimensions_available:
    st.error("Could not find suitable metrics or dimensions in this file.")
    st.stop()

with st.expander("📋 Detected columns"):
    c1, c2, c3 = st.columns(3)
    with c1:
        st.markdown("**Dimensions**"); st.write(dimensions_available)
    with c2:
        st.markdown("**Metrics**"); st.write(metrics_available)
    with c3:
        st.markdown("**Dates**"); st.write(dates_available or ["None"])

st.subheader("Build Your Audience Micro-Segment")
col1, col2 = st.columns([2, 1])
with col1:
    selected_dims = st.multiselect(
        "Drill-Down Dimensions (order matters):", dimensions_available,
        default=dimensions_available[:2] if len(dimensions_available) > 1 else dimensions_available[:1],
    )
with col2:
    selected_metric = st.selectbox("Metric to Measure:", metrics_available)

st.divider()
tab1, tab2 = st.tabs(["🎯 Micro-Segment Analysis", "📈 Time Trends"])

# ── TAB 1 ─────────────────────────────────────────────────────────────────────
with tab1:
    if not selected_dims:
        st.info("Select at least one dimension above.")
    else:
        with st.spinner("Querying…"):
            cube_rows = api_query_cube(active_metric_id, selected_dims, selected_metric)
        if cube_rows is None:
            st.stop()

        cube_df = pd.DataFrame(cube_rows)
        cube_df[selected_metric] = cube_df[selected_metric].fillna(0)
        cube_df = cube_df[cube_df[selected_metric] > 0]

        if cube_df.empty:
            st.warning("No data returned.")
        elif len(selected_dims) == 1:
            fig = px.bar(cube_df, x=selected_dims[0], y=selected_metric,
                         title=f"{selected_metric} by {selected_dims[0]}", text_auto=".2s", color=selected_metric, color_continuous_scale="Purples")
            fig.update_layout(
                template="plotly_dark" if st.session_state.get("is_dark", True) else "plotly_white",
                paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                font=dict(family="Plus Jakarta Sans", size=14),
                margin=dict(l=20, r=20, t=60, b=20)
            )
            st.plotly_chart(fig, use_container_width=True)
        else:
            chart_style = st.radio("Layout:", ["🔲 Treemap", "🌊 Parallel Flow", "🎯 Sunburst"], horizontal=True)
            if "Treemap" in chart_style:
                fig = px.treemap(cube_df, path=selected_dims, values=selected_metric,
                                 color=selected_metric, color_continuous_scale="Purples",
                                 title=f"Hierarchical: {selected_metric}")
                fig.update_traces(textinfo="label+value", marker=dict(cornerradius=5))
            elif "Parallel" in chart_style:
                fig = px.parallel_categories(cube_df, dimensions=selected_dims,
                                             color=selected_metric, color_continuous_scale="Purples")
            else:
                fig = px.sunburst(cube_df, path=selected_dims, values=selected_metric,
                                  color=selected_metric, color_continuous_scale="Purples",
                                  title=f"Radial: {selected_metric}")
                fig.update_traces(textinfo="label+value")
            
            fig.update_layout(
                template="plotly_dark" if st.session_state.get("is_dark", True) else "plotly_white",
                paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                font=dict(family="Plus Jakarta Sans", size=14),
                margin=dict(l=20, r=20, t=60, b=20)
            )
            st.plotly_chart(fig, use_container_width=True)

        with st.expander("View Data Table"):
            st.dataframe(cube_df, use_container_width=True)

# ── TAB 2 ─────────────────────────────────────────────────────────────────────
with tab2:
    if not dates_available:
        st.info("No date columns detected.")
    else:
        t1, t2 = st.columns(2)
        with t1:
            trend_metric = st.selectbox("Metric:", metrics_available, key="trend_metric")
        with t2:
            date_pick = st.selectbox("Date column:", ["Auto"] + dates_available, key="date_pick")
            date_col  = None if date_pick == "Auto" else date_pick

        trend_dims = st.multiselect("Break down by (optional):", dimensions_available, key="trend_dims")

        with st.spinner("Fetching trends…"):
            trend_rows = api_query_trends(active_metric_id, trend_metric, trend_dims or None, date_col)

        if trend_rows:
            trend_df = pd.DataFrame(trend_rows)
            if trend_dims:
                color_col = trend_dims[0] if len(trend_dims) == 1 else "_group"
                if len(trend_dims) > 1:
                    trend_df["_group"] = trend_df[trend_dims].astype(str).agg(" | ".join, axis=1)
                fig_time = px.line(trend_df, x="year_month", y=trend_metric,
                                   color=color_col, markers=True, line_shape="spline",
                                   title=f"Monthly {trend_metric} by {' + '.join(trend_dims)}")
                fig_time.update_traces(line=dict(width=3), marker=dict(size=8))
            else:
                fig_time = px.line(trend_df, x="year_month", y=trend_metric,
                                   markers=True, line_shape="spline",
                                   title=f"Monthly {trend_metric} (Total)",
                                   color_discrete_sequence=["#8b5cf6"])
                fig_time.update_traces(fill="tozeroy", fillcolor="rgba(139, 92, 246, 0.2)", line=dict(width=4), marker=dict(size=8))
            
            fig_time.update_layout(
                template="plotly_dark" if st.session_state.get("is_dark", True) else "plotly_white",
                paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                font=dict(family="Plus Jakarta Sans", size=14),
                hovermode="x unified",
                xaxis=dict(showgrid=False),
                yaxis=dict(gridcolor="rgba(255,255,255,0.1)" if st.session_state.get("is_dark", True) else "rgba(0,0,0,0.05)")
            )
            st.plotly_chart(fig_time, use_container_width=True)
            with st.expander("View Trend Table"):
                st.dataframe(trend_df, use_container_width=True)
