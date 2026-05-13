"""
Admin panel – client & user management.
Only accessible to users with role == 'admin'.
"""

import uuid
import streamlit as st
import requests

API_BASE = "http://localhost:8000"


def _auth_headers(idem_key: str | None = None):
    h = {"Authorization": f"Bearer {st.session_state.get('token', '')}"}
    if idem_key:
        h["Idempotency-Key"] = idem_key
    return h


def _safe_detail(resp):
    try:
        return resp.json().get("detail", resp.text)
    except Exception:
        return resp.text or f"HTTP {resp.status_code}"


# ── Guards ────────────────────────────────────────────────────────────────────
if not st.session_state.get("token"):
    st.warning("⚠️ Please sign in first — use the **Home** page in the sidebar.")
    st.stop()

if st.session_state.get("user_role") != "admin":
    st.error("🚫 This page is for agency admins only.")
    st.stop()

# ── Session state defaults (idempotency keys per form) ───────────────────────
for k, v in [
    ("admin_idem_client",  str(uuid.uuid4())),
    ("admin_idem_invite",  str(uuid.uuid4())),
    ("admin_idem_access",  str(uuid.uuid4())),
]:
    if k not in st.session_state:
        st.session_state[k] = v

# ── Page ──────────────────────────────────────────────────────────────────────
import sys, os; sys.path.append(os.path.dirname(os.path.dirname(__file__)))
from style import inject_custom_css
inject_custom_css(st.session_state.get('is_dark', True))
st.title("⚙️ Admin Panel")
st.caption("Agency admin workspace")

tab_clients, tab_users, tab_access = st.tabs(["🏢 Clients", "👥 Team Members", "🔑 Client Access"])


# ═══════════════════════════════════════════════════════════════════════════════
# TAB 1 — CLIENTS
# ═══════════════════════════════════════════════════════════════════════════════
with tab_clients:
    st.subheader("Your clients")

    clients_resp = requests.get(f"{API_BASE}/clients/", headers=_auth_headers(), timeout=10)
    clients = clients_resp.json() if clients_resp.status_code == 200 else []

    if clients:
        for c in clients:
            col_name, col_ind, col_id = st.columns([3, 2, 4])
            with col_name:
                st.markdown(f"**{c['name']}**")
            with col_ind:
                st.caption(c.get("industry") or "—")
            with col_id:
                st.caption(f"ID: `{c['id']}`")
                if st.button("Select as active client", key=f"sel_{c['id']}"):
                    st.session_state["client_id"]   = c["id"]
                    st.session_state["client_name"] = c["name"]
                    st.success(f"✅ Active client set to **{c['name']}**. Navigate to the Dashboard page.")
        st.divider()
    else:
        st.info("No clients yet. Create one below.")

    with st.expander("➕ Add new client", expanded=not bool(clients)):
        agency_id    = st.session_state.get("agency_id")
        new_name     = st.text_input("Client name *", placeholder="e.g. Nike Egypt", key="new_client_name")
        new_industry = st.text_input("Industry (optional)", placeholder="e.g. Sportswear", key="new_client_ind")

        if st.button("Create client →", type="primary"):
            if not new_name.strip():
                st.error("Client name is required.")
            elif not agency_id:
                st.error("Agency ID missing from session. Please sign out and sign in again.")
            else:
                resp = requests.post(
                    f"{API_BASE}/clients/",
                    headers=_auth_headers(st.session_state["admin_idem_client"]),
                    json={"name": new_name.strip(), "industry": new_industry.strip() or None,
                          "agency_id": agency_id},
                    timeout=10,
                )
                replayed = resp.headers.get("X-Idempotency-Replayed") == "true"
                if resp.status_code == 201:
                    if replayed:
                        st.info("ℹ️ Client already created — no duplicate was made.")
                    else:
                        st.success(f"Client **{new_name}** created!")
                        st.session_state["admin_idem_client"] = str(uuid.uuid4())
                    st.rerun()
                else:
                    st.error(f"Failed: {_safe_detail(resp)}")


# ═══════════════════════════════════════════════════════════════════════════════
# TAB 2 — TEAM MEMBERS
# ═══════════════════════════════════════════════════════════════════════════════
with tab_users:
    st.subheader("Team members")

    # ── Fetch current members ─────────────────────────────────────────────────
    members_resp = requests.get(f"{API_BASE}/users/agency-members", headers=_auth_headers(), timeout=10)
    members = members_resp.json() if members_resp.status_code == 200 else []

    if members:
        st.markdown("#### Current team")
        for m in members:
            is_owner = m.get("is_agency_owner", False)
            col_name, col_role, col_change, col_remove = st.columns([3, 2, 3, 2])

            with col_name:
                owner_badge = " 👑" if is_owner else ""
                st.markdown(f"**{m['username']}**{owner_badge}")
                st.caption(m["email"])

            with col_role:
                badge = "🔴 admin" if m["role"] == "admin" else "🔵 member"
                st.markdown(badge)

            with col_change:
                if is_owner:
                    st.caption("Protected — sole admin")
                elif m["id"] == str(st.session_state.get("user_id")):
                    st.caption("(you)")
                else:
                    new_role = "member" if m["role"] == "admin" else "admin"
                    label = f"⬇️ Demote to member" if m["role"] == "admin" else "⬆️ Promote to admin"
                    if st.button(label, key=f"role_{m['id']}"):
                        r = requests.patch(
                            f"{API_BASE}/users/{m['id']}/role",
                            headers=_auth_headers(),
                            json={"role": new_role},
                            timeout=10,
                        )
                        if r.status_code == 200:
                            st.success(f"Role updated to **{new_role}**.")
                            st.rerun()
                        else:
                            st.error(_safe_detail(r))

            with col_remove:
                if is_owner:
                    st.caption("—")
                elif m["id"] == str(st.session_state.get("user_id")):
                    st.caption("—")
                else:
                    if st.button("🗑 Remove", key=f"del_{m['id']}"):
                        r = requests.delete(
                            f"{API_BASE}/users/{m['id']}",
                            headers=_auth_headers(),
                            timeout=10,
                        )
                        if r.status_code == 204:
                            st.success("Member removed.")
                            st.rerun()
                        else:
                            st.error(_safe_detail(r))
        st.divider()
    else:
        st.info("No members found.")

    # ── Invite new member ─────────────────────────────────────────────────────
    with st.container(border=True):
        st.markdown("##### ➕ Invite new member")
        inv_username = st.text_input("Username", key="inv_un")
        inv_email    = st.text_input("Email", key="inv_em")
        inv_password = st.text_input(
            "Temporary password", type="password",
            placeholder="Min 8 chars + special char (@$!%*?&)", key="inv_pw",
        )
        inv_role = st.selectbox(
            "Role", ["member", "admin"], key="inv_role",
            help="admin = full agency access. member = only assigned clients.",
        )

        if st.button("Send invite →", type="primary"):
            errors = []
            if not inv_username.strip(): errors.append("Username required.")
            if not inv_email.strip():    errors.append("Email required.")
            if len(inv_password) < 8 or not any(c in inv_password for c in "@$!%*?&"):
                errors.append("Password must be ≥8 chars and contain a special character.")
            if errors:
                for e in errors: st.error(e)
            else:
                resp = requests.post(
                    f"{API_BASE}/users/agency-invite",
                    headers=_auth_headers(st.session_state["admin_idem_invite"]),
                    json={"username": inv_username.strip(), "email": inv_email.strip(),
                          "password": inv_password, "role": inv_role},
                    timeout=10,
                )
                replayed = resp.headers.get("X-Idempotency-Replayed") == "true"
                if resp.status_code == 201:
                    if replayed:
                        st.info("ℹ️ Invite already sent — no duplicate was created.")
                    else:
                        st.success(f"✅ **{inv_username}** invited as `{inv_role}`!")
                        st.session_state["admin_idem_invite"] = str(uuid.uuid4())
                    st.rerun()
                else:
                    st.error(f"Failed: {_safe_detail(resp)}")

    st.divider()
    st.markdown("""
    #### Role permissions

    | Permission | `admin` | `member` |
    |---|:---:|:---:|
    | Create / view all clients | ✅ | ❌ |
    | Upload metric files | ✅ | ✅ (assigned clients only) |
    | Run dashboard queries | ✅ | ✅ (assigned clients only) |
    | Invite / remove team members | ✅ | ❌ |
    | Run competitor analysis | ✅ | ✅ |
    | Save AI analyses | ✅ | ✅ (assigned clients only) |
    """)


# ═══════════════════════════════════════════════════════════════════════════════
# TAB 3 — CLIENT ACCESS
# ═══════════════════════════════════════════════════════════════════════════════
with tab_access:
    st.subheader("Grant / revoke client access")
    st.caption("Control which team members can see which clients.")

    # Fetch clients and members in parallel for the dropdowns
    clients_resp  = requests.get(f"{API_BASE}/clients/", headers=_auth_headers(), timeout=10)
    clients_list  = clients_resp.json() if clients_resp.status_code == 200 else []

    members_resp2 = requests.get(f"{API_BASE}/users/agency-members", headers=_auth_headers(), timeout=10)
    members_list  = members_resp2.json() if members_resp2.status_code == 200 else []

    # Filter out admins — they have full access by default; only members need explicit grants
    non_admin_members = [m for m in members_list if m["role"] != "admin"]

    if not clients_list:
        st.info("Create clients first (Clients tab).")
    elif not non_admin_members:
        st.info("No non-admin members yet. Invite members first (Team Members tab).")
    else:
        client_map  = {c["name"]: c["id"] for c in clients_list}
        member_map  = {f"{m['username']} ({m['email']})": m["id"] for m in non_admin_members}

        col_c, col_m = st.columns(2)
        with col_c:
            chosen_client_name = st.selectbox("Client", list(client_map.keys()), key="ac_client")
        with col_m:
            chosen_member_label = st.selectbox("Member", list(member_map.keys()), key="ac_member")

        chosen_client_id = client_map[chosen_client_name]
        chosen_member_id = member_map[chosen_member_label]

        col_grant, col_revoke = st.columns(2)
        with col_grant:
            if st.button("✅ Grant access", width="stretch", type="primary"):
                resp = requests.post(
                    f"{API_BASE}/clients/{chosen_client_id}/access",
                    headers=_auth_headers(st.session_state["admin_idem_access"]),
                    json={"user_id": chosen_member_id, "client_id": chosen_client_id},
                    timeout=10,
                )
                replayed = resp.headers.get("X-Idempotency-Replayed") == "true"
                if resp.status_code in (200, 201):
                    if replayed:
                        st.info("ℹ️ Access already granted.")
                    else:
                        st.success(f"Access granted to **{chosen_member_label}** for **{chosen_client_name}**.")
                        st.session_state["admin_idem_access"] = str(uuid.uuid4())
                else:
                    st.error(f"Failed: {_safe_detail(resp)}")

        with col_revoke:
            if st.button("🚫 Revoke access", width="stretch"):
                resp = requests.delete(
                    f"{API_BASE}/clients/{chosen_client_id}/access/{chosen_member_id}",
                    headers=_auth_headers(),
                    timeout=10,
                )
                if resp.status_code == 204:
                    st.success(f"Access revoked for **{chosen_member_label}** on **{chosen_client_name}**.")
                else:
                    st.error(f"Failed: {_safe_detail(resp)}")
