import sqlite3
import os
import secrets
import string
from datetime import datetime, timedelta

DB_PATH = os.environ.get("DB_PATH", "vip_bot.db")


def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_conn()
    c = conn.cursor()

    # VIP Users — token দিয়ে access
    c.execute("""
        CREATE TABLE IF NOT EXISTS vip_users (
            user_id     INTEGER PRIMARY KEY,
            username    TEXT,
            full_name   TEXT,
            token       TEXT,
            added_at    TEXT,
            expires_at  TEXT,
            is_active   INTEGER DEFAULT 1,
            note        TEXT
        )
    """)

    # VIP Tokens — Admin তৈরি করে, user redeem করে
    c.execute("""
        CREATE TABLE IF NOT EXISTS vip_tokens (
            token       TEXT PRIMARY KEY,
            days        INTEGER DEFAULT 30,
            created_by  INTEGER,
            created_at  TEXT,
            used_by     INTEGER DEFAULT NULL,
            used_at     TEXT DEFAULT NULL,
            is_used     INTEGER DEFAULT 0,
            note        TEXT
        )
    """)

    # Free Users — নিজেদের API key দেয়
    c.execute("""
        CREATE TABLE IF NOT EXISTS free_users (
            user_id     INTEGER PRIMARY KEY,
            username    TEXT,
            full_name   TEXT,
            api_key     TEXT,
            key_added_at TEXT,
            key_expires_at TEXT,
            is_active   INTEGER DEFAULT 1
        )
    """)

    # API Key Pool — সব free user-এর key জমা থাকে
    c.execute("""
        CREATE TABLE IF NOT EXISTS api_keys (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id     INTEGER,
            api_key     TEXT UNIQUE,
            added_at    TEXT,
            expires_at  TEXT,
            is_active   INTEGER DEFAULT 1,
            fail_count  INTEGER DEFAULT 0
        )
    """)

    # User Settings
    c.execute("""
        CREATE TABLE IF NOT EXISTS user_settings (
            user_id     INTEGER PRIMARY KEY,
            pairs       TEXT DEFAULT 'EUR/USD,GBP/USD',
            timeframe   TEXT DEFAULT 'M5',
            auto_signal INTEGER DEFAULT 1,
            user_type   TEXT DEFAULT 'free'
        )
    """)

    # Signal Logs
    c.execute("""
        CREATE TABLE IF NOT EXISTS signal_logs (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id     INTEGER,
            asset       TEXT,
            timeframe   TEXT,
            signal      TEXT,
            confidence  INTEGER,
            sent_at     TEXT
        )
    """)

    # Bot Config
    c.execute("""
        CREATE TABLE IF NOT EXISTS bot_config (
            key   TEXT PRIMARY KEY,
            value TEXT
        )
    """)

    defaults = [
        ("public_channel", "@YourPublicChannel"),
        ("admin_username", "@YourAdminUsername"),
        ("auto_scan", "1"),
        ("scan_interval", "5"),
        ("min_confidence", "70"),
        ("default_vip_days", "30"),
        ("free_key_hours", "12"),
    ]
    for key, val in defaults:
        c.execute("INSERT OR IGNORE INTO bot_config (key, value) VALUES (?, ?)", (key, val))

    conn.commit()
    conn.close()
    print("✅ Database initialized")


# ─── Token জেনারেটর ──────────────────────

def generate_token(prefix="VIP", length=8):
    chars = string.ascii_uppercase + string.digits
    rand = ''.join(secrets.choice(chars) for _ in range(length))
    return f"{prefix}-{rand}"


# ─── VIP Token (Admin তৈরি করে) ──────────

def create_vip_token(admin_id: int, days: int = 30, note: str = "") -> str:
    token = generate_token()
    conn = get_conn()
    conn.execute("""
        INSERT INTO vip_tokens (token, days, created_by, created_at, note)
        VALUES (?, ?, ?, ?, ?)
    """, (token, days, admin_id, datetime.now().strftime("%Y-%m-%d %H:%M"), note))
    conn.commit()
    conn.close()
    return token


def get_token_info(token: str) -> dict | None:
    conn = get_conn()
    row = conn.execute("SELECT * FROM vip_tokens WHERE token=?", (token,)).fetchone()
    conn.close()
    return dict(row) if row else None


def redeem_vip_token(token: str, user_id: int, username: str, full_name: str) -> dict:
    """
    ইউজার token দিয়ে VIP access নেয়
    return: {"ok": True/False, "msg": "..."}
    """
    conn = get_conn()
    row = conn.execute("SELECT * FROM vip_tokens WHERE token=?", (token,)).fetchone()

    if not row:
        conn.close()
        return {"ok": False, "msg": "❌ Token সঠিক নয়।"}

    if row['is_used']:
        conn.close()
        return {"ok": False, "msg": "❌ এই Token আগেই ব্যবহার হয়েছে।"}

    days = row['days']
    expires_at = (datetime.now() + timedelta(days=days)).strftime("%Y-%m-%d")
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M")

    # Token mark as used
    conn.execute("""
        UPDATE vip_tokens SET is_used=1, used_by=?, used_at=? WHERE token=?
    """, (user_id, now_str, token))

    # VIP user যোগ করো
    conn.execute("""
        INSERT OR REPLACE INTO vip_users
        (user_id, username, full_name, token, added_at, expires_at, is_active)
        VALUES (?, ?, ?, ?, ?, ?, 1)
    """, (user_id, username, full_name, token, now_str, expires_at))

    # Settings সেট করো
    existing = conn.execute("SELECT * FROM user_settings WHERE user_id=?", (user_id,)).fetchone()
    if not existing:
        conn.execute("""
            INSERT INTO user_settings (user_id, pairs, timeframe, auto_signal, user_type)
            VALUES (?, 'EUR/USD,GBP/USD', 'M5', 1, 'vip')
        """, (user_id,))
    else:
        conn.execute("UPDATE user_settings SET user_type='vip' WHERE user_id=?", (user_id,))

    conn.commit()
    conn.close()
    return {"ok": True, "msg": f"✅ VIP Access পেয়েছ! মেয়াদ: {days} দিন ({expires_at} পর্যন্ত)"}


def get_all_vip_tokens(admin_id: int = None) -> list:
    conn = get_conn()
    rows = conn.execute(
        "SELECT * FROM vip_tokens ORDER BY created_at DESC LIMIT 50"
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


# ─── VIP User ───────────────────────────

def is_vip(user_id: int) -> bool:
    conn = get_conn()
    row = conn.execute(
        "SELECT is_active, expires_at FROM vip_users WHERE user_id=? AND is_active=1",
        (user_id,)
    ).fetchone()
    conn.close()
    if not row:
        return False
    if row['expires_at']:
        if datetime.now().strftime("%Y-%m-%d") > row['expires_at']:
            _expire_vip(user_id)
            return False
    return True


def _expire_vip(user_id: int):
    conn = get_conn()
    conn.execute("UPDATE vip_users SET is_active=0 WHERE user_id=?", (user_id,))
    conn.execute("UPDATE user_settings SET user_type='expired' WHERE user_id=?", (user_id,))
    conn.commit()
    conn.close()


def remove_vip(user_id: int):
    conn = get_conn()
    conn.execute("UPDATE vip_users SET is_active=0 WHERE user_id=?", (user_id,))
    conn.execute("UPDATE user_settings SET user_type='free' WHERE user_id=?", (user_id,))
    conn.commit()
    conn.close()


def get_vip_info(user_id: int) -> dict | None:
    conn = get_conn()
    row = conn.execute("SELECT * FROM vip_users WHERE user_id=?", (user_id,)).fetchone()
    conn.close()
    return dict(row) if row else None


def get_all_vip() -> list:
    conn = get_conn()
    rows = conn.execute(
        "SELECT * FROM vip_users WHERE is_active=1 ORDER BY added_at DESC"
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_all_active_vip_ids() -> list:
    conn = get_conn()
    rows = conn.execute(
        "SELECT user_id FROM vip_users WHERE is_active=1"
    ).fetchall()
    conn.close()
    return [r['user_id'] for r in rows]


# ─── Free User API Key ───────────────────

def register_free_user(user_id: int, username: str, full_name: str) -> bool:
    conn = get_conn()
    conn.execute("""
        INSERT OR IGNORE INTO free_users (user_id, username, full_name)
        VALUES (?, ?, ?)
    """, (user_id, username, full_name))
    existing = conn.execute("SELECT * FROM user_settings WHERE user_id=?", (user_id,)).fetchone()
    if not existing:
        conn.execute("""
            INSERT INTO user_settings (user_id, pairs, timeframe, auto_signal, user_type)
            VALUES (?, 'EUR/USD,GBP/USD', 'M5', 1, 'free')
        """, (user_id,))
    conn.commit()
    conn.close()
    return True


def save_free_api_key(user_id: int, api_key: str) -> bool:
    """Free user-এর API key সেভ করো (১২ ঘণ্টার মেয়াদ)"""
    hours = int(get_config("free_key_hours") or "12")
    now = datetime.now()
    expires_at = (now + timedelta(hours=hours)).strftime("%Y-%m-%d %H:%M")

    conn = get_conn()
    # আগের key নিষ্ক্রিয় করো
    conn.execute("UPDATE api_keys SET is_active=0 WHERE user_id=?", (user_id,))

    # নতুন key যোগ করো
    conn.execute("""
        INSERT OR REPLACE INTO api_keys (user_id, api_key, added_at, expires_at, is_active, fail_count)
        VALUES (?, ?, ?, ?, 1, 0)
    """, (user_id, api_key, now.strftime("%Y-%m-%d %H:%M"), expires_at))

    # free_users আপডেট করো
    conn.execute("""
        UPDATE free_users SET api_key=?, key_added_at=?, key_expires_at=? WHERE user_id=?
    """, (api_key, now.strftime("%Y-%m-%d %H:%M"), expires_at, user_id))

    conn.commit()
    conn.close()
    return True


def get_active_api_key(user_id: int) -> str | None:
    """একজন free user-এর সক্রিয় API key পাও"""
    conn = get_conn()
    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    row = conn.execute("""
        SELECT api_key FROM api_keys
        WHERE user_id=? AND is_active=1 AND expires_at > ? AND fail_count < 5
        ORDER BY added_at DESC LIMIT 1
    """, (user_id, now)).fetchone()
    conn.close()
    return row['api_key'] if row else None


def get_any_active_api_key() -> str | None:
    """যেকোনো একটা সক্রিয় API key পাও (pool থেকে)"""
    conn = get_conn()
    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    row = conn.execute("""
        SELECT api_key FROM api_keys
        WHERE is_active=1 AND expires_at > ? AND fail_count < 5
        ORDER BY RANDOM() LIMIT 1
    """, (now,)).fetchone()
    conn.close()
    return row['api_key'] if row else None


def mark_key_failed(api_key: str):
    """API key fail হলে count বাড়াও"""
    conn = get_conn()
    conn.execute("UPDATE api_keys SET fail_count = fail_count + 1 WHERE api_key=?", (api_key,))
    conn.commit()
    conn.close()


def get_free_user_key_status(user_id: int) -> dict:
    """Free user-এর key এর অবস্থা"""
    conn = get_conn()
    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    row = conn.execute("""
        SELECT api_key, expires_at, fail_count FROM api_keys
        WHERE user_id=? AND is_active=1
        ORDER BY added_at DESC LIMIT 1
    """, (user_id,)).fetchone()
    conn.close()
    if not row:
        return {"has_key": False, "expired": False, "expires_at": None}
    expired = row['expires_at'] < now
    return {
        "has_key": True,
        "expired": expired,
        "expires_at": row['expires_at'],
        "fail_count": row['fail_count']
    }


def get_api_pool_stats() -> dict:
    conn = get_conn()
    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    total = conn.execute("SELECT COUNT(*) as c FROM api_keys").fetchone()['c']
    active = conn.execute(
        "SELECT COUNT(*) as c FROM api_keys WHERE is_active=1 AND expires_at > ?", (now,)
    ).fetchone()['c']
    conn.close()
    return {"total": total, "active": active}


# ─── User Settings ───────────────────────

def get_user_settings(user_id: int) -> dict:
    conn = get_conn()
    row = conn.execute("SELECT * FROM user_settings WHERE user_id=?", (user_id,)).fetchone()
    conn.close()
    if row:
        return dict(row)
    return {"user_id": user_id, "pairs": "EUR/USD,GBP/USD",
            "timeframe": "M5", "auto_signal": 1, "user_type": "unknown"}


def save_user_settings(user_id: int, pairs=None, timeframe=None, auto_signal=None):
    conn = get_conn()
    existing = conn.execute("SELECT * FROM user_settings WHERE user_id=?", (user_id,)).fetchone()
    if existing:
        if pairs is not None:
            conn.execute("UPDATE user_settings SET pairs=? WHERE user_id=?", (pairs, user_id))
        if timeframe is not None:
            conn.execute("UPDATE user_settings SET timeframe=? WHERE user_id=?", (timeframe, user_id))
        if auto_signal is not None:
            conn.execute("UPDATE user_settings SET auto_signal=? WHERE user_id=?", (auto_signal, user_id))
    else:
        conn.execute("""
            INSERT INTO user_settings (user_id, pairs, timeframe, auto_signal, user_type)
            VALUES (?, ?, ?, ?, 'free')
        """, (user_id, pairs or "EUR/USD,GBP/USD", timeframe or "M5",
              auto_signal if auto_signal is not None else 1))
    conn.commit()
    conn.close()


def get_user_type(user_id: int) -> str:
    """'vip', 'free', 'expired', 'unknown' ফেরত দেয়"""
    if is_vip(user_id):
        return "vip"
    conn = get_conn()
    row = conn.execute("SELECT user_type FROM user_settings WHERE user_id=?", (user_id,)).fetchone()
    conn.close()
    if row:
        return row['user_type']
    return "unknown"


# ─── Config ──────────────────────────────

def get_config(key: str) -> str:
    conn = get_conn()
    row = conn.execute("SELECT value FROM bot_config WHERE key=?", (key,)).fetchone()
    conn.close()
    return row['value'] if row else ""


def set_config(key: str, value: str):
    conn = get_conn()
    conn.execute("INSERT OR REPLACE INTO bot_config (key, value) VALUES (?, ?)", (key, value))
    conn.commit()
    conn.close()


# ─── Signal Log ──────────────────────────

def log_signal(user_id, asset, timeframe, signal, confidence):
    conn = get_conn()
    conn.execute("""
        INSERT INTO signal_logs (user_id, asset, timeframe, signal, confidence, sent_at)
        VALUES (?, ?, ?, ?, ?, ?)
    """, (user_id, asset, timeframe, signal, confidence,
          datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
    conn.commit()
    conn.close()


def get_signal_stats() -> dict:
    conn = get_conn()
    total = conn.execute("SELECT COUNT(*) as c FROM signal_logs").fetchone()['c']
    today = conn.execute(
        "SELECT COUNT(*) as c FROM signal_logs WHERE sent_at LIKE ?",
        (datetime.now().strftime("%Y-%m-%d") + "%",)
    ).fetchone()['c']
    conn.close()
    return {"total": total, "today": today}
