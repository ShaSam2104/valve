"""Data Management: reimport Master CSV and brand_defaults.json."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent.parent))

import streamlit as st
import pandas as pd

st.set_page_config(page_title="Data Management - Valve ERP", layout="wide")

from app.components.theme import init_theme
from app.components.auth import check_auth, require_role
from app.components.sidebar import render_sidebar
from app.services import data_service, product_service

init_theme()
check_auth()
require_role("admin")
render_sidebar()

st.title("Data Management")
st.caption("Replace product catalog or brand defaults with a new file.")

# ── Master CSV Reimport ───────────────────────────────────────────────────────

st.subheader("Product Catalog (Master CSV)")

current_stats = product_service.get_product_stats()
st.markdown(
    f"**Current data:** {current_stats['total_products']:,} products, "
    f"{current_stats['total_brands']} brands, "
    f"{current_stats['total_types']} type families"
)

csv_file = st.file_uploader(
    "Upload new Master CSV",
    type=["csv"],
    key="csv_uploader",
    help="Expected columns: Item Code, Brand, Type Family, Size, Rating, Short Desc, Long Desc, MRP",
)

if csv_file:
    file_bytes = csv_file.getvalue()

    # Preview
    headers, preview_rows, total_rows = data_service.preview_csv(file_bytes)

    st.markdown(f"**File:** {csv_file.name} ({csv_file.size / 1024:.1f} KB)")
    st.markdown(f"**Columns:** {', '.join(headers)}")
    st.markdown(f"**Valid product rows:** {total_rows:,}")

    if preview_rows:
        preview_df = pd.DataFrame(preview_rows, columns=headers[:len(preview_rows[0])])
        st.dataframe(preview_df, use_container_width=True, hide_index=True)

    st.warning(
        f"This will **delete all {current_stats['total_products']:,} existing products** "
        "and replace them with data from this CSV. User accounts will not be affected."
    )

    # Two-step confirmation
    if "csv_confirm" not in st.session_state:
        st.session_state.csv_confirm = False

    col1, col2 = st.columns([1, 3])
    with col1:
        if not st.session_state.csv_confirm:
            if st.button("Replace Products", type="primary"):
                st.session_state.csv_confirm = True
                st.rerun()
        else:
            st.error("Are you sure? This cannot be undone.")
            col_yes, col_no = st.columns(2)
            with col_yes:
                if st.button("Yes, replace all", type="primary"):
                    with st.spinner("Importing..."):
                        stats = data_service.reimport_csv(file_bytes)
                    st.session_state.csv_confirm = False
                    st.session_state.csv_import_stats = stats
                    st.rerun()
            with col_no:
                if st.button("Cancel"):
                    st.session_state.csv_confirm = False
                    st.rerun()

# Show results from last import
if "csv_import_stats" in st.session_state:
    stats = st.session_state.csv_import_stats
    st.success(
        f"Import complete: **{stats['inserted']:,}** products loaded "
        f"({stats['brands']} brands, {stats['types']} type families, "
        f"{stats['size_pct']}% with parsed sizes). "
        f"{stats['skipped']} rows skipped."
    )
    del st.session_state.csv_import_stats

st.divider()

# ── Brand Defaults JSON Reimport ──────────────────────────────────────────────

st.subheader("Brand Defaults (JSON)")

from app.services import brand_defaults_service

current_defaults = brand_defaults_service.load_defaults()
st.markdown(f"**Current data:** {len(current_defaults)} type-family-to-brand mappings")

json_file = st.file_uploader(
    "Upload new brand_defaults.json",
    type=["json"],
    key="json_uploader",
    help='Expected format: {"Type Family Name": "Brand Name", ...}',
)

if json_file:
    file_bytes = json_file.getvalue()

    # Preview and validate
    parsed, error = data_service.preview_brand_defaults_json(file_bytes)

    st.markdown(f"**File:** {json_file.name} ({json_file.size / 1024:.1f} KB)")

    if error:
        st.error(error)
    else:
        st.markdown(f"**Entries:** {len(parsed):,}")

        # Show preview table
        preview_data = [
            {"Type Family": k, "Brand": v}
            for k, v in sorted(list(parsed.items())[:20])
        ]
        if preview_data:
            st.dataframe(
                pd.DataFrame(preview_data),
                use_container_width=True,
                hide_index=True,
            )
            if len(parsed) > 20:
                st.caption(f"...and {len(parsed) - 20} more entries")

        st.warning(
            f"This will **replace all {len(current_defaults)} existing defaults** "
            f"with {len(parsed)} entries from this file."
        )

        # Two-step confirmation
        if "json_confirm" not in st.session_state:
            st.session_state.json_confirm = False

        col1, col2 = st.columns([1, 3])
        with col1:
            if not st.session_state.json_confirm:
                if st.button("Replace Defaults", type="primary", key="json_replace_btn"):
                    st.session_state.json_confirm = True
                    st.rerun()
            else:
                st.error("Are you sure? This cannot be undone.")
                col_yes, col_no = st.columns(2)
                with col_yes:
                    if st.button("Yes, replace all", type="primary", key="json_yes_btn"):
                        count, err = data_service.reimport_brand_defaults(file_bytes)
                        st.session_state.json_confirm = False
                        if err:
                            st.session_state.json_import_error = err
                        else:
                            st.session_state.json_import_count = count
                        st.rerun()
                with col_no:
                    if st.button("Cancel", key="json_cancel_btn"):
                        st.session_state.json_confirm = False
                        st.rerun()

# Show results from last import
if "json_import_count" in st.session_state:
    st.success(f"Import complete: **{st.session_state.json_import_count}** brand defaults loaded.")
    del st.session_state.json_import_count

if "json_import_error" in st.session_state:
    st.error(f"Import failed: {st.session_state.json_import_error}")
    del st.session_state.json_import_error
