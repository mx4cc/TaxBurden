"""Census school finance file (elsec24.txt) -> school_system rows.

The file is CSV. Columns used: FIPST (state FIPS), PID6 (unit ID), UNIT_TYPE,
CONUM (state + county FIPS), NAME, NCESID.

UNIT_TYPE 5 = independent school district: its Census ID is
FIPST + "5" + county + PID6, and it carries its own finances.
UNIT_TYPE 0-3 = dependent system; the digit is the parent government type.
The parent is resolved only when exactly one government of that type exists
in the same state and county. Otherwise gov_id stays NULL (unresolved).
"""

from __future__ import annotations

import csv
import sqlite3
from collections import defaultdict
from collections.abc import Iterable, Iterator
from pathlib import Path

from . import GOV_TYPE


def parse(lines: Iterable[str]) -> Iterator[dict]:
    for r in csv.DictReader(lines):
        st, county, unit_type = r["FIPST"], r["CONUM"][2:5], r["UNIT_TYPE"]
        dependent = unit_type != "5"
        yield {
            "nces_id": r["NCESID"].strip(),
            "census_unit_id": st + unit_type + county + r["PID6"],
            "name": r["NAME"].strip(),
            "state_fips": st,
            "county_fips": county,
            "dependent": int(dependent),
            "parent_type": GOV_TYPE[unit_type] if dependent else None,
        }


def load(conn: sqlite3.Connection, path: Path) -> dict:
    """Load school systems; government rows must already be loaded."""
    with open(path, encoding="latin-1", newline="") as f:
        rows = list(parse(f))
    govs = defaultdict(list)
    for gov_id, type_, st, county in conn.execute(
        "SELECT gov_id, type, state_fips, county_fips FROM government"
    ):
        govs[(st, type_, county)].append(gov_id)
    known = {k for v in govs.values() for k in v}
    stats = {"rows": len(rows), "independent_matched": 0, "independent_missing": 0,
             "dependent_resolved": 0, "dependent_unresolved": 0}
    for r in rows:
        if not r["dependent"]:
            ok = r["census_unit_id"] in known
            r["gov_id"] = r["census_unit_id"] if ok else None
            stats["independent_matched" if ok else "independent_missing"] += 1
        else:
            cands = govs.get((r["state_fips"], r["parent_type"], r["county_fips"]), [])
            r["gov_id"] = cands[0] if len(cands) == 1 else None
            stats["dependent_resolved" if r["gov_id"] else "dependent_unresolved"] += 1
    conn.executemany(
        "INSERT INTO school_system (nces_id, census_unit_id, name, state_fips, county_fips, "
        "dependent, parent_type, gov_id) VALUES (:nces_id, :census_unit_id, :name, "
        ":state_fips, :county_fips, :dependent, :parent_type, :gov_id)",
        rows,
    )
    return stats
