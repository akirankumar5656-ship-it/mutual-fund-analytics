# Data Dictionary — Bluestock Mutual Fund Analytics Platform

**Database:** `db/bluestock_mf.db` (SQLite 3, `PRAGMA foreign_keys = ON`)  
**Schema DDL:** `sql/schema.sql`  
**ETL Pipeline:** `scripts/etl_pipeline.py`  
**Processed CSVs:** `data/processed/clean_*.csv` (10 files)

---

## 1. Star Schema Overview

| Table | Type | Grain | Rows | Source File |
|---|---|---|---|---|
| `dim_fund` | Dimension | 1 row per AMFI scheme | 40 | `data/processed/clean_fund_master.csv` (`01_fund_master.csv`) |
| `dim_date` | Dimension | 1 row per calendar day (`2022-01-01` – `2026-05-31`) | 1,612 | Generated calendar dimension |
| `fact_nav` | Fact | 1 row per scheme × business day | 46,000 | `data/processed/clean_nav.csv` (`02_nav_history.csv`) |
| `fact_transactions` | Fact | 1 row per investor transaction | 32,778 | `data/processed/clean_transactions.csv` (`08_investor_transactions.csv`) |
| `fact_performance` | Fact | 1 row per scheme (summary snapshot) | 40 | `data/processed/clean_performance.csv` (`07_scheme_performance.csv`) |
| `fact_aum` | Fact | 1 row per AMC × reporting date | 90 | `data/processed/clean_aum_by_fund_house.csv` (`03_aum_by_fund_house.csv`) |
| `fact_sip_industry` | Fact | 1 row per month (`2022-01` – `2025-12`) | 48 | `data/processed/clean_monthly_sip_inflows.csv` (`04_monthly_sip_inflows.csv`) |
| `fact_category_inflows` | Fact | 1 row per month × fund category (FY 2024-25) | 144 | `data/processed/clean_category_inflows.csv` (`05_category_inflows.csv`) |
| `fact_folio_count` | Fact | 1 row per reporting month | 21 | `data/processed/clean_industry_folio_count.csv` (`06_industry_folio_count.csv`) |
| `fact_portfolio` | Fact | 1 row per scheme × equity holding × portfolio date | 322 | `data/processed/clean_portfolio_holdings.csv` (`09_portfolio_holdings.csv`) |
| `fact_benchmark_indices` | Fact | 1 row per date × benchmark index | 8,050 | `data/processed/clean_benchmark_indices.csv` (`10_benchmark_indices.csv`) |

---

## 2. Dimension Tables

### `dim_fund` (`clean_fund_master.csv`)
Master metadata for 40 mutual fund schemes across 10 Indian AMCs.

| Column | SQLite Type | Pandas Type | Constraints | Business Definition | Source |
|---|---|---|---|---|---|
| `amfi_code` | TEXT | `str` | `PRIMARY KEY` | 6-digit AMFI unique scheme identifier (e.g., `125497`) | AMFI India / `01_fund_master.csv` |
| `fund_house` | TEXT | `str` | `NOT NULL` | Asset Management Company (AMC) name | AMFI India / `01_fund_master.csv` |
| `scheme_name` | TEXT | `str` | `NOT NULL` | Full official scheme name including plan and growth option | AMFI India / `01_fund_master.csv` |
| `category` | TEXT | `str` | `NOT NULL` | Broad asset class (`Equity` or `Debt`) | AMFI / `01_fund_master.csv` |
| `sub_category` | TEXT | `str` | `NOT NULL` | SEBI scheme sub-category (`Large Cap`, `Mid Cap`, `Small Cap`, `Liquid`, `Gilt`, etc.) | SEBI / AMFI / `01_fund_master.csv` |
| `plan` | TEXT | `str` | `CHECK IN ('Direct','Regular')` | Distribution plan (`Direct` or `Regular`) | AMFI / `01_fund_master.csv` |
| `launch_date` | TEXT | `str` | `NOT NULL` (`YYYY-MM-DD`) | Scheme inception/launch date | AMFI / `01_fund_master.csv` |
| `benchmark` | TEXT | `str` | `NOT NULL` | Official Total Return Index (TRI) or CRISIL benchmark | AMFI / `01_fund_master.csv` |
| `expense_ratio_pct` | REAL | `float64` | `0.0 <= x <= 5.0` | Annual Total Expense Ratio (TER) in percent (%) | AMFI / `01_fund_master.csv` |
| `exit_load_pct` | REAL | `float64` | `>= 0.0` | Redemption exit load percentage (0 for Liquid/Gilt/Index) | AMFI / `01_fund_master.csv` |
| `min_sip_amount` | INTEGER | `int64` | `> 0` | Minimum Systematic Investment Plan (SIP) installment in INR | AMFI / `01_fund_master.csv` |
| `min_lumpsum_amount` | INTEGER | `int64` | `> 0` | Minimum initial lumpsum investment in INR | AMFI / `01_fund_master.csv` |
| `fund_manager` | TEXT | `str` | `NOT NULL` | Primary fund manager name | AMFI / `01_fund_master.csv` |
| `risk_category` | TEXT | `str` | `CHECK ('Low'..'Very High')` | SEBI Riskometer grade (`Low`, `Moderate`, `Moderately High`, `High`, `Very High`) | SEBI / `01_fund_master.csv` |
| `sebi_category_code` | TEXT | `str` | `NOT NULL` | Internal SEBI category code (`EC01`–`EC06`, `EI01`, `DC01`, `DC02`) | Internal / `01_fund_master.csv` |

### `dim_date`
Calendar date dimension spanning `2022-01-01` to `2026-05-31` (`1,612` days) supporting time-series joins across all dated fact tables.

| Column | SQLite Type | Pandas Type | Constraints | Business Definition | Source |
|---|---|---|---|---|---|
| `date` | TEXT | `str` | `PRIMARY KEY` (`YYYY-MM-DD`) | ISO calendar date | Derived calendar |
| `date_id` | INTEGER | `int64` | `UNIQUE NOT NULL` | Surrogate integer date key (`YYYYMMDD`) | Derived calendar |
| `year` | INTEGER | `int64` | `NOT NULL` | Calendar year (e.g., `2024`) | Derived calendar |
| `month` | INTEGER | `int64` | `NOT NULL` | Calendar month number (`1`–`12`) | Derived calendar |
| `month_str` | TEXT | `str` | `NOT NULL` | Year-month string (`YYYY-MM`) | Derived calendar |
| `quarter` | INTEGER | `int64` | `NOT NULL` | Calendar quarter (`1`–`4`) | Derived calendar |
| `day_of_week` | INTEGER | `int64` | `NOT NULL` | Day index (`0`=Monday .. `6`=Sunday) | Derived calendar |
| `day_name` | TEXT | `str` | `NOT NULL` | Weekday name (`Monday`..`Sunday`) | Derived calendar |
| `is_weekday` | INTEGER | `int64` | `CHECK IN (0,1)` | `1` for Monday–Friday, `0` for Saturday–Sunday | Derived calendar |

---

## 3. Fact Tables

### `fact_nav` (`clean_nav.csv`)
Daily Net Asset Value (NAV) history for all 40 schemes across 1,150 business days (`2022-01-03` to `2026-05-29`), business-day reindexed with forward-fill for market holidays.

| Column | SQLite Type | Pandas Type | Constraints | Business Definition | Source |
|---|---|---|---|---|---|
| `amfi_code` | TEXT | `str` | `PK (composite), FK -> dim_fund` | AMFI scheme identifier | `02_nav_history.csv` |
| `nav_date` | TEXT | `str` | `PK (composite), FK -> dim_date` | NAV valuation date (`YYYY-MM-DD`) | `02_nav_history.csv` |
| `nav` | REAL | `float64` | `> 0` | Net Asset Value per unit in INR | AMFI / mfapi.in / `02_nav_history.csv` |
| `daily_return` | REAL | `float64` | Nullable on first day per scheme | Simple daily return `(NAV_t / NAV_{t-1}) - 1` | Computed in ETL |

### `fact_transactions` (`clean_transactions.csv`)
Investor-level mutual fund transactions across 5,000 investors (`2024-01-01` to `2025-05-30`).

| Column | SQLite Type | Pandas Type | Constraints | Business Definition | Source |
|---|---|---|---|---|---|
| `tx_id` | INTEGER | `int64` | `PRIMARY KEY` | Sequential transaction surrogate key (`1`–`32778`) | Assigned in ETL |
| `investor_id` | TEXT | `str` | `NOT NULL` | Unique investor ID (`INV000001`–`INV005000`) | `08_investor_transactions.csv` |
| `transaction_date` | TEXT | `str` | `FK -> dim_date` | Transaction execution date (`YYYY-MM-DD`) | `08_investor_transactions.csv` |
| `amfi_code` | TEXT | `str` | `FK -> dim_fund` | Target mutual fund scheme code | `08_investor_transactions.csv` |
| `transaction_type` | TEXT | `str` | `CHECK IN ('SIP','Lumpsum','Redemption')` | Standardised transaction flow type | `08_investor_transactions.csv` |
| `amount_inr` | REAL | `int64`/`float64` | `> 0` | Transaction value in Indian Rupees (INR) | `08_investor_transactions.csv` |
| `state` | TEXT | `str` | `NOT NULL` | Investor state (12 Indian states) | `08_investor_transactions.csv` |
| `city` | TEXT | `str` | `NOT NULL` | Investor city | `08_investor_transactions.csv` |
| `city_tier` | TEXT | `str` | `CHECK IN ('T30','B30')` | AMFI city classification (`T30` Top 30 vs `B30` Beyond Top 30) | AMFI / `08_investor_transactions.csv` |
| `age_group` | TEXT | `str` | `NOT NULL` | Investor age bracket (`18-25`, `26-35`, `36-45`, `46-55`, `56+`) | `08_investor_transactions.csv` |
| `gender` | TEXT | `str` | `NOT NULL` | Investor gender (`Male`, `Female`) | `08_investor_transactions.csv` |
| `annual_income_lakh` | REAL | `float64` | `>= 0` | Self-reported annual income in INR lakh | `08_investor_transactions.csv` |
| `payment_mode` | TEXT | `str` | `NOT NULL` | Payment rail (`UPI`, `Net Banking`, `Mandate`, `Cheque`) | `08_investor_transactions.csv` |
| `kyc_status` | TEXT | `str` | `CHECK IN ('Verified','Pending')` | Investor KYC compliance status | `08_investor_transactions.csv` |

### `fact_performance` (`clean_performance.csv`)
Scheme-level trailing returns, risk-adjusted ratios, AUM, and validation flags.

| Column | SQLite Type | Pandas Type | Constraints | Business Definition | Source |
|---|---|---|---|---|---|
| `amfi_code` | TEXT | `str` | `PRIMARY KEY, FK -> dim_fund` | AMFI scheme identifier | `07_scheme_performance.csv` |
| `scheme_name` | TEXT | `str` | `NOT NULL` | Scheme name | `07_scheme_performance.csv` |
| `fund_house` | TEXT | `str` | `NOT NULL` | AMC name | `07_scheme_performance.csv` |
| `category` | TEXT | `str` | `NOT NULL` | Sub-category label (`Large Cap`, `Mid Cap`, `Liquid`, etc.) | `07_scheme_performance.csv` |
| `plan` | TEXT | `str` | `CHECK IN ('Direct','Regular')` | Plan type | `07_scheme_performance.csv` |
| `return_1yr_pct` | REAL | `float64` | `NOT NULL` | 1-year absolute return (%) | `07_scheme_performance.csv` |
| `return_3yr_pct` | REAL | `float64` | `NOT NULL` | 3-year annualized CAGR (%) | `07_scheme_performance.csv` |
| `return_5yr_pct` | REAL | `float64` | `NOT NULL` | 5-year annualized CAGR (%) | `07_scheme_performance.csv` |
| `benchmark_3yr_pct` | REAL | `float64` | `NOT NULL` | Benchmark 3-year CAGR (%) | `07_scheme_performance.csv` |
| `alpha` | REAL | `float64` | `NOT NULL` | Excess 3-year return over benchmark (%) | `07_scheme_performance.csv` |
| `beta` | REAL | `float64` | `NOT NULL` | Market sensitivity slope | `07_scheme_performance.csv` |
| `sharpe_ratio` | REAL | `float64` | `NOT NULL` | Risk-adjusted return per unit of total volatility | `07_scheme_performance.csv` |
| `sortino_ratio` | REAL | `float64` | `NOT NULL` | Risk-adjusted return per unit of downside deviation | `07_scheme_performance.csv` |
| `std_dev_ann_pct` | REAL | `float64` | `>= 0` | Annualized standard deviation of returns (%) | `07_scheme_performance.csv` |
| `max_drawdown_pct` | REAL | `float64` | `NOT NULL` | Worst peak-to-trough drawdown (%) | `07_scheme_performance.csv` |
| `aum_crore` | REAL | `int64` | `> 0` | Scheme Assets Under Management in INR crore | `07_scheme_performance.csv` |
| `expense_ratio_pct` | REAL | `float64` | `NOT NULL` | Annual expense ratio (%) | `07_scheme_performance.csv` |
| `morningstar_rating` | INTEGER | `int64` | `1..5` | Star rating (1–5) | `07_scheme_performance.csv` |
| `risk_grade` | TEXT | `str` | `CHECK ('Low'..'Very High')` | SEBI risk grade | `07_scheme_performance.csv` |
| `is_negative_sharpe` | INTEGER | `int64` | `0` or `1` | Flag = `1` if `sharpe_ratio < 0` | Computed in ETL |
| `is_expense_out_of_range` | INTEGER | `int64` | `0` or `1` | Flag = `1` if `expense_ratio_pct` outside `[0.1%, 2.5%]` | Computed in ETL |
| `is_high_sharpe_outlier` | INTEGER | `int64` | `0` or `1` | Flag = `1` if `sharpe_ratio > 3.0` (e.g., low-vol Liquid funds) | Computed in ETL |

### `fact_aum` (`clean_aum_by_fund_house.csv`)
Quarterly/snapshot Assets Under Management for the top 10 fund houses (`2022-03-31` to `2025-12-31`).

| Column | SQLite Type | Pandas Type | Constraints | Business Definition | Source |
|---|---|---|---|---|---|
| `date` | TEXT | `str` | `PK (composite), FK -> dim_date` | Reporting quarter-end date (`YYYY-MM-DD`) | AMFI Quarterly / `03_aum_by_fund_house.csv` |
| `fund_house` | TEXT | `str` | `PK (composite)` | AMC name | AMFI Quarterly / `03_aum_by_fund_house.csv` |
| `aum_lakh_crore` | REAL | `float64` | `> 0` | AMC AUM in INR lakh crore | AMFI Quarterly / `03_aum_by_fund_house.csv` |
| `aum_crore` | INTEGER | `int64` | `> 0` | AMC AUM in INR crore (`aum_lakh_crore * 100,000`) | AMFI Quarterly / `03_aum_by_fund_house.csv` |
| `num_schemes` | INTEGER | `int64` | `> 0` | Total schemes managed by the AMC | AMFI Quarterly / `03_aum_by_fund_house.csv` |

### `fact_sip_industry` (`clean_monthly_sip_inflows.csv`)
Monthly industry-wide SIP inflows, accounts, and SIP AUM (`2022-01` to `2025-12`).

| Column | SQLite Type | Pandas Type | Constraints | Business Definition | Source |
|---|---|---|---|---|---|
| `month` | TEXT | `str` | `PRIMARY KEY` (`YYYY-MM`) | Reporting month | AMFI Monthly Note / `04_monthly_sip_inflows.csv` |
| `sip_inflow_crore` | INTEGER | `int64` | `> 0` | Monthly industry SIP inflows in INR crore | AMFI Monthly Note / `04_monthly_sip_inflows.csv` |
| `active_sip_accounts_crore` | REAL | `float64` | `> 0` | Contributing SIP accounts in crore | AMFI Monthly Note / `04_monthly_sip_inflows.csv` |
| `new_sip_accounts_lakh` | REAL | `float64` | `>= 0` | New SIP registrations in lakh | AMFI Monthly Note / `04_monthly_sip_inflows.csv` |
| `sip_aum_lakh_crore` | REAL | `float64` | `> 0` | Industry SIP AUM in INR lakh crore | AMFI Monthly Note / `04_monthly_sip_inflows.csv` |
| `yoy_growth_pct` | REAL | `float64` | Nullable (`2022-01`..`2022-12`) | Year-over-year SIP inflow growth (%) | `04_monthly_sip_inflows.csv` |
| `is_new_sip_spike` | INTEGER | `int64` | `0` or `1` | Flag = `1` where `new_sip_accounts_lakh > 20` (`2025-04`: `46.0` lakh) | Computed in ETL |

### `fact_category_inflows` (`clean_category_inflows.csv`)
Monthly net mutual fund inflows across 12 categories for FY 2024-25 (`2024-04` to `2025-03`).

| Column | SQLite Type | Pandas Type | Constraints | Business Definition | Source |
|---|---|---|---|---|---|
| `month` | TEXT | `str` | `PK (composite)` (`YYYY-MM`) | Reporting month | AMFI / `05_category_inflows.csv` |
| `category` | TEXT | `str` | `PK (composite)` | Fund category (`Large Cap`, `Liquid`, `Sectoral/Thematic`, etc.) | AMFI / `05_category_inflows.csv` |
| `net_inflow_crore` | REAL | `float64` | `NOT NULL` | Net category inflows (inflows minus redemptions) in INR crore | AMFI / `05_category_inflows.csv` |

### `fact_folio_count` (`clean_industry_folio_count.csv`)
Industry mutual fund folio milestones broken down by broad asset class (`2022-01` to `2025-12`).

| Column | SQLite Type | Pandas Type | Constraints | Business Definition | Source |
|---|---|---|---|---|---|
| `month` | TEXT | `str` | `PRIMARY KEY` (`YYYY-MM`) | Reporting milestone month | AMFI / `06_industry_folio_count.csv` |
| `total_folios_crore` | REAL | `float64` | `> 0` | Total industry investor folios in crore | AMFI / `06_industry_folio_count.csv` |
| `equity_folios_crore` | REAL | `float64` | `>= 0` | Equity scheme folios in crore | AMFI / `06_industry_folio_count.csv` |
| `debt_folios_crore` | REAL | `float64` | `>= 0` | Debt scheme folios in crore | AMFI / `06_industry_folio_count.csv` |
| `hybrid_folios_crore` | REAL | `float64` | `>= 0` | Hybrid scheme folios in crore | AMFI / `06_industry_folio_count.csv` |
| `others_folios_crore` | REAL | `float64` | `>= 0` | Solution/Index/ETF/FoF folios in crore | AMFI / `06_industry_folio_count.csv` |

### `fact_portfolio` (`clean_portfolio_holdings.csv`)
Top equity stock holdings across all 34 equity schemes as of `2025-12-31`.

| Column | SQLite Type | Pandas Type | Constraints | Business Definition | Source |
|---|---|---|---|---|---|
| `amfi_code` | TEXT | `str` | `PK (composite), FK -> dim_fund` | Holding equity scheme AMFI code | `09_portfolio_holdings.csv` |
| `stock_symbol` | TEXT | `str` | `PK (composite)` | NSE/BSE ticker symbol | `09_portfolio_holdings.csv` |
| `stock_name` | TEXT | `str` | `NOT NULL` | Company full name | `09_portfolio_holdings.csv` |
| `sector` | TEXT | `str` | `NOT NULL` | Equity sector classification (`Banking`, `IT`, `Pharma`, etc.) | `09_portfolio_holdings.csv` |
| `weight_pct` | REAL | `float64` | `> 0` | Portfolio allocation weight (%) | `09_portfolio_holdings.csv` |
| `market_value_cr` | REAL | `float64` | `> 0` | Holding market value in INR crore | `09_portfolio_holdings.csv` |
| `current_price_inr` | REAL | `float64` | `> 0` | Reference stock price in INR | `09_portfolio_holdings.csv` |
| `portfolio_date` | TEXT | `str` | `PK (composite), FK -> dim_date` | Portfolio disclosure date (`2025-12-31`) | `09_portfolio_holdings.csv` |

### `fact_benchmark_indices` (`clean_benchmark_indices.csv`)
Daily closing values for 7 benchmark indices (`2022-01-03` to `2026-05-29`).

| Column | SQLite Type | Pandas Type | Constraints | Business Definition | Source |
|---|---|---|---|---|---|
| `date` | TEXT | `str` | `PK (composite), FK -> dim_date` | Trading date (`YYYY-MM-DD`) | NSE / BSE / `10_benchmark_indices.csv` |
| `index_name` | TEXT | `str` | `PK (composite)` | Benchmark identifier (`NIFTY50`, `NIFTY100`, `NIFTY_MIDCAP150`, `BSE_SMALLCAP`, `NIFTY500`, `CRISIL_LIQUID`, `CRISIL_GILT`) | NSE / BSE / `10_benchmark_indices.csv` |
| `close_value` | REAL | `float64` | `> 0` | Daily index closing level | NSE / BSE / `10_benchmark_indices.csv` |
