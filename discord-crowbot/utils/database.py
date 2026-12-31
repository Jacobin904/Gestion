# -*- coding: utf-8 -*-
"""Base de données SQLite du bot (sanctions, absences, blacklist, snipe, backups...)."""
import sqlite3
import time
import threading
from config import config

_lock = threading.Lock()
_local = threading.local()


def _conn() -> sqlite3.Connection:
    if not hasattr(_local, "conn"):
        import os
        os.makedirs(os.path.dirname(config.DATABASE_PATH) or ".", exist_ok=True)
        _local.conn = sqlite3.connect(config.DATABASE_PATH)
        _local.conn.row_factory = sqlite3.Row
    return _local.conn


def init_db() -> None:
    with _lock:
        c = _conn()
        c.executescript("""
        CREATE TABLE IF NOT EXISTS warnings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            guild_id INTEGER, user_id INTEGER,
            mod_id INTEGER, reason TEXT,
            created_at REAL, expires_at REAL, active INTEGER DEFAULT 1
        );
        CREATE TABLE IF NOT EXISTS sanctions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            guild_id INTEGER, user_id INTEGER,
            mod_id INTEGER, action TEXT, reason TEXT,
            duration TEXT, created_at REAL
        );
        CREATE TABLE IF NOT EXISTS mutes (
            guild_id INTEGER, user_id INTEGER,
            until_ts REAL, reason TEXT,
            PRIMARY KEY (guild_id, user_id)
        );
        CREATE TABLE IF NOT EXISTS blacklist (
            guild_id INTEGER, user_id INTEGER,
            mod_id INTEGER, reason TEXT, created_at REAL,
            PRIMARY KEY (guild_id, user_id)
        );
        CREATE TABLE IF NOT EXISTS blrank (
            guild_id INTEGER, rank_name TEXT,
            PRIMARY KEY (guild_id, rank_name)
        );
        CREATE TABLE IF NOT EXISTS absences (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            guild_id INTEGER, user_id INTEGER,
            start_ts REAL, end_ts REAL, reason TEXT, active INTEGER DEFAULT 1
        );
        CREATE TABLE IF NOT EXISTS snipes (
            channel_id INTEGER, user_id INTEGER,
            username TEXT, content TEXT,
            deleted_at REAL, purged INTEGER DEFAULT 0
        );
        CREATE TABLE IF NOT EXISTS backups (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            guild_id INTEGER, name TEXT, path TEXT,
            created_at REAL, size_kb INTEGER
        );
        CREATE TABLE IF NOT EXISTS settings (
            guild_id INTEGER, key TEXT, value TEXT,
            PRIMARY KEY (guild_id, key)
        );
        """)
        c.commit()


def q(sql: str, params: tuple = ()) -> list[sqlite3.Row]:
    with _lock:
        cur = _conn().execute(sql, params)
        _conn().commit()
        return cur.fetchall()


def one(sql: str, params: tuple = ()):
    rows = q(sql, params)
    return rows[0] if rows else None


def now() -> float:
    return time.time()
