"""Brand Defaults: view and edit preferred brand per product type."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent.parent))

import streamlit as st
import pandas as pd

st.set_page_config(page_title="Brand Defaults - Valve ERP", layout="wide")

from app.components.theme import init_theme
from app.components.auth import check_auth, require_role
from app.components.sidebar import render_sidebar
from app.services import brand_defaults_service, product_service

init_theme()
check_auth()
require_role("admin", "manager")
render_sidebar()

st.title("Brand Defaults")
st.caption(
    "Preferred brand for each product type when the BOQ description doesn't specify one."
)

# Load data
defaults = brand_defaults_service.load_defaults()
all_brands = product_service.get_distinct_brands()

# Search filter
search = st.text_input("Search type family...", key="brand_default_search")

# Build DataFrame
data = [
    {"Type Family": k, "Default Brand": v}
    for k, v in sorted(defaults.items())
]
if search:
    data = [d for d in data if search.lower() in d["Type Family"].lower()]

st.caption(f"Showing {len(data)} of {len(defaults)} entries")

if data:
    df = pd.DataFrame(data)

    edited_df = st.data_editor(
        df,
        key="brand_defaults_editor",
        use_container_width=True,
        hide_index=True,
        num_rows="fixed",
        column_config={
            "Type Family": st.column_config.TextColumn(
                "Type Family", disabled=True, width="large"
            ),
            "Default Brand": st.column_config.SelectboxColumn(
                "Default Brand", options=all_brands, width="medium"
            ),
        },
    )

    if st.button("Save Defaults", type="primary"):
        updated = dict(defaults)
        for _, row in edited_df.iterrows():
            updated[row["Type Family"]] = row["Default Brand"]
        brand_defaults_service.save_defaults(updated)
        st.toast("Brand defaults saved")
        st.rerun()
else:
    st.info("No entries match your search.")

# Add new default
st.divider()
with st.expander("Add New Default"):
    with st.form("add_default_form"):
        col1, col2 = st.columns(2)
        with col1:
            new_type = st.text_input("Type Family")
        with col2:
            new_brand = st.selectbox(
                "Brand", all_brands, key="new_default_brand"
            )

        submitted = st.form_submit_button("Add Default")
        if submitted:
            if not new_type:
                st.error("Type Family is required.")
            elif new_type in defaults:
                st.warning(
                    f"'{new_type}' already exists. Edit it in the table above."
                )
            else:
                defaults[new_type] = new_brand
                brand_defaults_service.save_defaults(defaults)
                st.toast(f"Added default: {new_type} -> {new_brand}")
                st.rerun()
