"""Download the raw public files into data/raw. Run: python -m taxburden.fetch"""

from __future__ import annotations

import zipfile
from pathlib import Path

import httpx

RAW = Path("data") / "raw"

SOURCES = {
    "2024_Individual_Unit_Files.zip":
        "https://www2.census.gov/programs-surveys/gov-finances/tables/2024/2024_Individual_Unit_Files.zip",
    "2022_Individual_Unit_File.zip":
        "https://www2.census.gov/programs-surveys/gov-finances/tables/2022/2022_Individual_Unit_File.zip",
    "elsec24.txt":
        "https://www2.census.gov/programs-surveys/school-finances/tables/2024/secondary-education-finance/elsec24.txt",
}


def fetch(raw: Path = RAW) -> None:
    raw.mkdir(parents=True, exist_ok=True)
    for name, url in SOURCES.items():
        dest = raw / name
        if dest.exists():
            print(f"have  {dest} ({dest.stat().st_size:,} bytes)")
            continue
        with httpx.stream("GET", url, timeout=120, follow_redirects=True) as r:
            r.raise_for_status()
            with open(dest, "wb") as f:
                for chunk in r.iter_bytes():
                    f.write(chunk)
        print(f"got   {dest} ({dest.stat().st_size:,} bytes)")
    for name in SOURCES:
        if name.endswith(".zip"):
            with zipfile.ZipFile(raw / name) as zf:
                zf.extractall(raw)


if __name__ == "__main__":
    fetch()
