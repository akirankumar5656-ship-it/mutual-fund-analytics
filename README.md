# Bluestock Fintech — Mutual Fund Analytics Platform

End-to-end Mutual Fund Data Engineering, ETL Pipeline, SQLite Star Schema, Performance Analytics, and BI Dashboard capstone project.

## Project Structure

```
.
├── data/
│   ├── raw/            # Provided CSV datasets + live mfapi.in NAV extracts
│   └── processed/      # Cleaned CSVs ready for DB load & analytics
├── db/                 # SQLite database (bluestock_mf.db, gitignored)
├── notebooks/          # Jupyter notebooks (01_data_ingestion.ipynb, ...)
├── scripts/            # Python ETL & live API ingestion scripts
├── sql/                # Schema DDL and analytical SQL queries
├── dashboard/          # Power BI / Tableau files
├── reports/            # Data quality reports, final PDF report, slides
├── requirements.txt    # Python dependencies
└── .gitignore
```

## Setup

```bash
pip install -r requirements.txt
```

## Dataset Descriptions

| File (`data/raw/`) | Rows | Grain / Scope | Cleaned Output (`data/processed/`) |
|---|---|---|---|
| `01_fund_master.csv` | 40 | AMFI schemes across 10 AMCs, 2 categories, 12 sub-categories, 5 risk grades | `clean_fund_master.csv` |
| `02_nav_history.csv` | 46,000 | Daily scheme NAV (`2022-01-03` to `2026-05-29`, 1,150 business days) | `clean_nav.csv` |
| `03_aum_by_fund_house.csv` | 90 | AMC-level AUM (`₹ Lakh Cr` & `₹ Crore`) & scheme counts (2022–2025) | `clean_aum_by_fund_house.csv` |
| `04_monthly_sip_inflows.csv` | 48 | Monthly industry SIP inflows, active accounts & SIP AUM (Jan 2022 – Dec 2025) | `clean_monthly_sip_inflows.csv` |
| `05_category_inflows.csv` | 144 | Monthly net inflows/outflows across 12 mutual fund categories (FY25) | `clean_category_inflows.csv` |
| `06_industry_folio_count.csv` | 21 | Industry folio counts (`Total`, `Equity`, `Debt`, `Hybrid`, `Others` in Cr) | `clean_industry_folio_count.csv` |
| `07_scheme_performance.csv` | 40 | Trailing 1Y/3Y/5Y returns, Sharpe, Sortino, Alpha, Beta, expense ratio & AUM | `clean_performance.csv` |
| `08_investor_transactions.csv` | 32,778 | Investor ledger (`5,000` investors, `12` states, `T30`/`B30`, `SIP`/`Lumpsum`/`Redemption`) | `clean_transactions.csv` |
| `09_portfolio_holdings.csv` | 322 | Equity scheme top stock & sector weight allocations (`%` & `₹ Cr`) | `clean_portfolio_holdings.csv` |
| `10_benchmark_indices.csv` | 8,050 | Daily closes across 7 benchmarks (`NIFTY50`, `NIFTY100`, `NIFTY_MIDCAP150`, etc.) | `clean_benchmark_indices.csv` |
| `live_nav_*.csv` | 6 schemes | Live JSON extracts from `https://api.mfapi.in/mf/{amfi_code}` | Verified Day 1 ingestion |

## Power BI Desktop & Live Publishing

- Open [dashboard/bluestock_mf_dashboard.pbip](dashboard/bluestock_mf_dashboard.pbip) in Power BI Desktop (`bluestock_mf_dashboard.SemanticModel` links all 12 tables via `amfi_code` and `date`), refresh, apply `dashboard/bluestock_theme.json`, and save as `dashboard/bluestock_mf.pbix`.
- Repository URL (with interactive Streamlit app source, 4-page `Dashboard.pdf`, `Final_Report.pdf`, and 12-slide `Bluestock_MF_Presentation.pptx`): `https://github.com/akirankumar5656-ship-it/mutual-fund-analytics` (`git tag v1.0`).

## Day 1 Scripts

- Fetch live NAV history from `mfapi.in` for HDFC Top 100 Direct (`125497`) and 5 key Large Cap schemes (`119551`, `120503`, `118632`, `119092`, `120841`):
  ```bash
  python scripts/live_nav_fetch.py
  ```
- Ingest, profile, explore `01_fund_master.csv`, and validate AMFI codes across all 10 provided CSVs in `data/raw/`:
  ```bash
  python scripts/data_ingestion.py
  ```

## Day 2 Scripts & Deliverables

- Clean all 10 raw CSVs into `data/processed/`, build the SQLite star schema (`sql/schema.sql`), load `db/bluestock_mf.db` via SQLAlchemy, and verify row counts:
  ```bash
  python scripts/etl_pipeline.py
  ```
- Analytical SQL queries: `sql/queries.sql` (10 queries verified against `db/bluestock_mf.db`)
- Data dictionary: `reports/data_dictionary.md`
- Cleaning & SQLite verification notebook: `notebooks/02_data_cleaning.ipynb`

## Day 3 Exploratory Data Analysis (EDA)

- Generate all 16 publication-quality PNG charts (`reports/charts/`) and interactive Plotly views:
  ```bash
  python scripts/eda_charts.py
  ```
- Notebook & deliverables: `notebooks/EDA_Analysis.ipynb` (16+ charts + 10 key EDA findings), `reports/charts/*.png`

## Day 4 Performance & Risk Analytics

- Compute daily returns, 1yr/3yr/full-period CAGR, Sharpe & Sortino ratios (`Rf = 6.5%`), OLS Alpha & Beta vs Nifty 100, Maximum Drawdown, Tracking Error, 0–100 Composite Scorecard, and 3-year benchmark chart:
  ```bash
  python scripts/compute_metrics.py
  ```
- Notebook & deliverables: `notebooks/Performance_Analytics.ipynb`, `data/processed/fund_scorecard.csv`, `data/processed/alpha_beta.csv`, `reports/benchmark_chart.png`

## Day 6 Advanced Analytics & Risk Metrics

- Compute Historical 95% VaR/CVaR, Rolling 90-day Sharpe chart, Investor Cohorts, SIP Continuity (`6+` SIPs), and Portfolio Sector HHI:
  ```bash
  python scripts/advanced_analytics.py
  ```
- Run the risk-profile fund recommender (`Low` / `Moderate` / `High`):
  ```bash
  python scripts/recommender.py --risk Moderate
  ```
- Notebook & deliverables: `notebooks/Advanced_Analytics.ipynb`, `data/processed/var_cvar_report.csv`, `scripts/recommender.py`, `reports/rolling_sharpe_chart.png`

## Day 5 & Day 7 Interactive Dashboard, Final Report & Bonus Suite (`D5`, `D7`, `B1`–`B5`)

### End-to-End Master Pipeline
Run all ingestion, ETL, EDA charts, performance metrics, advanced analytics, bonus quant models, dashboard PDF/PNGs, Final Report PDF, and 12-slide Presentation PPTX in one command:
```bash
python run_pipeline.py
# Add --include-live-nav to refresh live JSON feeds from api.mfapi.in first
```

### Interactive Dashboard (`D5` + `B2`)
- Launch the 5-page interactive Streamlit web app (with >=2 slicers/filters on every page):
  ```bash
  streamlit run dashboard/app.py
  ```
- Executive static exports & Power BI SQLite connection guide: `dashboard/Dashboard.pdf`, `dashboard/page1_industry_overview.png` .. `page4_sip_market_trends.png`, and `dashboard/README.md`.

### Final Report & Presentation (`D7`)
- Comprehensive analytical report (16–18 pages): `reports/Final_Report.pdf`
- 12-slide executive deck: `reports/Bluestock_MF_Presentation.pptx` (also mirrored at `reports/Presentation.pptx`)

### Bonus Challenges Implemented (`B1`–`B5`)
- **B1 (Weekday 8 PM Auto-ETL)**: `scripts/scheduled_nav_etl.py` (`--print-schedule` outputs Linux `cron` & Windows `schtasks` definitions)
- **B2 (Streamlit App)**: `dashboard/app.py` (5 interactive pages including Bonus Quant Lab)
- **B3 & B4 (Monte Carlo 5Y & Markowitz Efficient Frontier)**: `scripts/bonus_quant.py` (`data/processed/monte_carlo_5yr.csv`, `data/processed/markowitz_weights.csv`, `reports/charts/18_monte_carlo_5yr.png`, `19_markowitz_frontier.png`)
- **B5 (HTML Weekly Email Report)**: `scripts/email_report_generator.py` (`reports/weekly_performance_summary.html`, optional SMTP delivery via env vars)
