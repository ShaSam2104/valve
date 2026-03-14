"""Product CRUD operations against products.db."""

import sys
from pathlib import Path

# Ensure project root is on path for src imports
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from app.db.connection import get_db_connection
from src.jargon import parse_size_mm, normalize_rating
from src.data_loader import build_search_text


def list_products(
    brand: str | None = None,
    type_family: str | None = None,
    rating: str | None = None,
    search_term: str | None = None,
    mrp_min: float | None = None,
    mrp_max: float | None = None,
    offset: int = 0,
    limit: int = 50,
) -> tuple[list[dict], int]:
    """Paginated product listing with filters. Returns (rows, total_count)."""
    conn = get_db_connection()
    conditions = []
    params = []

    if brand:
        conditions.append("brand = ?")
        params.append(brand)
    if type_family:
        conditions.append("type_family = ?")
        params.append(type_family)
    if rating:
        conditions.append("rating_normalized = ?")
        params.append(rating)
    if search_term:
        conditions.append("search_text LIKE ?")
        params.append(f"%{search_term.lower()}%")
    if mrp_min is not None:
        conditions.append("CAST(REPLACE(mrp, ',', '') AS REAL) >= ?")
        params.append(mrp_min)
    if mrp_max is not None:
        conditions.append("CAST(REPLACE(mrp, ',', '') AS REAL) <= ?")
        params.append(mrp_max)

    where = " AND ".join(conditions) if conditions else "1=1"

    count = conn.execute(f"SELECT COUNT(*) FROM products WHERE {where}", params).fetchone()[0]

    rows = conn.execute(
        f"SELECT * FROM products WHERE {where} ORDER BY brand, type_family, size_mm LIMIT ? OFFSET ?",
        params + [limit, offset],
    ).fetchall()

    conn.close()
    return [dict(r) for r in rows], count


def get_product(product_id: int) -> dict | None:
    conn = get_db_connection()
    row = conn.execute("SELECT * FROM products WHERE id = ?", (product_id,)).fetchone()
    conn.close()
    return dict(row) if row else None


def add_product(data: dict):
    """Insert a new product. Auto-computes size_mm, rating_normalized, search_text."""
    size_mm = parse_size_mm(data.get("size_raw", ""))
    rating_normalized = normalize_rating(data.get("rating_raw", ""))
    search_text = build_search_text(data)

    conn = get_db_connection()
    conn.execute(
        """INSERT INTO products
           (item_code, brand, type_family, size_raw, size_mm,
            rating_raw, rating_normalized, short_desc, long_desc, mrp, search_text)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            data.get("item_code", ""),
            data.get("brand", ""),
            data.get("type_family", ""),
            data.get("size_raw", ""),
            size_mm,
            data.get("rating_raw", ""),
            rating_normalized,
            data.get("short_desc", ""),
            data.get("long_desc", ""),
            data.get("mrp", ""),
            search_text,
        ),
    )
    conn.commit()
    conn.close()


def update_product(product_id: int, updates: dict):
    """Update specific product fields. Recomputes derived fields."""
    conn = get_db_connection()

    # Get current row to merge with updates
    current = conn.execute("SELECT * FROM products WHERE id = ?", (product_id,)).fetchone()
    if not current:
        conn.close()
        return
    current = dict(current)

    # Merge updates
    for key, val in updates.items():
        if key in current and key != "id":
            current[key] = val

    # Recompute derived fields
    current["size_mm"] = parse_size_mm(current.get("size_raw", ""))
    current["rating_normalized"] = normalize_rating(current.get("rating_raw", ""))
    current["search_text"] = build_search_text(current)

    conn.execute(
        """UPDATE products SET
           item_code=?, brand=?, type_family=?, size_raw=?, size_mm=?,
           rating_raw=?, rating_normalized=?, short_desc=?, long_desc=?, mrp=?, search_text=?
           WHERE id=?""",
        (
            current["item_code"], current["brand"], current["type_family"],
            current["size_raw"], current["size_mm"],
            current["rating_raw"], current["rating_normalized"],
            current["short_desc"], current["long_desc"], current["mrp"],
            current["search_text"], product_id,
        ),
    )
    conn.commit()
    conn.close()


def delete_product(product_id: int):
    conn = get_db_connection()
    conn.execute("DELETE FROM products WHERE id = ?", (product_id,))
    conn.commit()
    conn.close()


def get_distinct_brands() -> list[str]:
    conn = get_db_connection()
    rows = conn.execute("SELECT DISTINCT brand FROM products WHERE brand != '' ORDER BY brand").fetchall()
    conn.close()
    return [r[0] for r in rows]


def get_distinct_type_families(brand: str | None = None) -> list[str]:
    conn = get_db_connection()
    if brand:
        rows = conn.execute(
            "SELECT DISTINCT type_family FROM products WHERE brand = ? AND type_family != '' ORDER BY type_family",
            (brand,),
        ).fetchall()
    else:
        rows = conn.execute(
            "SELECT DISTINCT type_family FROM products WHERE type_family != '' ORDER BY type_family"
        ).fetchall()
    conn.close()
    return [r[0] for r in rows]


def get_distinct_ratings() -> list[str]:
    conn = get_db_connection()
    rows = conn.execute(
        "SELECT DISTINCT rating_normalized FROM products WHERE rating_normalized != '' ORDER BY rating_normalized"
    ).fetchall()
    conn.close()
    return [r[0] for r in rows]


def get_products_by_brand_and_size(brand: str, size_mm: float | None = None) -> list[dict]:
    """Get products filtered by brand and optionally size. Used for re-match dropdowns."""
    conn = get_db_connection()
    conditions = ["brand = ?"]
    params = [brand]

    if size_mm is not None:
        conditions.append("size_mm = ?")
        params.append(size_mm)

    where = " AND ".join(conditions)
    rows = conn.execute(
        f"SELECT * FROM products WHERE {where} ORDER BY type_family, size_mm LIMIT 200",
        params,
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_product_stats() -> dict:
    """Get summary statistics for the dashboard."""
    conn = get_db_connection()
    stats = {
        "total_products": conn.execute("SELECT COUNT(*) FROM products").fetchone()[0],
        "total_brands": conn.execute("SELECT COUNT(DISTINCT brand) FROM products WHERE brand != ''").fetchone()[0],
        "total_types": conn.execute("SELECT COUNT(DISTINCT type_family) FROM products WHERE type_family != ''").fetchone()[0],
        "no_mrp": conn.execute("SELECT COUNT(*) FROM products WHERE mrp = '' OR mrp IS NULL").fetchone()[0],
    }
    conn.close()
    return stats
