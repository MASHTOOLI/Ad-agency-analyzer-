import streamlit as st
import os
import requests

# ── API config ─────────────────────────────────────────────────────────────────
API_BASE = "http://localhost:8000"


def _auth_headers() -> dict:
    return {"Authorization": f"Bearer {st.session_state.get('token', '')}"}


st.set_page_config(
    page_title="Ad-Agency Analyzer",
    page_icon="🔬",
    layout="wide",
    initial_sidebar_state="expanded",
)

if "is_dark" not in st.session_state:
    st.session_state.is_dark = True

from style import inject_custom_css
inject_custom_css(st.session_state.is_dark)

# ── Theme ──────────────────────────────────────────────────────────────────────
_, col_toggle = st.columns([8.5, 1.5])
with col_toggle:
    dark_label = "☀️ Light Mode" if st.session_state.is_dark else "🌙 Dark Mode"
    if st.button(dark_label, width="stretch"):
        st.session_state.is_dark = not st.session_state.is_dark
        st.rerun()


# ── Session state ──────────────────────────────────────────────────────────────
for k, v in [
    ("logged_in", False), ("analysis_done", False),
    ("analysis_data", None), ("saved", False),
    ("token", None), ("user_id", None), ("user_role", None), ("agency_id", None),
    ("client_id", None), ("client_name", None),
]:
    if k not in st.session_state:
        st.session_state[k] = v


# ── Helpers ────────────────────────────────────────────────────────────────────
def check_credentials(email: str, password: str) -> bool:
    resp = requests.post(
        f"{API_BASE}/users/login",
        data={"username": email.strip(), "password": password},
        timeout=10,
    )
    if resp.status_code == 200:
        st.session_state["token"] = resp.json()["access_token"]
        me = requests.get(f"{API_BASE}/users/me", headers=_auth_headers(), timeout=5)
        if me.status_code == 200:
            me_data = me.json()
            st.session_state["user_id"]   = me_data.get("id")
            st.session_state["user_role"] = me_data.get("role", "member")
            st.session_state["agency_id"] = me_data.get("agency_id")
        return True
    return False


def fetch_my_clients() -> list[dict]:
    resp = requests.get(f"{API_BASE}/clients/", headers=_auth_headers(), timeout=10)
    return resp.json() if resp.status_code == 200 else []


def _safe_detail(resp) -> str:
    try:
        return resp.json().get("detail", resp.text)
    except Exception:
        return resp.text or f"HTTP {resp.status_code}"


# ══════════════════════════════════════════════════════════════════════════════
# PAGE A — SIGN IN / SIGN UP
# ══════════════════════════════════════════════════════════════════════════════
if not st.session_state.logged_in:

    st.markdown("## 🔬 Ad-Agency Analyzer")
    st.markdown("##### AI Agency Intelligence Platform")
    st.divider()

    tab_login, tab_signup = st.tabs(["Sign in", "Create account"])

    # ── Sign In ───────────────────────────────────────────────────────────────
    with tab_login:
        st.markdown("### Sign in")
        li_email    = st.text_input("Email", placeholder="you@agency.com", key="li_email")
        li_password = st.text_input("Password", type="password", placeholder="••••••••", key="li_pass")

        col_btn, _ = st.columns([3, 1])
        with col_btn:
            if st.button("Sign in →", width="stretch", type="primary", key="btn_login"):
                with st.spinner("Signing in…"):
                    ok = check_credentials(li_email, li_password)
                if ok:
                    st.session_state.logged_in = True
                    st.rerun()
                else:
                    st.error("Incorrect email or password.")

    # ── Create Account ────────────────────────────────────────────────────────
    with tab_signup:
        st.markdown("### Create account")
        st.caption("Register your agency and admin account in one step")

        with st.container(border=True):
            st.markdown("**Agency details**")
            su_agency_name  = st.text_input("Agency name", placeholder="e.g. Acme Media Agency", key="su_agency")
            su_subscription = st.selectbox("Subscription plan", ["free", "pro", "enterprise"], key="su_sub")

        with st.container(border=True):
            st.markdown("**Admin account**")
            su_username = st.text_input("Username", placeholder="john_doe", key="su_username")
            su_email    = st.text_input("Email", placeholder="you@agency.com", key="su_email")
            su_password = st.text_input(
                "Password", type="password",
                placeholder="Min 8 chars + special character (@$!%*?&)",
                key="su_pass",
            )

        col_reg, _ = st.columns([3, 1])
        with col_reg:
            if st.button("Create account →", width="stretch", type="primary", key="btn_signup"):
                errors = []
                if not su_agency_name.strip(): errors.append("Agency name is required.")
                if not su_username.strip():    errors.append("Username is required.")
                if not su_email.strip():       errors.append("Email is required.")
                if len(su_password) < 8 or not any(c in su_password for c in "@$!%*?&"):
                    errors.append("Password must be ≥8 chars and contain a special character (@$!%*?&).")

                if errors:
                    for e in errors:
                        st.error(e)
                else:
                    with st.spinner("Creating your agency…"):
                        agency_resp = requests.post(
                            f"{API_BASE}/agencies/",
                            json={"name": su_agency_name.strip(), "subscription": su_subscription},
                            timeout=10,
                        )

                    if agency_resp.status_code != 201:
                        st.error(f"Agency creation failed ({agency_resp.status_code}): {_safe_detail(agency_resp)}")
                        st.code(agency_resp.text, language="text")
                    else:
                        agency_id = agency_resp.json()["id"]

                        with st.spinner("Creating your admin account…"):
                            user_resp = requests.post(
                                f"{API_BASE}/users/register",
                                json={
                                    "email":     su_email.strip(),
                                    "username":  su_username.strip(),
                                    "password":  su_password,
                                    "role":      "admin",
                                    "agency_id": agency_id,
                                },
                                timeout=10,
                            )

                        if user_resp.status_code != 201:
                            st.error(f"Registration failed ({user_resp.status_code}): {_safe_detail(user_resp)}")
                            st.code(user_resp.text, language="text")
                        else:
                            with st.spinner("Logging you in…"):
                                ok = check_credentials(su_email.strip(), su_password)
                            if ok:
                                st.session_state.logged_in = True
                                st.success("Account created! Welcome to Ad-Agency Analyzer 🎉")
                                st.rerun()
                            else:
                                st.success("Account created! Please sign in with your new credentials.")

# ══════════════════════════════════════════════════════════════════════════════
# PAGE B — HOME (post-login)
# ══════════════════════════════════════════════════════════════════════════════
else:

    col_logo, col_out = st.columns([5, 1])
    with col_logo:
        st.markdown("### 🔬 Ad-Agency Analyzer &nbsp; `AI Intelligence Platform`")
    with col_out:
        if st.button("Sign out"):
            for key in ["logged_in", "analysis_done", "analysis_data", "saved",
                        "token", "user_id", "user_role", "agency_id",
                        "client_id", "client_name"]:
                st.session_state[key] = False if key == "logged_in" else None
            st.rerun()

    # ── Client selector ───────────────────────────────────────────────────────
    if not st.session_state.get("client_id"):
        st.divider()
        st.markdown("### Select a client to continue")
        with st.spinner("Loading your clients…"):
            clients = fetch_my_clients()
        if not clients:
            st.warning("No clients found. Go to **⚙️ Admin** in the sidebar to create one first.")
            st.stop()
        client_map = {c["name"]: c["id"] for c in clients}
        chosen = st.selectbox("Which client are you working on?", list(client_map.keys()))
        if st.button("Continue →", type="primary"):
            st.session_state["client_id"]   = client_map[chosen]
            st.session_state["client_name"] = chosen
            st.rerun()
        st.stop()

    # ── Welcome screen ────────────────────────────────────────────────────────
    st.divider()
    client_name = st.session_state.get("client_name", "—")
    st.markdown(f"## 👋 Welcome back — working on **{client_name}**")
    st.markdown("Use the **sidebar** to navigate between modules:")

    c1, c2, c3 = st.columns(3)
    with c1:
        with st.container(border=True):
            st.markdown("### 🌌 Dashboard")
            st.markdown("Upload Meta Ads CSV files and run N-dimensional queries, cube analysis, and time-series trends.")
    with c2:
        with st.container(border=True):
            st.markdown("### 🔬 Competitor Analysis")
            st.markdown("Enter a competitor Facebook URL to generate an AI pitch strategy.")
    with c3:
        with st.container(border=True):
            st.markdown("### ⚙️ Admin")
            st.markdown("Create clients, invite team members, and control who has access to what.")

    if st.session_state.get("user_role") == "admin":
        st.info("💡 **Admin tip:** If this is your first time, go to ⚙️ Admin → Clients tab to create your first client.")

    st.divider()
    if st.button("🔄 Switch client"):
        st.session_state["client_id"]   = None
        st.session_state["client_name"] = None
        st.rerun()