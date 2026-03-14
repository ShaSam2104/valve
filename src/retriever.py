"""SQL query builder and executor for product retrieval from SQLite."""

import sqlite3
from pathlib import Path

from .jargon import parse_size_mm

DB_PATH = Path(__file__).parent.parent / "data" / "products.db"


def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def retrieve_candidates(
    product_group: dict,
    size_mm: float | None = None,
    conn: sqlite3.Connection | None = None,
) -> list[dict]:
    """Query SQLite for candidate products matching the parsed parameters.

    Uses progressive relaxation: start strict, loosen if too few results.
    """
    should_close = conn is None
    if conn is None:
        conn = get_connection()

    try:
        candidates = _query_strict(conn, product_group, size_mm)

        # If too few results, relax constraints progressively
        if len(candidates) < 3:
            candidates = _query_relaxed(conn, product_group, size_mm)

        if len(candidates) < 1:
            candidates = _query_fallback(conn, product_group, size_mm)

        return candidates
    finally:
        if should_close:
            conn.close()


def _query_strict(conn: sqlite3.Connection, pg: dict, size_mm: float | None) -> list[dict]:
    """Strict query: match type + rating + size + operation keywords."""
    conditions = []
    params = []

    # Type family matching
    type_keywords = pg.get("type_keywords", [])
    if type_keywords:
        type_clauses = []
        for kw in type_keywords:
            type_clauses.append("type_family LIKE ?")
            params.append(f"%{kw}%")
        conditions.append(f"({' OR '.join(type_clauses)})")

    # Rating
    rating = pg.get("rating")
    if rating:
        conditions.append("rating_normalized = ?")
        params.append(rating.upper().replace(" ", "").replace("-", ""))

    # Size (exact match)
    if size_mm is not None:
        conditions.append("size_mm = ?")
        params.append(size_mm)

    # Brand
    brand = pg.get("brand")
    if brand:
        conditions.append("brand LIKE ?")
        params.append(f"%{brand}%")

    # Operation type in search_text
    op = pg.get("operation_type")
    if op:
        conditions.append("search_text LIKE ?")
        params.append(f"%{op}%")

    # Description keywords in search_text
    for kw in pg.get("description_keywords", [])[:3]:  # Limit to top 3
        conditions.append("search_text LIKE ?")
        params.append(f"%{kw.lower()}%")

    where = " AND ".join(conditions) if conditions else "1=1"
    query = f"SELECT * FROM products WHERE {where} LIMIT 100"

    rows = conn.execute(query, params).fetchall()
    return [dict(r) for r in rows]


def _query_relaxed(conn: sqlite3.Connection, pg: dict, size_mm: float | None) -> list[dict]:
    """Relaxed: type + size + rating only (drop description keywords)."""
    conditions = []
    params = []

    type_keywords = pg.get("type_keywords", [])
    if type_keywords:
        type_clauses = []
        for kw in type_keywords:
            type_clauses.append("type_family LIKE ?")
            params.append(f"%{kw}%")
        conditions.append(f"({' OR '.join(type_clauses)})")

    rating = pg.get("rating")
    if rating:
        conditions.append("rating_normalized = ?")
        params.append(rating.upper().replace(" ", "").replace("-", ""))

    if size_mm is not None:
        conditions.append("size_mm = ?")
        params.append(size_mm)

    where = " AND ".join(conditions) if conditions else "1=1"
    query = f"SELECT * FROM products WHERE {where} LIMIT 100"

    rows = conn.execute(query, params).fetchall()
    return [dict(r) for r in rows]


def _query_fallback(conn: sqlite3.Connection, pg: dict, size_mm: float | None) -> list[dict]:
    """Fallback: type + size only (drop rating too)."""
    conditions = []
    params = []

    type_keywords = pg.get("type_keywords", [])
    if type_keywords:
        type_clauses = []
        for kw in type_keywords:
            type_clauses.append("type_family LIKE ?")
            params.append(f"%{kw}%")
        conditions.append(f"({' OR '.join(type_clauses)})")

    if size_mm is not None:
        conditions.append("size_mm = ?")
        params.append(size_mm)

    where = " AND ".join(conditions) if conditions else "1=1"
    query = f"SELECT * FROM products WHERE {where} LIMIT 100"

    rows = conn.execute(query, params).fetchall()
    return [dict(r) for r in rows]


def format_candidates_for_llm(candidates: list[dict]) -> str:
    """Format candidate products as a readable table for the LLM matcher."""
    if not candidates:
        return "No candidates found."

    lines = []
    for i, c in enumerate(candidates, 1):
        lines.append(
            f"{i}. {c['item_code']} | {c['brand']} | {c['type_family']} | "
            f"{c['size_raw']} | {c['rating_normalized'] or c['rating_raw']} | "
            f"{c['short_desc']} | MRP: {c['mrp']}"
        )
    return "\n".join(lines)
