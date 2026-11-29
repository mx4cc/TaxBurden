"""M2: address lookup. Fixtures are real rows cut from the FY2024 Census files
and real Census Geocoder responses for two public buildings (Herndon Town Hall;
Schuyler County office building, Watkins Glen)."""

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from taxburden.db import connect
from taxburden.loaders import elsec, pid
from taxburden.lookup import resolve

FIX = Path(__file__).parent / "fixtures"


def geocode_fixture(name):
    data = json.loads((FIX / name).read_text(encoding="utf-8"))
    return lambda address: data


@pytest.fixture
def loaded(tmp_path):
    c = connect(tmp_path / "m2.db")
    pid.load(c, FIX / "pid_sample.txt", 2024)
    stats = elsec.load(c, FIX / "elsec_sample.txt")
    c.commit()
    return c, stats


@pytest.fixture
def conn(loaded):
    return loaded[0]


def by_role(result):
    out = {}
    for g in result["governments"]:
        out.setdefault(g["role"], []).append(g)
    return out


def test_pid_parse_types_and_codes(conn):
    rows = {r["gov_id"]: dict(r) for r in conn.execute("SELECT * FROM government")}
    assert rows["512059183685"]["type"] == "municipal"
    assert rows["512059183685"]["fips_place"] == "36648"
    assert rows["363059170895"]["type"] == "township"
    assert rows["363059170895"]["fips_place"] == "34000"
    assert rows["511059114514"]["type"] == "county"
    assert rows["511059114514"]["population"] == 1138331


def test_elsec_dependent_and_independent(loaded):
    conn, stats = loaded
    fcps = dict(conn.execute("SELECT * FROM school_system WHERE nces_id='5101260'").fetchone())
    assert fcps["dependent"] == 1 and fcps["parent_type"] == "county"
    assert fcps["gov_id"] == "511059114514"  # Fairfax County carries FCPS money
    wg = dict(conn.execute("SELECT * FROM school_system WHERE nces_id='3630240'").fetchone())
    assert wg["dependent"] == 0 and wg["gov_id"] == "365097181636"
    assert stats == {"rows": 2, "independent_matched": 1, "independent_missing": 0,
                          "dependent_resolved": 1, "dependent_resolved_by_name": 0,
                          "dependent_unresolved": 0}


def test_gate1_herndon_returns_county_town_fcps(conn):
    r = resolve(conn, "777 Lynn St, Herndon, VA 20170", geocode_fixture("geocode_herndon.json"))
    roles = by_role(r)
    assert [g["gov_name"] for g in roles["county"]] == ["FAIRFAX COUNTY"]
    assert [g["gov_name"] for g in roles["municipal"]] == ["HERNDON TOWN"]
    school = roles["school"][0]
    assert school["nces_id"] == "5101260" and school["dependent"] is True
    assert school["finances_carried_by"] == "511059114514"
    # Dranesville magisterial district (FUNCSTAT N) is not a government
    assert "township" not in roles


def test_watkins_glen_mixed_vintage(conn):
    r = resolve(conn, "105 9th St, Watkins Glen, NY 14891", geocode_fixture("geocode_watkins_glen.json"))
    roles = by_role(r)
    assert roles["county"][0]["status"] == "matched"
    assert roles["school"][0]["gov_id"] == "365097181636"
    # Village and town are not in the FY2024 sample: found by geocoder, no row yet (M3: 2022 census)
    assert roles["municipal"][0]["status"] == "no_government_row"
    assert roles["township"][0]["geo_name"] == "Dix town"
    assert roles["township"][0]["status"] == "no_government_row"


def test_no_address_match(conn):
    r = resolve(conn, "nowhere", lambda a: {"result": {"addressMatches": []}})
    assert r["governments"] == [] and r["matched_address"] is None


def test_lookup_endpoint(tmp_path, monkeypatch):
    db = tmp_path / "api.db"
    c = connect(db)
    pid.load(c, FIX / "pid_sample.txt", 2024)
    elsec.load(c, FIX / "elsec_sample.txt")
    c.commit()
    c.close()
    monkeypatch.setenv("TAXBURDEN_DB", str(db))
    from taxburden.api import app
    app.state.geocode = geocode_fixture("geocode_herndon.json")
    try:
        with TestClient(app) as client:
            r = client.get("/lookup", params={"address": "777 Lynn St, Herndon, VA 20170"})
            assert r.status_code == 200
            names = {g["gov_name"] for g in r.json()["governments"]}
            assert {"FAIRFAX COUNTY", "HERNDON TOWN"} <= names
    finally:
        del app.state.geocode
