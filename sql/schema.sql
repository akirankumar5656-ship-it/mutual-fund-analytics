-- Bluestock Fintech Mutual Fund Analytics Platform
-- SQLite Star Schema DDL

PRAGMA foreign_keys = ON;

DROP TABLE IF EXISTS fact_benchmark_indices;
DROP TABLE IF EXISTS fact_portfolio;
DROP TABLE IF EXISTS fact_folio_count;
DROP TABLE IF EXISTS fact_category_inflows;
DROP TABLE IF EXISTS fact_sip_industry;
DROP TABLE IF EXISTS fact_aum;
DROP TABLE IF EXISTS fact_performance;
DROP TABLE IF EXISTS fact_transactions;
DROP TABLE IF EXISTS fact_nav;
DROP TABLE IF EXISTS dim_date;
DROP TABLE IF EXISTS dim_fund;

-- ============================================================================
-- DIMENSION TABLES
-- ============================================================================

CREATE TABLE dim_fund (
    amfi_code TEXT PRIMARY KEY,
    fund_house TEXT NOT NULL,
    scheme_name TEXT NOT NULL,
    category TEXT NOT NULL,
    sub_category TEXT NOT NULL,
    plan TEXT NOT NULL CHECK (plan IN ('Direct', 'Regular')),
    launch_date TEXT NOT NULL,
    benchmark TEXT NOT NULL,
    expense_ratio_pct REAL NOT NULL CHECK (expense_ratio_pct >= 0.0 AND expense_ratio_pct <= 5.0),
    exit_load_pct REAL NOT NULL CHECK (exit_load_pct >= 0.0),
    min_sip_amount INTEGER NOT NULL CHECK (min_sip_amount > 0),
    min_lumpsum_amount INTEGER NOT NULL CHECK (min_lumpsum_amount > 0),
    fund_manager TEXT NOT NULL,
    risk_category TEXT NOT NULL CHECK (risk_category IN ('Low', 'Moderate', 'Moderately High', 'High', 'Very High')),
    sebi_category_code TEXT NOT NULL
);

CREATE TABLE dim_date (
    date TEXT PRIMARY KEY,
    date_id INTEGER NOT NULL UNIQUE,
    year INTEGER NOT NULL,
    month INTEGER NOT NULL,
    month_str TEXT NOT NULL,
    quarter INTEGER NOT NULL,
    day_of_week INTEGER NOT NULL,
    day_name TEXT NOT NULL,
    is_weekday INTEGER NOT NULL CHECK (is_weekday IN (0, 1))
);

-- ============================================================================
-- FACT TABLES
-- ============================================================================

CREATE TABLE fact_nav (
    amfi_code TEXT NOT NULL,
    nav_date TEXT NOT NULL,
    nav REAL NOT NULL CHECK (nav > 0),
    daily_return REAL,
    PRIMARY KEY (amfi_code, nav_date),
    FOREIGN KEY (amfi_code) REFERENCES dim_fund(amfi_code),
    FOREIGN KEY (nav_date) REFERENCES dim_date(date)
);

CREATE TABLE fact_transactions (
    tx_id INTEGER PRIMARY KEY,
    investor_id TEXT NOT NULL,
    transaction_date TEXT NOT NULL,
    amfi_code TEXT NOT NULL,
    transaction_type TEXT NOT NULL CHECK (transaction_type IN ('SIP', 'Lumpsum', 'Redemption')),
    amount_inr REAL NOT NULL CHECK (amount_inr > 0),
    state TEXT NOT NULL,
    city TEXT NOT NULL,
    city_tier TEXT NOT NULL CHECK (city_tier IN ('T30', 'B30')),
    age_group TEXT NOT NULL,
    gender TEXT NOT NULL,
    annual_income_lakh REAL NOT NULL CHECK (annual_income_lakh >= 0),
    payment_mode TEXT NOT NULL,
    kyc_status TEXT NOT NULL CHECK (kyc_status IN ('Verified', 'Pending')),
    FOREIGN KEY (amfi_code) REFERENCES dim_fund(amfi_code),
    FOREIGN KEY (transaction_date) REFERENCES dim_date(date)
);

CREATE TABLE fact_performance (
    amfi_code TEXT PRIMARY KEY,
    scheme_name TEXT NOT NULL,
    fund_house TEXT NOT NULL,
    category TEXT NOT NULL,
    plan TEXT NOT NULL CHECK (plan IN ('Direct', 'Regular')),
    return_1yr_pct REAL NOT NULL,
    return_3yr_pct REAL NOT NULL,
    return_5yr_pct REAL NOT NULL,
    benchmark_3yr_pct REAL NOT NULL,
    alpha REAL NOT NULL,
    beta REAL NOT NULL,
    sharpe_ratio REAL NOT NULL,
    sortino_ratio REAL NOT NULL,
    std_dev_ann_pct REAL NOT NULL CHECK (std_dev_ann_pct >= 0),
    max_drawdown_pct REAL NOT NULL,
    aum_crore REAL NOT NULL CHECK (aum_crore > 0),
    expense_ratio_pct REAL NOT NULL,
    morningstar_rating INTEGER NOT NULL CHECK (morningstar_rating BETWEEN 1 AND 5),
    risk_grade TEXT NOT NULL CHECK (risk_grade IN ('Low', 'Moderate', 'Moderately High', 'High', 'Very High')),
    is_negative_sharpe INTEGER NOT NULL CHECK (is_negative_sharpe IN (0, 1)),
    is_expense_out_of_range INTEGER NOT NULL CHECK (is_expense_out_of_range IN (0, 1)),
    is_high_sharpe_outlier INTEGER NOT NULL CHECK (is_high_sharpe_outlier IN (0, 1)),
    FOREIGN KEY (amfi_code) REFERENCES dim_fund(amfi_code)
);

CREATE TABLE fact_aum (
    date TEXT NOT NULL,
    fund_house TEXT NOT NULL,
    aum_lakh_crore REAL NOT NULL CHECK (aum_lakh_crore > 0),
    aum_crore INTEGER NOT NULL CHECK (aum_crore > 0),
    num_schemes INTEGER NOT NULL CHECK (num_schemes > 0),
    PRIMARY KEY (date, fund_house),
    FOREIGN KEY (date) REFERENCES dim_date(date)
);

CREATE TABLE fact_sip_industry (
    month TEXT PRIMARY KEY,
    sip_inflow_crore INTEGER NOT NULL CHECK (sip_inflow_crore > 0),
    active_sip_accounts_crore REAL NOT NULL CHECK (active_sip_accounts_crore > 0),
    new_sip_accounts_lakh REAL NOT NULL CHECK (new_sip_accounts_lakh >= 0),
    sip_aum_lakh_crore REAL NOT NULL CHECK (sip_aum_lakh_crore > 0),
    yoy_growth_pct REAL,
    is_new_sip_spike INTEGER NOT NULL CHECK (is_new_sip_spike IN (0, 1))
);

CREATE TABLE fact_category_inflows (
    month TEXT NOT NULL,
    category TEXT NOT NULL,
    net_inflow_crore REAL NOT NULL,
    PRIMARY KEY (month, category)
);

CREATE TABLE fact_folio_count (
    month TEXT PRIMARY KEY,
    total_folios_crore REAL NOT NULL CHECK (total_folios_crore > 0),
    equity_folios_crore REAL NOT NULL CHECK (equity_folios_crore >= 0),
    debt_folios_crore REAL NOT NULL CHECK (debt_folios_crore >= 0),
    hybrid_folios_crore REAL NOT NULL CHECK (hybrid_folios_crore >= 0),
    others_folios_crore REAL NOT NULL CHECK (others_folios_crore >= 0)
);

CREATE TABLE fact_portfolio (
    amfi_code TEXT NOT NULL,
    stock_symbol TEXT NOT NULL,
    stock_name TEXT NOT NULL,
    sector TEXT NOT NULL,
    weight_pct REAL NOT NULL CHECK (weight_pct > 0),
    market_value_cr REAL NOT NULL CHECK (market_value_cr > 0),
    current_price_inr REAL NOT NULL CHECK (current_price_inr > 0),
    portfolio_date TEXT NOT NULL,
    PRIMARY KEY (amfi_code, stock_symbol, portfolio_date),
    FOREIGN KEY (amfi_code) REFERENCES dim_fund(amfi_code),
    FOREIGN KEY (portfolio_date) REFERENCES dim_date(date)
);

CREATE TABLE fact_benchmark_indices (
    date TEXT NOT NULL,
    index_name TEXT NOT NULL,
    close_value REAL NOT NULL CHECK (close_value > 0),
    PRIMARY KEY (date, index_name),
    FOREIGN KEY (date) REFERENCES dim_date(date)
);

-- ============================================================================
-- INDEXES
-- ============================================================================

CREATE INDEX idx_fact_nav_date ON fact_nav(nav_date);
CREATE INDEX idx_fact_tx_amfi ON fact_transactions(amfi_code);
CREATE INDEX idx_fact_tx_date ON fact_transactions(transaction_date);
CREATE INDEX idx_fact_tx_state ON fact_transactions(state);
CREATE INDEX idx_fact_tx_type ON fact_transactions(transaction_type);
CREATE INDEX idx_fact_perf_aum ON fact_performance(aum_crore DESC);
CREATE INDEX idx_fact_aum_house ON fact_aum(fund_house);
CREATE INDEX idx_fact_portfolio_sector ON fact_portfolio(sector);
CREATE INDEX idx_fact_benchmark_name ON fact_benchmark_indices(index_name);
