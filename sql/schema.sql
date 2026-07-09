-- ============================================================
-- Petal Ledger — Financial statement data model
-- Dialect: PostgreSQL (also runs on SQLite with minor tweaks)
--
-- A small, normalised schema for storing a business's financial
-- statements period-by-period, so that ratios and trends can be
-- computed with SQL rather than by hand.
-- ============================================================

-- One row per business/entity the tool tracks.
CREATE TABLE entity (
    entity_id     SERIAL PRIMARY KEY,
    name          TEXT NOT NULL,
    industry      TEXT,          -- e.g. ANZSIC description, used later for benchmarking
    base_currency CHAR(3) DEFAULT 'NZD'
);

-- Reporting periods (e.g. a financial year or a month).
CREATE TABLE period (
    period_id   SERIAL PRIMARY KEY,
    entity_id   INTEGER NOT NULL REFERENCES entity(entity_id),
    label       TEXT NOT NULL,     -- e.g. 'FY2024', 'FY2025'
    period_end  DATE NOT NULL,     -- lets us order periods reliably
    UNIQUE (entity_id, label)
);

-- Chart of accounts. `statement` and `category` are what make
-- ratio queries possible without hard-coding account names.
CREATE TABLE account (
    account_id  SERIAL PRIMARY KEY,
    code        TEXT NOT NULL UNIQUE,        -- e.g. '1000'
    name        TEXT NOT NULL,               -- e.g. 'Cash at bank'
    statement   TEXT NOT NULL                -- 'balance_sheet' | 'income_statement'
                CHECK (statement IN ('balance_sheet', 'income_statement')),
    category    TEXT NOT NULL                -- see CHECK below
                CHECK (category IN (
                    'current_asset', 'non_current_asset',
                    'current_liability', 'non_current_liability',
                    'equity',
                    'revenue', 'cogs', 'operating_expense'
                ))
);

-- The actual numbers: one amount per account, per period.
CREATE TABLE statement_line (
    entity_id  INTEGER NOT NULL REFERENCES entity(entity_id),
    period_id  INTEGER NOT NULL REFERENCES period(period_id),
    account_id INTEGER NOT NULL REFERENCES account(account_id),
    amount     NUMERIC(14, 2) NOT NULL,      -- stored as a positive magnitude
    PRIMARY KEY (period_id, account_id)
);

-- Helpful index for the period-over-period queries in ratios.sql
CREATE INDEX idx_line_entity_period ON statement_line (entity_id, period_id);