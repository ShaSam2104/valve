"""User authentication and management service."""

import bcrypt
from app.db.connection import get_db_connection


def authenticate(username: str, password: str) -> dict | None:
    conn = get_db_connection()
    row = conn.execute(
        "SELECT id, username, display_name, password_hash, role, is_active FROM users WHERE username = ?",
        (username,),
    ).fetchone()
    conn.close()

    if not row or not row["is_active"]:
        return None

    if bcrypt.checkpw(password.encode(), row["password_hash"].encode()):
        return {
            "id": row["id"],
            "username": row["username"],
            "display_name": row["display_name"],
            "role": row["role"],
        }
    return None


def create_user(username: str, display_name: str, password: str, role: str = "user"):
    password_hash = bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()
    conn = get_db_connection()
    conn.execute(
        "INSERT INTO users (username, display_name, password_hash, role) VALUES (?, ?, ?, ?)",
        (username, display_name, password_hash, role),
    )
    conn.commit()
    conn.close()


def list_users() -> list[dict]:
    conn = get_db_connection()
    rows = conn.execute(
        "SELECT id, username, display_name, role, is_active, created_at FROM users ORDER BY id"
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def update_user(user_id: int, updates: dict):
    conn = get_db_connection()
    allowed = {"display_name", "role", "is_active"}
    sets = []
    params = []
    for key, val in updates.items():
        if key in allowed:
            sets.append(f"{key} = ?")
            params.append(val)
    if sets:
        sets.append("updated_at = datetime('now')")
        params.append(user_id)
        conn.execute(f"UPDATE users SET {', '.join(sets)} WHERE id = ?", params)
        conn.commit()
    conn.close()


def reset_password(user_id: int, new_password: str):
    password_hash = bcrypt.hashpw(new_password.encode(), bcrypt.gensalt()).decode()
    conn = get_db_connection()
    conn.execute(
        "UPDATE users SET password_hash = ?, updated_at = datetime('now') WHERE id = ?",
        (password_hash, user_id),
    )
    conn.commit()
    conn.close()
