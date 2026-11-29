"""function_map.csv (checked in, reviewed by hand) -> function_map rows."""

from __future__ import annotations

import csv
import sqlite3
from importlib import resources


def load(conn: sqlite3.Connection) -> int:
    text = resources.files("taxburden").joinpath("data/function_map.csv").read_text(encoding="utf-8")
    rows = list(csv.DictReader(text.splitlines()))
    conn.executemany(
        "INSERT INTO function_map (item_code, description, kind, function, in_tax_allocation, note) "
        "VALUES (:item_code, :description, :kind, :function, :in_tax_allocation, :note)", rows)
    return len(rows)
