"""Data management: CSV reimport and brand defaults reimport."""

import csv
import json
import io
import tempfile
from pathlib import Path

from app.db.connection import get_db_connection
from src.jargon import parse_size_mm, normalize_rating
from src.data_loader import build_search_text, parse_mrp, SCHEMA


def preview_csv(file_bytes: bytes, max_rows: int = 10) -> tuple[list[str], list[list[str]], int]:
    """Read a CSV and return (headers, first N rows, total_row_count).

    Skips empty rows and section-header rows (same logic as data_loader).
    """
    text = file_bytes.decode("utf-8")
    reader = csv.reader(io.StringIO(text))

    headers = next(reader, [])
    rows = []
    total = 0

    for row in reader:
        if len(row) < 1 or not row[0].strip():
            continue
        if len(row) >= 2 and row[1].strip().lower() == "brand":
            continue
        total += 1
        if len(rows) < max_rows:
            rows.append(row)

    return headers, rows, total


def reimport_csv(file_bytes: bytes) -> dict:
    """Drop the products table, recreate it, and import from the CSV bytes.

    Preserves the users table — only touches products.
    Returns stats dict: {inserted, skipped, brands, types, with_size}.
    """
    text = file_bytes.decode("utf-8")
    reader = csv.reader(io.StringIO(text))
    _header = next(reader)  # skip header row

    conn = get_db_connection()

    # Drop only the products table and its indexes (preserves users)
    conn.execute("DROP TABLE IF EXISTS products")
    conn.executescript(SCHEMA)

    inserted = 0
    skipped = 0

    for row in reader:
        if len(row) < 1 or not row[0].strip():
            skipped += 1
            continue
        if len(row) >= 2 and row[1].strip().lower() == "brand":
            skipped += 1
            continue

        item_code = row[0].strip()
        brand = row[1].strip() if len(row) > 1 else ""
        type_family = row[2].strip() if len(row) > 2 else ""
        size_raw = row[3].strip() if len(row) > 3 else ""
        rating_raw = row[4].strip() if len(row) > 4 else ""
        short_desc = row[5].strip() if len(row) > 5 else ""
        long_desc = row[6].strip() if len(row) > 6 else ""
        mrp = parse_mrp(row[7]) if len(row) > 7 else ""

        size_mm = parse_size_mm(size_raw)
        rating_normalized = normalize_rating(rating_raw)

        data = {
            "item_code": item_code,
            "brand": brand,
            "type_family": type_family,
            "size_raw": size_raw,
            "rating_raw": rating_raw,
            "short_desc": short_desc,
            "long_desc": long_desc,
            "mrp": mrp,
        }
        search_text = build_search_text(data)

        conn.execute(
            """INSERT INTO products
               (item_code, brand, type_family, size_raw, size_mm,
                rating_raw, rating_normalized, short_desc, long_desc, mrp, search_text)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                item_code, brand, type_family, size_raw, size_mm,
                rating_raw, rating_normalized, short_desc, long_desc, mrp, search_text,
            ),
        )
        inserted += 1

    conn.commit()

    # Gather stats
    count = conn.execute("SELECT COUNT(*) FROM products").fetchone()[0]
    brands = conn.execute("SELECT COUNT(DISTINCT brand) FROM products WHERE brand != ''").fetchone()[0]
    types = conn.execute("SELECT COUNT(DISTINCT type_family) FROM products WHERE type_family != ''").fetchone()[0]
    with_size = conn.execute("SELECT COUNT(*) FROM products WHERE size_mm IS NOT NULL").fetchone()[0]

    conn.close()

    return {
        "inserted": inserted,
        "skipped": skipped,
        "total": count,
        "brands": brands,
        "types": types,
        "with_size": with_size,
        "size_pct": round(100 * with_size / count, 1) if count else 0,
    }


def preview_brand_defaults_json(file_bytes: bytes) -> tuple[dict | None, str | None]:
    """Parse and validate a brand_defaults JSON file.

    Returns (parsed_dict, error_message). On success error is None.
    """
    try:
        text = file_bytes.decode("utf-8")
        data = json.loads(text)
    except (UnicodeDecodeError, json.JSONDecodeError) as e:
        return None, f"Invalid JSON: {e}"

    if not isinstance(data, dict):
        return None, "JSON must be a top-level object (key-value pairs), not a list."

    # Validate all values are strings
    bad_keys = [k for k, v in data.items() if not isinstance(v, str)]
    if bad_keys:
        return None, f"All values must be strings. Bad keys: {bad_keys[:5]}"

    return data, None


def reimport_brand_defaults(file_bytes: bytes) -> tuple[int, str | None]:
    """Validate and overwrite config/brand_defaults.json.

    Returns (entry_count, error_message). On success error is None.
    """
    data, error = preview_brand_defaults_json(file_bytes)
    if error:
        return 0, error

    defaults_path = Path(__file__).parent.parent.parent / "config" / "brand_defaults.json"
    defaults_path.parent.mkdir(parents=True, exist_ok=True)

    with open(defaults_path, "w") as f:
        json.dump(data, f, indent=2, sort_keys=True)

    return len(data), None
