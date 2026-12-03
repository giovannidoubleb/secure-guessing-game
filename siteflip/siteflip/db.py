"""SQLite storage: businesses, messages, and a suppression list."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS businesses (
    id INTEGER PRIMARY KEY,
    source_id TEXT UNIQUE,
    name TEXT NOT NULL,
    category TEXT,
    website TEXT,
    email TEXT,
    phone TEXT,
    address TEXT,
    lat REAL,
    lon REAL,
    status TEXT NOT NULL DEFAULT 'found',
    score INTEGER,
    findings TEXT,
    facts TEXT,
    slug TEXT,
    site_path TEXT,
    created_at TEXT,
    updated_at TEXT
);
CREATE TABLE IF NOT EXISTS messages (
    id INTEGER PRIMARY KEY,
    business_id INTEGER NOT NULL REFERENCES businesses(id),
    kind TEXT NOT NULL,          -- initial | followup | reply | inbound
    direction TEXT NOT NULL,     -- out | in
    to_addr TEXT,
    subject TEXT,
    body TEXT,
    status TEXT NOT NULL,        -- draft | approved | sent | rejected | received
    message_id TEXT,
    in_reply_to TEXT,
    created_at TEXT,
    sent_at TEXT
);
CREATE TABLE IF NOT EXISTS suppress (
    email TEXT PRIMARY KEY,
    reason TEXT,
    created_at TEXT
);
"""

# found -> audited -> built -> drafted -> contacted -> replied -> meeting
# terminal: no_contact, skipped, unsubscribed, not_interested, closed


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class DB:
    def __init__(self, path: str | Path):
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(str(path))
        self.conn.row_factory = sqlite3.Row
        self.conn.executescript(SCHEMA)
        self.conn.commit()

    # -- businesses -------------------------------------------------------
    def upsert_business(self, b: dict) -> bool:
        """Insert a newly discovered business. Returns True if it was new."""
        cur = self.conn.execute(
            """INSERT OR IGNORE INTO businesses
               (source_id, name, category, website, email, phone, address, lat, lon,
                status, created_at, updated_at)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
            (
                b["source_id"], b["name"], b.get("category"), b.get("website"),
                b.get("email"), b.get("phone"), b.get("address"), b.get("lat"),
                b.get("lon"), "found", now(), now(),
            ),
        )
        self.conn.commit()
        return cur.rowcount > 0

    def update_business(self, bid: int, **fields) -> None:
        for k in ("findings", "facts"):
            if k in fields and not isinstance(fields[k], str) and fields[k] is not None:
                fields[k] = json.dumps(fields[k])
        fields["updated_at"] = now()
        cols = ", ".join(f"{k}=?" for k in fields)
        self.conn.execute(f"UPDATE businesses SET {cols} WHERE id=?", (*fields.values(), bid))
        self.conn.commit()

    def business(self, bid: int) -> dict | None:
        row = self.conn.execute("SELECT * FROM businesses WHERE id=?", (bid,)).fetchone()
        return _b(row) if row else None

    def businesses(self, status: str | None = None, order: str = "score DESC") -> list[dict]:
        q = "SELECT * FROM businesses"
        args: tuple = ()
        if status:
            q += " WHERE status=?"
            args = (status,)
        q += f" ORDER BY {order}"
        return [_b(r) for r in self.conn.execute(q, args)]

    # -- messages ---------------------------------------------------------
    def add_message(self, **m) -> int:
        m.setdefault("created_at", now())
        cols = ", ".join(m)
        qs = ", ".join("?" for _ in m)
        cur = self.conn.execute(f"INSERT INTO messages ({cols}) VALUES ({qs})", tuple(m.values()))
        self.conn.commit()
        return cur.lastrowid

    def update_message(self, mid: int, **fields) -> None:
        cols = ", ".join(f"{k}=?" for k in fields)
        self.conn.execute(f"UPDATE messages SET {cols} WHERE id=?", (*fields.values(), mid))
        self.conn.commit()

    def messages(self, business_id: int | None = None, status: str | None = None) -> list[dict]:
        q, where, args = "SELECT * FROM messages", [], []
        if business_id is not None:
            where.append("business_id=?")
            args.append(business_id)
        if status:
            where.append("status=?")
            args.append(status)
        if where:
            q += " WHERE " + " AND ".join(where)
        q += " ORDER BY id"
        return [dict(r) for r in self.conn.execute(q, args)]

    def find_by_message_id(self, msg_ids: list[str]) -> dict | None:
        for mid in msg_ids:
            row = self.conn.execute(
                "SELECT * FROM messages WHERE message_id=? AND direction='out'", (mid,)
            ).fetchone()
            if row:
                return dict(row)
        return None

    def sent_today(self) -> int:
        today = datetime.now(timezone.utc).date().isoformat()
        return self.conn.execute(
            "SELECT COUNT(*) FROM messages WHERE direction='out' AND status='sent' AND sent_at >= ?",
            (today,),
        ).fetchone()[0]

    # -- suppression ------------------------------------------------------
    def suppress(self, email: str, reason: str) -> None:
        self.conn.execute(
            "INSERT OR IGNORE INTO suppress (email, reason, created_at) VALUES (?,?,?)",
            (email.lower().strip(), reason, now()),
        )
        self.conn.commit()

    def is_suppressed(self, email: str | None) -> bool:
        if not email:
            return False
        return self.conn.execute(
            "SELECT 1 FROM suppress WHERE email=?", (email.lower().strip(),)
        ).fetchone() is not None


def _b(row: sqlite3.Row) -> dict:
    d = dict(row)
    for k in ("findings", "facts"):
        d[k] = json.loads(d[k]) if d.get(k) else ([] if k == "findings" else {})
    return d
