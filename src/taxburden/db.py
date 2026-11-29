"""SQLite connection and schema setup."""

from __future__ import annotations

import os
import sqlite3
from importlib import resources
from pathlib import Path

from . import SCHEMA_VERSION

DEFAULT_DB = Path("data") / "taxburden.db"


def db_path() -> Path:
    return Path(os.environ.get("TAXBURDEN_DB", DEFAULT_DB))


def connect(path: Path | str | None = None) -> sqlite3.Connection:
    """Open the database, creating the schema if it is missing."""
    p = Path(path) if path is not None else db_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(p, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    init_schema(conn)
    return conn


def init_schema(conn: sqlite3.Connection) -> None:
    sql = resources.files("taxburden").joinpath("schema.sql").read_text(encoding="utf-8")
    conn.executescript(sql)
    row = conn.execute("SELECT version FROM schema_version").fetchone()
    if row is None:
        conn.execute("INSERT INTO schema_version (version) VALUES (?)", (SCHEMA_VERSION,))
    elif row[0] != SCHEMA_VERSION:
        raise RuntimeError(
            f"database schema is version {row[0]}, code expects {SCHEMA_VERSION}"
        )
    conn.commit()
