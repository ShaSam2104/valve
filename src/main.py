"""Orchestrator: BOQ folder → output quotation xlsx files."""

import json
import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from google import genai

# Load environment variables from .env file
load_dotenv()

from .boq_parser import parse_boq
from .query_parser import parse_query
from .retriever import get_connection, retrieve_candidates
from .matcher import match_product
from .jargon import parse_size_mm
from .excel_writer import write_quotation

BOQ_DIR = Path(__file__).parent.parent / "boq"
OUTPUT_DIR = Path(__file__).parent.parent / "output"
BRAND_DEFAULTS_PATH = Path(__file__).parent.parent / "config" / "brand_defaults.json"


def load_brand_defaults() -> dict:
    if BRAND_DEFAULTS_PATH.exists():
        with open(BRAND_DEFAULTS_PATH) as f:
            return json.load(f)
    return {}


def determine_size_group(size_str: str, product_groups: list[dict]) -> dict | None:
    """Determine which product group a given size belongs to based on size_condition."""
    size_mm = parse_size_mm(size_str)
    if size_mm is None:
        # Default to first group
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

    # Fallback to first group with "all" condition, or just the first group
    for pg in product_groups:
        if pg.get("size_condition", "all") == "all":
            return pg
    return product_groups[0] if product_groups else None


def process_boq(client: genai.Client, boq_path: str, brand_defaults: dict) -> str:
    """Process a single BOQ file end-to-end and generate output xlsx."""
    boq_path = Path(boq_path)
    project_name = boq_path.stem

    # Step 1: Parse BOQ
    line_items = parse_boq(client, str(boq_path))
    if not line_items:
        print(f"  No line items extracted from {boq_path.name}")
        return ""

    conn = get_connection()
    matched_rows = []

    for li_idx, line_item in enumerate(line_items):
        description = line_item.get("description", "")
        items = line_item.get("items", [])
        brand_hint = line_item.get("brand_hint")

        if not description or not items:
            continue

        sizes = [item.get("size") or "NA" for item in items]
        print(f"\n  [{li_idx+1}/{len(line_items)}] {description[:80]}...")
        print(f"    Sizes: {sizes}")

        # Step 2: Parse query
        product_groups = parse_query(client, description, sizes, brand_hint)
        if not product_groups:
            print(f"    Warning: Could not decompose description")
            continue

        for pg in product_groups:
            print(f"    Group: type={pg.get('type_keywords')}, rating={pg.get('rating')}, "
                  f"op={pg.get('operation_type')}, condition={pg.get('size_condition')}")

        # Step 3+4: For each size/qty, retrieve candidates and match
        for item in items:
            size = item.get("size") or ""
            raw_qty = item.get("qty", 0)

            # Determine if this is a rate-only item
            is_ro = str(raw_qty).strip().upper() == "RO"
            if is_ro:
                qty_for_output = "RO"
                qty_for_match = 1  # use 1 as placeholder for matching
            else:
                try:
                    qty_for_output = int(raw_qty)
                    qty_for_match = qty_for_output
                except (ValueError, TypeError):
                    continue  # truly empty/invalid qty

            # Skip items with no size info at all
            if not size or size == "NA":
                print(f"    Skipping item with no size (qty {qty_for_output})")
                continue

            size_mm = parse_size_mm(size)
            pg = determine_size_group(size, product_groups)
            if not pg:
                print(f"    No product group for size {size}")
                continue

            # Retrieve candidates
            candidates = retrieve_candidates(pg, size_mm, conn)
            qty_label = "RO" if is_ro else str(qty_for_output)
            print(f"    {size} (qty {qty_label}): {len(candidates)} candidates")

            if not candidates:
                print(f"    Warning: No candidates found for {size}")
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
                })
                continue

            # Match best product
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
                confidence = matched.get("_match_confidence", "?")
                print(f"    → {matched['item_code']} ({matched['brand']}) [{confidence}]")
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
                })

    conn.close()

    # Step 5: Write output
    if not matched_rows:
        print(f"  No matched products for {boq_path.name}")
        return ""

    output_path = OUTPUT_DIR / f"Quotation - {project_name}.xlsx"
    write_quotation(matched_rows, str(output_path), project_name)

    matched_count = sum(1 for r in matched_rows if r.get("item_code") not in ("NOT FOUND", "NO MATCH"))
    total_count = len(matched_rows)
    print(f"\n  Summary: {matched_count}/{total_count} items matched successfully")

    return str(output_path)


def main():
    api_key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
    if not api_key:
        print("Error: Set GEMINI_API_KEY or GOOGLE_API_KEY environment variable")
        sys.exit(1)

    client = genai.Client(api_key=api_key)
    brand_defaults = load_brand_defaults()

    # Process specific file or all BOQ files
    if len(sys.argv) > 1:
        boq_files = [Path(sys.argv[1])]
    else:
        boq_files = sorted(BOQ_DIR.glob("*.xlsx"))

    if not boq_files:
        print(f"No BOQ files found in {BOQ_DIR}")
        sys.exit(1)

    print(f"Processing {len(boq_files)} BOQ file(s)...")
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    outputs = []
    for boq_file in boq_files:
        print(f"\n{'='*60}")
        print(f"Processing: {boq_file.name}")
        print(f"{'='*60}")
        output = process_boq(client, str(boq_file), brand_defaults)
        if output:
            outputs.append(output)

    print(f"\n{'='*60}")
    print(f"Done. Generated {len(outputs)} quotation(s):")
    for o in outputs:
        print(f"  {o}")


if __name__ == "__main__":
    main()
