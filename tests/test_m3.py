"""M3: finance data. Fixtures are real lines cut from the Census files:
Herndon town FY2024 finance (46 lines), Dix town NY 2022 finance (29 lines),
2022 PID rows for Dix town and Watkins Glen village, three state-estimate rows."""

import csv
from importlib import resources
from pathlib import Path

import pytest

from taxburden import profile
from taxburden.db import connect
from taxburden.loaders import elsec, finance, function_map, pid, statetype

FIX = Path(__file__).parent / "fixtures"


@pytest.fixture
def conn(tmp_path):
    c = connect(tmp_path / "m3.db")
    pid.load(c, FIX / "pid2022_sample.txt", 2022)
    pid.load(c, FIX / "pid_sample.txt", 2024)
    function_map.load(c)
    return c


def test_function_map_covers_every_code_in_both_years():
    text = resources.files("taxburden").joinpath("data/function_map.csv").read_text(encoding="utf-8")
    rows = list(csv.DictReader(text.splitlines()))
    assert len(rows) == 211
    assert len({r["item_code"] for r in rows}) == 211
    by = {r["item_code"]: r for r in rows}
    assert by["T01"]["function"] == "property_tax"
    assert by["E62"]["function"] == "police" and by["E62"]["in_tax_allocation"] == "1"
    assert by["E91"]["in_tax_allocation"] == "0"          # water utility: fee-funded
    assert by["M12"]["kind"] == "transfer"                # counted where spent
    assert by["M12"]["in_tax_allocation"] == "0"


def test_newer_pid_replaces_older(tmp_path):
    c = connect(tmp_path / "v.db")
    pid.load(c, FIX / "pid2022_sample.txt", 2022)
    pid.load(c, FIX / "pid_sample.txt", 2024)
    years = dict(c.execute("SELECT gov_id, source_year FROM government"))
    assert years["363097171001"] == 2022     # Dix town: 2022 only
    assert years["512059183685"] == 2024     # Herndon: in FY2024 sample
    assert c.execute("SELECT fips_place FROM government WHERE gov_id='363097171001'").fetchone()[0] == "20676"


def test_finance_lines_and_orphans(conn):
    s = finance.load(conn, FIX / "fin2024_herndon.txt", "census_alfin_2024")
    assert s == {"lines": 46, "skipped_no_government": 0}
    t01 = conn.execute("SELECT amount_thousands, flag FROM finance_line WHERE gov_id='512059183685' "
                       "AND item_code='T01'").fetchone()
    assert tuple(t01) == (14794, "R")


def test_profile_uses_newest_year_and_excludes_enterprise(conn):
    finance.load(conn, FIX / "fin2024_herndon.txt", "census_alfin_2024")
    finance.load(conn, FIX / "fin2022_dix.txt", "census_cog_2022")
    assert profile.build(conn) == 2
    h = dict(conn.execute("SELECT * FROM profile WHERE gov_id='512059183685'").fetchone())
    assert h["fiscal_year"] == 2024 and h["property_tax_thousands"] == 14794
    allocated = conn.execute(
        "SELECT sum(f.amount_thousands) FROM finance_line f JOIN function_map m USING(item_code) "
        "WHERE f.gov_id='512059183685' AND m.in_tax_allocation=1").fetchone()[0]
    assert h["total_spending_thousands"] == allocated
    fn_sum = conn.execute("SELECT sum(amount_thousands) FROM profile_function "
                          "WHERE gov_id='512059183685'").fetchone()[0]
    assert fn_sum == h["total_spending_thousands"]
    d = dict(conn.execute("SELECT * FROM profile WHERE gov_id='363097171001'").fetchone())
    assert d["fiscal_year"] == 2022
    assert d["imputed_share"] == 1.0   # Dix town 2022: every spending line imputed by Census


def test_state_estimates_accept_missing_cv(conn):
    assert statetype.load(conn, FIX / "statetype_sample.txt") == 3
    row = conn.execute("SELECT amount_thousands, cv, fiscal_year FROM state_estimate "
                       "WHERE state_fips='51' AND level_code='1' AND item_code='T01'").fetchone()
    assert tuple(row) == (20251887, 5.45, 2024)
    assert conn.execute("SELECT cv FROM state_estimate WHERE item_code='X30'").fetchone()[0] is None


def test_school_name_key():
    assert elsec.name_key("FREDERICK CO SCHS") == elsec.name_key("FREDERICK COUNTY") == "FREDERICK"
    assert elsec.name_key("WALES PUBLIC SCH") == elsec.name_key("WALES TOWN") == "WALES"
    assert elsec.name_key("SCHOOL DISTRICT") == ""


def test_school_detail_loaded(conn):
    elsec.load(conn, FIX / "elsec_sample.txt")
    n = elsec.load_detail(conn, FIX / "elsec_sample.txt")
    assert n > 100
    inst = conn.execute("SELECT value FROM school_finance WHERE nces_id='3630240' "
                        "AND item='TCURINST'").fetchone()[0]
    assert inst == 16409
