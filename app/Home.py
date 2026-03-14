"""Home page: login + dashboard."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

import streamlit as st

st.set_page_config(
    page_title="Valve ERP",
    layout="wide",
    initial_sidebar_state="expanded",
)

from app.db.migrations import run_migrations
from app.components.theme import init_theme
from app.components.auth import check_auth
from app.components.sidebar import render_sidebar
from app.services import product_service

# Run migrations on first load
if "migrations_done" not in st.session_state:
    run_migrations()
    st.session_state.migrations_done = True

# Theme first (injects CSS), then auth, then sidebar
init_theme()
check_auth()
render_sidebar()

# Dashboard
st.title("Dashboard")

stats = product_service.get_product_stats()

col1, col2, col3, col4 = st.columns(4)
with col1:
    st.metric("Total Products", f"{stats['total_products']:,}")
with col2:
    st.metric("Brands", stats["total_brands"])
with col3:
    st.metric("Type Families", stats["total_types"])
with col4:
    st.metric("Missing MRP", stats["no_mrp"])

st.divider()

# Quick actions
st.subheader("Quick Actions")
col1, col2, col3 = st.columns(3)
with col1:
    if st.button("Process BOQ", use_container_width=True, type="primary"):
        st.switch_page("pages/1_BOQ_Processing.py")
with col2:
    if st.button("View Products", use_container_width=True):
        st.switch_page("pages/2_Products.py")
with col3:
    user = st.session_state.get("user", {})
    if user.get("role") in ("admin", "manager"):
        if st.button("Brand Defaults", use_container_width=True):
            st.switch_page("pages/3_Brand_Defaults.py")
