"""
history_service.py
──────────────────
SQLite-backed history storage for InvoiceAI.
Stores: filename, upload time, thumbnail (base64), extracted JSON, validation errors.
"""

import sqlite3
import json
import base64
import os
from datetime import datetime
from pathlib import Path

DB_PATH = Path("storage/history.db")


def _conn():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    return con


def init_db():
    """Create tables if they don't exist."""
    with _conn() as con:
        con.execute("""
            CREATE TABLE IF NOT EXISTS history (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                filename    TEXT    NOT NULL,
                uploaded_at TEXT    NOT NULL,
                image_path  TEXT    NOT NULL,
                thumbnail   TEXT    NOT NULL,
                result_json TEXT    NOT NULL,
                field_count INTEGER DEFAULT 0,
                filled_count INTEGER DEFAULT 0,
                error_count INTEGER DEFAULT 0
            )
        """)


def _make_thumbnail(image_path: str, size: int = 300) -> str:
    """
    Create a base64-encoded JPEG thumbnail from an image file.
    Falls back to empty string if PIL not available.
    """
    try:
        from PIL import Image
        img = Image.open(image_path)
        img.thumbnail((size, size * 2))
        import io
        buf = io.BytesIO()
        img.convert("RGB").save(buf, format="JPEG", quality=75)
        return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()
    except Exception:
        return ""


def save_history(filename: str, image_path: str, result: dict) -> int:
    """
    Save an extraction result to history.
    Returns the new record id.
    """
    # Count fields
    skip = {"validation_errors"}
    fields = {k: v for k, v in result.items() if k not in skip}
    field_count  = len(fields)
    filled_count = sum(1 for v in fields.values() if v not in (None, "", "null"))
    error_count  = len(result.get("validation_errors", []))

    thumbnail = _make_thumbnail(image_path)
    uploaded_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    with _conn() as con:
        cur = con.execute("""
            INSERT INTO history
              (filename, uploaded_at, image_path, thumbnail, result_json,
               field_count, filled_count, error_count)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            filename, uploaded_at, str(image_path),
            thumbnail, json.dumps(result),
            field_count, filled_count, error_count
        ))
        return cur.lastrowid


def get_history(limit: int = 50) -> list[dict]:
    """Return recent history records (newest first), without thumbnail to keep response light."""
    with _conn() as con:
        rows = con.execute("""
            SELECT id, filename, uploaded_at, image_path,
                   thumbnail, field_count, filled_count, error_count
            FROM history
            ORDER BY id DESC
            LIMIT ?
        """, (limit,)).fetchall()
    return [dict(r) for r in rows]


def get_history_item(record_id: int) -> dict | None:
    """Return a single history record including full result_json."""
    with _conn() as con:
        row = con.execute("""
            SELECT id, filename, uploaded_at, image_path,
                   thumbnail, result_json, field_count, filled_count, error_count
            FROM history WHERE id = ?
        """, (record_id,)).fetchone()
    if not row:
        return None
    item = dict(row)
    item["result"] = json.loads(item.pop("result_json"))
    return item


def delete_history_item(record_id: int) -> bool:
    """Delete a single history record."""
    with _conn() as con:
        cur = con.execute("DELETE FROM history WHERE id = ?", (record_id,))
        return cur.rowcount > 0


def clear_history() -> int:
    """Delete all history records. Returns number of deleted rows."""
    with _conn() as con:
        cur = con.execute("DELETE FROM history")
        return cur.rowcount