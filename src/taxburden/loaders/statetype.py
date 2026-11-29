"""Census state-by-level estimates file -> state_estimate rows.

Fixed width (1-based): state FIPS 1-2, level code 3, item code 5-7,
amount in thousands 9-20, coefficient of variation 23-32, survey year 34-35.
These are the weighted Census estimates: the right source for state totals.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path


def load(conn: sqlite3.Connection, path: Path) -> int:
    rows = []
    with open(path, encoding="latin-1") as f:
        for raw in f:
            line = raw.rstrip("\r\n")
            if len(line) < 20:
                continue
            cv = line[22:32].strip()
            try:
                cv_val = float(cv)
            except ValueError:  # blank or "." = not published
                cv_val = None
            rows.append((line[0:2], line[2], line[4:7], 2000 + int(line[33:35]),
                         int(line[8:20]), cv_val))
    conn.executemany(
        "INSERT INTO state_estimate (state_fips, level_code, item_code, fiscal_year, "
        "amount_thousands, cv) VALUES (?, ?, ?, ?, ?, ?)", rows)
    return len(rows)
