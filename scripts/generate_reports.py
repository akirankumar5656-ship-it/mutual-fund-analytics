"""Generate comprehensive Final_Report.pdf (15-20 pages) and 12-slide Bluestock_MF_Presentation.pptx."""

from pathlib import Path
import sqlite3
import pandas as pd
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.util import Inches, Pt
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    Image as RLImage,
    KeepTogether,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

PROJECT_ROOT = Path(__file__).resolve().parent.parent
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
REPORTS_DIR = PROJECT_ROOT / "reports"
CHARTS_DIR = REPORTS_DIR / "charts"
DASHBOARD_DIR = PROJECT_ROOT / "dashboard"
DB_PATH = PROJECT_ROOT / "db" / "bluestock_mf.db"

NAVY_HEX = "#0F172A"
BLUE_HEX = "#1D4ED8"
TEAL_HEX = "#0D9488"
SLATE_HEX = "#475569"
LIGHT_BG_HEX = "#F1F5F9"


def _load_metrics() -> dict:
    sc = pd.read_csv(PROCESSED_DIR / "fund_scorecard.csv").sort_values("composite_score", ascending=False)
    aum = pd.read_csv(PROCESSED_DIR / "clean_aum_by_fund_house.csv")
    sip = pd.read_csv(PROCESSED_DIR / "clean_monthly_sip_inflows.csv").sort_values("month")
    folios = pd.read_csv(PROCESSED_DIR / "clean_industry_folio_count.csv").sort_values("month")
    txns = pd.read_csv(PROCESSED_DIR / "clean_transactions.csv")
    holdings = pd.read_csv(PROCESSED_DIR / "clean_portfolio_holdings.csv")
    cat_inflows = pd.read_csv(PROCESSED_DIR / "clean_category_inflows.csv")
    var_df = pd.read_csv(PROCESSED_DIR / "var_cvar_report.csv").sort_values("var_95_daily_pct")
    cohorts = pd.read_csv(PROCESSED_DIR / "cohort_analysis.csv")
    cont = pd.read_csv(PROCESSED_DIR / "sip_continuity.csv")
    hhi = pd.read_csv(PROCESSED_DIR / "sector_hhi.csv").sort_values("sector_hhi", ascending=False)
    mc = pd.read_csv(PROCESSED_DIR / "monte_carlo_5yr.csv")
    mk = pd.read_csv(PROCESSED_DIR / "markowitz_weights.csv")

    db_counts = {}
    if DB_PATH.exists():
        conn = sqlite3.connect(DB_PATH)
        tables = [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name").fetchall()]
        for t in tables:
            db_counts[t] = conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
        conn.close()

    return {
        "scorecard": sc,
        "aum": aum,
        "sip": sip,
        "folios": folios,
        "txns": txns,
        "holdings": holdings,
        "cat_inflows": cat_inflows,
        "var_df": var_df,
        "cohorts": cohorts,
        "cont": cont,
        "hhi": hhi,
        "mc": mc,
        "mk": mk,
        "db_counts": db_counts,
    }


def _rl_image(path: Path, max_w: float = 6.7 * inch, max_h: float = 3.45 * inch) -> RLImage:
    img = RLImage(str(path))
    iw, ih = img.imageWidth, img.imageHeight
    scale = min(max_w / iw, max_h / ih)
    img.drawWidth = iw * scale
    img.drawHeight = ih * scale
    img.hAlign = "CENTER"
    return img


def _styled_table(rows: list[list[str]], col_widths: list[float] | None = None) -> Table:
    cell_style = ParagraphStyle(
        "TblCell",
        parent=getSampleStyleSheet()["Normal"],
        fontSize=7.9,
        leading=10.2,
        textColor=colors.HexColor("#1E293B"),
    )
    wrapped = [rows[0]] + [
        [Paragraph(str(val), cell_style) if isinstance(val, str) and len(val) > 16 else str(val) for val in row]
        for row in rows[1:]
    ]
    tbl = Table(wrapped, colWidths=col_widths, repeatRows=1)
    tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor(NAVY_HEX)),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8.0),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor(LIGHT_BG_HEX)]),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (-1, -1), 5),
                ("RIGHTPADDING", (0, 0), (-1, -1), 5),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    return tbl


def _draw_pdf_chrome(canvas_obj, doc) -> None:
    canvas_obj.saveState()
    w, h = A4
    canvas_obj.setStrokeColor(colors.HexColor("#CBD5E1"))
    canvas_obj.setLineWidth(0.6)
    canvas_obj.line(doc.leftMargin, h - 34, w - doc.rightMargin, h - 34)
    canvas_obj.setFont("Helvetica-Bold", 8)
    canvas_obj.setFillColor(colors.HexColor(BLUE_HEX))
    canvas_obj.drawString(doc.leftMargin, h - 26, "BLUESTOCK FINTECH | MUTUAL FUND ANALYTICS CAPSTONE")
    canvas_obj.setFont("Helvetica", 8)
    canvas_obj.setFillColor(colors.HexColor(SLATE_HEX))
    canvas_obj.drawRightString(w - doc.rightMargin, h - 26, "2022–2026 Industry & Quantitative Study")
    canvas_obj.line(doc.leftMargin, 34, w - doc.rightMargin, 34)
    canvas_obj.drawString(doc.leftMargin, 22, "Generated cleanly via scripts/generate_reports.py")
    canvas_obj.drawRightString(w - doc.rightMargin, 22, f"Page {doc.page}")
    canvas_obj.restoreState()


def build_final_report(data: dict, out_pdf: Path) -> Path:
    """Build the 15-20 page ReportLab Final_Report.pdf with complete sections, tables, and charts."""
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    doc = SimpleDocTemplate(
        str(out_pdf),
        pagesize=A4,
        leftMargin=0.6 * inch,
        rightMargin=0.6 * inch,
        topMargin=0.7 * inch,
        bottomMargin=0.65 * inch,
    )
    styles = getSampleStyleSheet()
    title_s = ParagraphStyle("TitleS", parent=styles["Title"], fontSize=22, leading=26, textColor=colors.HexColor(NAVY_HEX), spaceAfter=8)
    sub_s = ParagraphStyle("SubS", parent=styles["Normal"], fontSize=11, leading=15, textColor=colors.HexColor(SLATE_HEX), spaceAfter=14)
    h1_s = ParagraphStyle("H1S", parent=styles["Heading1"], fontSize=14.5, leading=18, textColor=colors.HexColor(BLUE_HEX), spaceBefore=10, spaceAfter=6)
    h2_s = ParagraphStyle("H2S", parent=styles["Heading2"], fontSize=11.5, leading=14, textColor=colors.HexColor(NAVY_HEX), spaceBefore=8, spaceAfter=4)
    body_s = ParagraphStyle("BodyS", parent=styles["Normal"], fontSize=9.5, leading=13.5, textColor=colors.HexColor("#1E293B"), spaceAfter=6)
    cap_s = ParagraphStyle("CapS", parent=styles["Italic"], fontSize=8.3, leading=11, textColor=colors.HexColor(SLATE_HEX), alignment=1, spaceAfter=8)

    sc = data["scorecard"]
    aum = data["aum"]
    sip = data["sip"]
    folios = data["folios"]
    txns = data["txns"]
    holdings = data["holdings"]
    cat_inflows = data["cat_inflows"]
    var_df = data["var_df"]
    cohorts = data["cohorts"]
    cont = data["cont"]
    hhi = data["hhi"]
    mc = data["mc"]
    mk = data["mk"]
    db_counts = data["db_counts"]

    latest_aum_df = aum[aum["date"] == aum["date"].max()]
    sbi_peak = latest_aum_df.loc[latest_aum_df["fund_house"].str.contains("SBI"), "aum_lakh_crore"].max()
    top10_aum_sum = latest_aum_df["aum_lakh_crore"].sum()
    sip_peak = sip["sip_inflow_crore"].max()
    sip_start = sip["sip_inflow_crore"].iloc[0]
    folio_end = folios["total_folios_crore"].iloc[-1]
    folio_start = folios["total_folios_crore"].iloc[0]
    b30_pct = txns.loc[txns["city_tier"] == "B30", "amount_inr"].sum() / txns["amount_inr"].sum() * 100
    kyc_pct = (txns["kyc_status"] == "Verified").mean() * 100
    at_risk_n = int((cont["continuity_status"] == "at-risk").sum())
    total_cont_n = len(cont)
    top_fund = sc.iloc[0]
    sec_order = holdings.groupby("sector")["weight_pct"].sum().sort_values(ascending=False)
    top_sector = str(sec_order.index[0])
    second_sector = str(sec_order.index[1])

    story = []

    # Page 1: Executive Title & Summary KPIs
    story.append(Spacer(1, 0.2 * inch))
    story.append(Paragraph("Indian Mutual Fund Analytics & Quantitative Portfolio Strategy", title_s))
    story.append(Paragraph("Bluestock Fintech Capstone Project — Data Engineering, EDA, Risk Modeling, Interactive Dashboards & Portfolio Optimization (2022–2026)", sub_s))

    kpi_rows = [
        ["Key Performance Indicator", "Verified Value", "Analytical Context"],
        ["SBI MF / Top-10 AMC AUM (Dec 2025)", f"INR {sbi_peak:.2f}L Cr / {top10_aum_sum:.2f}L Cr", "SBI MF expanded +106.61% from Mar 2022 (INR 6.05L Cr)"],
        ["Monthly SIP Inflow Peak (Dec 2025)", f"INR {sip_peak:,.0f} Cr", f"+{(sip_peak/sip_start - 1)*100:.1f}% vs Jan 2022 (INR {sip_start:,.0f} Cr)"],
        ["Industry Folios (Dec 2025)", f"{folio_end:.2f} Cr", f"Doubled from {folio_start:.2f} Cr Jan 2022 (Equity 18.28 Cr)"],
        ["#1 Composite Scorecard Fund", f"{top_fund['scheme_name']}", f"Score {top_fund['composite_score']:.2f}/100 | 3Y CAGR {top_fund['cagr_3yr_pct']:.2f}% | Sharpe {top_fund['sharpe_ratio']:.2f}"],
        ["Investor Sample & KYC Quality", f"{len(txns):,} Txns / {txns['investor_id'].nunique():,} Investors", f"B30 Share {b30_pct:.1f}% | KYC Verified {kyc_pct:.2f}%"],
        ["SIP Continuity Risk (6+ SIPs)", f"{at_risk_n:,} / {total_cont_n:,} At-Risk ({at_risk_n/total_cont_n*100:.2f}%)", "Average SIP gap > 35 days; high mandate retention opportunity"],
        ["Equity Sector Concentration (HHI)", f"Mean HHI {hhi['sector_hhi'].mean():,.2f}", f"Peak: {hhi.iloc[0]['scheme_name']} ({hhi.iloc[0]['sector_hhi']:,.2f})"],
    ]
    story.append(_styled_table(kpi_rows, [2.1 * inch, 2.2 * inch, 2.6 * inch]))
    story.append(Spacer(1, 0.16 * inch))
    story.append(Paragraph("1. Executive Summary & Problem Statement", h1_s))
    story.append(Paragraph(
        "India's mutual fund industry witnessed historic structural expansion between January 2022 and May 2026, driven by retail systematic investment plans (SIPs), digital KYC onboarding in Tier-2/B30 cities, and sustained domestic equity inflows. Yet raw trailing return rankings alone obscure volatility, downside tail risk (VaR/CVaR), expense drag, and hidden sector concentration.",
        body_s,
    ))
    story.append(Paragraph(
        "This capstone constructs an automated, institutional-grade mutual fund intelligence pipeline evaluating 40 AMFI schemes (34 Equity, 6 Debt) across 10 leading asset management companies (AMCs) using 46,000 daily NAV observations, 32,778 investor-level transactions across 12 Indian states, 8,050 NSE/BSE/CRISIL benchmark index points, 322 equity portfolio holdings, and live daily NAV JSON verification from api.mfapi.in.",
        body_s,
    ))
    story.append(Paragraph("1.1 Core Analytical Objectives", h2_s))
    for obj in [
        "1. Automated Data Engineering & Governance: Reconcile 10 heterogeneous CSV sources and live mfapi.in endpoints with 100% AMFI code referential integrity.",
        "2. Relational Star Schema & SQL Analytics: Materialize an 11-table SQLite warehouse (`bluestock_mf.db`) with verified row-count parity and 10 analytical queries.",
        "3. Quantitative Risk-Adjusted Evaluation: Benchmark all 40 schemes via 252 trading-day CAGR, Sharpe (Rf=6.5%), Sortino, Jensen Alpha/Beta vs NIFTY100, Max Drawdown, 95% Historical VaR/CVaR, Rolling Sharpe, and Sector HHI.",
        "4. Investor Retention & Quant Tooling: Identify at-risk SIP cohorts, build a risk-profile fund recommender, simulate 5-year Monte Carlo NAV bands, optimize a 5-fund Markowitz Efficient Frontier, and surface findings via interactive Streamlit and Power BI dashboards.",
    ]:
        story.append(Paragraph(obj, body_s))
    story.append(PageBreak())

    # Page 2: Data Sources Inventory & Star Schema
    story.append(Paragraph("2. Data Sources & Star Schema Architecture (D1 & D2)", h1_s))
    story.append(Paragraph(
        "Ten structured datasets in data/raw/ plus six live mfapi.in scheme extracts form the ingestion layer. Every scheme code across Fund Master (40), NAV History (40), Scheme Performance (40), Investor Transactions (40), and Equity Holdings (34/34 equity schemes) passed automated AMFI parity checks.",
        body_s,
    ))
    src_rows = [
        ["Source Dataset", "SQLite Table", "Rows", "Primary Grain & Key Columns"],
        ["01_fund_master.csv", "dim_fund", f"{db_counts.get('dim_fund', 40):,}", "AMFI code, fund house, SEBI category, plan, risk grade"],
        ["Derived Calendar", "dim_date", f"{db_counts.get('dim_date', 1612):,}", "Daily calendar & fiscal year/quarter metadata"],
        ["02_nav_history.csv", "fact_nav", f"{db_counts.get('fact_nav', 46000):,}", "amfi_code + nav_date + ffill NAV + daily return"],
        ["08_investor_transactions.csv", "fact_transactions", f"{db_counts.get('fact_transactions', 32778):,}", "tx_id, investor_id, type (SIP/Lumpsum/Redemption), state, T30/B30"],
        ["07_scheme_performance.csv", "fact_performance", f"{db_counts.get('fact_performance', 40):,}", "Reported 1Y/3Y/5Y CAGR, expense ratio, AUM, quality flags"],
        ["03_aum_by_fund_house.csv", "fact_aum", f"{db_counts.get('fact_aum', 90):,}", "date + fund_house + aum_lakh_crore + num_schemes"],
        ["04_monthly_sip_inflows.csv", "fact_sip_industry", f"{db_counts.get('fact_sip_industry', 48):,}", "Monthly SIP inflow (Cr), active accounts (Cr), SIP AUM"],
        ["05_category_inflows.csv", "fact_category_inflows", f"{db_counts.get('fact_category_inflows', 144):,}", "FY25 monthly net inflows across 12 SEBI categories"],
        ["06_industry_folio_count.csv", "fact_folio_count", f"{db_counts.get('fact_folio_count', 21):,}", "Total, Equity, Debt, Hybrid & Other folio counts (Cr)"],
        ["09_portfolio_holdings.csv", "fact_portfolio", f"{db_counts.get('fact_portfolio', 322):,}", "Top equity stock holdings & sector weight_pct"],
        ["10_benchmark_indices.csv", "fact_benchmark_indices", f"{db_counts.get('fact_benchmark_indices', 8050):,}", "Daily closes for NIFTY50, NIFTY100, MIDCAP150, LIQUID, GILT"],
    ]
    story.append(_styled_table(src_rows, [1.65*inch, 1.45*inch, 0.75*inch, 3.05*inch]))
    story.append(Spacer(1, 0.14 * inch))

    story.append(Paragraph("3. ETL Pipeline Design & SQL Analytics Governance", h1_s))
    story.append(Paragraph(
        "The ETL pipeline (scripts/etl_pipeline.py) enforces idempotent, exception-safe transformations using relative pathlib.Path resolution:",
        body_s,
    ))
    etl_bullets = [
        "• Business-Day NAV Forward-Fill: Reindexes each scheme onto pd.bdate_range(2022-01-03, 2026-05-29), forward-filling weekend/holiday gaps via .ffill() and validating nav > 0 prior to daily pct_change().",
        "• Transaction & KYC Standardization: Normalizes transaction enums (SIP, Lumpsum, Redemption), validates amount_inr > 0, parses ISO transaction_date values, and preserves KYC status ('Verified' vs 'Pending').",
        "• Anomaly & Expense Flagging: Flags schemes outside the 0.1%–2.5% expense ratio window or exhibiting negative/outlier Sharpe ratios without dropping audit visibility.",
        "• SQLite Star Schema + 10 Queries: Loads all 11 tables via SQLAlchemy with foreign-key schema DDL (sql/schema.sql) and runs 10 analytical queries (sql/queries.sql) covering top AUM funds, monthly avg NAV, SIP YoY growth, state flows, low-expense schemes, T30/B30 split, top benchmark alpha, equity HHI, KYC compliance, and category net flows.",
    ]
    for b in etl_bullets:
        story.append(Paragraph(b, body_s))
    story.append(PageBreak())

    # Pages 3-7: Exploratory Data Analysis (5 clean 2-chart pages = 10 key charts)
    eda_pages = [
        ("4. Exploratory Data Analysis — Industry Scale & AMC Dominance",
         "AMC AUM concentrated steadily among the top three houses: SBI MF (+106.6% to INR 12.50L Cr), ICICI Prudential (INR 10.74L Cr), and HDFC MF (INR 9.30L Cr), while total industry folios doubled from 13.26 Cr to 26.12 Cr.",
         CHARTS_DIR / "03_aum_growth_by_amc.png", CHARTS_DIR / "04_aum_market_share_2025.png"),
        ("4.2 Retail Systematic Investing & Account Growth",
         "Monthly SIP contributions expanded +169% from INR 11,517 Cr (Jan 2022) to an all-time high of INR 31,002 Cr (Dec 2025), backed by active SIP accounts climbing from 4.91 Cr to 9.35 Cr.",
         CHARTS_DIR / "05_monthly_sip_inflows.png", CHARTS_DIR / "06_sip_accounts_and_aum.png"),
        ("4.3 Category Net Flow Rotation & FY25 Leaders",
         "FY25 monthly category net inflows highlight sustained liquidity parking in Liquid funds alongside resilient Equity net additions in Sectoral/Thematic (INR 103,829 Cr), Flexi Cap (INR 63,989 Cr), and Large & Mid Cap (INR 57,752 Cr).",
         CHARTS_DIR / "07_category_inflow_heatmap.png", CHARTS_DIR / "08_category_net_inflows_total.png"),
        ("4.4 NAV Market Regimes, Folio Expansion & Correlation Structure",
         "Daily NAV series trace the 2023 broad rally and 2024 consolidations. Cross-fund correlation matrices confirm high intra-equity co-movement (>0.85) contrasted with near-zero correlation against CRISIL Liquid/Gilt mandates.",
         CHARTS_DIR / "01_nav_trends_all_40.png", CHARTS_DIR / "15_nav_correlation_matrix.png"),
        ("4.5 Investor Demographics: State Flows, T30 vs B30 & Age Distribution",
         "Sampled transactions span 12 states fairly evenly, with B30 cities contributing 34.1% (INR 120.23 Cr) and young investors aged 26–35 representing the largest demographic cohort (40.7%).",
         CHARTS_DIR / "12_sip_amount_by_state.png", CHARTS_DIR / "13_city_tier_t30_vs_b30.png"),
        ("4.6 Investor Ticket Patterns & Aggregate Equity Sector Exposure",
         "Average SIP installment sizes remain consistent (~INR 11,000) across working age brackets, while aggregate equity fund holdings tilt heavily toward " + top_sector + " and " + second_sector + ".",
         CHARTS_DIR / "10_sip_amount_by_age_group.png", CHARTS_DIR / "16_sector_allocation_donut.png"),
    ]
    for title_txt, desc_txt, img_a, img_b in eda_pages:
        story.append(Paragraph(title_txt, h1_s))
        story.append(Paragraph(desc_txt, body_s))
        if img_a.exists():
            story.append(_rl_image(img_a, max_w=6.7 * inch, max_h=3.25 * inch))
        story.append(Spacer(1, 0.1 * inch))
        if img_b.exists():
            story.append(_rl_image(img_b, max_w=6.7 * inch, max_h=3.25 * inch))
        story.append(PageBreak())

    # Page 9-10: Performance Metrics & Composite Scorecard
    story.append(Paragraph("5. Quantitative Performance & Composite Scorecard (D4)", h1_s))
    story.append(Paragraph(
        "All 40 schemes were annualized on a strict 252 trading-day basis with Risk-Free Rate Rf = 6.5% (RBI repo proxy). Composite scores weight 30% 3Y CAGR rank + 25% Sharpe rank + 20% Jensen Alpha rank + 15% inverse expense ratio rank + 10% inverse max drawdown rank.",
        body_s,
    ))
    top12_rows = [["Rank", "AMFI", "Scheme Name", "Sub-Cat", "3Y CAGR", "Sharpe", "Alpha", "Beta", "Max DD", "Score"]]
    for _, r in sc.head(12).iterrows():
        top12_rows.append([
            str(int(r["overall_rank"])),
            str(r["amfi_code"]),
            str(r["scheme_name"])[:26],
            str(r["sub_category"])[:11],
            f"{r['cagr_3yr_pct']:.2f}%",
            f"{r['sharpe_ratio']:.2f}",
            f"{r['alpha_pct']:.2f}%",
            f"{r['beta']:.2f}",
            f"{r['max_drawdown_pct']:.2f}%",
            f"{r['composite_score']:.2f}",
        ])
    story.append(_styled_table(top12_rows, [0.38*inch, 0.52*inch, 1.8*inch, 0.72*inch, 0.62*inch, 0.50*inch, 0.60*inch, 0.45*inch, 0.62*inch, 0.52*inch]))
    story.append(Spacer(1, 0.14 * inch))
    if (REPORTS_DIR / "benchmark_chart.png").exists():
        story.append(KeepTogether([
            Paragraph("5.1 Top 5 Scorecard Leaders vs NIFTY 50 & NIFTY 100 (3-Year Normalized Growth)", h2_s),
            _rl_image(REPORTS_DIR / "benchmark_chart.png", max_w=6.7 * inch, max_h=3.1 * inch),
        ]))
    story.append(PageBreak())

    # Page 11-12: Advanced Analytics (VaR/CVaR, Rolling Sharpe, Cohorts, Continuity, HHI)
    story.append(Paragraph("6. Advanced Risk, Investor Cohorts & Portfolio Concentration (D6)", h1_s))
    story.append(Paragraph(
        "Empirical 95% daily Historical VaR and Expected Shortfall (CVaR) separate aggressive Small Cap beta exposure from defensive Liquid stability. Table 6.1 contrasts the 6 highest tail-risk funds against the 4 lowest-VaR funds.",
        body_s,
    ))
    var_show = pd.concat([var_df.head(6), var_df.tail(4)])
    var_rows = [["AMFI", "Scheme Name", "Sub-Category", "95% Daily VaR", "95% Daily CVaR", "Worst Day"]]
    for _, r in var_show.iterrows():
        var_rows.append([
            str(r["amfi_code"]),
            str(r["scheme_name"])[:30],
            str(r["sub_category"]),
            f"{r['var_95_daily_pct']:.3f}%",
            f"{r['cvar_95_daily_pct']:.3f}%",
            f"{r['worst_day_pct']:.2f}%",
        ])
    story.append(_styled_table(var_rows, [0.6*inch, 2.25*inch, 1.05*inch, 1.0*inch, 1.05*inch, 0.95*inch]))
    story.append(Spacer(1, 0.12 * inch))
    if (REPORTS_DIR / "rolling_sharpe_chart.png").exists():
        story.append(_rl_image(REPORTS_DIR / "rolling_sharpe_chart.png", max_w=6.7 * inch, max_h=2.95 * inch))
    story.append(PageBreak())

    story.append(Paragraph("6.2 Investor Cohorts, SIP Continuity & Equity Sector HHI", h1_s))
    coh_rows = [["Cohort Yr", "Investors", "Total Txns", "SIP Txns", "Avg SIP (INR)", "Net Invested (Cr)", "Top Preferred Fund"]]
    for _, r in cohorts.iterrows():
        coh_rows.append([
            str(int(r["cohort_year"])),
            f"{int(r['unique_investors']):,}",
            f"{int(r['total_transactions']):,}",
            f"{int(r['sip_transactions']):,}",
            f"{r['avg_sip_amount_inr']:,.0f}",
            f"{r['net_invested_cr']:.2f}",
            str(r["top_fund_name"])[:26],
        ])
    story.append(_styled_table(coh_rows, [0.7*inch, 0.72*inch, 0.78*inch, 0.72*inch, 0.95*inch, 1.05*inch, 1.98*inch]))
    story.append(Spacer(1, 0.1 * inch))
    story.append(Paragraph(
        f"SIP Continuity Audit: Out of {total_cont_n:,} investors executing 6+ SIP installments, {at_risk_n:,} ({at_risk_n/total_cont_n*100:.2f}%) show an average inter-SIP gap > 35 days (mean {cont['avg_gap_days'].mean():.1f} days). Meanwhile, Portfolio Sector HHI reveals 4 schemes above the 2,500 high-concentration threshold led by {hhi.iloc[0]['scheme_name']} ({hhi.iloc[0]['sector_hhi']:,.2f}).",
        body_s,
    ))
    if (CHARTS_DIR / "17_sector_hhi_concentration.png").exists():
        story.append(_rl_image(CHARTS_DIR / "17_sector_hhi_concentration.png", max_w=6.7 * inch, max_h=3.2 * inch))
    story.append(PageBreak())

    # Page 13: Bonus Quant Modeling
    story.append(Paragraph("7. Bonus Quant Lab: Monte Carlo 5Y & Markowitz Frontier (B3 & B4)", h1_s))
    story.append(Paragraph(
        f"Using 1,000 Geometric Brownian Motion trajectories on #1 scheme {top_fund['scheme_name']} (start NAV INR {mc['p50_median'].iloc[0]:.2f}), projected Year-5 outcomes span INR {mc['p05'].iloc[-1]:.2f} (P05) to INR {mc['p95'].iloc[-1]:.2f} (P95), with median INR {mc['p50_median'].iloc[-1]:.2f}. Markowitz Efficient Frontier optimization balances equity growth against ICICI Pru Liquid downside cushioning:",
        body_s,
    ))
    mk_rows = [["AMFI", "Scheme Name", "Ann Return", "Ann Vol", "Max-Sharpe Wt", "Min-Var Wt"]]
    for _, r in mk.iterrows():
        mk_rows.append([str(r["amfi_code"]), str(r["scheme_name"])[:30], f"{r['ann_return_pct']:.2f}%", f"{r['ann_vol_pct']:.2f}%", f"{r['max_sharpe_weight_pct']:.2f}%", f"{r['min_var_weight_pct']:.2f}%"])
    story.append(_styled_table(mk_rows, [0.65*inch, 2.35*inch, 0.9*inch, 0.85*inch, 1.05*inch, 1.0*inch]))
    story.append(Spacer(1, 0.1 * inch))
    if (CHARTS_DIR / "18_monte_carlo_5yr.png").exists():
        story.append(_rl_image(CHARTS_DIR / "18_monte_carlo_5yr.png", max_w=6.5 * inch, max_h=2.35 * inch))
    if (CHARTS_DIR / "19_markowitz_frontier.png").exists():
        story.append(_rl_image(CHARTS_DIR / "19_markowitz_frontier.png", max_w=6.5 * inch, max_h=2.35 * inch))
    story.append(PageBreak())

    # Pages 14-15: Dashboard Gallery (2 pages, 2 views per page)
    story.append(Paragraph("8. Interactive Dashboard Showcase (D5 & B2)", h1_s))
    story.append(Paragraph(
        "The 5-page interactive Streamlit application (dashboard/app.py) and Power BI Project (dashboard/bluestock_mf_dashboard.pbip) deliver dynamic slicing across every analytical dimension. Figures 8.1–8.4 present the exported 4-page executive gallery:",
        body_s,
    ))
    for i, (fname, title_txt) in enumerate([
        ("page1_industry_overview.png", "Page 1 — Industry Overview (KPIs, AUM Trend 2022–2025, AMC Bar)"),
        ("page2_fund_performance.png", "Page 2 — Fund Performance (Return vs StdDev Scatter, Scorecard, NIFTY Benchmark)"),
    ]):
        p = DASHBOARD_DIR / fname
        if p.exists():
            story.append(Paragraph(title_txt, h2_s))
            story.append(_rl_image(p, max_w=6.7 * inch, max_h=3.35 * inch))
            story.append(Spacer(1, 0.08 * inch))
    story.append(PageBreak())

    story.append(Paragraph("8.2 Investor Analytics & Market Trend Dashboard Pages", h1_s))
    for fname, title_txt in [
        ("page3_investor_analytics.png", "Page 3 — Investor Analytics (State Bar, Txn Donut, Age Avg SIP, Monthly Trend)"),
        ("page4_sip_market_trends.png", "Page 4 — SIP & Market Trends (Dual-Axis SIP + NIFTY50, Heatmap, FY25 Top 5)"),
    ]:
        p = DASHBOARD_DIR / fname
        if p.exists():
            story.append(Paragraph(title_txt, h2_s))
            story.append(_rl_image(p, max_w=6.7 * inch, max_h=3.35 * inch))
            story.append(Spacer(1, 0.08 * inch))
    story.append(PageBreak())

    # Final Page: Strategic Recommendations & Limitations
    story.append(Paragraph("9. Strategic Recommendations & Methodological Limitations", h1_s))
    story.append(Paragraph("9.1 Actionable Recommendations for Wealth Platforms & AMCs", h2_s))
    recs = [
        "1. Launch Automated SIP Continuity Interventions: With 97.80% of 6+ SIP investors averaging >35-day payment gaps, automated UPI AutoPay retry triggers and T+3 reminder nudges can immediately safeguard recurring inflows.",
        "2. Deepen B30 Beyond-30 Penetration: B30 regions contribute 34.1% of gross transaction volume (INR 120.23 Cr); localized onboarding and INR 500 micro-SIP campaigns can close the T30/B30 ticket gap.",
        "3. Institutionalize Risk-Adjusted Suitability: Route investor onboarding through Sharpe-aware recommenders (scripts/recommender.py) and Markowitz allocations rather than headline small-cap 3Y CAGR.",
        "4. Disclose Single-Sector HHI Risk: Flag funds exceeding HHI 2,500 (such as Axis Bluechip Regular at 2,967.69) during portfolio suitability reviews.",
    ]
    for txt in recs:
        story.append(Paragraph(txt, body_s))

    story.append(Spacer(1, 0.12 * inch))
    story.append(Paragraph("9.2 Methodological & Data Limitations", h2_s))
    lims = [
        "• NAV Sample Duration (4.56 Years): Daily NAV data spans 1,150 business days (2022-01-03 to 2026-05-29), 110 days shy of a full 5-year (1,260-day) window; hence 4.56Y full-period CAGR supplements scheme-reported 5Y benchmarks.",
        "• Top-10 AMC Dataset Totals vs Industry Headline: Aggregate AUM across the 10 tracked fund houses reaches INR 62.74L Cr (1,522 schemes) in Dec 2025, compared to AMFI's full-industry ~INR 81L Cr / ~1,908-scheme universe.",
        "• Investor Ledger Window (2024–2025): Investor-level transaction logs span Jan 2024 – May 2025 (5,000 investors), whereas monthly industry SIP/AUM series cover Jan 2022 – Dec 2025.",
        "• Historical Simulation Assumptions: Monte Carlo GBM and Markowitz weights assume stationary 2022–2026 return moments and omit exit loads, expense ratio changes, and taxation.",
    ]
    for txt in lims:
        story.append(Paragraph(txt, body_s))

    doc.build(story, onFirstPage=_draw_pdf_chrome, onLaterPages=_draw_pdf_chrome)
    print(f"Generated Final Report PDF -> {out_pdf.relative_to(PROJECT_ROOT)}")
    return out_pdf


def _add_slide_header(slide, title: str, subtitle: str) -> None:
    hdr = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0), Inches(0), Inches(13.333), Inches(1.05))
    hdr.fill.solid()
    hdr.fill.fore_color.rgb = RGBColor(15, 23, 42)
    hdr.line.fill.background()

    tb = slide.shapes.add_textbox(Inches(0.55), Inches(0.14), Inches(10.5), Inches(0.8))
    tf = tb.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]
    p.text = title
    p.font.size = Pt(22)
    p.font.bold = True
    p.font.color.rgb = RGBColor(255, 255, 255)
    p2 = tf.add_paragraph()
    p2.text = subtitle
    p2.font.size = Pt(11.5)
    p2.font.color.rgb = RGBColor(148, 163, 184)

    tag = slide.shapes.add_textbox(Inches(11.0), Inches(0.3), Inches(1.85), Inches(0.4))
    tp = tag.text_frame.paragraphs[0]
    tp.text = "BLUESTOCK MF"
    tp.font.size = Pt(11)
    tp.font.bold = True
    tp.font.color.rgb = RGBColor(96, 165, 250)


def _add_bullets(slide, left: float, top: float, width: float, height: float, bullets: list[str], font_size: int = 14) -> None:
    tb = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height))
    tf = tb.text_frame
    tf.word_wrap = True
    for idx, line in enumerate(bullets):
        p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
        p.text = f"• {line}"
        p.font.size = Pt(font_size)
        p.font.color.rgb = RGBColor(30, 41, 59)
        p.space_after = Pt(8)


def build_presentation_pptx(data: dict, out_pptx: Path) -> Path:
    """Build the 12-slide widescreen PowerPoint deck per Day 7 specification."""
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank = prs.slide_layouts[6]

    sc = data["scorecard"]
    sip = data["sip"]
    txns = data["txns"]
    hhi = data["hhi"]
    mc = data["mc"]
    cont = data["cont"]

    # 1. Title
    s1 = prs.slides.add_slide(blank)
    bg = s1.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0), Inches(0), Inches(13.333), Inches(7.5))
    bg.fill.solid()
    bg.fill.fore_color.rgb = RGBColor(15, 23, 42)
    bg.line.fill.background()
    accent = s1.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0.8), Inches(2.0), Inches(0.14), Inches(2.8))
    accent.fill.solid()
    accent.fill.fore_color.rgb = RGBColor(37, 99, 235)
    accent.line.fill.background()
    tb1 = s1.shapes.add_textbox(Inches(1.2), Inches(1.95), Inches(11.0), Inches(3.3))
    tf1 = tb1.text_frame
    tf1.word_wrap = True
    p = tf1.paragraphs[0]
    p.text = "Indian Mutual Fund Analytics Capstone"
    p.font.size = Pt(38)
    p.font.bold = True
    p.font.color.rgb = RGBColor(255, 255, 255)
    p2 = tf1.add_paragraph()
    p2.text = "Bluestock Fintech — Industry Growth, Composite Scorecard, Investor Behaviour & Quant Suite"
    p2.font.size = Pt(18)
    p2.font.color.rgb = RGBColor(147, 197, 253)
    p3 = tf1.add_paragraph()
    p3.text = "\n40 AMFI Schemes | 46,000 NAV Rows | 32,778 Investor Txns | SQLite Star Schema | Streamlit & Power BI"
    p3.font.size = Pt(13)
    p3.font.color.rgb = RGBColor(203, 213, 225)

    # 2. Problem & Objective
    s2 = prs.slides.add_slide(blank)
    _add_slide_header(s2, "Problem Statement & Capstone Objectives", "Solving risk-blind fund selection & retail SIP churn with empirical analytics")
    _add_bullets(s2, 0.7, 1.4, 11.8, 5.4, [
        "Business Challenge: Identify which AMCs capture durable AUM growth and which funds generate superior risk-adjusted alpha rather than raw small-cap volatility.",
        "Data Engineering: Reconcile 10 raw CSVs + live api.mfapi.in feeds across 40 AMFI schemes into an automated, reproducible Python ETL pipeline.",
        "SQL Warehouse: Design an 11-table SQLite star schema with 10 production queries spanning AUM, NAV trends, KYC, T30/B30 penetration, and expense tiers.",
        "Quantitative & Risk Suite: Annualize performance (252d CAGR, Sharpe Rf=6.5%, Sortino, Alpha/Beta, Max DD), 95% VaR/CVaR, Rolling Sharpe, Cohorts, and Sector HHI.",
        "Interactive Delivery + Bonus Quant: Deliver Streamlit & Power BI dashboards, Recommender, 5Y Monte Carlo, Markowitz Frontier, cron ETL & HTML email brief.",
    ], font_size=15)

    # 3. Data Sources
    s3 = prs.slides.add_slide(blank)
    _add_slide_header(s3, "Data Sources & Coverage Inventory", "10 curated CSV datasets + 6 live mfapi.in scheme extracts (2022–2026)")
    _add_bullets(s3, 0.7, 1.4, 11.8, 5.5, [
        "Fund Master & Performance (40 Schemes): 34 Equity & 6 Debt schemes across 10 AMCs, 12 SEBI sub-categories, and 5 risk grades.",
        "Daily NAV & Benchmarks: 46,000 NAV observations (2022-01-03 to 2026-05-29; 1,150 business days) + 8,050 NSE/BSE/CRISIL index rows.",
        f"Investor Ledger ({len(txns):,} Txns): {txns['investor_id'].nunique():,} investors across 12 states (SIP: 19,716 | Lumpsum: 8,095 | Redemption: 4,967; 92.0% KYC Verified).",
        "Macro Industry Datasets: 90 AMC AUM snapshots, 48 monthly SIP inflow rows, 144 FY25 category flows, 21 folio snapshots, 322 portfolio holdings.",
        "100% AMFI Referential Integrity: All 40/40 master codes reconciled cleanly across NAV, performance, and transaction tables.",
    ], font_size=15)

    # 4. Architecture
    s4 = prs.slides.add_slide(blank)
    _add_slide_header(s4, "End-to-End Pipeline & Star Schema Architecture", "Automated Python orchestration from raw ingestion to executive BI & reports")
    _add_bullets(s4, 0.7, 1.4, 11.8, 5.5, [
        "Master Orchestrator (run_pipeline.py): Single-command reproducible pipeline finishing end-to-end in ~30 seconds.",
        "Cleaning & DB Layer (scripts/etl_pipeline.py): Business-day NAV reindexing + ffill(), expense bounds validation, 11 SQLite tables (sql/schema.sql + queries.sql).",
        "Visual & Quant Layer: scripts/eda_charts.py (16+ charts), compute_metrics.py (Scorecard), advanced_analytics.py (VaR, Cohorts, Continuity, HHI).",
        "Bonus Automation & Quant (B1–B5): scheduled_nav_etl.py (weekday 8 PM cron), bonus_quant.py (Monte Carlo & Markowitz), email_report_generator.py.",
        "Presentation Layer: 5-page Streamlit app (dashboard/app.py), Power BI Project (.pbip), 4-page Dashboard.pdf, Final_Report.pdf & 12-slide PPTX.",
    ], font_size=15)

    # 5. EDA Highlights 1
    s5 = prs.slides.add_slide(blank)
    _add_slide_header(s5, "EDA Highlights I: AMC AUM Dominance & SIP Trajectory", f"SBI MF reached ₹12.50L Cr (+106.6%) | Monthly SIP hit ₹{sip['sip_inflow_crore'].max():,.0f} Cr peak")
    s5.shapes.add_picture(str(CHARTS_DIR / "03_aum_growth_by_amc.png"), Inches(0.45), Inches(1.3), width=Inches(6.1))
    s5.shapes.add_picture(str(CHARTS_DIR / "05_monthly_sip_inflows.png"), Inches(6.75), Inches(1.3), width=Inches(6.1))
    _add_bullets(s5, 0.6, 5.7, 12.1, 1.5, [
        "Industry scale consolidated behind SBI (₹12.50L Cr), ICICI Pru (₹10.74L Cr), & HDFC (₹9.30L Cr), while monthly SIP inflows surged +169% (₹11,517 Cr -> ₹31,002 Cr).",
    ], font_size=13)

    # 6. EDA Highlights 2
    s6 = prs.slides.add_slide(blank)
    _add_slide_header(s6, "EDA Highlights II: Category Net Flows & Investor Geography", "Liquid & Sectoral/Flexi inflows lead FY25 | B30 cities drive 34.1% of gross volume")
    s6.shapes.add_picture(str(CHARTS_DIR / "07_category_inflow_heatmap.png"), Inches(0.45), Inches(1.3), width=Inches(6.1))
    s6.shapes.add_picture(str(CHARTS_DIR / "13_city_tier_t30_vs_b30.png"), Inches(6.75), Inches(1.3), width=Inches(6.1))
    _add_bullets(s6, 0.6, 5.7, 12.1, 1.5, [
        "Top FY25 categories by net inflow: Liquid (₹4.51L Cr), Sectoral/Thematic (₹1.04L Cr), Flexi Cap (₹63,989 Cr); B30 contributes ₹120.23 Cr across 12 states.",
    ], font_size=13)

    # 7. Performance Metrics 1
    s7 = prs.slides.add_slide(blank)
    _add_slide_header(s7, "Performance Metrics I: Composite Scorecard Leaderboard", "30% 3Y CAGR + 25% Sharpe + 20% Alpha + 15% Inv Expense + 10% Inv Max DD")
    top8 = sc.head(8)
    tbl_shape = s7.shapes.add_table(len(top8) + 1, 7, Inches(0.55), Inches(1.35), Inches(12.2), Inches(5.3))
    table = tbl_shape.table
    headers = ["Rank", "Scheme Name", "Sub-Category", "3Y CAGR", "Sharpe", "Alpha", "Composite"]
    for c_i, h in enumerate(headers):
        cell = table.cell(0, c_i)
        cell.text = h
        cell.fill.solid()
        cell.fill.fore_color.rgb = RGBColor(15, 23, 42)
        p = cell.text_frame.paragraphs[0]
        p.font.size = Pt(12)
        p.font.bold = True
        p.font.color.rgb = RGBColor(255, 255, 255)
    for r_i, (_, row) in enumerate(top8.iterrows(), start=1):
        vals = [
            f"#{int(row['overall_rank'])}",
            str(row["scheme_name"])[:34],
            str(row["sub_category"]),
            f"{row['cagr_3yr_pct']:.2f}%",
            f"{row['sharpe_ratio']:.2f}",
            f"{row['alpha_pct']:.2f}%",
            f"{row['composite_score']:.2f}",
        ]
        for c_i, v in enumerate(vals):
            cell = table.cell(r_i, c_i)
            cell.text = v
            cell.text_frame.paragraphs[0].font.size = Pt(11.5)

    # 8. Performance Metrics 2
    s8 = prs.slides.add_slide(blank)
    _add_slide_header(s8, "Performance Metrics II: Benchmarks, Risk & Quant Lab", "Top 5 scorecard funds outperform NIFTY 50 & NIFTY 100 | 5Y Monte Carlo & Markowitz")
    s8.shapes.add_picture(str(REPORTS_DIR / "benchmark_chart.png"), Inches(0.45), Inches(1.3), width=Inches(6.1))
    s8.shapes.add_picture(str(CHARTS_DIR / "19_markowitz_frontier.png"), Inches(6.75), Inches(1.3), width=Inches(6.1))
    _add_bullets(s8, 0.6, 5.7, 12.1, 1.5, [
        f"SBI Small Cap Direct has steepest 95% daily VaR (-2.69%) vs ICICI Liquid (-0.022%); Markowitz achieves 2.50 Sharpe; Monte Carlo median Year-5 NAV ₹{mc['p50_median'].iloc[-1]:.2f}.",
    ], font_size=13)

    # 9. Dashboard Screenshots 1
    s9 = prs.slides.add_slide(blank)
    _add_slide_header(s9, "Dashboard Screenshots I: Industry & Fund Performance", "Interactive slicers + Fund Scorecard -> NAV Drill-Through across Streamlit & Power BI")
    s9.shapes.add_picture(str(DASHBOARD_DIR / "page1_industry_overview.png"), Inches(0.45), Inches(1.35), width=Inches(6.1))
    s9.shapes.add_picture(str(DASHBOARD_DIR / "page2_fund_performance.png"), Inches(6.75), Inches(1.35), width=Inches(6.1))
    _add_bullets(s9, 0.6, 5.85, 12.1, 1.2, [
        "Left: Page 1 Industry Overview (AUM Trend & AMC Leader) | Right: Page 2 Return vs StdDev Scatter, Scorecard & NIFTY Benchmark curves.",
    ], font_size=13)

    # 10. Dashboard Screenshots 2
    s10 = prs.slides.add_slide(blank)
    _add_slide_header(s10, "Dashboard Screenshots II: Investor Analytics & SIP Trends", "Full state/age/tier slicing, dual-axis NIFTY 50 correlation & FY25 category heatmap")
    s10.shapes.add_picture(str(DASHBOARD_DIR / "page3_investor_analytics.png"), Inches(0.45), Inches(1.35), width=Inches(6.1))
    s10.shapes.add_picture(str(DASHBOARD_DIR / "page4_sip_market_trends.png"), Inches(6.75), Inches(1.35), width=Inches(6.1))
    _add_bullets(s10, 0.6, 5.85, 12.1, 1.2, [
        "Left: Page 3 State Volumes, SIP/Lumpsum/Redemption Donut & Monthly Volume | Right: Page 4 Dual-Axis SIP + NIFTY 50 & Category Flow Heatmap.",
    ], font_size=13)

    # 11. Key Findings & Recommendations
    s11 = prs.slides.add_slide(blank)
    _add_slide_header(s11, "Key Findings & Strategic Recommendations", f"{int((cont['continuity_status']=='at-risk').sum()):,} at-risk SIP investors | Mean Equity HHI {hhi['sector_hhi'].mean():,.0f}")
    _add_bullets(s11, 0.7, 1.45, 11.8, 5.4, [
        "1. Retention Priority: 97.8% of 6+ SIP investors average >35-day installment gaps — deploy automated UPI AutoPay retries & T+3 mandate reminders.",
        "2. Expand B30 Tier-2/3 Cities: Leverage 92.0% KYC readiness to scale beyond B30's current 34.1% volume share via localized micro-SIP onboarding.",
        "3. Composite & Sharpe-Aware Suitability: Pair top-scoring Large/Flexi Cap funds (#1 Mirae Asset Large Cap, 84.75) with Liquid ballast for 2.50 portfolio Sharpe.",
        "4. Portfolio Concentration Guardrails: Highlight schemes exceeding Sector HHI > 2,500 (Axis Bluechip Regular: 2,967.7) during advisory checkups.",
    ], font_size=15)

    # 12. Thank You
    s12 = prs.slides.add_slide(blank)
    bg12 = s12.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0), Inches(0), Inches(13.333), Inches(7.5))
    bg12.fill.solid()
    bg12.fill.fore_color.rgb = RGBColor(15, 23, 42)
    bg12.line.fill.background()
    tb12 = s12.shapes.add_textbox(Inches(1.2), Inches(2.1), Inches(11.0), Inches(3.2))
    tf12 = tb12.text_frame
    tf12.word_wrap = True
    tp1 = tf12.paragraphs[0]
    tp1.text = "Thank You — Questions & Live Demo"
    tp1.font.size = Pt(38)
    tp1.font.bold = True
    tp1.font.color.rgb = RGBColor(255, 255, 255)
    tp2 = tf12.add_paragraph()
    tp2.text = "\nRun Pipeline: python run_pipeline.py\nLaunch Interactive App: streamlit run dashboard/app.py\nGitHub: https://github.com/akirankumar5656-ship-it/mutual-fund-analytics (tag v1.0)"
    tp2.font.size = Pt(16)
    tp2.font.color.rgb = RGBColor(147, 197, 253)

    prs.save(str(out_pptx))
    print(f"Generated 12-slide Presentation PPTX -> {out_pptx.relative_to(PROJECT_ROOT)}")
    return out_pptx


def generate_all_reports() -> None:
    """Build Final_Report.pdf and both 12-slide PPTX deliverables."""
    data = _load_metrics()
    build_final_report(data, REPORTS_DIR / "Final_Report.pdf")
    pptx_primary = REPORTS_DIR / "Bluestock_MF_Presentation.pptx"
    pptx_alias = REPORTS_DIR / "Presentation.pptx"
    build_presentation_pptx(data, pptx_primary)
    build_presentation_pptx(data, pptx_alias)


if __name__ == "__main__":
    generate_all_reports()
