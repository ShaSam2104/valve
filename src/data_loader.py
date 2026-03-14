"""Load the master HVAC catalog CSV into SQLite."""

import csv
import sqlite3
import os
import re
from pathlib import Path

from .jargon import parse_size_mm, normalize_rating

DB_PATH = Path(__file__).parent.parent / "data" / "products.db"
CSV_PATH = Path(__file__).parent.parent / "HVAC QUOTATION (2025-26)V (01-08-25) (2) - Master.csv"

SCHEMA = """
CREATE TABLE IF NOT EXISTS products (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    item_code TEXT NOT NULL,
    brand TEXT NOT NULL,
    type_family TEXT,
    size_raw TEXT,
    size_mm REAL,
    rating_raw TEXT,
    rating_normalized TEXT,
    short_desc TEXT,
    long_desc TEXT,
    mrp TEXT,
    search_text TEXT
);

CREATE INDEX IF NOT EXISTS idx_type ON products(type_family);
CREATE INDEX IF NOT EXISTS idx_brand ON products(brand);
CREATE INDEX IF NOT EXISTS idx_rating ON products(rating_normalized);
CREATE INDEX IF NOT EXISTS idx_size ON products(size_mm);
"""


def parse_mrp(mrp_str: str) -> str:
    """Clean MRP string, keep as text to preserve original formatting."""
    if not mrp_str:
        return ""
    return mrp_str.strip().strip('"')


def build_search_text(row: dict) -> str:
    """Concatenate all fields into a single searchable string."""
    parts = [
        row.get("item_code", ""),
        row.get("brand", ""),
        row.get("type_family", ""),
        row.get("size_raw", ""),
        row.get("rating_raw", ""),
        row.get("short_desc", ""),
        row.get("long_desc", ""),
    ]
    return " ".join(p for p in parts if p).lower()


def load_csv_to_sqlite():
    """Parse the master CSV and populate SQLite database."""
    os.makedirs(DB_PATH.parent, exist_ok=True)

    if DB_PATH.exists():
        DB_PATH.unlink()

    conn = sqlite3.connect(DB_PATH)
    conn.executescript(SCHEMA)

    inserted = 0
    skipped = 0

    with open(CSV_PATH, "r", encoding="utf-8") as f:
        reader = csv.reader(f)
        header = next(reader)  # Skip header row

        for row_num, row in enumerate(reader, start=2):
            # Skip rows without item code
            if len(row) < 1 or not row[0].strip():
                skipped += 1
                continue

            # Skip if it looks like a section header (Brand column = "Brand")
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

    # Verify
    count = conn.execute("SELECT COUNT(*) FROM products").fetchone()[0]
    brands = conn.execute("SELECT COUNT(DISTINCT brand) FROM products").fetchone()[0]
    types = conn.execute("SELECT COUNT(DISTINCT type_family) FROM products").fetchone()[0]
    with_size = conn.execute("SELECT COUNT(*) FROM products WHERE size_mm IS NOT NULL").fetchone()[0]

    print(f"Loaded {count} products ({brands} brands, {types} type families)")
    print(f"  Size parsed: {with_size}/{count} ({100*with_size/count:.1f}%)")
    print(f"  Skipped rows: {skipped}")
    print(f"  Database: {DB_PATH}")

    conn.close()


if __name__ == "__main__":
    load_csv_to_sqlite()
