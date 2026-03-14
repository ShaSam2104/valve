"""BOQ Processing: Upload -> Process -> Verify/Edit -> Download."""

import sys
import os
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent.parent))

import streamlit as st
import pandas as pd

st.set_page_config(page_title="BOQ Processing - Valve ERP", layout="wide")

from app.components.theme import init_theme
from app.components.auth import check_auth
from app.components.sidebar import render_sidebar
from app.services import boq_service, product_service
from src.jargon import parse_size_mm

init_theme()
check_auth()
render_sidebar()

st.title("BOQ Processing")

# Init state
if "boq_phase" not in st.session_state:
    st.session_state.boq_phase = "upload"
if "matched_rows" not in st.session_state:
    st.session_state.matched_rows = []
if "boq_file_name" not in st.session_state:
    st.session_state.boq_file_name = ""


def reset_pipeline():
    st.session_state.boq_phase = "upload"
    st.session_state.matched_rows = []
    st.session_state.boq_file_name = ""
    st.session_state.pop("boq_tmp_path", None)
    st.session_state.pop("final_rows", None)


# ── Phase 1: Upload ──────────────────────────────────────────────────────────

if st.session_state.boq_phase == "upload":
    st.subheader("Upload BOQ File")

    uploaded = st.file_uploader(
        "Select a BOQ Excel file",
        type=["xlsx", "xls"],
        key="boq_uploader",
    )

    if uploaded:
        st.success(f"**{uploaded.name}** ({uploaded.size / 1024:.1f} KB)")

        if st.button("Process BOQ", type="primary"):
            tmp_path = boq_service.save_uploaded_file(uploaded)
            st.session_state.boq_tmp_path = tmp_path
            st.session_state.boq_file_name = Path(uploaded.name).stem
            st.session_state.boq_phase = "processing"
            st.rerun()

# ── Phase 2: Processing ──────────────────────────────────────────────────────

elif st.session_state.boq_phase == "processing":
    st.subheader(f"Processing: {st.session_state.boq_file_name}")

    progress_bar = st.progress(0.0)
    status_text = st.empty()

    def progress_callback(step, message, pct):
        progress_bar.progress(min(pct, 1.0))
        status_text.text(message)

    try:
        matched_rows = boq_service.process_boq_with_progress(
            st.session_state.boq_tmp_path,
            progress_callback=progress_callback,
        )

        # Clean up temp file
        tmp_path = st.session_state.get("boq_tmp_path")
        if tmp_path and os.path.exists(tmp_path):
            os.unlink(tmp_path)

        if not matched_rows:
            st.warning("No items could be matched from this BOQ file.")
            if st.button("Try Again"):
                reset_pipeline()
                st.rerun()
        else:
            st.session_state.matched_rows = matched_rows
            st.session_state.boq_phase = "verify"
            st.rerun()

    except Exception as e:
        st.error(f"Processing failed: {e}")
        if st.button("Try Again"):
            reset_pipeline()
            st.rerun()

# ── Phase 3: Verify / Edit ───────────────────────────────────────────────────

elif st.session_state.boq_phase == "verify":
    matched_rows = st.session_state.matched_rows

    matched_count = sum(
        1 for r in matched_rows
        if r.get("item_code") not in ("NOT FOUND", "NO MATCH")
    )
    total_count = len(matched_rows)

    st.subheader(f"Verify Quotation -- {matched_count}/{total_count} matched")

    all_brands = product_service.get_distinct_brands()

    # Build DataFrame
    display_data = []
    for i, row in enumerate(matched_rows):
        confidence = row.get("_match_confidence", "unknown")
        display_data.append({
            "_idx": i,
            "BOQ Description": row.get("boq_description", ""),
            "Brand": row.get("brand", ""),
            "Item Code": row.get("item_code", ""),
            "Size": row.get("size_raw", ""),
            "Rating": row.get("rating_normalized") or row.get("rating_raw", ""),
            "Description": row.get("short_desc", ""),
            "MRP": str(row.get("mrp", "")),
            "Qty": str(row.get("qty", "")),
            "Confidence": confidence,
            "Delete": False,
        })

    df = pd.DataFrame(display_data)

    edited_df = st.data_editor(
        df,
        key="quotation_editor",
        use_container_width=True,
        hide_index=True,
        num_rows="fixed",
        column_config={
            "_idx": None,
            "BOQ Description": st.column_config.TextColumn(
                "BOQ Description", disabled=True, width="large"
            ),
            "Brand": st.column_config.SelectboxColumn(
                "Brand", options=all_brands, width="medium"
            ),
            "Item Code": st.column_config.TextColumn("Item Code", width="medium"),
            "Size": st.column_config.TextColumn("Size", disabled=True, width="small"),
            "Rating": st.column_config.TextColumn(
                "Rating", disabled=True, width="small"
            ),
            "Description": st.column_config.TextColumn(
                "Description", disabled=True, width="large"
            ),
            "MRP": st.column_config.TextColumn("MRP", width="small"),
            "Qty": st.column_config.TextColumn("Qty", width="small"),
            "Confidence": st.column_config.TextColumn(
                "Match", disabled=True, width="small"
            ),
            "Delete": st.column_config.CheckboxColumn("Del", width="small"),
        },
    )

    st.divider()

    # ── Row Re-match Section ──
    with st.expander("Re-match a Row"):
        st.caption("Select a row to find a different product match.")

        problem_rows = [
            f"Row {i+1}: {r.get('size_raw', '')} -- {r.get('boq_description', '')[:50]}"
            for i, r in enumerate(matched_rows)
        ]

        col1, col2 = st.columns([1, 2])
        with col1:
            selected_row_label = st.selectbox(
                "Select row", problem_rows, key="rematch_row"
            )
            row_idx = (
                problem_rows.index(selected_row_label)
                if selected_row_label
                else 0
            )

        with col2:
            rematch_brand = st.selectbox(
                "Brand", [""] + all_brands, key="rematch_brand"
            )

        if rematch_brand:
            size_raw = matched_rows[row_idx].get("size_raw", "")
            size_mm = parse_size_mm(size_raw)

            candidates = product_service.get_products_by_brand_and_size(
                rematch_brand, size_mm
            )

            if candidates:
                product_options = [
                    f"{c['item_code']} | {c['type_family']} | {c['short_desc']} | MRP: {c['mrp']}"
                    for c in candidates
                ]
                selected_product = st.selectbox(
                    "Select product", product_options, key="rematch_product"
                )

                if st.button("Apply Re-match", type="primary"):
                    prod_idx = product_options.index(selected_product)
                    prod = candidates[prod_idx]

                    st.session_state.matched_rows[row_idx].update({
                        "brand": prod["brand"],
                        "type_family": prod["type_family"],
                        "item_code": prod["item_code"],
                        "size_raw": prod["size_raw"],
                        "rating_normalized": prod.get("rating_normalized", ""),
                        "short_desc": prod.get("short_desc", ""),
                        "mrp": prod.get("mrp", ""),
                        "_match_confidence": "high",
                        "_match_reason": "Manual re-match",
                    })
                    st.toast(f"Row {row_idx+1} updated to {prod['item_code']}")
                    st.rerun()
            else:
                st.info("No products found for this brand and size.")

    st.divider()

    # Action buttons
    col1, col2, col3 = st.columns([1, 1, 2])
    with col1:
        if st.button("Generate Quotation", type="primary"):
            final_rows = []
            for _, erow in edited_df.iterrows():
                if erow.get("Delete", False):
                    continue
                idx = int(erow["_idx"])
                row = st.session_state.matched_rows[idx].copy()
                row["brand"] = erow["Brand"]
                row["item_code"] = erow["Item Code"]
                row["mrp"] = erow["MRP"]
                # Parse qty
                qty_str = str(erow["Qty"]).strip()
                if qty_str.upper() == "RO":
                    row["qty"] = "RO"
                else:
                    try:
                        row["qty"] = int(qty_str)
                    except ValueError:
                        row["qty"] = qty_str
                final_rows.append(row)

            st.session_state.final_rows = final_rows
            st.session_state.boq_phase = "download"
            st.rerun()

    with col2:
        if st.button("Start Over"):
            reset_pipeline()
            st.rerun()

# ── Phase 4: Download ────────────────────────────────────────────────────────

elif st.session_state.boq_phase == "download":
    st.subheader("Download Quotation")

    final_rows = st.session_state.get("final_rows", [])
    project_name = st.session_state.boq_file_name

    if not final_rows:
        st.warning("No rows to generate.")
    else:
        try:
            output_path = boq_service.generate_quotation(final_rows, project_name)

            matched_count = sum(
                1 for r in final_rows
                if r.get("item_code") not in ("NOT FOUND", "NO MATCH")
            )
            st.success(
                f"Quotation generated: {matched_count}/{len(final_rows)} items matched"
            )

            with open(output_path, "rb") as f:
                st.download_button(
                    label="Download Quotation Excel",
                    data=f.read(),
                    file_name=f"Quotation - {project_name}.xlsx",
                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    type="primary",
                )
        except Exception as e:
            st.error(f"Failed to generate quotation: {e}")

    if st.button("Process Another BOQ"):
        reset_pipeline()
        st.rerun()
