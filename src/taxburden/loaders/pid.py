"""Census finance PID directory file -> government rows.

Fixed-width layout from the FY2024 technical documentation (1-based):
ID 1-12, name 13-76, county name 77-111, FIPS place 112-116,
population 117-125, population year 126-127, enrollment 128-134,
enrollment year 135-136, special-district function 137-138,
school level 139-140, fiscal year ending 141-144, survey year 145-146.

FIPS place holds the place code for cities, the county subdivision code for
townships, and 99 + county code for counties (checked 2026-11-29 against the
Census Geocoder for Herndon town, Hempstead town and Hempstead village).
"""

from __future__ import annotations

import sqlite3
from collections.abc import Iterable, Iterator
from pathlib import Path

from . import GOV_TYPE


def parse(lines: Iterable[str]) -> Iterator[dict]:
    for raw in lines:
        line = raw.rstrip("\r\n")
        if len(line) < 12:
            continue
        gov_id = line[0:12]
        pop = line[116:125].strip()
        place = line[111:116].strip()
        yield {
            "gov_id": gov_id,
            "type": GOV_TYPE[gov_id[2]],
            "name": line[12:76].strip(),
            "state_fips": gov_id[0:2],
            "county_fips": gov_id[3:6],
            "fips_place": place or None,
            "population": int(pop) if pop.isdigit() else None,
        }


def load(conn: sqlite3.Connection, path: Path, source_year: int) -> int:
    """Load one PID file. Load older years first: a newer file replaces rows."""
    with open(path, encoding="latin-1") as f:
        rows = [dict(r, source_year=source_year) for r in parse(f)]
    conn.executemany(
        "INSERT OR REPLACE INTO government (gov_id, type, name, state_fips, county_fips, "
        "fips_place, population, source_year) VALUES (:gov_id, :type, :name, :state_fips, "
        ":county_fips, :fips_place, :population, :source_year)",
        rows,
    )
    return len(rows)
