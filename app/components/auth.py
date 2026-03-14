"""Authentication components: login form, auth check, role guard."""

import streamlit as st
from app.services import auth_service
from app.components.theme_config import DARK, LIGHT


def check_auth():
    """Call at top of every page. Shows login form if not authenticated."""
    if "user" not in st.session_state or st.session_state.user is None:
        # Hide sidebar on login page
        st.markdown(
            """<style>
            section[data-testid="stSidebar"] { display: none !important; }
            [data-testid="stSidebarCollapsedControl"] { display: none !important; }
            </style>""",
            unsafe_allow_html=True,
        )
        _show_login_form()
        st.stop()


def require_role(*allowed_roles: str):
    """Call after check_auth() to enforce role-based access."""
    user = st.session_state.user
    if user["role"] not in allowed_roles:
        st.error("You do not have permission to access this page.")
        st.stop()


def _show_login_form():
    t = DARK if st.session_state.get("theme_dark", True) else LIGHT

    st.markdown(
        f"""<style>
        .stApp, [data-testid="stAppViewContainer"] {{
            background-color: {t['bg']} !important;
        }}
        header[data-testid="stHeader"] {{
            background-color: {t['bg']} !important;
        }}
        .login-title {{
            text-align: center;
            color: {t['text']};
            font-size: 2rem;
            font-weight: 700;
            margin-top: 60px;
            margin-bottom: 4px;
        }}
        .login-subtitle {{
            text-align: center;
            color: {t['muted']};
            font-size: 1rem;
            margin-bottom: 32px;
        }}
        [data-testid="stForm"] {{
            background-color: {t['surface']} !important;
            border: 1px solid {t['border']} !important;
            border-radius: 10px !important;
            padding: 24px !important;
            max-width: 400px;
            margin: 0 auto;
        }}
        .stTextInput input {{
            background-color: {t['bg']} !important;
            color: {t['text']} !important;
            border: 1px solid {t['border']} !important;
        }}
        .stTextInput input:focus {{
            border-color: {t['primary']} !important;
        }}
        .stTextInput label, label {{
            color: {t['text']} !important;
        }}
        .stFormSubmitButton > button {{
            background-color: {t['primary']} !important;
            color: {t['primary_fg']} !important;
            border: none !important;
            width: 100%;
        }}
        </style>""",
        unsafe_allow_html=True,
    )

    st.markdown('<div class="login-title">Valve ERP</div>', unsafe_allow_html=True)
    st.markdown(
        '<div class="login-subtitle">BOQ to Quotation System</div>',
        unsafe_allow_html=True,
    )

    col1, col2, col3 = st.columns([1, 1.2, 1])
    with col2:
        with st.form("login_form"):
            username = st.text_input("Username")
            password = st.text_input("Password", type="password")
            submitted = st.form_submit_button("Login", use_container_width=True)

            if submitted:
                if not username or not password:
                    st.error("Please enter both username and password.")
                else:
                    user = auth_service.authenticate(username, password)
                    if user:
                        st.session_state.user = user
                        st.rerun()
                    else:
                        st.error("Invalid username or password.")
