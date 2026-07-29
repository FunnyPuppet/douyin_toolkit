import sqlite3
import os

from .appdir import get_db_path

DB_PATH = get_db_path()


def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def _get_db_version(conn) -> str:
    conn.execute("""
        CREATE TABLE IF NOT EXISTS _meta (
            key   TEXT PRIMARY KEY,
            value TEXT NOT NULL DEFAULT ''
        )
    """)
    row = conn.execute("SELECT value FROM _meta WHERE key='version'").fetchone()
    return row["value"] if row else "0.0.0"


def _set_db_version(conn, version: str):
    conn.execute("INSERT OR REPLACE INTO _meta (key, value) VALUES ('version', ?)", (version,))
    conn.commit()


def _migrate_v0_to_v1_0_0(conn):
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS cookies (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL DEFAULT 'default',
            cookie TEXT NOT NULL,
            is_active INTEGER NOT NULL DEFAULT 0,
            remark TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL DEFAULT (datetime('now','localtime')),
            updated_at TEXT NOT NULL DEFAULT (datetime('now','localtime'))
        );

        CREATE TABLE IF NOT EXISTS tasks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            web_rid TEXT NOT NULL UNIQUE,
            room_id TEXT NOT NULL DEFAULT '',
            title TEXT NOT NULL DEFAULT '',
            owner_nickname TEXT NOT NULL DEFAULT '',
            status TEXT NOT NULL DEFAULT 'waiting',
            cookie_id INTEGER DEFAULT NULL,
            collect_danmaku INTEGER NOT NULL DEFAULT 0,
            record_video INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL DEFAULT (datetime('now','localtime')),
            updated_at TEXT NOT NULL DEFAULT (datetime('now','localtime'))
        );

        CREATE TABLE IF NOT EXISTS danmaku (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            task_id INTEGER NOT NULL,
            nickname TEXT NOT NULL DEFAULT '',
            content TEXT NOT NULL DEFAULT '',
            timestamp REAL NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL DEFAULT (datetime('now','localtime'))
        );

        CREATE INDEX IF NOT EXISTS idx_danmaku_task ON danmaku(task_id);

        CREATE TABLE IF NOT EXISTS recordings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            task_id INTEGER NOT NULL,
            file_path TEXT NOT NULL DEFAULT '',
            file_size INTEGER NOT NULL DEFAULT 0,
            duration INTEGER NOT NULL DEFAULT 0,
            status TEXT NOT NULL DEFAULT 'recording',
            started_at TEXT NOT NULL DEFAULT (datetime('now','localtime')),
            ended_at TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL DEFAULT (datetime('now','localtime'))
        );
    """)


MIGRATIONS = [
    ("1.0.0", _migrate_v0_to_v1_0_0),
]


def init_db(app_version: str):
    conn = get_conn()
    try:
        current = _get_db_version(conn)
        for target, migrate_fn in MIGRATIONS:
            if current < target:
                migrate_fn(conn)
                _set_db_version(conn, target)
                current = target
        if current < app_version:
            _set_db_version(conn, app_version)
    finally:
        conn.close()
