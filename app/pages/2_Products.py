"""Product management: list, search, filter, CRUD."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent.parent))

import streamlit as st
import pandas as pd

st.set_page_config(page_title="Products - Valve ERP", layout="wide")

from app.components.theme import init_theme
from app.components.auth import check_auth
from app.components.sidebar import render_sidebar
from app.services import product_service

init_theme()
check_auth()
render_sidebar()

user = st.session_state.user
can_edit = user["role"] in ("admin", "manager")

st.title("Products")

# ── Filters ───────────────────────────────────────────────────────────────────

col1, col2, col3, col4 = st.columns(4)

with col1:
    brands = ["All"] + product_service.get_distinct_brands()
    selected_brand = st.selectbox("Brand", brands, key="prod_brand")

with col2:
    if selected_brand != "All":
        type_families = ["All"] + product_service.get_distinct_type_families(
            selected_brand
        )
    else:
        type_families = ["All"] + product_service.get_distinct_type_families()
    selected_type = st.selectbox("Type Family", type_families, key="prod_type")

with col3:
    ratings = ["All"] + product_service.get_distinct_ratings()
    selected_rating = st.selectbox("Rating", ratings, key="prod_rating")

with col4:
    search_term = st.text_input(
        "Search", placeholder="Item code, description...", key="prod_search"
    )

# Reset page when filters change
filter_key = f"{selected_brand}|{selected_type}|{selected_rating}|{search_term}"
if st.session_state.get("_last_filter_key") != filter_key:
    st.session_state["_last_filter_key"] = filter_key
    st.session_state["prod_page"] = 0

# ── Pagination state ──────────────────────────────────────────────────────────

if "prod_page" not in st.session_state:
    st.session_state.prod_page = 0

PAGE_SIZE = 50

# ── Query ─────────────────────────────────────────────────────────────────────

brand_filter = selected_brand if selected_brand != "All" else None
type_filter = selected_type if selected_type != "All" else None
rating_filter = selected_rating if selected_rating != "All" else None
search_filter = search_term if search_term else None

products, total_count = product_service.list_products(
    brand=brand_filter,
    type_family=type_filter,
    rating=rating_filter,
    search_term=search_filter,
    offset=st.session_state.prod_page * PAGE_SIZE,
    limit=PAGE_SIZE,
)

st.caption(f"Showing {len(products)} of {total_count:,} products")

# ── Product Table ─────────────────────────────────────────────────────────────

if products:
    df = pd.DataFrame(products)
    display_cols = [
        "id", "item_code", "brand", "type_family",
        "size_raw", "rating_normalized", "short_desc", "mrp",
    ]
    df_display = df[display_cols].copy()
    df_display.columns = [
        "ID", "Item Code", "Brand", "Type Family",
        "Size", "Rating", "Description", "MRP",
    ]

    if can_edit:
        edited_df = st.data_editor(
            df_display,
            key="product_table",
            use_container_width=True,
            hide_index=True,
            num_rows="fixed",
            column_config={
                "ID": st.column_config.NumberColumn(
                    "ID", disabled=True, width="small"
                ),
                "Item Code": st.column_config.TextColumn(
                    "Item Code", disabled=True, width="medium"
                ),
                "Brand": st.column_config.TextColumn(
                    "Brand", disabled=True, width="medium"
                ),
                "Type Family": st.column_config.TextColumn(
                    "Type Family", disabled=True, width="medium"
                ),
                "Size": st.column_config.TextColumn(
                    "Size", disabled=True, width="small"
                ),
                "Rating": st.column_config.TextColumn(
                    "Rating", disabled=True, width="small"
                ),
                "Description": st.column_config.TextColumn(
                    "Description", width="large"
                ),
                "MRP": st.column_config.TextColumn("MRP", width="small"),
            },
        )

        if st.button("Save Changes", type="primary"):
            changes = 0
            for i, row in edited_df.iterrows():
                orig = df_display.iloc[i]
                updates = {}
                if str(row["Description"]) != str(orig["Description"]):
                    updates["short_desc"] = row["Description"]
                if str(row["MRP"]) != str(orig["MRP"]):
                    updates["mrp"] = str(row["MRP"])
                if updates:
                    product_service.update_product(int(row["ID"]), updates)
                    changes += 1
            if changes:
                st.toast(f"Updated {changes} product(s)")
                st.rerun()
            else:
                st.info("No changes detected")
    else:
        st.dataframe(df_display, use_container_width=True, hide_index=True)

    # Pagination
    total_pages = max(1, (total_count + PAGE_SIZE - 1) // PAGE_SIZE)
    col1, col2, col3 = st.columns([1, 2, 1])
    with col1:
        if st.button("Previous", disabled=st.session_state.prod_page == 0):
            st.session_state.prod_page -= 1
            st.rerun()
    with col2:
        st.caption(f"Page {st.session_state.prod_page + 1} of {total_pages}")
    with col3:
        if st.button(
            "Next", disabled=st.session_state.prod_page >= total_pages - 1
        ):
            st.session_state.prod_page += 1
            st.rerun()
else:
    st.info("No products match your filters.")

# ── Add Product (Manager/Admin) ──────────────────────────────────────────────

if can_edit:
    st.divider()
    with st.expander("Add New Product"):
        with st.form("add_product_form"):
            col1, col2 = st.columns(2)
            with col1:
                new_item_code = st.text_input("Item Code *")
                new_brand = st.selectbox(
                    "Brand",
                    product_service.get_distinct_brands(),
                    key="new_brand",
                )
                new_type_family = st.text_input("Type Family")
                new_size = st.text_input("Size (e.g., 50 MM, 2 inch, DN50)")
            with col2:
                new_rating = st.text_input("Rating (e.g., PN16, CLASS150)")
                new_short_desc = st.text_input("Short Description")
                new_long_desc = st.text_area("Long Description")
                new_mrp = st.text_input("MRP")

            submitted = st.form_submit_button("Add Product")
            if submitted:
                if not new_item_code:
                    st.error("Item Code is required.")
                else:
                    product_service.add_product({
                        "item_code": new_item_code,
                        "brand": new_brand,
                        "type_family": new_type_family,
                        "size_raw": new_size,
                        "rating_raw": new_rating,
                        "short_desc": new_short_desc,
                        "long_desc": new_long_desc,
                        "mrp": new_mrp,
                    })
                    st.toast(f"Product {new_item_code} added")
                    st.rerun()
