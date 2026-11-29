-- Where Your Taxes Go: phase 2 schema, version 3.
-- Plain SQL that runs on SQLite now and ports to Postgres later.
-- Money is stored as integer thousands of dollars, as Census publishes it.

CREATE TABLE IF NOT EXISTS schema_version (
  version INTEGER NOT NULL
);

-- Census geographies a geocoder result can name. No geometry: lookup is the
-- live Census Geocoder (decision 2026-11-29); offline boundaries are deferred.
CREATE TABLE IF NOT EXISTS geography (
  geoid      TEXT NOT NULL,
  type       TEXT NOT NULL CHECK (type IN
               ('state','county','place','county_subdivision',
                'school_unified','school_elementary','school_secondary')),
  name       TEXT NOT NULL,
  state_fips TEXT NOT NULL,
  PRIMARY KEY (geoid, type)
);

-- Governments, keyed by the 12-character Census government ID:
-- state(2) type(1) county(3) unit(6). Type digit: 0 state, 1 county,
-- 2 city, 3 township, 4 special district, 5 independent school district.
CREATE TABLE IF NOT EXISTS government (
  gov_id      TEXT PRIMARY KEY CHECK (length(gov_id) = 12),
  type        TEXT NOT NULL CHECK (type IN
                ('state','county','municipal','township',
                 'special_district','school_district')),
  name        TEXT NOT NULL,
  state_fips  TEXT NOT NULL,
  county_fips TEXT,
  fips_place  TEXT,  -- PID file place code; county governments use 99 + county code
  population  INTEGER,
  geoid       TEXT,  -- link to geography once the join is proven
  source_year INTEGER NOT NULL  -- PID file year this row came from (newest wins)
);

-- School systems, from the Census school finance file (NCES ID <-> Census ID).
-- A system either IS a government (independent district, as in New York) or
-- sits inside one (dependent, as every Virginia division does: the FY2024
-- file has 0 independent school districts in Virginia).
-- census_unit_id: FIPST + UNIT_TYPE + county + PID6 from the school file. For
-- an independent system this is its government ID; for a dependent system it
-- is only a label (the type digit is the parent's type).
-- gov_id: the government whose finance lines carry the system's money. For an
-- independent system it equals census_unit_id. For a dependent system it is
-- the parent county/city/township, or NULL until that parent is resolved.
-- Never add separate school finance on top of a dependent system's parent,
-- or schools count twice.
CREATE TABLE IF NOT EXISTS school_system (
  nces_id         TEXT PRIMARY KEY,
  census_unit_id  TEXT NOT NULL CHECK (length(census_unit_id) = 12),
  name            TEXT NOT NULL,
  state_fips      TEXT NOT NULL,
  county_fips     TEXT,
  dependent       INTEGER NOT NULL CHECK (dependent IN (0, 1)),
  parent_type     TEXT,  -- dependent only: county, municipal, township, state
  gov_id          TEXT REFERENCES government(gov_id)
);

-- Raw finance records, untouched. One row per government, year, item, source.
-- flag is the Census imputation flag: R reported, I imputed, A analyst
-- correction, S alternative source, M unknown, N not applicable.
-- The public unit files carry no sampling weight; never sum these rows into a
-- state total. State totals live in state_estimate.
CREATE TABLE IF NOT EXISTS finance_line (
  gov_id           TEXT NOT NULL REFERENCES government(gov_id),
  fiscal_year      INTEGER NOT NULL,
  item_code        TEXT NOT NULL,
  amount_thousands INTEGER NOT NULL,
  flag             TEXT NOT NULL CHECK (flag IN ('R','I','A','S','M','N')),
  source           TEXT NOT NULL,  -- e.g. 'census_alfin_2024', 'census_cog_2022'
  PRIMARY KEY (gov_id, fiscal_year, item_code, source)
);

-- Census state-level estimates by level of government (the weighted totals).
-- level_code: 1 state+local, 2 state, 3 local, 5 county, 6 city,
-- 7 township, 8 special district, 9 school district.
CREATE TABLE IF NOT EXISTS state_estimate (
  state_fips       TEXT NOT NULL,
  level_code       TEXT NOT NULL,
  item_code        TEXT NOT NULL,
  fiscal_year      INTEGER NOT NULL,
  amount_thousands INTEGER NOT NULL,
  cv               REAL,
  PRIMARY KEY (state_fips, level_code, item_code, fiscal_year)
);

-- Our crosswalk from Census item codes to the app's spending areas.
-- Source of truth: src/taxburden/data/function_map.csv (reviewable by hand).
-- kind 'transfer' = paid to another government: counted where it is spent.
-- in_tax_allocation = 1 when the line is spending that taxes are spread over
-- (fee-funded enterprises such as water/electric/gas utilities are 0).
CREATE TABLE IF NOT EXISTS function_map (
  item_code         TEXT PRIMARY KEY,
  description       TEXT NOT NULL,
  kind              TEXT NOT NULL CHECK (kind IN
                      ('revenue','spending','transfer','debt','trust')),
  function          TEXT NOT NULL,
  in_tax_allocation INTEGER NOT NULL CHECK (in_tax_allocation IN (0, 1)),
  note              TEXT
);

-- School system finance detail from the Census school finance file, keyed by
-- NCES ID (dependent systems have no government row). item = the file's
-- column name (e.g. TCURINST = instruction current spending); value is in
-- thousands of dollars except count columns such as V33 (enrollment).
CREATE TABLE IF NOT EXISTS school_finance (
  nces_id     TEXT NOT NULL REFERENCES school_system(nces_id),
  fiscal_year INTEGER NOT NULL,
  item        TEXT NOT NULL,
  value       INTEGER NOT NULL,
  PRIMARY KEY (nces_id, fiscal_year, item)
);

-- Current tax rates from local sources. rate is per the stated basis
-- (e.g. 1.12 with basis 'per_100_assessed').
CREATE TABLE IF NOT EXISTS tax_rate (
  gov_id         TEXT NOT NULL REFERENCES government(gov_id),
  tax            TEXT NOT NULL CHECK (tax IN ('property','sales','income')),
  rate           REAL NOT NULL,
  basis          TEXT NOT NULL,
  effective_year INTEGER NOT NULL,
  source_url     TEXT NOT NULL,
  PRIMARY KEY (gov_id, tax, effective_year)
);

-- Precomputed per-government profile served at request time.
CREATE TABLE IF NOT EXISTS profile (
  gov_id                  TEXT NOT NULL REFERENCES government(gov_id),
  fiscal_year             INTEGER NOT NULL,
  source                  TEXT NOT NULL,
  property_tax_thousands  INTEGER,
  total_spending_thousands INTEGER,
  imputed_share           REAL,  -- share of spending dollars on imputed lines
  PRIMARY KEY (gov_id, fiscal_year, source)
);

CREATE TABLE IF NOT EXISTS profile_function (
  gov_id           TEXT NOT NULL,
  fiscal_year      INTEGER NOT NULL,
  source           TEXT NOT NULL,
  function         TEXT NOT NULL,
  amount_thousands INTEGER NOT NULL,
  PRIMARY KEY (gov_id, fiscal_year, source, function),
  FOREIGN KEY (gov_id, fiscal_year, source)
    REFERENCES profile(gov_id, fiscal_year, source)
);
