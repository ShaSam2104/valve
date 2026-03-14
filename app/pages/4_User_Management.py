"""User Management: Admin-only CRUD for users."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent.parent))

import streamlit as st
import pandas as pd

st.set_page_config(page_title="User Management - Valve ERP", layout="wide")

from app.components.theme import init_theme
from app.components.auth import check_auth, require_role
from app.components.sidebar import render_sidebar
from app.services import auth_service

init_theme()
check_auth()
require_role("admin")
render_sidebar()

st.title("User Management")

# ── User List ─────────────────────────────────────────────────────────────────

users = auth_service.list_users()

if users:
    df = pd.DataFrame(users)
    display_cols = [
        "id", "username", "display_name", "role", "is_active", "created_at",
    ]
    df_display = df[display_cols].copy()
    df_display.columns = [
        "ID", "Username", "Display Name", "Role", "Active", "Created",
    ]
    df_display["Active"] = df_display["Active"].astype(bool)

    edited_df = st.data_editor(
        df_display,
        key="users_table",
        use_container_width=True,
        hide_index=True,
        num_rows="fixed",
        column_config={
            "ID": st.column_config.NumberColumn(
                "ID", disabled=True, width="small"
            ),
            "Username": st.column_config.TextColumn(
                "Username", disabled=True, width="medium"
            ),
            "Display Name": st.column_config.TextColumn(
                "Display Name", width="medium"
            ),
            "Role": st.column_config.SelectboxColumn(
                "Role", options=["admin", "manager", "user"], width="small"
            ),
            "Active": st.column_config.CheckboxColumn("Active", width="small"),
            "Created": st.column_config.TextColumn(
                "Created", disabled=True, width="medium"
            ),
        },
    )

    if st.button("Save Changes", type="primary"):
        changes = 0
        for i, row in edited_df.iterrows():
            orig = df_display.iloc[i]
            updates = {}
            if row["Display Name"] != orig["Display Name"]:
                updates["display_name"] = row["Display Name"]
            if row["Role"] != orig["Role"]:
                updates["role"] = row["Role"]
            if row["Active"] != orig["Active"]:
                updates["is_active"] = 1 if row["Active"] else 0
            if updates:
                auth_service.update_user(int(row["ID"]), updates)
                changes += 1
        if changes:
            st.toast(f"Updated {changes} user(s)")
            st.rerun()
        else:
            st.info("No changes detected")

# ── Reset Password ────────────────────────────────────────────────────────────

st.divider()
st.subheader("Reset Password")
col1, col2 = st.columns(2)
with col1:
    user_options = [
        f"{u['username']} ({u['display_name']})" for u in users
    ]
    selected_user = st.selectbox(
        "Select user", user_options, key="reset_user"
    )
with col2:
    new_password = st.text_input(
        "New password", type="password", key="reset_pw"
    )

if st.button("Reset Password"):
    if not new_password:
        st.error("Please enter a new password.")
    else:
        user_idx = user_options.index(selected_user)
        auth_service.reset_password(users[user_idx]["id"], new_password)
        st.toast(f"Password reset for {users[user_idx]['username']}")

# ── Add User ──────────────────────────────────────────────────────────────────

st.divider()
with st.expander("Add New User"):
    with st.form("add_user_form"):
        col1, col2 = st.columns(2)
        with col1:
            new_username = st.text_input("Username")
            new_display_name = st.text_input("Display Name")
        with col2:
            new_pw = st.text_input(
                "Password", type="password", key="new_user_pw"
            )
            new_pw_confirm = st.text_input(
                "Confirm Password", type="password", key="new_user_pw2"
            )

        new_role = st.selectbox(
            "Role", ["user", "manager", "admin"], key="new_user_role"
        )

        submitted = st.form_submit_button("Create User")
        if submitted:
            if not new_username or not new_display_name or not new_pw:
                st.error("All fields are required.")
            elif new_pw != new_pw_confirm:
                st.error("Passwords do not match.")
            else:
                try:
                    auth_service.create_user(
                        new_username, new_display_name, new_pw, new_role
                    )
                    st.toast(f"User '{new_username}' created")
                    st.rerun()
                except Exception as e:
                    st.error(f"Failed to create user: {e}")
