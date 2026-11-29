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
| Census item code → spending area crosswalk (hand-reviewed) | `src/taxburden/data/function_map.csv` |
| Loaders and database build | `src/taxburden/loaders/`, `src/taxburden/build.py` |
| Address lookup | `src/taxburden/lookup.py` |
| API (FastAPI) | `src/taxburden/api.py` |
| Tests | `tests/` |

Build the local database (downloads about 22 MB from census.gov; the built
file is about 375 MB):

```sh
.venv/Scripts/python -m taxburden.fetch
.venv/Scripts/python -m taxburden.build
```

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
- Census files a large share of local spending under "General, not elsewhere
  classified" (item codes E89/F89). It cannot be split further from Census
  data and is shown as such.
- Fee-funded enterprises (water, electric and gas utilities, liquor stores)
  are left out when taxes are spread over spending. Payments from one
  government to another are counted once, where the money is spent.

Estimates for illustration, not tax advice.
