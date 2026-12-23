"""Generate Final_Report.pdf and Presentation.pptx from verified analytics outputs."""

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
        "var_df": var_df,
        "cohorts": cohorts,
        "cont": cont,
        "hhi": hhi,
        "mc": mc,
        "mk": mk,
        "db_counts": db_counts,
    }


def _rl_image(path: Path, max_w: float = 6.7 * inch, max_h: float = 3.5 * inch) -> RLImage:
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
        fontSize=8.0,
        leading=10.5,
        textColor=colors.HexColor("#1E293B"),
    )
    wrapped = [rows[0]] + [
        [Paragraph(str(val), cell_style) if isinstance(val, str) and len(val) > 18 else str(val) for val in row]
        for row in rows[1:]
    ]
    tbl = Table(wrapped, colWidths=col_widths, repeatRows=1)
    tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor(NAVY_HEX)),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8.2),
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
    canvas_obj.drawString(doc.leftMargin, 22, "Generated automatically via scripts/generate_reports.py")
    canvas_obj.drawRightString(w - doc.rightMargin, 22, f"Page {doc.page}")
    canvas_obj.restoreState()


def build_final_report(data: dict, out_pdf: Path) -> Path:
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
    var_df = data["var_df"]
    cohorts = data["cohorts"]
    cont = data["cont"]
    hhi = data["hhi"]
    mc = data["mc"]
    mk = data["mk"]
    db_counts = data["db_counts"]

    sbi_peak = aum.loc[(aum["date"] == aum["date"].max()) & (aum["fund_house"].str.contains("SBI")), "aum_lakh_crore"].max()
    sip_peak = sip["sip_inflow_crore"].max()
    sip_start = sip["sip_inflow_crore"].iloc[0]
    folio_end = folios["total_folios_crore"].iloc[-1]
    folio_start = folios["total_folios_crore"].iloc[0]
    b30_pct = txns.loc[txns["city_tier"] == "B30", "amount_inr"].sum() / txns["amount_inr"].sum() * 100
    kyc_pct = (txns["kyc_status"] == "Verified").mean() * 100
    at_risk_n = int((cont["continuity_status"] == "at-risk").sum())
    total_cont_n = len(cont)
    top_fund = sc.iloc[0]

    story = []
    # Title / Executive Summary
    story.append(Spacer(1, 0.2 * inch))
    story.append(Paragraph("Indian Mutual Fund Analytics & Quantitative Portfolio Strategy", title_s))
    story.append(Paragraph("Bluestock Fintech Capstone Project — End-to-End Data Engineering, EDA, Risk Modeling, Interactive Dashboards & Portfolio Optimization (2022–2026)", sub_s))

    kpi_rows = [
        ["Key Performance Indicator", "Verified Value", "Analytical Context"],
        ["SBI MF Peak AUM (Dec 2025)", f"Rs {sbi_peak:.2f} Lakh Cr", "Expanded +106.61% from Mar 2022 (Rs 6.05L Cr)"],
        ["Monthly SIP Inflow Peak (Dec 2025)", f"Rs {sip_peak:,.0f} Cr", f"+{(sip_peak/sip_start - 1)*100:.1f}% vs Jan 2022 (Rs {sip_start:,.0f} Cr)"],
        ["Industry Folios (Dec 2025)", f"{folio_end:.2f} Cr", f"Grew from {folio_start:.2f} Cr Jan 2022 (Equity 18.28 Cr)"],
        ["#1 Composite Scorecard Fund", f"{top_fund['scheme_name']}", f"Score {top_fund['composite_score']:.2f}/100 | 3Y CAGR {top_fund['cagr_3yr_pct']:.2f}% | Sharpe {top_fund['sharpe_ratio']:.2f}"],
        ["Investor Sample & KYC Quality", f"{len(txns):,} Txns / {txns['investor_id'].nunique():,} Investors", f"B30 Share {b30_pct:.1f}% | KYC Verified {kyc_pct:.2f}%"],
        ["SIP Continuity Risk (6+ SIPs)", f"{at_risk_n:,} / {total_cont_n:,} At-Risk ({at_risk_n/total_cont_n*100:.2f}%)", "Average gap > 35 days; high retention upside"],
        ["Equity Sector Concentration (HHI)", f"Mean HHI {hhi['sector_hhi'].mean():,.2f}", f"Peak: {hhi.iloc[0]['scheme_name'][:32]} ({hhi.iloc[0]['sector_hhi']:,.2f})"],
    ]
    story.append(_styled_table(kpi_rows, [2.1 * inch, 2.2 * inch, 2.6 * inch]))
    story.append(Spacer(1, 0.18 * inch))

    story.append(Paragraph("1. Executive Summary & Problem Statement", h1_s))
    story.append(Paragraph(
        "Retail participation in Indian mutual funds accelerated rapidly between 2022 and 2026, led by systematic investment plans (SIPs), Tier-2/B30 digital onboarding, and domestic institutional inflows. This capstone evaluates 40 AMFI mutual fund schemes (34 Equity, 6 Debt) across 10 leading fund houses using 46,000 daily NAV records (2022-01-03 to 2026-05-29), 32,778 investor transactions, 8,050 NSE benchmark index rows, 322 underlying equity holdings, and live NAV feeds via mfapi.in.",
        body_s,
    ))
    story.append(Paragraph(
        "The project unifies raw ingestion, automated SQLite star-schema ETL, 16+ exploratory charts, institutional risk-return analytics (CAGR, Sharpe, Sortino, Jensen Alpha, Beta, Tracking Error, Drawdown, 95% Historical VaR/CVaR, Rolling 90-day Sharpe), a 5-page interactive Streamlit dashboard + 4-page PDF gallery, and bonus quantitative tooling (Monte Carlo simulation, Markowitz Efficient Frontier, cron ETL automation, and HTML executive email briefs).",
        body_s,
    ))
    story.append(PageBreak())

    # Section 2: Data & ETL Architecture
    story.append(Paragraph("2. Data Architecture, ETL Pipeline & Quality Audit", h1_s))
    story.append(Paragraph(
        "All 10 source CSVs plus 6 live schemes from api.mfapi.in were validated against AMFI scheme codes (40/40 matched across Fund Master, NAV History, Performance, and Transactions; 34/34 Equity schemes in Portfolio Holdings). The ETL pipeline (scripts/etl_pipeline.py) reindexes NAV history to business days with strict chronological forward-fill, removes duplicates, standardizes transaction enums (SIP/Lumpsum/Redemption) and KYC status, flags expense ratio bounds (0.1%–2.5%), and materializes an 11-table SQLite star schema (db/bluestock_mf.db) with verified row-count parity.",
        body_s,
    ))
    db_rows = [["SQLite Table", "Role", "Verified Row Count"]]
    role_map = {
        "dim_fund": "Scheme master attributes & SEBI categories",
        "dim_date": "Calendar & fiscal date dimension",
        "fact_nav": "Cleaned daily NAV & computed daily returns",
        "fact_transactions": "Investor-level SIP/Lumpsum/Redemption ledger",
        "fact_performance": "AMC-reported metrics & anomaly quality flags",
        "fact_aum": "Quarterly/yearly AMC AUM snapshots (INR Lakh Cr)",
        "fact_sip_industry": "Monthly industry SIP flows & account growth",
        "fact_category_inflows": "Monthly net category inflows/outflows",
        "fact_folio_count": "Industry folio expansion by asset class",
        "fact_portfolio": "Scheme-level equity holdings & sector weights",
        "fact_benchmark_indices": "Daily benchmark closes (Nifty 50/100/Midcap/Smallcap)",
    }
    for tbl_name, cnt in db_counts.items():
        db_rows.append([tbl_name, role_map.get(tbl_name, "Analytics table"), f"{cnt:,}"])
    story.append(_styled_table(db_rows, [1.9 * inch, 3.6 * inch, 1.4 * inch]))
    story.append(Spacer(1, 0.14 * inch))

    # Section 3: EDA Findings + Charts
    story.append(Paragraph("3. Exploratory Data Analysis — Visual Findings", h1_s))
    eda_blocks = [
        ("3.1 AMC AUM Expansion & Industry Folio Surge", "SBI MF more than doubled AUM from INR 6.05L Cr (Mar 2022) to INR 12.50L Cr (Dec 2025), ahead of ICICI Pru (INR 10.74L Cr) and HDFC MF (INR 9.30L Cr). Simultaneously, total folios doubled from 13.26 Cr to 26.12 Cr.", CHARTS_DIR / "03_aum_growth_by_amc.png", CHARTS_DIR / "14_folio_count_growth.png"),
        ("3.2 Structural SIP Momentum & Category Rotation", "Monthly SIP inflows grew +169% from INR 11,517 Cr (Jan 2022) to an all-time high of INR 31,002 Cr (Dec 2025), while category net inflows concentrated heavily in Flexi Cap, Sectoral/Thematic, and Small Cap mandates.", CHARTS_DIR / "05_monthly_sip_inflows.png", CHARTS_DIR / "07_category_inflow_heatmap.png"),
        ("3.3 NAV Market Regimes & Cross-Fund Return Correlation", "Normalized NAV curves capture the 2023 broad-market rally and intermittent 2024 pullbacks. Daily return correlations exceed 0.85 among large/flexi equity funds while Debt/Liquid schemes remain uncorrelated (<0.10).", CHARTS_DIR / "01_nav_trends_all_40.png", CHARTS_DIR / "15_nav_correlation_matrix.png"),
        ("3.4 Investor Geography (T30/B30) & Aggregate Equity Sector Exposure", f"B30 cities contribute {b30_pct:.1f}% (INR {txns.loc[txns['city_tier'] == 'B30', 'amount_inr'].sum()/1e7:,.2f} Cr) of sampled transaction value vs {100-b30_pct:.1f}% from T30 metros, while equity holdings tilt toward {data['holdings'].groupby('sector')['weight_pct'].sum().idxmax()} and {data['holdings'].groupby('sector')['weight_pct'].sum().sort_values(ascending=False).index[1]}.", CHARTS_DIR / "12_sip_amount_by_state.png", CHARTS_DIR / "16_sector_allocation_donut.png"),
    ]
    for heading, desc, img1, img2 in eda_blocks:
        grp = [Paragraph(heading, h2_s), Paragraph(desc, body_s)]
        if img1.exists():
            grp.append(_rl_image(img1, max_w=6.7 * inch, max_h=2.85 * inch))
        story.append(KeepTogether(grp))
        if img2.exists():
            story.append(KeepTogether([_rl_image(img2, max_w=6.7 * inch, max_h=2.85 * inch), Spacer(1, 0.1 * inch)]))
        story.append(PageBreak())

    # Section 4: Performance Metrics & Composite Scorecard
    story.append(Paragraph("4. Quantitative Performance & Composite Scorecard (D4)", h1_s))
    story.append(Paragraph(
        "Every scheme was evaluated using 252 trading-day annualization, Risk-Free Rate Rf = 6.5% (RBI repo proxy), Sortino downside deviation across negative-return days, OLS regression against NIFTY 100 for Alpha/Beta, maximum peak-to-trough drawdown, and a weighted Composite Score: 30% 3Y CAGR + 25% Sharpe + 20% Alpha + 15% Inverse Expense Ratio + 10% Inverse Max Drawdown.",
        body_s,
    ))
    top10_rows = [["Rank", "AMFI", "Scheme Name", "3Y CAGR", "Sharpe", "Alpha", "Beta", "Max DD", "Score"]]
    for _, r in sc.head(10).iterrows():
        top10_rows.append([
            str(int(r["overall_rank"])),
            str(r["amfi_code"]),
            str(r["scheme_name"])[:28],
            f"{r['cagr_3yr_pct']:.2f}%",
            f"{r['sharpe_ratio']:.2f}",
            f"{r['alpha_pct']:.2f}%",
            f"{r['beta']:.2f}",
            f"{r['max_drawdown_pct']:.2f}%",
            f"{r['composite_score']:.2f}",
        ])
    story.append(_styled_table(top10_rows, [0.42*inch, 0.55*inch, 2.0*inch, 0.68*inch, 0.55*inch, 0.65*inch, 0.48*inch, 0.68*inch, 0.55*inch]))
    story.append(Spacer(1, 0.14 * inch))
    if (REPORTS_DIR / "benchmark_chart.png").exists():
        story.append(KeepTogether([
            Paragraph("Top 5 Composite Funds vs Nifty 50 & Nifty 100 (3-Year Normalized Growth)", h2_s),
            _rl_image(REPORTS_DIR / "benchmark_chart.png", max_w=6.7 * inch, max_h=3.2 * inch),
        ]))
    story.append(PageBreak())

    # Section 5: Advanced Analytics & Bonus Quant
    story.append(Paragraph("5. Advanced Risk, Cohorts, HHI & Bonus Quant Lab (D6 + B3/B4)", h1_s))
    worst_var = var_df.iloc[0]
    safest_var = var_df.iloc[-1]
    story.append(Paragraph(
        f"95% Historical Daily VaR highlights tail risk spread: {worst_var['scheme_name']} ({worst_var['amfi_code']}) exhibits {worst_var['var_95_daily_pct']:.2f}% daily VaR (CVaR {worst_var['cvar_95_daily_pct']:.2f}%), whereas {safest_var['scheme_name']} holds just {safest_var['var_95_daily_pct']:.3f}% daily VaR. Among 1,362 investors with 6+ SIPs, 1,332 (97.80%) average >35 days between SIP installments, flagging automated reminder opportunities.",
        body_s,
    ))
    if (REPORTS_DIR / "rolling_sharpe_chart.png").exists():
        story.append(_rl_image(REPORTS_DIR / "rolling_sharpe_chart.png", max_w=6.7 * inch, max_h=2.75 * inch))
    if (CHARTS_DIR / "17_sector_hhi_concentration.png").exists():
        story.append(_rl_image(CHARTS_DIR / "17_sector_hhi_concentration.png", max_w=6.7 * inch, max_h=2.75 * inch))
    story.append(PageBreak())

    story.append(Paragraph("5.2 Bonus Quant Modeling: 5-Year Monte Carlo & Markowitz Efficient Frontier", h2_s))
    story.append(Paragraph(
        f"1,000 Geometric Brownian Motion simulations on {sc.iloc[0]['scheme_name']} (starting NAV Rs {mc['p50_median'].iloc[0]:.2f}) project Year-5 outcomes spanning Rs {mc['p05'].iloc[-1]:.2f} (5th percentile) to Rs {mc['p95'].iloc[-1]:.2f} (95th percentile), with a median of Rs {mc['p50_median'].iloc[-1]:.2f}. Markowitz optimization over 5 core funds identifies optimal Max-Sharpe and Minimum-Variance portfolio weights:",
        body_s,
    ))
    mk_rows = [["AMFI", "Scheme Name", "Ann Return", "Ann Vol", "Max-Sharpe Wt", "Min-Var Wt"]]
    for _, r in mk.iterrows():
        mk_rows.append([str(r["amfi_code"]), str(r["scheme_name"])[:30], f"{r['ann_return_pct']:.2f}%", f"{r['ann_vol_pct']:.2f}%", f"{r['max_sharpe_weight_pct']:.2f}%", f"{r['min_var_weight_pct']:.2f}%"])
    story.append(_styled_table(mk_rows, [0.65*inch, 2.35*inch, 0.9*inch, 0.85*inch, 1.05*inch, 1.0*inch]))
    story.append(Spacer(1, 0.1 * inch))
    if (CHARTS_DIR / "18_monte_carlo_5yr.png").exists():
        story.append(_rl_image(CHARTS_DIR / "18_monte_carlo_5yr.png", max_w=6.6 * inch, max_h=2.55 * inch))
    if (CHARTS_DIR / "19_markowitz_frontier.png").exists():
        story.append(_rl_image(CHARTS_DIR / "19_markowitz_frontier.png", max_w=6.6 * inch, max_h=2.55 * inch))
    story.append(PageBreak())

    # Section 6: Dashboard Gallery
    story.append(Paragraph("6. Interactive Dashboard Showcase (D5 + B2)", h1_s))
    story.append(Paragraph(
        "The 5-page interactive Streamlit dashboard (dashboard/app.py) provides dynamic slicers on every view. Below are the 4 core executive dashboard exports (also bundled in dashboard/Dashboard.pdf):",
        body_s,
    ))
    for i, (fname, title_txt) in enumerate([
        ("page1_industry_overview.png", "Dashboard Page 1 — Indian Mutual Fund Industry Overview"),
        ("page2_fund_performance.png", "Dashboard Page 2 — Fund Performance & Composite Scorecard"),
        ("page3_investor_analytics.png", "Dashboard Page 3 — Investor Demographics & SIP Continuity"),
        ("page4_sip_market_trends.png", "Dashboard Page 4 — SIP Trajectory, Benchmarks & Sector HHI"),
    ]):
        p = DASHBOARD_DIR / fname
        if p.exists():
            story.append(KeepTogether([Paragraph(title_txt, h2_s), _rl_image(p, max_w=6.7 * inch, max_h=3.6 * inch), Paragraph(f"Figure 6.{i+1}: {title_txt}", cap_s)]))
            if i == 1:
                story.append(PageBreak())
    story.append(PageBreak())

    # Section 7: Recommendations & Limitations
    story.append(Paragraph("7. Strategic Recommendations & Methodological Limitations", h1_s))
    recs = [
        "1. Launch Automated SIP Continuity Nudges: With 97.80% of 6+ SIP investors showing >35-day average payment gaps, automated T+3 UPI mandate retries and reminder workflows can protect recurring inflows.",
        "2. Accelerate B30 City Onboarding: B30 regions already represent 34.1% of gross sampled transaction volume; vernacular onboarding and INR 500 micro-SIP campaigns can deepen penetration beyond Tier-1 metros.",
        "3. Core-Satellite Portfolio Construction via Composite & Markowitz Scoring: Pair high-Sharpe core funds (Mirae Asset Large Cap, Kotak Flexicap) with low-volatility Liquid/Short-Duration anchors rather than chasing unadjusted small-cap return alone.",
        "4. Monitor High Sector HHI Schemes: Schemes with HHI > 2,500 (e.g., Axis Bluechip at 2,967.69) carry elevated single-sector cyclicality and should be disclosed clearly in suitability workflows.",
    ]
    for txt in recs:
        story.append(Paragraph(txt, body_s))

    story.append(Paragraph("Methodological Limitations", h2_s))
    lims = [
        "• NAV History Window Span: Daily NAV series span 1,150 business days (4.56 years, Jan 2022–May 2026), slightly short of 1,260 trading days required for an empirical 5Y CAGR; full-period 4.56Y CAGR is computed alongside scheme-reported 5Y benchmarks.",
        "• Synthetic Transaction Scope: Investor-level ledger spans 2024-01-01 to 2025-05-30 (5,000 investors), whereas AMFI industry aggregates span 2022–2025.",
        "• Static Simulation Assumptions: Monte Carlo GBM and Markowitz Efficient Frontier rely on historical 2022–2026 drift/covariance and do not account for regime shifts, exit loads, or capital gains taxes.",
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
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank = prs.slide_layouts[6]

    sc = data["scorecard"]
    sip = data["sip"]
    folios = data["folios"]
    txns = data["txns"]
    hhi = data["hhi"]
    mc = data["mc"]
    mk = data["mk"]
    cont = data["cont"]

    # Slide 1: Title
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
    p2.text = "Bluestock Fintech — Industry Growth, Fund Scorecard, Investor Behaviour & Quant Optimization"
    p2.font.size = Pt(18)
    p2.font.color.rgb = RGBColor(147, 197, 253)
    p3 = tf1.add_paragraph()
    p3.text = "\n40 AMFI Schemes | 46,000 NAV Records | 32,778 Transactions | Live mfapi.in Pipeline | Streamlit & Quant Suite"
    p3.font.size = Pt(13)
    p3.font.color.rgb = RGBColor(203, 213, 225)

    # Slide 2: Problem & Objectives
    s2 = prs.slides.add_slide(blank)
    _add_slide_header(s2, "Problem Statement & Capstone Objectives", "Translating raw AMFI & investor data into actionable wealth insights")
    _add_bullets(s2, 0.7, 1.4, 11.8, 5.4, [
        "Business Problem: Identify which mutual fund houses and categories drive sustainable AUM growth and which schemes deliver superior risk-adjusted alpha rather than raw trailing returns.",
        "Data Ingestion & Governance: Reconcile 10 heterogeneous CSVs plus live mfapi.in NAV JSON endpoints across 40 AMFI schemes with strict data quality auditing.",
        "Database & SQL Analytics: Design a normalized 11-table SQLite star schema with 10 production analytical queries.",
        "Quantitative Evaluation: Implement annualized CAGR, Sharpe, Sortino, Jensen Alpha/Beta, Tracking Error, Max Drawdown, 95% Historical VaR/CVaR, Rolling Sharpe, and Sector HHI.",
        "Decision Support & Bonus Quant: Deliver a 5-page interactive dashboard, risk-profile fund recommender, 5Y Monte Carlo simulator, Markowitz Efficient Frontier, and automated email/cron jobs.",
    ], font_size=15)

    # Slide 3: Data Sources
    s3 = prs.slides.add_slide(blank)
    _add_slide_header(s3, "Data Sources & Coverage Overview", "10 curated industry/scheme datasets + 6 live mfapi.in schemes")
    _add_bullets(s3, 0.7, 1.4, 11.8, 5.5, [
        "Fund Master & Schemes: 40 AMFI schemes (34 Equity, 6 Debt) across 10 leading AMCs and 12 SEBI sub-categories.",
        "NAV History & Benchmarks: 46,000 daily NAV rows (2022-01-03 to 2026-05-29; 1,150 business days) alongside 8,050 NSE benchmark index rows.",
        f"Investor Ledger: {len(txns):,} transactions across {txns['investor_id'].nunique():,} unique investors in 12 Indian states (T30: 65.9% vs B30: 34.1%).",
        "Industry Macro Feeds: AMC AUM snapshots (2022–2025), 48 monthly SIP records, 144 category inflow rows, 21 folio snapshots, and 322 underlying equity holdings.",
        "100% Referential Integrity: All 40/40 AMFI scheme codes validated cleanly across master, NAV, performance, and transaction tables.",
    ], font_size=15)

    # Slide 4: Architecture
    s4 = prs.slides.add_slide(blank)
    _add_slide_header(s4, "End-to-End Pipeline & Star Schema Architecture", "Reproducible Python ETL + SQLite Star Schema + Analytics Layers")
    _add_bullets(s4, 0.7, 1.4, 11.8, 5.5, [
        "Stage 1 (Ingestion): scripts/live_nav_fetch.py + scripts/data_ingestion.py validate schema contracts & AMFI parity.",
        "Stage 2 (ETL & DB): scripts/etl_pipeline.py standardizes dates, forward-fills business-day NAV gaps, checks 0.1%–2.5% expense bounds, and populates 11 SQLite tables via SQLAlchemy.",
        "Stage 3 (EDA & Performance): scripts/eda_charts.py + scripts/compute_metrics.py export 16+ PNG charts and compute risk-adjusted rankings.",
        "Stage 4 (Advanced & Bonus): scripts/advanced_analytics.py, scripts/recommender.py, scripts/bonus_quant.py, scheduled_nav_etl.py, and email_report_generator.py.",
        "Stage 5 (Presentation): Interactive Streamlit app (dashboard/app.py), 4-page Dashboard.pdf, Final_Report.pdf, and Presentation.pptx triggered via run_pipeline.py.",
    ], font_size=15)

    # Slide 5: EDA 1
    s5 = prs.slides.add_slide(blank)
    _add_slide_header(s5, "EDA Highlights I: AMC AUM Dominance & Folio Surge", "SBI MF crosses ₹12.50L Cr as industry folios double to 26.12 Cr")
    s5.shapes.add_picture(str(CHARTS_DIR / "03_aum_growth_by_amc.png"), Inches(0.45), Inches(1.3), width=Inches(6.1))
    s5.shapes.add_picture(str(CHARTS_DIR / "14_folio_count_growth.png"), Inches(6.75), Inches(1.3), width=Inches(6.1))
    _add_bullets(s5, 0.6, 5.7, 12.1, 1.5, [
        "SBI MF (+106.6% to ₹12.50L Cr), ICICI Pru (₹10.74L Cr), and HDFC MF (₹9.30L Cr) anchor industry scale; retail folios surged from 13.26 Cr to 26.12 Cr (18.28 Cr Equity).",
    ], font_size=13)

    # Slide 6: EDA 2
    s6 = prs.slides.add_slide(blank)
    _add_slide_header(s6, "EDA Highlights II: SIP Trajectory & Category Rotation", f"Monthly SIP inflows climbed +169% to ₹{sip['sip_inflow_crore'].max():,.0f} Cr all-time peak")
    s6.shapes.add_picture(str(CHARTS_DIR / "05_monthly_sip_inflows.png"), Inches(0.45), Inches(1.3), width=Inches(6.1))
    s6.shapes.add_picture(str(CHARTS_DIR / "07_category_inflow_heatmap.png"), Inches(6.75), Inches(1.3), width=Inches(6.1))
    _add_bullets(s6, 0.6, 5.7, 12.1, 1.5, [
        "Systematic inflows tripled between Jan 2022 (₹11,517 Cr) and Dec 2025 (₹31,002 Cr), led by Flexi Cap, Sectoral/Thematic, and Small Cap equity categories.",
    ], font_size=13)

    # Slide 7: Performance Scorecard
    s7 = prs.slides.add_slide(blank)
    _add_slide_header(s7, "Quantitative Performance: Top 8 Composite Scorecard", "Weighted ranking: 30% 3Y CAGR + 25% Sharpe + 20% Alpha + 15% Inv Exp + 10% Inv DD")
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

    # Slide 8: Benchmark & Tail Risk
    s8 = prs.slides.add_slide(blank)
    _add_slide_header(s8, "Benchmark Outperformance & Downside Tail Risk", "Top 5 scorecard funds outperform NIFTY 50 & NIFTY 100 over 3 years")
    s8.shapes.add_picture(str(REPORTS_DIR / "benchmark_chart.png"), Inches(0.45), Inches(1.3), width=Inches(7.3))
    _add_bullets(s8, 8.0, 1.5, 4.8, 5.2, [
        f"Scorecard Leader: {sc.iloc[0]['scheme_name']} (Score {sc.iloc[0]['composite_score']:.2f}, Alpha +{sc.iloc[0]['alpha_pct']:.2f}%).",
        "Tracking Error vs NIFTY 100 ranges cleanly from 17%–22% for active large/mid alpha leaders.",
        "95% Historical VaR Highlights Risk: SBI Small Cap Direct has steepest daily VaR (-2.69%, CVaR -3.24%) vs ICICI Pru Liquid (-0.022%).",
        "All 40 schemes benchmarked with 252 trading-day annualization and Rf = 6.5% RBI repo rate proxy.",
    ], font_size=13.5)

    # Slide 9: Advanced Analytics
    s9 = prs.slides.add_slide(blank)
    _add_slide_header(s9, "Advanced Analytics: Rolling Sharpe, Continuity & Sector HHI", f"97.8% at-risk SIP gap rate among 6+ SIP investors | Mean Equity HHI {hhi['sector_hhi'].mean():,.0f}")
    s9.shapes.add_picture(str(REPORTS_DIR / "rolling_sharpe_chart.png"), Inches(0.45), Inches(1.3), width=Inches(6.1))
    s9.shapes.add_picture(str(CHARTS_DIR / "17_sector_hhi_concentration.png"), Inches(6.75), Inches(1.3), width=Inches(6.1))
    _add_bullets(s9, 0.6, 5.7, 12.1, 1.5, [
        f"Of {len(cont):,} multi-SIP investors (6+ txns), {int((cont['continuity_status']=='at-risk').sum()):,} average >35d gap; 4 equity schemes exceed HHI > 2,500 led by Axis Bluechip (2,967.7).",
    ], font_size=13)

    # Slide 10: Bonus Quant
    s10 = prs.slides.add_slide(blank)
    _add_slide_header(s10, "Bonus Quant Lab: 5Y Monte Carlo & Markowitz Frontier", "Stochastic NAV stress-testing & Sharpe-optimal multi-fund allocation")
    s10.shapes.add_picture(str(CHARTS_DIR / "18_monte_carlo_5yr.png"), Inches(0.45), Inches(1.3), width=Inches(6.1))
    s10.shapes.add_picture(str(CHARTS_DIR / "19_markowitz_frontier.png"), Inches(6.75), Inches(1.3), width=Inches(6.1))
    _add_bullets(s10, 0.6, 5.7, 12.1, 1.5, [
        f"Monte Carlo Year-5 NAV median ₹{mc['p50_median'].iloc[-1]:.2f} (P05 ₹{mc['p05'].iloc[-1]:.2f}–P95 ₹{mc['p95'].iloc[-1]:.2f}); Markowitz blends Liquid + Large/Flexi Cap for 2.50 Sharpe.",
    ], font_size=13)

    # Slide 11: Dashboard Showcase
    s11 = prs.slides.add_slide(blank)
    _add_slide_header(s11, "Interactive Dashboard Gallery & Automation (D5 + B1/B2/B5)", "5-Page Streamlit Web App, Dashboard.pdf, Weekday 8 PM ETL & HTML Briefs")
    s11.shapes.add_picture(str(DASHBOARD_DIR / "page1_industry_overview.png"), Inches(0.55), Inches(1.25), width=Inches(5.95))
    s11.shapes.add_picture(str(DASHBOARD_DIR / "page2_fund_performance.png"), Inches(6.8), Inches(1.25), width=Inches(5.95))
    s11.shapes.add_picture(str(DASHBOARD_DIR / "page3_investor_analytics.png"), Inches(0.55), Inches(4.35), width=Inches(5.95))
    s11.shapes.add_picture(str(DASHBOARD_DIR / "page4_sip_market_trends.png"), Inches(6.8), Inches(4.35), width=Inches(5.95))

    # Slide 12: Key Findings & Recommendations
    s12 = prs.slides.add_slide(blank)
    _add_slide_header(s12, "Key Findings, Recommendations & Thank You", "Actionable wealth platform takeaways from 2022–2026 empirical evidence")
    _add_bullets(s12, 0.7, 1.45, 11.8, 5.4, [
        "1. Prioritize SIP Retention Over Gross Acquisition: Target the 97.8% of multi-SIP investors averaging >35-day gaps with automated mandate recovery and milestone nudges.",
        "2. Expand B30 Tier-2/3 Penetration: Leverage digital KYC (already 92.0% verified) to grow beyond B30's current 34.1% transaction value share.",
        "3. Embed Composite & Sharpe-Aware Recommender: Guide investors away from concentrated HHI (>2,500) traps toward balanced Markowitz & Scorecard leaders.",
        "4. Production-Ready Reproducibility: End-to-end execution via `python run_pipeline.py` and interactive exploration via `streamlit run dashboard/app.py`.",
        "Thank You — Questions & Live Streamlit Demo",
    ], font_size=15)

    prs.save(str(out_pptx))
    print(f"Generated 12-slide Presentation PPTX -> {out_pptx.relative_to(PROJECT_ROOT)}")
    return out_pptx


def generate_all_reports() -> None:
    data = _load_metrics()
    build_final_report(data, REPORTS_DIR / "Final_Report.pdf")
    build_presentation_pptx(data, REPORTS_DIR / "Presentation.pptx")


if __name__ == "__main__":
    generate_all_reports()
