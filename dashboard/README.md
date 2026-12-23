# Bluestock Mutual Fund Analytics — Interactive Dashboard (`D5` + `B2`)

## 1. Interactive Streamlit Web App (`B2`)
Because Power BI Desktop (`.pbix`) and Tableau Desktop (`.twbx`) require interactive desktop GUI applications on Windows, the primary interactive implementation in this repository is the **5-page Streamlit dashboard** (`dashboard/app.py`), accompanied by static high-resolution dashboard exports (`dashboard/Dashboard.pdf` and `dashboard/page1_industry_overview.png` .. `dashboard/page4_sip_market_trends.png`).

### Run Locally
```bash
streamlit run dashboard/app.py
```

### Pages & Interactive Filters (>=2 per page)
1. **Page 1 — Industry Overview**: Year selector, Fund House (AMC) multiselect, Category Group inflow filter; SBI MF ₹12.50L Cr AUM dominance, ₹31,002 Cr Dec 2025 SIP peak, Folio growth (13.26 Cr -> 26.12 Cr), Category inflow heatmap.
2. **Page 2 — Fund Performance**: Broad Category selector, Risk Grade multiselect, Min Composite Score slider, Top-N chart selector; Scorecard ranking, Sharpe vs Volatility risk-return bubble plot, Normalized growth vs Nifty 50 & Nifty 100.
3. **Page 3 — Investor Analytics**: City Tier filter (`T30` / `B30`), Transaction Type filter, KYC Status filter, State multiselect; State SIP volume, T30 vs B30 donut, Age & Gender ticket distribution, SIP continuity (`6+` SIPs).
4. **Page 4 — SIP & Market Trends**: SIP Calendar Year multiselect, Benchmark Index multiselect, Portfolio Sub-category selector; Monthly SIP inflow trend, Benchmark normalized curves, Sector allocation & HHI concentration.
5. **Page 5 — Bonus Quant Lab (`B3` / `B4` / Recommender)**: Interactive risk-profile fund recommender (`Low` / `Moderate` / `High`), 5-Year Monte Carlo NAV projection bands, and Markowitz Efficient Frontier optimal portfolio weights.

## 2. Connecting Power BI Desktop (`.pbix`) or Tableau Desktop (`.twbx`)
If opening in Power BI Desktop:
1. Open **Power BI Desktop -> Get Data -> SQLite / ODBC** (or connect directly to the cleaned CSVs in `data/processed/`).
2. Point to `db/bluestock_mf.db` (`sql/schema.sql` star schema) or load `clean_fund_master.csv`, `fund_scorecard.csv`, `clean_nav.csv`, `clean_transactions.csv`, `clean_aum_by_fund_house.csv`, `clean_monthly_sip_inflows.csv`, `clean_category_inflows.csv`, `clean_industry_folio_count.csv`, and `clean_portfolio_holdings.csv`.
3. Relate all fact tables to `dim_fund[amfi_code]` and `dim_date[date_key]` and recreate the 4 pages shown in `dashboard/Dashboard.pdf`.
