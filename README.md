# Where Your Taxes Go

An itemized tax receipt for a US household: what you pay to Washington, your
state and your local governments, and what each one spends it on.

**Try phase 1:** <https://mx4cc.github.io/TaxBurden/> — a single self-contained
page (`docs/index.html`). Federal and state detail for any ZIP code, full local
detail for Herndon, Virginia. Starting figures are a synthetic example
household; nothing you type leaves your browser.

## Phase 2 (in progress)

County, city, town and school-district spending for any address, from public
Census finance data.

| Part | Path |
| --- | --- |
| Database schema (SQLite, portable SQL) | `src/taxburden/schema.sql` |
| API (FastAPI) | `src/taxburden/api.py` |
| Tests | `tests/` |

```sh
# Tested on Windows. On Linux/macOS the venv Python is .venv/bin/python.
python -m venv .venv
.venv/Scripts/python -m pip install -e ".[dev]"
.venv/Scripts/python -m pytest
.venv/Scripts/python -m uvicorn taxburden.api:app
```

### Data notes

- Per-government figures come from the Census Annual Survey of State and Local
  Government Finances (FY2024) and the 2022 Census of Governments. Most small
  governments have FY2022 data only; every number shows its fiscal year.
- The FY2024 unit file is a sample. Summing its governments does not give a
  state total; state totals come from the Census state-level estimates file.
- Some unit records are imputed by Census rather than reported. The flag is
  kept on every line.
- Virginia school divisions are not separate governments in Census data; their
  spending sits inside the parent county or city.

Estimates for illustration, not tax advice.
