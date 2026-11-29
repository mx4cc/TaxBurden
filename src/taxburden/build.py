"""Build a fresh database from data/raw. Run: python -m taxburden.build

Loads are yearly, so the database is rebuilt from scratch, never patched.

Vintages: the 2022 Census of Governments covers nearly every government; the
FY2024 annual survey covers a sample (all independent school districts, large
counties and cities, and sampled others). Governments come from both PID files
(FY2024 rows replace 2022 rows). Finance lines from both years are kept; each
profile uses the government's newest year.
"""

from __future__ import annotations

from pathlib import Path

from . import profile
from .db import connect, db_path
from .fetch import RAW
from .loaders import elsec, finance, function_map, pid, statetype

U22 = "2022_Individual_Unit_files"
U24 = "2024_Individual_Unit_Files"


def build(raw: Path = RAW, out: Path | None = None) -> dict:
    out = Path(out) if out is not None else db_path()
    tmp = out.with_suffix(".building")
    tmp.unlink(missing_ok=True)
    conn = connect(tmp)
    s: dict = {}
    s["governments_2022_pid"] = pid.load(conn, raw / U22 / "Fin_PID_2022.txt", 2022)
    s["governments_2024_pid"] = pid.load(conn, raw / U24 / "Fin_PID_2024.txt", 2024)
    s["governments_total"] = conn.execute("SELECT count(*) FROM government").fetchone()[0]
    s["function_map"] = function_map.load(conn)
    s["finance_2022"] = finance.load(conn, raw / U22 / "2022FinEstDAT_07152026modp.txt", "census_cog_2022")
    s["finance_2024"] = finance.load(conn, raw / U24 / "2024FinEstDAT_07152026modp.txt", "census_alfin_2024")
    s["state_estimates"] = (statetype.load(conn, raw / U22 / "22statetypepu.txt")
                            + statetype.load(conn, raw / U24 / "24statetypepu.txt"))
    s["school_systems"] = elsec.load(conn, raw / "elsec24.txt")
    s["school_finance_values"] = elsec.load_detail(conn, raw / "elsec24.txt")
    s["profiles"] = profile.build(conn)
    unmapped = conn.execute(
        "SELECT count(DISTINCT item_code) FROM finance_line "
        "WHERE item_code NOT IN (SELECT item_code FROM function_map)").fetchone()[0]
    s["unmapped_item_codes"] = unmapped
    conn.commit()
    conn.close()
    tmp.replace(out)
    return s


if __name__ == "__main__":
    import json
    print(json.dumps(build(), indent=2))
