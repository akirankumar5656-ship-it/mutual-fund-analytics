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

## Day 1 Scripts

- Fetch live NAV history from `mfapi.in` for HDFC Top 100 Direct (`125497`) and 5 key Large Cap schemes (`119551`, `120503`, `118632`, `119092`, `120841`):
  ```bash
  python scripts/live_nav_fetch.py
  ```
- Ingest, profile, explore `01_fund_master.csv`, and validate AMFI codes across all 10 provided CSVs in `data/raw/`:
  ```bash
  python scripts/data_ingestion.py
  ```
