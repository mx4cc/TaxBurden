"""HTTP API: health, address lookup (M2), government by ID.

The receipt endpoint arrives in M4.
"""

from __future__ import annotations

import sqlite3
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException, Request

from . import SCHEMA_VERSION
from .db import connect
from .lookup import census_geocode, resolve


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.db = connect()
    if not hasattr(app.state, "geocode"):
        app.state.geocode = census_geocode  # tests swap in a fixture
    try:
        yield
    finally:
        app.state.db.close()


app = FastAPI(title="Where Your Taxes Go", version="0.1.0", lifespan=lifespan)


def get_db(request: Request) -> sqlite3.Connection:
    return request.app.state.db


@app.get("/health")
def health(db: sqlite3.Connection = Depends(get_db)) -> dict:
    version = db.execute("SELECT version FROM schema_version").fetchone()[0]
    governments = db.execute("SELECT count(*) FROM government").fetchone()[0]
    return {"ok": True, "schema_version": version, "code_schema_version": SCHEMA_VERSION,
            "governments": governments}


@app.get("/lookup")
def lookup(address: str, db: sqlite3.Connection = Depends(get_db)) -> dict:
    """Address -> overlapping governments (live Census Geocoder)."""
    return resolve(db, address, geocode=app.state.geocode)


@app.get("/governments/{gov_id}")
def get_government(gov_id: str, db: sqlite3.Connection = Depends(get_db)) -> dict:
    row = db.execute("SELECT * FROM government WHERE gov_id = ?", (gov_id,)).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="government not found")
    return dict(row)
