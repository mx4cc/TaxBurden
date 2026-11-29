"""Census unit finance file -> finance_line rows.

Fixed width (FY2024 and 2022 technical documentation, 1-based):
ID 1-12, item code 13-15, amount in thousands 16-27, year of data 28-31,
imputation flag 32-33.

The public files carry no sampling weight. Never sum these rows into a state
total; use state_estimate.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Iterable, Iterator
from pathlib import Path


def parse(lines: Iterable[str]) -> Iterator[tuple]:
    for raw in lines:
        line = raw.rstrip("\r\n")
        if len(line) < 31:
            continue
        yield (line[0:12], int(line[27:31]), line[12:15], int(line[15:27]),
               line[31:33].strip() or "M")


def load(conn: sqlite3.Connection, path: Path, source: str) -> dict:
    known = {r[0] for r in conn.execute("SELECT gov_id FROM government")}
    rows, orphans = [], 0
    with open(path, encoding="latin-1") as f:
        for gov_id, year, item, amount, flag in parse(f):
            if gov_id not in known:
                orphans += 1
                continue
            rows.append((gov_id, year, item, amount, flag, source))
    conn.executemany(
        "INSERT INTO finance_line (gov_id, fiscal_year, item_code, amount_thousands, flag, source) "
        "VALUES (?, ?, ?, ?, ?, ?)", rows)
    return {"lines": len(rows), "skipped_no_government": orphans}
