-- Bluestock Fintech Mutual Fund Analytics Platform
-- Day 2: 10 Analytical SQL Queries

-- ============================================================================
-- Query 1: Top 5 Funds by AUM
-- ============================================================================
SELECT
    f.amfi_code,
    f.scheme_name,
    f.fund_house,
    f.sub_category,
    f.plan,
    p.aum_crore,
    p.return_3yr_pct,
    p.sharpe_ratio
FROM fact_performance p
JOIN dim_fund f ON p.amfi_code = f.amfi_code
ORDER BY p.aum_crore DESC
LIMIT 5;

-- ============================================================================
-- Query 2: Average NAV per Month (HDFC Top 100 Direct & Overall Monthly Summary)
-- ============================================================================
SELECT
    d.month_str AS month,
    f.amfi_code,
    f.scheme_name,
    ROUND(AVG(n.nav), 4) AS avg_nav,
    ROUND(MIN(n.nav), 4) AS min_nav,
    ROUND(MAX(n.nav), 4) AS max_nav,
    COUNT(*) AS trading_days
FROM fact_nav n
JOIN dim_date d ON n.nav_date = d.date
JOIN dim_fund f ON n.amfi_code = f.amfi_code
WHERE f.amfi_code = '125497'
GROUP BY d.month_str, f.amfi_code, f.scheme_name
ORDER BY d.month_str;

-- ============================================================================
-- Query 3: Monthly SIP Inflow YoY Growth
-- ============================================================================
SELECT
    month,
    sip_inflow_crore,
    active_sip_accounts_crore,
    sip_aum_lakh_crore,
    yoy_growth_pct AS reported_yoy_growth_pct,
    ROUND(
        (sip_inflow_crore - LAG(sip_inflow_crore, 12) OVER (ORDER BY month)) * 100.0
        / NULLIF(LAG(sip_inflow_crore, 12) OVER (ORDER BY month), 0),
        2
    ) AS computed_yoy_growth_pct
FROM fact_sip_industry
ORDER BY month;

-- ============================================================================
-- Query 4: Investor Transactions by State
-- ============================================================================
SELECT
    state,
    COUNT(*) AS total_transactions,
    COUNT(DISTINCT investor_id) AS unique_investors,
    ROUND(SUM(amount_inr), 2) AS total_amount_inr,
    ROUND(AVG(amount_inr), 2) AS avg_ticket_inr,
    ROUND(SUM(CASE WHEN transaction_type = 'SIP' THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 2) AS sip_tx_pct
FROM fact_transactions
GROUP BY state
ORDER BY total_amount_inr DESC;

-- ============================================================================
-- Query 5: Funds with Expense Ratio < 1%
-- ============================================================================
SELECT
    f.amfi_code,
    f.scheme_name,
    f.fund_house,
    f.category,
    f.sub_category,
    f.plan,
    f.expense_ratio_pct,
    p.return_3yr_pct,
    p.sharpe_ratio
FROM dim_fund f
JOIN fact_performance p ON f.amfi_code = p.amfi_code
WHERE f.expense_ratio_pct < 1.0
ORDER BY f.expense_ratio_pct ASC, p.return_3yr_pct DESC;

-- ============================================================================
-- Query 6: Top 5 Equity Funds by Alpha and Risk-Adjusted Sharpe Ratio
-- ============================================================================
SELECT
    f.amfi_code,
    f.scheme_name,
    f.sub_category,
    p.return_3yr_pct,
    p.benchmark_3yr_pct,
    p.alpha,
    p.beta,
    p.sharpe_ratio,
    p.sortino_ratio
FROM fact_performance p
JOIN dim_fund f ON p.amfi_code = f.amfi_code
WHERE f.category = 'Equity'
ORDER BY p.alpha DESC, p.sharpe_ratio DESC
LIMIT 5;

-- ============================================================================
-- Query 7: T30 vs B30 City Tier Breakdown by Transaction Type
-- ============================================================================
SELECT
    city_tier,
    transaction_type,
    COUNT(*) AS tx_count,
    COUNT(DISTINCT investor_id) AS unique_investors,
    ROUND(SUM(amount_inr) / 10000000.0, 2) AS total_amount_crore,
    ROUND(AVG(amount_inr), 2) AS avg_ticket_inr
FROM fact_transactions
GROUP BY city_tier, transaction_type
ORDER BY city_tier, total_amount_crore DESC;

-- ============================================================================
-- Query 8: Fund House AUM Growth (Mar 2022 vs Dec 2025)
-- ============================================================================
SELECT
    fund_house,
    MAX(CASE WHEN date = '2022-03-31' THEN aum_lakh_crore END) AS aum_mar2022_lakh_cr,
    MAX(CASE WHEN date = '2025-12-31' THEN aum_lakh_crore END) AS aum_dec2025_lakh_cr,
    ROUND(
        (MAX(CASE WHEN date = '2025-12-31' THEN aum_lakh_crore END) -
         MAX(CASE WHEN date = '2022-03-31' THEN aum_lakh_crore END)) * 100.0 /
        NULLIF(MAX(CASE WHEN date = '2022-03-31' THEN aum_lakh_crore END), 0),
        2
    ) AS growth_pct,
    MAX(num_schemes) AS num_schemes
FROM fact_aum
GROUP BY fund_house
ORDER BY aum_dec2025_lakh_cr DESC;

-- ============================================================================
-- Query 9: Top Equity Portfolio Sectors by Total Market Value & Avg Weight
-- ============================================================================
SELECT
    sector,
    COUNT(DISTINCT amfi_code) AS schemes_holding,
    COUNT(DISTINCT stock_symbol) AS unique_stocks,
    ROUND(SUM(market_value_cr), 2) AS total_market_value_cr,
    ROUND(AVG(weight_pct), 2) AS avg_position_weight_pct
FROM fact_portfolio
GROUP BY sector
ORDER BY total_market_value_cr DESC;

-- ============================================================================
-- Query 10: FY 2024-25 Net Inflows by Fund Category (Ranked)
-- ============================================================================
SELECT
    category,
    ROUND(SUM(net_inflow_crore), 2) AS fy25_total_net_inflow_cr,
    ROUND(AVG(net_inflow_crore), 2) AS avg_monthly_inflow_cr,
    RANK() OVER (ORDER BY SUM(net_inflow_crore) DESC) AS inflow_rank
FROM fact_category_inflows
GROUP BY category
ORDER BY inflow_rank;
