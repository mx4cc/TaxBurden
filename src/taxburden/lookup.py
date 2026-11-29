"""Address -> the governments that overlap it.

Calls the live Census Geocoder (geographies endpoint, all layers), then
matches each returned geography to a government row:

- Counties                -> county, by state + county code
- Incorporated Places     -> municipal, by state + place code
- County Subdivisions     -> township, by state + county + subdivision code,
                             only when FUNCSTAT marks a general-purpose
                             government: A (active), B (partly consolidated),
                             G (subordinate to another government). Virginia
                             magisterial districts are N (nonfunctioning).
                             Codes per census.gov functional-status-codes
                             page, checked 2026-11-29.
- School district layers  -> school_system by NCES ID (= the layer's GEOID),
                             then to the government that carries its money
"""

from __future__ import annotations

import sqlite3
from collections.abc import Callable

import httpx

GEOCODER = "https://geocoding.geo.census.gov/geocoder/geographies/onelineaddress"
GOVERNMENT_FUNCSTAT = {"A", "B", "G"}
SCHOOL_LAYERS = ("Unified School Districts", "Elementary School Districts",
                 "Secondary School Districts")


def census_geocode(address: str) -> dict:
    r = httpx.get(GEOCODER, params={
        "address": address, "benchmark": "Public_AR_Current",
        "vintage": "Current_Current", "layers": "all", "format": "json",
    }, timeout=30)
    r.raise_for_status()
    return r.json()


def _gov(conn: sqlite3.Connection, sql: str, args: tuple) -> dict | None:
    row = conn.execute(sql, args).fetchone()
    return dict(row) if row else None


def resolve(conn: sqlite3.Connection, address: str,
            geocode: Callable[[str], dict] = census_geocode) -> dict:
    data = geocode(address)
    matches = data.get("result", {}).get("addressMatches", [])
    if not matches:
        return {"address": address, "matched_address": None, "governments": []}
    m = matches[0]
    layers = m.get("geographies", {})
    out: list[dict] = []

    def add(role: str, layer: str, g: dict, gov: dict | None, **extra) -> None:
        out.append({
            "role": role, "layer": layer, "geoid": g.get("GEOID"), "geo_name": g.get("NAME"),
            "gov_id": gov["gov_id"] if gov else None,
            "gov_name": gov["name"] if gov else None,
            "status": "matched" if gov else "no_government_row",
            **extra,
        })

    for g in layers.get("Counties", []):
        gov = _gov(conn, "SELECT * FROM government WHERE type='county' AND state_fips=? "
                         "AND county_fips=?", (g["STATE"], g["COUNTY"]))
        add("county", "Counties", g, gov)

    for g in layers.get("County Subdivisions", []):
        if g.get("FUNCSTAT") not in GOVERNMENT_FUNCSTAT:
            continue
        gov = _gov(conn, "SELECT * FROM government WHERE type='township' AND state_fips=? "
                         "AND county_fips=? AND fips_place=?", (g["STATE"], g["COUNTY"], g["COUSUB"]))
        add("township", "County Subdivisions", g, gov)

    for g in layers.get("Incorporated Places", []):
        gov = _gov(conn, "SELECT * FROM government WHERE type='municipal' AND state_fips=? "
                         "AND fips_place=?", (g["STATE"], g["PLACE"]))
        add("municipal", "Incorporated Places", g, gov)

    for layer in SCHOOL_LAYERS:
        for g in layers.get(layer, []):
            ss = conn.execute("SELECT * FROM school_system WHERE nces_id=?", (g["GEOID"],)).fetchone()
            if ss is None:
                add("school", layer, g, None, status_detail="no_school_system_row")
                continue
            gov = _gov(conn, "SELECT * FROM government WHERE gov_id=?", (ss["gov_id"],)) \
                if ss["gov_id"] else None
            add("school", layer, g, gov, nces_id=ss["nces_id"], school_name=ss["name"],
                dependent=bool(ss["dependent"]),
                finances_carried_by=ss["gov_id"])

    return {"address": address, "matched_address": m.get("matchedAddress"), "governments": out}
