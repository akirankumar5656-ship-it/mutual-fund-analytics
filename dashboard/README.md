# Bluestock Mutual Fund Analytics — Interactive Dashboard (`D5` + `B2`)

## Environment Notice
Power BI Desktop (`PBIDesktop.exe`) and a SQLite ODBC driver are not installed on this machine, so the binary `bluestock_mf_dashboard.pbix` file must be saved interactively inside Power BI Desktop GUI on a workstation with Power BI Desktop installed.

Everything required for both live interactive exploration and Power BI authoring is provided here:
1. **Live 5-Page Streamlit Interactive Dashboard (`dashboard/app.py`)** — implements all 4 requested dashboard pages, slicers, tooltips, and interactive Fund Scorecard -> NAV Drill-Through, plus Page 5 (`Bonus Quant Lab`).
2. **4-Page Executive Dashboard Exports** — `dashboard/Dashboard.pdf` plus `dashboard/page1_industry_overview.png` .. `dashboard/page4_sip_market_trends.png`.
3. **Bluestock Power BI Theme JSON** — `dashboard/bluestock_theme.json` for direct import into Power BI Desktop (`View -> Themes -> Browse for themes`).

## Launch Interactive Dashboard
```bash
streamlit run dashboard/app.py
```

## Step-by-Step Power BI Desktop Build Guide (`bluestock_mf_dashboard.pbix`)
1. Open **Power BI Desktop -> Get Data -> Text/CSV** (avoids requiring a SQLite ODBC driver) and load these 8 cleaned tables from `data/processed/`:
   - `clean_fund_master.csv` (`amfi_code` PK)
   - `clean_nav.csv` (`amfi_code`, `nav_date`)
   - `fund_scorecard.csv` (`amfi_code`)
   - `clean_transactions.csv` (`amfi_code`, `transaction_date`)
   - `clean_aum_by_fund_house.csv` (`date`, `fund_house`)
   - `clean_monthly_sip_inflows.csv` (`month`)
   - `clean_category_inflows.csv` (`month`, `category`)
   - `clean_benchmark_indices.csv` (`date`, `index_name`)
   *(Optional additional context tables: `clean_industry_folio_count.csv`, `clean_portfolio_holdings.csv`, `clean_performance.csv`)*
2. In **Model View**, create a `Date` dimension table and link relationships on `amfi_code` (1-to-Many from `clean_fund_master`) and `date` (1-to-Many from `Date`).
3. Apply branding via **View -> Themes -> Browse for themes** -> select `dashboard/bluestock_theme.json`.
4. Recreate the 4 pages shown in `dashboard/Dashboard.pdf`:
   - **Page 1 — Industry Overview**: KPI cards, Industry AUM Trend line (2022–2025), AUM by AMC horizontal bar.
   - **Page 2 — Fund Performance**: Return (X) vs StdDev (Y) scatter (bubble = AUM), Sortable Scorecard table, NAV vs Benchmark line, Slicers (`fund_house`, `category`, `plan`) + **Drill-Through** on `amfi_code` to NAV Detail page.
   - **Page 3 — Investor Analytics**: Amount by State bar, SIP/Lumpsum/Redemption donut, Age Group vs Avg SIP bar, Monthly volume line, Slicers (`state`, `age_group`, `city_tier`).
   - **Page 4 — SIP & Market Trends**: Dual-axis SIP inflow bar + NIFTY 50 line, Category inflow heatmap, Top 5 Categories by FY25 net inflow bar.
5. Save as `dashboard/bluestock_mf_dashboard.pbix` and use **File -> Export -> Export to PDF**.
