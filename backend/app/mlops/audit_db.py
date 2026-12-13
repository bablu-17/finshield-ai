"""SQLite-backed audit log, multi-user OTP auth, profiles, daily logs, and history."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from typing import Any

from app.config import DB_PATH


def _connect() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def _ensure_column(conn: sqlite3.Connection, table: str, column: str, definition: str) -> None:
    cols = {row["name"] for row in conn.execute(f"PRAGMA table_info({table})").fetchall()}
    if column not in cols:
        conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")


def init_db() -> None:
    """Create auth, profile, daily log, history, and operational tables if absent."""
    with _connect() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                contact TEXT UNIQUE NOT NULL,
                name TEXT NOT NULL DEFAULT 'Friend',
                created_at TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS otp_codes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                contact TEXT NOT NULL,
                otp_hash TEXT NOT NULL,
                salt TEXT NOT NULL,
                channel TEXT NOT NULL,
                expires_at TEXT NOT NULL,
                attempts INTEGER NOT NULL DEFAULT 0,
                verified INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS auth_sessions (
                token TEXT PRIMARY KEY,
                user_id INTEGER NOT NULL,
                contact TEXT NOT NULL,
                expires_at TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS audit_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT NOT NULL,
                feature_area TEXT NOT NULL,
                risk_level TEXT NOT NULL,
                score REAL NOT NULL,
                engine_used TEXT NOT NULL,
                model_version TEXT NOT NULL,
                latency_ms REAL NOT NULL,
                summary TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS live_feature_samples (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT NOT NULL,
                emi_ratio REAL NOT NULL,
                buffer_days REAL NOT NULL,
                spend_ratio REAL NOT NULL,
                savings_rate REAL NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS ops_counters (
                key TEXT PRIMARY KEY,
                value INTEGER NOT NULL DEFAULT 0
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS user_profile (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER UNIQUE NOT NULL DEFAULT 1,
                name TEXT NOT NULL DEFAULT 'Friend',
                preferred_language TEXT NOT NULL DEFAULT 'en',
                monthly_income_inr REAL NOT NULL DEFAULT 35000,
                fixed_bills_inr REAL NOT NULL DEFAULT 14000,
                existing_emis_inr REAL NOT NULL DEFAULT 4500,
                current_savings_inr REAL NOT NULL DEFAULT 22000,
                income_type TEXT NOT NULL DEFAULT 'salaried',
                days_to_payday INTEGER NOT NULL DEFAULT 15,
                updated_at TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS daily_entries (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL DEFAULT 1,
                timestamp TEXT NOT NULL,
                entry_type TEXT NOT NULL,
                amount_inr REAL NOT NULL,
                category TEXT NOT NULL,
                note TEXT NOT NULL,
                source TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS saved_reports (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL DEFAULT 1,
                timestamp TEXT NOT NULL,
                feature_area TEXT NOT NULL,
                risk_level TEXT NOT NULL,
                title TEXT NOT NULL,
                request_json TEXT NOT NULL,
                response_json TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS chat_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL DEFAULT 1,
                timestamp TEXT NOT NULL,
                user_text TEXT NOT NULL,
                language TEXT NOT NULL,
                intent TEXT NOT NULL,
                risk_level TEXT NOT NULL,
                voice_reply TEXT NOT NULL,
                response_json TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS voice_recordings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL DEFAULT 1,
                timestamp TEXT NOT NULL,
                filename TEXT NOT NULL,
                mime_type TEXT NOT NULL,
                size_bytes INTEGER NOT NULL,
                language TEXT NOT NULL,
                transcript TEXT NOT NULL,
                transcription_engine TEXT NOT NULL,
                chat_id INTEGER
            )
            """
        )

        # Safe schema upgrades if an older DB exists
        for tbl in ("user_profile", "daily_entries", "saved_reports", "chat_history", "voice_recordings"):
            _ensure_column(conn, tbl, "user_id", "INTEGER NOT NULL DEFAULT 1")

        conn.execute(
            "INSERT OR IGNORE INTO ops_counters (key, value) VALUES ('quarantined_records', 0)"
        )
        now = datetime.now(timezone.utc).isoformat()
        conn.execute(
            "INSERT OR IGNORE INTO users (id, contact, name, created_at) VALUES (1, 'guest@finshield.local', 'Friend', ?)",
            (now,),
        )
        conn.execute(
            """
            INSERT OR IGNORE INTO user_profile
            (user_id, name, preferred_language, monthly_income_inr, fixed_bills_inr, existing_emis_inr, current_savings_inr, income_type, days_to_payday, updated_at)
            VALUES (1, 'Friend', 'en', 35000, 14000, 4500, 22000, 'salaried', 15, ?)
            """,
            (now,),
        )
        conn.commit()


def ensure_user_profile(user_id: int, default_name: str = "Friend") -> dict[str, Any]:
    now = datetime.now(timezone.utc).isoformat()
    with _connect() as conn:
        row = conn.execute("SELECT * FROM user_profile WHERE user_id = ?", (user_id,)).fetchone()
        if not row:
            conn.execute(
                """
                INSERT INTO user_profile
                (user_id, name, preferred_language, monthly_income_inr, fixed_bills_inr, existing_emis_inr, current_savings_inr, income_type, days_to_payday, updated_at)
                VALUES (?, ?, 'en', 35000, 14000, 4500, 22000, 'salaried', 15, ?)
                """,
                (user_id, default_name.strip() or "Friend", now),
            )
            conn.commit()
            row = conn.execute("SELECT * FROM user_profile WHERE user_id = ?", (user_id,)).fetchone()
        return dict(row)


def get_user_profile(user_id: int = 1) -> dict[str, Any]:
    return ensure_user_profile(user_id)


def save_user_profile(
    name: str,
    preferred_language: str,
    monthly_income_inr: float,
    fixed_bills_inr: float,
    existing_emis_inr: float,
    current_savings_inr: float,
    income_type: str,
    days_to_payday: int,
    user_id: int = 1,
) -> dict[str, Any]:
    ensure_user_profile(user_id, name)
    ts = datetime.now(timezone.utc).isoformat()
    with _connect() as conn:
        conn.execute(
            """
            UPDATE user_profile
            SET name = ?, preferred_language = ?, monthly_income_inr = ?, fixed_bills_inr = ?,
                existing_emis_inr = ?, current_savings_inr = ?, income_type = ?, days_to_payday = ?, updated_at = ?
            WHERE user_id = ?
            """,
            (
                name.strip() or "Friend",
                preferred_language,
                max(0.0, monthly_income_inr),
                max(0.0, fixed_bills_inr),
                max(0.0, existing_emis_inr),
                max(0.0, current_savings_inr),
                income_type,
                max(0, min(31, days_to_payday)),
                ts,
                user_id,
            ),
        )
        conn.execute(
            "UPDATE users SET name = ? WHERE id = ?",
            (name.strip() or "Friend", user_id),
        )
        conn.commit()
    return get_user_profile(user_id)


def update_preferred_language(language: str, user_id: int = 1) -> dict[str, Any]:
    ensure_user_profile(user_id)
    ts = datetime.now(timezone.utc).isoformat()
    with _connect() as conn:
        conn.execute(
            "UPDATE user_profile SET preferred_language = ?, updated_at = ? WHERE user_id = ?",
            (language, ts, user_id),
        )
        conn.commit()
    return get_user_profile(user_id)


def add_daily_entry(
    entry_type: str,
    amount_inr: float,
    category: str,
    note: str,
    source: str = "voice_chat",
    user_id: int = 1,
) -> dict[str, Any]:
    ts = datetime.now(timezone.utc).isoformat()
    with _connect() as conn:
        cur = conn.execute(
            """
            INSERT INTO daily_entries (user_id, timestamp, entry_type, amount_inr, category, note, source)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (user_id, ts, entry_type, round(max(0.0, amount_inr), 2), category, note[:180], source),
        )
        conn.commit()
        row = conn.execute("SELECT * FROM daily_entries WHERE id = ?", (cur.lastrowid,)).fetchone()
        return dict(row)


def get_daily_entries(limit: int = 25, user_id: int = 1) -> list[dict[str, Any]]:
    with _connect() as conn:
        rows = conn.execute(
            "SELECT * FROM daily_entries WHERE user_id = ? ORDER BY id DESC LIMIT ?",
            (user_id, limit),
        ).fetchall()
        return [dict(r) for r in rows]


def get_daily_totals(user_id: int = 1) -> tuple[float, float]:
    """Return (total_logged_expenses_inr, total_logged_extra_income_inr)."""
    with _connect() as conn:
        exp_row = conn.execute(
            "SELECT COALESCE(SUM(amount_inr), 0) AS s FROM daily_entries WHERE user_id = ? AND entry_type = 'expense'",
            (user_id,),
        ).fetchone()
        inc_row = conn.execute(
            "SELECT COALESCE(SUM(amount_inr), 0) AS s FROM daily_entries WHERE user_id = ? AND entry_type = 'income'",
            (user_id,),
        ).fetchone()
        return float(exp_row["s"]), float(inc_row["s"])


def delete_daily_entry(entry_id: int, user_id: int = 1) -> None:
    with _connect() as conn:
        conn.execute("DELETE FROM daily_entries WHERE id = ? AND user_id = ?", (entry_id, user_id))
        conn.commit()


def clear_daily_entries(user_id: int = 1) -> None:
    with _connect() as conn:
        conn.execute("DELETE FROM daily_entries WHERE user_id = ?", (user_id,))
        conn.commit()


def save_report(
    feature_area: str,
    risk_level: str,
    title: str,
    request_payload: dict[str, Any],
    response_payload: dict[str, Any],
    user_id: int = 1,
) -> dict[str, Any]:
    ts = datetime.now(timezone.utc).isoformat()
    with _connect() as conn:
        cur = conn.execute(
            """
            INSERT INTO saved_reports (user_id, timestamp, feature_area, risk_level, title, request_json, response_json)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                user_id,
                ts,
                feature_area,
                risk_level,
                title[:180],
                json.dumps(request_payload),
                json.dumps(response_payload),
            ),
        )
        conn.commit()
        row = conn.execute("SELECT * FROM saved_reports WHERE id = ?", (cur.lastrowid,)).fetchone()
        return _decode_report_row(row)


def _decode_report_row(row: sqlite3.Row) -> dict[str, Any]:
    d = dict(row)
    d["request_data"] = json.loads(d.pop("request_json"))
    d["response_data"] = json.loads(d.pop("response_json"))
    return d


def get_saved_reports(
    feature_area: str | None = None,
    limit: int = 15,
    user_id: int = 1,
) -> list[dict[str, Any]]:
    with _connect() as conn:
        if feature_area:
            rows = conn.execute(
                "SELECT * FROM saved_reports WHERE user_id = ? AND feature_area = ? ORDER BY id DESC LIMIT ?",
                (user_id, feature_area, limit),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM saved_reports WHERE user_id = ? ORDER BY id DESC LIMIT ?",
                (user_id, limit),
            ).fetchall()
        return [_decode_report_row(r) for r in rows]


def delete_saved_report(report_id: int, user_id: int = 1) -> None:
    with _connect() as conn:
        conn.execute("DELETE FROM saved_reports WHERE id = ? AND user_id = ?", (report_id, user_id))
        conn.commit()


def save_chat_message(
    user_text: str,
    language: str,
    intent: str,
    risk_level: str,
    voice_reply: str,
    response_payload: dict[str, Any],
    user_id: int = 1,
) -> dict[str, Any]:
    ts = datetime.now(timezone.utc).isoformat()
    with _connect() as conn:
        cur = conn.execute(
            """
            INSERT INTO chat_history (user_id, timestamp, user_text, language, intent, risk_level, voice_reply, response_json)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (user_id, ts, user_text[:500], language, intent, risk_level, voice_reply[:600], json.dumps(response_payload)),
        )
        conn.commit()
        row = conn.execute("SELECT * FROM chat_history WHERE id = ?", (cur.lastrowid,)).fetchone()
        return _decode_chat_row(row)


def _decode_chat_row(row: sqlite3.Row) -> dict[str, Any]:
    d = dict(row)
    d["response_data"] = json.loads(d.pop("response_json"))
    return d


def get_chat_history(limit: int = 20, user_id: int = 1) -> list[dict[str, Any]]:
    with _connect() as conn:
        rows = conn.execute(
            "SELECT * FROM chat_history WHERE user_id = ? ORDER BY id DESC LIMIT ?",
            (user_id, limit),
        ).fetchall()
        return [_decode_chat_row(r) for r in rows]


def save_voice_recording(
    filename: str,
    mime_type: str,
    size_bytes: int,
    language: str,
    transcript: str,
    transcription_engine: str,
    chat_id: int | None = None,
    user_id: int = 1,
) -> dict[str, Any]:
    ts = datetime.now(timezone.utc).isoformat()
    with _connect() as conn:
        cur = conn.execute(
            """
            INSERT INTO voice_recordings
            (user_id, timestamp, filename, mime_type, size_bytes, language, transcript, transcription_engine, chat_id)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (user_id, ts, filename, mime_type, size_bytes, language, transcript[:600], transcription_engine, chat_id),
        )
        conn.commit()
        row = conn.execute("SELECT * FROM voice_recordings WHERE id = ?", (cur.lastrowid,)).fetchone()
        return dict(row)


def get_voice_recordings(limit: int = 15, user_id: int = 1) -> list[dict[str, Any]]:
    with _connect() as conn:
        rows = conn.execute(
            "SELECT * FROM voice_recordings WHERE user_id = ? ORDER BY id DESC LIMIT ?",
            (user_id, limit),
        ).fetchall()
        return [dict(r) for r in rows]


def get_voice_recording_by_id(recording_id: int) -> dict[str, Any] | None:
    with _connect() as conn:
        row = conn.execute("SELECT * FROM voice_recordings WHERE id = ?", (recording_id,)).fetchone()
        return dict(row) if row else None


# ---- OTP & Session Auth Persistence ----

def store_otp_code(
    contact: str,
    otp_hash: str,
    salt: str,
    channel: str,
    expires_at: str,
) -> None:
    now = datetime.now(timezone.utc).isoformat()
    with _connect() as conn:
        conn.execute(
            """
            INSERT INTO otp_codes (contact, otp_hash, salt, channel, expires_at, attempts, verified, created_at)
            VALUES (?, ?, ?, ?, ?, 0, 0, ?)
            """,
            (contact, otp_hash, salt, channel, expires_at, now),
        )
        conn.commit()


def get_latest_active_otp(contact: str) -> dict[str, Any] | None:
    with _connect() as conn:
        row = conn.execute(
            """
            SELECT * FROM otp_codes
            WHERE contact = ? AND verified = 0
            ORDER BY id DESC LIMIT 1
            """,
            (contact,),
        ).fetchone()
        return dict(row) if row else None


def increment_otp_attempts(otp_id: int) -> None:
    with _connect() as conn:
        conn.execute("UPDATE otp_codes SET attempts = attempts + 1 WHERE id = ?", (otp_id,))
        conn.commit()


def mark_otp_verified(otp_id: int) -> None:
    with _connect() as conn:
        conn.execute("UPDATE otp_codes SET verified = 1 WHERE id = ?", (otp_id,))
        conn.commit()


def get_user_by_contact(contact: str) -> dict[str, Any] | None:
    with _connect() as conn:
        row = conn.execute("SELECT * FROM users WHERE contact = ?", (contact,)).fetchone()
        return dict(row) if row else None


def upsert_user(contact: str, name: str = "Friend") -> dict[str, Any]:
    now = datetime.now(timezone.utc).isoformat()
    clean_name = name.strip() or "Friend"
    with _connect() as conn:
        row = conn.execute("SELECT * FROM users WHERE contact = ?", (contact,)).fetchone()
        if row:
            user = dict(row)
            if name.strip() and name.strip() != "Friend":
                conn.execute("UPDATE users SET name = ? WHERE id = ?", (clean_name, user["id"]))
                conn.commit()
                user["name"] = clean_name
            ensure_user_profile(user["id"], user["name"])
            return user

        cur = conn.execute(
            "INSERT INTO users (contact, name, created_at) VALUES (?, ?, ?)",
            (contact, clean_name, now),
        )
        conn.commit()
        user_id = int(cur.lastrowid)
        ensure_user_profile(user_id, clean_name)
        row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        return dict(row)


def create_auth_session(token: str, user_id: int, contact: str, expires_at: str) -> None:
    now = datetime.now(timezone.utc).isoformat()
    with _connect() as conn:
        conn.execute(
            "INSERT INTO auth_sessions (token, user_id, contact, expires_at, created_at) VALUES (?, ?, ?, ?, ?)",
            (token, user_id, contact, expires_at, now),
        )
        conn.commit()


def get_session_user(token: str) -> dict[str, Any] | None:
    if not token:
        return None
    with _connect() as conn:
        row = conn.execute(
            """
            SELECT s.token, s.expires_at, u.id AS user_id, u.contact, u.name
            FROM auth_sessions s
            JOIN users u ON u.id = s.user_id
            WHERE s.token = ?
            """,
            (token,),
        ).fetchone()
        if not row:
            return None
        data = dict(row)
        if datetime.fromisoformat(data["expires_at"]) < datetime.now(timezone.utc):
            conn.execute("DELETE FROM auth_sessions WHERE token = ?", (token,))
            conn.commit()
            return None
        return data


def delete_auth_session(token: str) -> None:
    with _connect() as conn:
        conn.execute("DELETE FROM auth_sessions WHERE token = ?", (token,))
        conn.commit()


# ---- MLOps Audit & Telemetry ----

def record_audit(
    feature_area: str,
    risk_level: str,
    score: float,
    engine_used: str,
    model_version: str,
    latency_ms: float,
    summary: str,
) -> None:
    ts = datetime.now(timezone.utc).isoformat()
    with _connect() as conn:
        conn.execute(
            """
            INSERT INTO audit_logs
            (timestamp, feature_area, risk_level, score, engine_used, model_version, latency_ms, summary)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (ts, feature_area, risk_level, round(score, 2), engine_used, model_version, round(latency_ms, 2), summary[:240]),
        )
        conn.commit()


def record_live_features(
    emi_ratio: float,
    buffer_days: float,
    spend_ratio: float,
    savings_rate: float,
) -> None:
    ts = datetime.now(timezone.utc).isoformat()
    with _connect() as conn:
        conn.execute(
            """
            INSERT INTO live_feature_samples
            (timestamp, emi_ratio, buffer_days, spend_ratio, savings_rate)
            VALUES (?, ?, ?, ?, ?)
            """,
            (ts, emi_ratio, buffer_days, spend_ratio, savings_rate),
        )
        conn.commit()


def increment_quarantined(count: int) -> None:
    if count <= 0:
        return
    with _connect() as conn:
        conn.execute(
            """
            INSERT INTO ops_counters (key, value) VALUES ('quarantined_records', ?)
            ON CONFLICT(key) DO UPDATE SET value = value + ?
            """,
            (count, count),
        )
        conn.commit()


def get_quarantined_total() -> int:
    with _connect() as conn:
        row = conn.execute(
            "SELECT value FROM ops_counters WHERE key = 'quarantined_records'"
        ).fetchone()
        return int(row["value"]) if row else 0


def get_recent_audit_logs(limit: int = 20) -> list[dict[str, Any]]:
    with _connect() as conn:
        rows = conn.execute(
            "SELECT * FROM audit_logs ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()
        return [dict(r) for r in rows]


def get_prediction_counts() -> tuple[int, int]:
    with _connect() as conn:
        total_row = conn.execute("SELECT COUNT(*) AS cnt FROM audit_logs").fetchone()
        fb_row = conn.execute(
            "SELECT COUNT(*) AS cnt FROM audit_logs WHERE engine_used = 'SAFETY_FALLBACK'"
        ).fetchone()
        return int(total_row["cnt"]), int(fb_row["cnt"])


def get_recent_live_features(limit: int = 250) -> list[dict[str, float]]:
    with _connect() as conn:
        rows = conn.execute(
            """
            SELECT emi_ratio, buffer_days, spend_ratio, savings_rate
            FROM live_feature_samples
            ORDER BY id DESC LIMIT ?
            """,
            (limit,),
        ).fetchall()
        return [dict(r) for r in rows]


def clear_live_features() -> None:
    with _connect() as conn:
        conn.execute("DELETE FROM live_feature_samples")
        conn.commit()
