"""Wraps the src/ pipeline with progress callbacks for Streamlit UI."""

import os
import sys
import tempfile
from pathlib import Path

from dotenv import load_dotenv
from google import genai

# Ensure project root is on path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from src.boq_parser import parse_boq
from src.query_parser import parse_query
from src.retriever import get_connection, retrieve_candidates
from src.matcher import match_product
from src.jargon import parse_size_mm
from src.excel_writer import write_quotation

BRAND_DEFAULTS_PATH = Path(__file__).parent.parent.parent / "config" / "brand_defaults.json"
OUTPUT_DIR = Path(__file__).parent.parent.parent / "output"


def _get_client() -> genai.Client:
    load_dotenv()
    api_key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
    if not api_key:
        raise ValueError("Set GEMINI_API_KEY or GOOGLE_API_KEY in your .env file")
    return genai.Client(api_key=api_key)


def _load_brand_defaults() -> dict:
    import json
    if BRAND_DEFAULTS_PATH.exists():
        with open(BRAND_DEFAULTS_PATH) as f:
            return json.load(f)
    return {}


def _determine_size_group(size_str: str, product_groups: list[dict]) -> dict | None:
    """Determine which product group a given size belongs to based on size_condition."""
    size_mm = parse_size_mm(size_str)
    if size_mm is None:
        return product_groups[0] if product_groups else None

    if len(product_groups) == 1:
        return product_groups[0]

    for pg in product_groups:
        condition = pg.get("size_condition", "all")
        if condition == "all":
            continue
        if condition.startswith("lte:"):
            threshold = float(condition.split(":")[1])
            if size_mm <= threshold:
                return pg
        elif condition.startswith("gte:"):
            threshold = float(condition.split(":")[1])
            if size_mm >= threshold:
                return pg
        elif condition.startswith("eq:"):
            target = float(condition.split(":")[1])
            if size_mm == target:
                return pg

    for pg in product_groups:
        if pg.get("size_condition", "all") == "all":
            return pg
    return product_groups[0] if product_groups else None


def save_uploaded_file(uploaded_file) -> str:
    """Save Streamlit UploadedFile to a temp file and return the path."""
    suffix = Path(uploaded_file.name).suffix
    tmp = tempfile.NamedTemporaryFile(suffix=suffix, delete=False)
    tmp.write(uploaded_file.getvalue())
    tmp.close()
    return tmp.name


def process_boq_with_progress(boq_path: str, progress_callback=None) -> list[dict]:
    """Run the full pipeline with progress reporting.

    progress_callback(step: str, message: str, percent: float) is called
    between major steps so the UI can update.

    Returns list[dict] of matched_rows (same structure as src/main.py).
    """
    client = _get_client()

    # Step 1: Parse BOQ
    if progress_callback:
        progress_callback("parse", "Parsing BOQ file...", 0.05)

    line_items = parse_boq(client, boq_path)
    if not line_items:
        return []

    if progress_callback:
        progress_callback("parse", f"Extracted {len(line_items)} line items", 0.15)

    # Compute total item count for progress
    total_items = sum(len(li.get("items", [])) for li in line_items)
    processed = 0

    conn = get_connection()
    matched_rows = []

    for li_idx, line_item in enumerate(line_items):
        description = line_item.get("description", "")
        items = line_item.get("items", [])
        brand_hint = line_item.get("brand_hint")

        if not description or not items:
            continue

        sizes = [item.get("size") or "NA" for item in items]

        if progress_callback:
            progress_callback(
                "query",
                f"[{li_idx+1}/{len(line_items)}] {description[:60]}...",
                0.15 + (0.1 * li_idx / max(len(line_items), 1)),
            )

        # Step 2: Parse query
        product_groups = parse_query(client, description, sizes, brand_hint)
        if not product_groups:
            continue

        # Step 3+4: For each size/qty, retrieve candidates and match
        for item in items:
            size = item.get("size") or ""
            raw_qty = item.get("qty", 0)

            is_ro = str(raw_qty).strip().upper() == "RO"
            if is_ro:
                qty_for_output = "RO"
                qty_for_match = 1
            else:
                try:
                    qty_for_output = int(raw_qty)
                    qty_for_match = qty_for_output
                except (ValueError, TypeError):
                    continue

            if not size or size == "NA":
                continue

            size_mm = parse_size_mm(size)
            pg = _determine_size_group(size, product_groups)
            if not pg:
                continue

            processed += 1
            if progress_callback:
                pct = 0.25 + (0.65 * processed / max(total_items, 1))
                progress_callback(
                    "match",
                    f"Matching {size} ({processed}/{total_items})...",
                    min(pct, 0.90),
                )

            candidates = retrieve_candidates(pg, size_mm, conn)

            if not candidates:
                matched_rows.append({
                    "brand": "",
                    "type_family": "",
                    "item_code": "NOT FOUND",
                    "size_raw": size,
                    "rating_normalized": pg.get("rating", ""),
                    "short_desc": f"No match: {description[:60]}",
                    "mrp": "",
                    "qty": qty_for_output,
                    "boq_description": description,
                    "_match_confidence": "none",
                    "_match_reason": "No candidates found",
                })
                continue

            matched = match_product(
                client,
                description,
                size,
                qty_for_match,
                candidates,
                operation_type=pg.get("operation_type"),
                rating=pg.get("rating"),
            )

            if matched:
                matched["qty"] = qty_for_output
                matched["boq_description"] = description
                if "_match_confidence" not in matched:
                    matched["_match_confidence"] = "medium"
                matched_rows.append(matched)
            else:
                matched_rows.append({
                    "brand": "",
                    "type_family": "",
                    "item_code": "NO MATCH",
                    "size_raw": size,
                    "rating_normalized": pg.get("rating", ""),
                    "short_desc": f"LLM could not match: {description[:60]}",
                    "mrp": "",
                    "qty": qty_for_output,
                    "boq_description": description,
                    "_match_confidence": "none",
                    "_match_reason": "LLM rejected all candidates",
                })

    conn.close()

    if progress_callback:
        progress_callback("done", f"Matched {len(matched_rows)} items", 1.0)

    return matched_rows


def generate_quotation(matched_rows: list[dict], project_name: str) -> str:
    """Generate the output Excel file and return the path."""
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    output_path = OUTPUT_DIR / f"Quotation - {project_name}.xlsx"
    write_quotation(matched_rows, str(output_path), project_name)
    return str(output_path)
