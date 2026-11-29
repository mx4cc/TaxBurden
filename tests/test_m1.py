import sqlite3

import pytest
from fastapi.testclient import TestClient

from taxburden import SCHEMA_VERSION
from taxburden.db import connect


@pytest.fixture
def db_file(tmp_path, monkeypatch):
    path = tmp_path / "t.db"
    monkeypatch.setenv("TAXBURDEN_DB", str(path))
    return path


def test_schema_creates_tables_and_version(db_file):
    conn = connect(db_file)
    tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    assert {"geography", "government", "school_system", "finance_line", "state_estimate",
            "function_map", "tax_rate", "profile", "profile_function"} <= tables
    assert conn.execute("SELECT version FROM schema_version").fetchone()[0] == SCHEMA_VERSION


def test_connect_twice_keeps_one_version_row(db_file):
    connect(db_file).close()
    conn = connect(db_file)
    assert conn.execute("SELECT count(*) FROM schema_version").fetchone()[0] == 1


def test_gov_id_must_be_12_chars(db_file):
    conn = connect(db_file)
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute("INSERT INTO government (gov_id, type, name, state_fips, source_year) "
                     "VALUES ('5120591', 'municipal', 'X', '51', 2024)")


def test_finance_flag_rejects_unknown(db_file):
    conn = connect(db_file)
    conn.execute("INSERT INTO government (gov_id, type, name, state_fips, source_year) "
                 "VALUES ('512059183685', 'municipal', 'HERNDON TOWN', '51', 2024)")
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute("INSERT INTO finance_line VALUES "
                     "('512059183685', 2024, 'T01', 14794, 'W', 'census_alfin_2024')")


def test_dependent_school_system_needs_parent_government(db_file):
    conn = connect(db_file)
    with pytest.raises(sqlite3.IntegrityError):
        # parent government row absent -> foreign key must refuse (IDs are test values)
        conn.execute("INSERT INTO school_system (nces_id, census_unit_id, name, state_fips, "
                     "dependent, gov_id) VALUES ('5199999', '511059999998', 'TEST SCHOOLS', "
                     "'51', 1, '511059999999')")


def test_api_health_and_lookup(db_file):
    from taxburden.api import app
    with TestClient(app) as client:
        r = client.get("/health")
        assert r.status_code == 200
        assert r.json()["ok"] is True
        assert r.json()["governments"] == 0
        app.state.db.execute("INSERT INTO government (gov_id, type, name, state_fips, source_year) "
                             "VALUES ('512059183685', 'municipal', 'HERNDON TOWN', '51', 2024)")
        assert client.get("/governments/512059183685").json()["name"] == "HERNDON TOWN"
        assert client.get("/governments/000000000000").status_code == 404
