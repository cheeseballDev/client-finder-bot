"""SQLite storage. One Database object = one connection, reused for the
life of the program (open once, close on exit)."""

import os
import sqlite3
import time

from .config import DB_PATH

SCHEMA = """
CREATE TABLE IF NOT EXISTS seen (
    uid TEXT PRIMARY KEY,
    source TEXT,
    score INTEGER,
    first_seen INTEGER
);
CREATE TABLE IF NOT EXISTS leads (
    message_id INTEGER PRIMARY KEY,   -- Discord message id of the posted lead
    uid TEXT,
    status TEXT DEFAULT 'new',
    updated INTEGER
);
"""


class Database:
    def __init__(self, path=DB_PATH):
        folder = os.path.dirname(path)
        if folder:
            os.makedirs(folder, exist_ok=True)
        self.conn = sqlite3.connect(path)
        # WAL mode: safer on power loss and lets reads happen during writes
        self.conn.execute("PRAGMA journal_mode=WAL")
        self.conn.execute("PRAGMA synchronous=NORMAL")
        self.conn.executescript(SCHEMA)   # runs once per program start
        self.conn.commit()

    def already_seen(self, uid):
        row = self.conn.execute("SELECT 1 FROM seen WHERE uid = ?", (uid,)).fetchone()
        return row is not None

    def record(self, post, score, message_id=None):
        """Mark a post as seen (and save the lead if it was sent) in ONE
        transaction, so a power cut can't save one without the other."""
        now = int(time.time())
        with self.conn:   # commits on success, rolls back on error
            self.conn.execute(
                "INSERT OR IGNORE INTO seen VALUES (?, ?, ?, ?)",
                (post.uid, post.source, score, now),
            )
            if message_id is not None:
                self.conn.execute(
                    "INSERT OR IGNORE INTO leads VALUES (?, ?, 'new', ?)",
                    (message_id, post.uid, now),
                )

    def set_status(self, message_id, status):
        with self.conn:
            self.conn.execute(
                "UPDATE leads SET status = ?, updated = ? WHERE message_id = ?",
                (status, int(time.time()), message_id),
            )

    def status_counts(self):
        rows = self.conn.execute("SELECT status, COUNT(*) FROM leads GROUP BY status")
        return dict(rows.fetchall())

    def close(self):
        self.conn.close()
