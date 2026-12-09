"""SQLite persistence for quotations, drafts, auth sessions, corrections, custom items, and WhatsApp bot sessions."""

from __future__ import annotations

import base64
import json
import os
import secrets
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

DEFAULT_DB_PATH = Path(__file__).resolve().parent / "data" / "skylift.db"
MAX_QUOTATIONS = 20


def get_db_path() -> Path:
    env_path = os.environ.get("SKYLIFT_DB_PATH")
    path = Path(env_path) if env_path else DEFAULT_DB_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def _connect() -> sqlite3.Connection:
    conn = sqlite3.connect(str(get_db_path()), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def normalize_key(text: str) -> str:
    """Normalize an OCR string for reliable correction lookup."""
    return " ".join(text.strip().lower().split())


def init_db() -> None:
    with _connect() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS quotations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                client_name TEXT NOT NULL,
                location TEXT DEFAULT '',
                quotation_date TEXT NOT NULL,
                amount INTEGER NOT NULL,
                form_answers_json TEXT NOT NULL,
                items_json TEXT NOT NULL,
                pdf_bytes BLOB NOT NULL,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS corrections (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ocr_key TEXT UNIQUE NOT NULL,
                ocr_text TEXT NOT NULL,
                final_text TEXT NOT NULL,
                action TEXT NOT NULL DEFAULT 'rename',
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS custom_items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                item_name TEXT UNIQUE NOT NULL,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS draft_state (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                state_json TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS auth_tokens (
                token TEXT PRIMARY KEY,
                expires_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS wa_sessions (
                phone TEXT PRIMARY KEY,
                state_json TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
            """
        )


def save_quotation(
    client_name: str,
    location: str,
    quotation_date: str,
    amount: int,
    form_answers: dict[str, Any],
    items: list[dict[str, Any]],
    pdf_bytes: bytes,
) -> int:
    init_db()
    now = datetime.now().isoformat(timespec="seconds")
    with _connect() as conn:
        cur = conn.execute(
            """
            INSERT INTO quotations
                (client_name, location, quotation_date, amount, form_answers_json, items_json, pdf_bytes, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                client_name.strip(),
                location.strip(),
                quotation_date.strip(),
                int(amount),
                json.dumps(form_answers, ensure_ascii=False),
                json.dumps(items, ensure_ascii=False),
                sqlite3.Binary(pdf_bytes),
                now,
            ),
        )
        qid = int(cur.lastrowid)
        conn.execute(
            """
            DELETE FROM quotations
            WHERE id NOT IN (
                SELECT id FROM quotations ORDER BY id DESC LIMIT ?
            )
            """,
            (MAX_QUOTATIONS,),
        )
    return qid


def get_recent_quotations(limit: int = MAX_QUOTATIONS) -> list[dict[str, Any]]:
    init_db()
    with _connect() as conn:
        rows = conn.execute(
            """
            SELECT id, client_name, location, quotation_date, amount,
                   form_answers_json, items_json, pdf_bytes, created_at
            FROM quotations
            ORDER BY id DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
    result = []
    for r in rows:
        result.append(
            {
                "id": r["id"],
                "client_name": r["client_name"],
                "location": r["location"],
                "quotation_date": r["quotation_date"],
                "amount": r["amount"],
                "form_answers": json.loads(r["form_answers_json"]),
                "items": json.loads(r["items_json"]),
                "pdf_bytes": bytes(r["pdf_bytes"]),
                "created_at": r["created_at"],
            }
        )
    return result


def get_quotation(qid: int) -> dict[str, Any] | None:
    init_db()
    with _connect() as conn:
        r = conn.execute(
            """
            SELECT id, client_name, location, quotation_date, amount,
                   form_answers_json, items_json, pdf_bytes, created_at
            FROM quotations WHERE id = ?
            """,
            (qid,),
        ).fetchone()
    if not r:
        return None
    return {
        "id": r["id"],
        "client_name": r["client_name"],
        "location": r["location"],
        "quotation_date": r["quotation_date"],
        "amount": r["amount"],
        "form_answers": json.loads(r["form_answers_json"]),
        "items": json.loads(r["items_json"]),
        "pdf_bytes": bytes(r["pdf_bytes"]),
        "created_at": r["created_at"],
    }


def save_correction(ocr_text: str, final_text: str, action: str = "rename") -> None:
    key = normalize_key(ocr_text)
    if not key:
        return
    init_db()
    now = datetime.now().isoformat(timespec="seconds")
    with _connect() as conn:
        conn.execute(
            """
            INSERT INTO corrections (ocr_key, ocr_text, final_text, action, updated_at)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(ocr_key) DO UPDATE SET
                ocr_text = excluded.ocr_text,
                final_text = excluded.final_text,
                action = excluded.action,
                updated_at = excluded.updated_at
            """,
            (key, ocr_text.strip(), final_text.strip(), action, now),
        )


def get_all_corrections() -> dict[str, dict[str, str]]:
    init_db()
    with _connect() as conn:
        rows = conn.execute(
            "SELECT ocr_key, ocr_text, final_text, action FROM corrections"
        ).fetchall()
    return {
        r["ocr_key"]: {
            "ocr_text": r["ocr_text"],
            "final_text": r["final_text"],
            "action": r["action"],
        }
        for r in rows
    }


def add_custom_item(item_name: str) -> None:
    cleaned = " ".join(item_name.strip().split())
    if not cleaned:
        return
    init_db()
    now = datetime.now().isoformat(timespec="seconds")
    with _connect() as conn:
        conn.execute(
            """
            INSERT OR IGNORE INTO custom_items (item_name, created_at)
            VALUES (?, ?)
            """,
            (cleaned, now),
        )


def get_custom_items() -> list[str]:
    init_db()
    with _connect() as conn:
        rows = conn.execute(
            "SELECT item_name FROM custom_items ORDER BY id ASC"
        ).fetchall()
    return [r["item_name"] for r in rows]


def save_draft(state: dict[str, Any]) -> None:
    """Persist unfinished wizard state so the user resumes right where they paused."""
    init_db()
    now = datetime.now().isoformat(timespec="seconds")
    payload = json.dumps(state, ensure_ascii=False)
    with _connect() as conn:
        conn.execute(
            """
            INSERT INTO draft_state (id, state_json, updated_at)
            VALUES (1, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                state_json = excluded.state_json,
                updated_at = excluded.updated_at
            """,
            (payload, now),
        )


def load_draft() -> dict[str, Any] | None:
    init_db()
    with _connect() as conn:
        row = conn.execute("SELECT state_json FROM draft_state WHERE id = 1").fetchone()
    if not row:
        return None
    try:
        data = json.loads(row["state_json"])
        return data if isinstance(data, dict) else None
    except Exception:
        return None


def clear_draft() -> None:
    init_db()
    with _connect() as conn:
        conn.execute("DELETE FROM draft_state WHERE id = 1")


def create_auth_token(days: int = 14) -> str:
    init_db()
    token = secrets.token_urlsafe(24)
    expires = (datetime.now() + timedelta(days=days)).isoformat(timespec="seconds")
    with _connect() as conn:
        conn.execute(
            "INSERT INTO auth_tokens (token, expires_at) VALUES (?, ?)",
            (token, expires),
        )
    return token


def validate_auth_token(token: str | None) -> bool:
    if not token:
        return False
    init_db()
    with _connect() as conn:
        row = conn.execute(
            "SELECT expires_at FROM auth_tokens WHERE token = ?", (token,)
        ).fetchone()
    if not row:
        return False
    try:
        return datetime.fromisoformat(row["expires_at"]) > datetime.now()
    except Exception:
        return False


def revoke_auth_token(token: str | None) -> None:
    if not token:
        return
    init_db()
    with _connect() as conn:
        conn.execute("DELETE FROM auth_tokens WHERE token = ?", (token,))


def get_wa_session(phone: str) -> dict[str, Any] | None:
    init_db()
    with _connect() as conn:
        row = conn.execute(
            "SELECT state_json FROM wa_sessions WHERE phone = ?", (phone,)
        ).fetchone()
    if not row:
        return None
    try:
        return json.loads(row["state_json"])
    except Exception:
        return None


def save_wa_session(phone: str, state: dict[str, Any]) -> None:
    init_db()
    now = datetime.now().isoformat(timespec="seconds")
    with _connect() as conn:
        conn.execute(
            """
            INSERT INTO wa_sessions (phone, state_json, updated_at)
            VALUES (?, ?, ?)
            ON CONFLICT(phone) DO UPDATE SET
                state_json = excluded.state_json,
                updated_at = excluded.updated_at
            """,
            (phone, json.dumps(state, ensure_ascii=False), now),
        )


def clear_wa_session(phone: str) -> None:
    init_db()
    with _connect() as conn:
        conn.execute("DELETE FROM wa_sessions WHERE phone = ?", (phone,))


def export_backup_json() -> str:
    init_db()
    quotations = get_recent_quotations(MAX_QUOTATIONS)
    exported_q = []
    for q in reversed(quotations):
        exported_q.append(
            {
                "client_name": q["client_name"],
                "location": q["location"],
                "quotation_date": q["quotation_date"],
                "amount": q["amount"],
                "form_answers": q["form_answers"],
                "items": q["items"],
                "pdf_base64": base64.b64encode(q["pdf_bytes"]).decode("ascii"),
                "created_at": q["created_at"],
            }
        )
    corrections = list(get_all_corrections().values())
    custom_items = get_custom_items()
    payload = {
        "app": "Skylift Elevators Quotation App",
        "version": 1,
        "exported_at": datetime.now().isoformat(timespec="seconds"),
        "quotations": exported_q,
        "corrections": corrections,
        "custom_items": custom_items,
    }
    return json.dumps(payload, indent=2, ensure_ascii=False)


def restore_backup_json(json_str: str) -> tuple[int, int, int]:
    data = json.loads(json_str)
    if not isinstance(data, dict) or "quotations" not in data:
        raise ValueError("Invalid backup file format.")
    init_db()
    q_count = 0
    c_count = 0
    i_count = 0

    for item in data.get("custom_items", []):
        if isinstance(item, str) and item.strip():
            add_custom_item(item)
            i_count += 1

    for corr in data.get("corrections", []):
        if isinstance(corr, dict) and corr.get("ocr_text"):
            save_correction(
                corr["ocr_text"],
                corr.get("final_text", ""),
                corr.get("action", "rename"),
            )
            c_count += 1

    for q in data.get("quotations", []):
        if not isinstance(q, dict) or not q.get("client_name"):
            continue
        pdf_b64 = q.get("pdf_base64", "")
        pdf_bytes = base64.b64decode(pdf_b64) if pdf_b64 else b""
        save_quotation(
            client_name=q["client_name"],
            location=q.get("location", ""),
            quotation_date=q.get("quotation_date", ""),
            amount=int(q.get("amount", 0)),
            form_answers=q.get("form_answers", {}),
            items=q.get("items", []),
            pdf_bytes=pdf_bytes,
        )
        q_count += 1

    return q_count, c_count, i_count
