"""Build a fresh database from data/raw. Run: python -m taxburden.build

Loads are yearly, so the database is rebuilt from scratch, never patched.
"""

from __future__ import annotations

from pathlib import Path

from .db import connect, db_path
from .fetch import RAW
from .loaders import elsec, pid


def build(raw: Path = RAW, out: Path | None = None) -> dict:
    out = Path(out) if out is not None else db_path()
    tmp = out.with_suffix(".building")
    tmp.unlink(missing_ok=True)
    conn = connect(tmp)
    stats = {"governments": pid.load(conn, raw / "2024_Individual_Unit_Files" / "Fin_PID_2024.txt")}
    stats["school_systems"] = elsec.load(conn, raw / "elsec24.txt")
    conn.commit()
    conn.close()
    tmp.replace(out)
    return stats


if __name__ == "__main__":
    import json
    print(json.dumps(build(), indent=2))
