"""Export 4-page Power-BI-style Executive Dashboard PNGs and Dashboard.pdf."""

from pathlib import Path
import matplotlib.pyplot as plt
import matplotlib.gridspec as gridspec
import numpy as np
import pandas as pd
from reportlab.lib.pagesizes import landscape
from reportlab.pdfgen import canvas

PROJECT_ROOT = Path(__file__).resolve().parent.parent
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
DASHBOARD_DIR = PROJECT_ROOT / "dashboard"

NAVY = "#0F172A"
BLUE = "#1D4ED8"
TEAL = "#0D9488"
AMBER = "#D97706"
SLATE = "#475569"
BG = "#F8FAFC"
CARD_BG = "#FFFFFF"


def _add_kpi_card(ax, title: str, value: str, subtitle: str, accent: str = BLUE, val_size: int = 16) -> None:
    ax.set_facecolor(CARD_BG)
    ax.set_xticks([])
    ax.set_yticks([])
    for spine in ax.spines.values():
        spine.set_edgecolor("#CBD5E1")
        spine.set_linewidth(1.0)
    ax.axhline(0.98, color=accent, linewidth=5)
    ax.text(0.05, 0.72, title, fontsize=9.5, fontweight="bold", color=SLATE, transform=ax.transAxes)
    ax.text(0.05, 0.34, value, fontsize=val_size, fontweight="bold", color=NAVY, transform=ax.transAxes)
    ax.text(0.05, 0.12, subtitle, fontsize=8.5, color=accent, fontweight="bold", transform=ax.transAxes)


def _page_header(fig, title: str, subtitle: str) -> None:
    fig.patch.set_facecolor(BG)
    fig.text(0.025, 0.955, title, fontsize=16.5, fontweight="bold", color=NAVY)
    fig.text(0.025, 0.928, subtitle, fontsize=10, color=SLATE)
    fig.text(0.975, 0.955, "BLUESTOCK MF CAPSTONE", fontsize=10, fontweight="bold", color=BLUE, ha="right")


def _short_scheme(name: str, max_len: int = 26) -> str:
    s = str(name).replace(" Mutual Fund", "").replace(" Fund - ", " ").replace("Regular Plan", "Reg").replace("Direct Plan", "Dir")
    return s if len(s) <= max_len else s[: max_len - 1] + "…"


def build_page1(out_path: Path) -> None:
    aum = pd.read_csv(PROCESSED_DIR / "clean_aum_by_fund_house.csv")
    aum["month_label"] = pd.to_datetime(aum["date"]).dt.strftime("%b %Y")
    folios = pd.read_csv(PROCESSED_DIR / "clean_industry_folio_count.csv").sort_values("month")
    sip = pd.read_csv(PROCESSED_DIR / "clean_monthly_sip_inflows.csv").sort_values("month")
    cat = pd.read_csv(PROCESSED_DIR / "clean_category_inflows.csv")

    fig = plt.figure(figsize=(16, 9), dpi=150)
    _page_header(
        fig,
        "Page 1: Indian Mutual Fund Industry Overview (2022–2025)",
        "Slicers: Fiscal Year (2022–2025) | AMC Universe (Top 10 Fund Houses) | Category Inflow Group",
    )
    gs = gridspec.GridSpec(3, 4, figure=fig, top=0.89, bottom=0.07, left=0.145, right=0.975, hspace=0.45, wspace=0.38, height_ratios=[0.9, 1.8, 1.8])

    sbi_peak = aum.loc[(aum["month_label"] == "Dec 2025") & (aum["fund_house"].str.contains("SBI")), "aum_lakh_crore"].max()
    _add_kpi_card(fig.add_subplot(gs[0, 0]), "SBI MF AUM (Dec 2025)", f"₹{sbi_peak:.2f}L Cr", "+106.6% vs Mar 2022", BLUE)
    _add_kpi_card(fig.add_subplot(gs[0, 1]), "Monthly SIP Peak (Dec 2025)", f"₹{sip['sip_inflow_crore'].max():,.0f} Cr", "All-Time Industry Record", TEAL)
    _add_kpi_card(fig.add_subplot(gs[0, 2]), "Total Industry Folios", f"{folios['total_folios_crore'].iloc[-1]:.2f} Cr", "2.0x Growth from 13.26 Cr", AMBER)
    _add_kpi_card(fig.add_subplot(gs[0, 3]), "Tracked AMC Schemes", "40 Schemes", "34 Equity | 6 Debt across 10 AMCs", SLATE)

    ax1 = fig.add_subplot(gs[1:, :2])
    piv_aum = aum[aum["month_label"].isin(["Mar 2022", "Dec 2025"])].pivot(
        index="fund_house", columns="month_label", values="aum_lakh_crore"
    ).sort_values("Dec 2025", ascending=True)
    y = np.arange(len(piv_aum))
    h = 0.36
    ax1.barh(y - h / 2, piv_aum["Mar 2022"], height=h, label="Mar 2022", color="#94A3B8")
    ax1.barh(y + h / 2, piv_aum["Dec 2025"], height=h, label="Dec 2025", color=BLUE)
    ax1.set_yticks(y)
    ax1.set_yticklabels([x.replace(" Mutual Fund", " MF") for x in piv_aum.index], fontsize=8.5)
    ax1.set_xlabel("AUM (₹ Lakh Crore)")
    ax1.set_title("AMC AUM Expansion: Mar 2022 vs Dec 2025 (SBI ₹12.50L Cr Leader)", fontsize=10.5, fontweight="bold")
    ax1.legend(loc="lower right")
    ax1.grid(axis="x", linestyle="--", alpha=0.4)

    ax2 = fig.add_subplot(gs[1, 2:])
    ax2.plot(folios["month"], folios["total_folios_crore"], marker="o", linewidth=2.2, color=BLUE, label="Total Folios (Cr)")
    ax2.plot(folios["month"], folios["equity_folios_crore"], marker="s", linewidth=1.8, color=TEAL, label="Equity Folios (Cr)")
    step_idx = list(range(0, len(folios), 3))
    ax2.set_xticks(step_idx)
    ax2.set_xticklabels(folios["month"].iloc[step_idx], rotation=20, fontsize=8)
    ax2.set_ylabel("Folios (Crore)")
    ax2.set_title("Retail Participation: Industry Folio Growth (13.26 -> 26.12 Cr)", fontsize=10.5, fontweight="bold")
    ax2.legend()
    ax2.grid(alpha=0.35)

    ax3 = fig.add_subplot(gs[2, 2:])
    cat_sum = cat.groupby("category", as_index=False)["net_inflow_crore"].sum().sort_values("net_inflow_crore")
    colors = [TEAL if v >= 0 else "#DC2626" for v in cat_sum["net_inflow_crore"]]
    ax3.barh(cat_sum["category"], cat_sum["net_inflow_crore"], color=colors)
    ax3.axvline(0, color="#334155", linewidth=0.8)
    ax3.set_xlabel("Cumulative Net Inflow (₹ Crore)")
    ax3.set_title("Cumulative Net Flows by Fund Category", fontsize=10.5, fontweight="bold")
    ax3.tick_params(axis="y", labelsize=8)
    ax3.grid(axis="x", linestyle="--", alpha=0.4)

    fig.savefig(out_path, dpi=150)
    plt.close(fig)


def build_page2(out_path: Path) -> None:
    sc = pd.read_csv(PROCESSED_DIR / "fund_scorecard.csv").sort_values("composite_score", ascending=False)
    perf = pd.read_csv(PROCESSED_DIR / "clean_performance.csv")
    sc["aum_crore"] = sc["amfi_code"].map(perf.set_index("amfi_code")["aum_crore"].to_dict()).fillna(5000.0)
    nav = pd.read_csv(PROCESSED_DIR / "clean_nav.csv", parse_dates=["nav_date"])
    bench = pd.read_csv(PROCESSED_DIR / "clean_benchmark_indices.csv", parse_dates=["date"])

    fig = plt.figure(figsize=(16, 9), dpi=150)
    _page_header(
        fig,
        "Page 2: Mutual Fund Performance & Risk-Adjusted Scorecard",
        "Slicers: Category (Equity / Debt) | Risk Category | Min Score | Top-N Funds",
    )
    gs = gridspec.GridSpec(3, 4, figure=fig, top=0.89, bottom=0.07, left=0.175, right=0.975, hspace=0.46, wspace=0.38, height_ratios=[0.9, 1.8, 1.8])

    leader = sc.iloc[0]
    _add_kpi_card(fig.add_subplot(gs[0, 0]), "#1 Composite Fund", _short_scheme(leader["scheme_name"], 22), f"Score: {leader['composite_score']:.2f} / 100", BLUE, val_size=13)
    _add_kpi_card(fig.add_subplot(gs[0, 1]), "Highest 3Y CAGR", f"{sc['cagr_3yr_pct'].max():.2f}%", _short_scheme(sc.loc[sc["cagr_3yr_pct"].idxmax(), "scheme_name"], 24), TEAL)
    _add_kpi_card(fig.add_subplot(gs[0, 2]), "Top Sharpe Ratio", f"{sc['sharpe_ratio'].max():.2f}", "Rf = 6.5% (RBI Repo Proxy)", AMBER)
    _add_kpi_card(fig.add_subplot(gs[0, 3]), "Top Jensen Alpha", f"+{sc['alpha_pct'].max():.2f}%", "OLS vs NIFTY100 Daily Returns", SLATE)

    ax1 = fig.add_subplot(gs[1:, :2])
    top10 = sc.head(10).sort_values("composite_score", ascending=True)
    ax1.barh([_short_scheme(x, 26) for x in top10["scheme_name"]], top10["composite_score"], color=BLUE)
    for idx, val in enumerate(top10["composite_score"]):
        ax1.text(val + 0.8, idx, f"{val:.1f}", va="center", fontsize=8.5, fontweight="bold")
    ax1.set_xlim(0, 100)
    ax1.set_xlabel("Composite Score (0–100)")
    ax1.set_title("Top 10 Funds by Weighted Composite Scorecard", fontsize=10.5, fontweight="bold")
    ax1.tick_params(axis="y", labelsize=8)
    ax1.grid(axis="x", linestyle="--", alpha=0.4)

    ax2 = fig.add_subplot(gs[1, 2:])
    for rg, grp in sc.groupby("risk_category"):
        ax2.scatter(grp["ann_std_dev_pct"], grp["cagr_3yr_pct"], s=grp["aum_crore"].clip(lower=1500) / 180, alpha=0.8, label=rg)
    ax2.set_xlabel("Annualized Volatility (%)")
    ax2.set_ylabel("3Y CAGR (%)")
    ax2.set_title("Risk-Return Frontier (Bubble Size = Scheme AUM)", fontsize=10.5, fontweight="bold")
    ax2.legend(fontsize=7.5, ncol=2)
    ax2.grid(alpha=0.35)

    ax3 = fig.add_subplot(gs[2, 2:])
    top5 = sc.head(5)
    top5_map = top5.set_index(top5["amfi_code"].astype(str))["scheme_name"].to_dict()
    nav["amfi_code_str"] = nav["amfi_code"].astype(str)
    cutoff = nav["nav_date"].max() - pd.DateOffset(years=3)
    sub_nav = nav[(nav["amfi_code_str"].isin(list(top5_map.keys()))) & (nav["nav_date"] >= cutoff)].sort_values("nav_date")
    sub_nav["scheme_name"] = sub_nav["amfi_code_str"].map(top5_map)
    for sname, grp in sub_nav.groupby("scheme_name"):
        norm = grp["nav"] / grp["nav"].iloc[0] * 100.0
        ax3.plot(grp["nav_date"], norm, linewidth=1.5, label=_short_scheme(sname, 18))
    bench_sub = bench[(bench["date"] >= cutoff) & (bench["index_name"].isin(["NIFTY50", "NIFTY100"]))].sort_values("date")
    for bname, grp in bench_sub.groupby("index_name"):
        norm = grp["close_value"] / grp["close_value"].iloc[0] * 100.0
        ax3.plot(grp["date"], norm, linestyle="--", linewidth=2.0, color="#111827" if "100" in bname else "#DC2626", label=bname)
    ax3.set_ylabel("Indexed (Base=100)")
    ax3.set_title("3-Year Cumulative Growth: Top 5 Scorecard Funds vs Nifty", fontsize=10.5, fontweight="bold")
    ax3.legend(fontsize=6.8, loc="upper left", ncol=2)
    ax3.grid(alpha=0.35)

    fig.savefig(out_path, dpi=150)
    plt.close(fig)


def build_page3(out_path: Path) -> None:
    txns = pd.read_csv(PROCESSED_DIR / "clean_transactions.csv")
    cont = pd.read_csv(PROCESSED_DIR / "sip_continuity.csv")

    fig = plt.figure(figsize=(16, 9), dpi=150)
    _page_header(
        fig,
        "Page 3: Investor Demographics, Geography & SIP Continuity",
        "Slicers: City Tier (T30 / B30) | Transaction Type (SIP / Lumpsum / Redemption) | State | KYC Status",
    )
    gs = gridspec.GridSpec(3, 4, figure=fig, top=0.89, bottom=0.07, left=0.11, right=0.975, hspace=0.45, wspace=0.32, height_ratios=[0.9, 1.8, 1.8])

    total_cr = txns["amount_inr"].sum() / 1e7
    kyc_pct = (txns["kyc_status"] == "Verified").mean() * 100
    at_risk_pct = (cont["continuity_status"] == "at-risk").mean() * 100
    b30_share = txns.loc[txns["city_tier"] == "B30", "amount_inr"].sum() / txns["amount_inr"].sum() * 100

    _add_kpi_card(fig.add_subplot(gs[0, 0]), "Sampled Transaction Volume", f"₹{total_cr:,.2f} Cr", "32,778 Txns | 5,000 Investors", BLUE)
    _add_kpi_card(fig.add_subplot(gs[0, 1]), "KYC Compliance Rate", f"{kyc_pct:.2f}%", "30,146 Verified Transactions", TEAL)
    _add_kpi_card(fig.add_subplot(gs[0, 2]), "B30 Beyond-30 Share", f"{b30_share:.1f}%", "₹120.23 Cr B30 Penetration", AMBER)
    _add_kpi_card(fig.add_subplot(gs[0, 3]), "At-Risk SIP Investors", f"{at_risk_pct:.1f}%", "Avg SIP Gap > 35 Days (6+ SIPs)", "#DC2626")

    ax1 = fig.add_subplot(gs[1:, :2])
    st_agg = txns.groupby("state", as_index=False)["amount_inr"].sum().assign(cr=lambda d: d["amount_inr"] / 1e7).sort_values("cr")
    ax1.barh(st_agg["state"], st_agg["cr"], color=BLUE)
    ax1.set_xlabel("Gross Investment Volume (₹ Crore)")
    ax1.set_title("State-Wise Mutual Fund Investment Volume (12 States)", fontsize=10.5, fontweight="bold")
    ax1.grid(axis="x", linestyle="--", alpha=0.4)

    ax2 = fig.add_subplot(gs[1, 2])
    tier_agg = txns.groupby("city_tier")["amount_inr"].sum() / 1e7
    ax2.pie(tier_agg.values, labels=[f"{k}\n₹{v:.1f}Cr" for k, v in tier_agg.items()], autopct="%1.1f%%", colors=[TEAL, BLUE], wedgeprops={"width": 0.48})
    ax2.set_title("T30 vs B30 Volume Split", fontsize=10.5, fontweight="bold")

    ax3 = fig.add_subplot(gs[1, 3])
    cont_agg = cont["continuity_status"].value_counts()
    ax3.pie(cont_agg.values, labels=cont_agg.index, autopct="%1.1f%%", colors=["#DC2626", TEAL], wedgeprops={"width": 0.48})
    ax3.set_title("SIP Continuity (6+ SIPs)", fontsize=10.5, fontweight="bold")

    ax4 = fig.add_subplot(gs[2, 2:])
    age_gen = txns.groupby(["age_group", "gender"])["amount_inr"].mean().unstack()
    age_gen.plot(kind="bar", ax=ax4, color=[BLUE, AMBER])
    ax4.set_ylabel("Mean Ticket (₹)")
    ax4.set_xlabel("Age Group")
    ax4.set_title("Average Investment Ticket by Age Group & Gender", fontsize=10.5, fontweight="bold")
    ax4.tick_params(axis="x", rotation=0)
    ax4.grid(axis="y", linestyle="--", alpha=0.4)

    fig.savefig(out_path, dpi=150)
    plt.close(fig)


def build_page4(out_path: Path) -> None:
    sip = pd.read_csv(PROCESSED_DIR / "clean_monthly_sip_inflows.csv").sort_values("month")
    bench = pd.read_csv(PROCESSED_DIR / "clean_benchmark_indices.csv", parse_dates=["date"])
    holdings = pd.read_csv(PROCESSED_DIR / "clean_portfolio_holdings.csv")
    hhi = pd.read_csv(PROCESSED_DIR / "sector_hhi.csv")

    fig = plt.figure(figsize=(16, 9), dpi=150)
    _page_header(
        fig,
        "Page 4: SIP Structural Growth, Market Benchmarks & Sector Concentration",
        "Slicers: Calendar Year (2022–2025) | Benchmark Index | Equity Sub-Category",
    )
    gs = gridspec.GridSpec(3, 4, figure=fig, top=0.89, bottom=0.07, left=0.10, right=0.975, hspace=0.48, wspace=0.58, height_ratios=[0.9, 1.8, 1.8])

    top_sector = str(holdings.groupby("sector")["weight_pct"].sum().idxmax())
    _add_kpi_card(fig.add_subplot(gs[0, 0]), "SIP Monthly Peak (Dec 2025)", f"₹{sip['sip_inflow_crore'].max():,.0f} Cr", "+169% vs Jan 2022 ₹11,517 Cr", BLUE)
    _add_kpi_card(fig.add_subplot(gs[0, 1]), "Active SIP Accounts", f"{sip['active_sip_accounts_crore'].iloc[-1]:.2f} Cr", "Up from 4.91 Cr in Jan 2022", TEAL)
    _add_kpi_card(fig.add_subplot(gs[0, 2]), "Mean Equity Sector HHI", f"{hhi['sector_hhi'].mean():,.0f}", "Moderate Diversification Range", AMBER)
    _add_kpi_card(fig.add_subplot(gs[0, 3]), "Top Sector Exposure", top_sector[:20], "Largest Equity Aggregate Allocation", SLATE)

    ax1 = fig.add_subplot(gs[1, :2])
    ax1.fill_between(range(len(sip)), sip["sip_inflow_crore"], alpha=0.25, color=BLUE)
    ax1.plot(range(len(sip)), sip["sip_inflow_crore"], linewidth=2.2, color=BLUE)
    ticks = list(range(0, len(sip), 6))
    ax1.set_xticks(ticks)
    ax1.set_xticklabels(sip["month"].iloc[ticks], rotation=20, fontsize=8)
    ax1.annotate("₹31,002 Cr Peak", xy=(len(sip) - 1, sip["sip_inflow_crore"].iloc[-1]), xytext=(len(sip) - 15, sip["sip_inflow_crore"].max() - 2800), arrowprops={"arrowstyle": "->", "color": AMBER}, fontsize=9, fontweight="bold", color=AMBER)
    ax1.set_ylabel("SIP Inflow (₹ Cr)")
    ax1.set_title("Monthly SIP Trajectory (Jan 2022 – Dec 2025)", fontsize=10.5, fontweight="bold")
    ax1.grid(alpha=0.35)

    ax2 = fig.add_subplot(gs[1, 2:])
    for bname, grp in bench[bench["index_name"].isin(["NIFTY50", "NIFTY100", "NIFTY_MIDCAP150"])].sort_values("date").groupby("index_name"):
        ax2.plot(grp["date"], grp["close_value"] / grp["close_value"].iloc[0] * 100.0, linewidth=1.8, label=bname)
    ax2.set_ylabel("Indexed (Base=100)")
    ax2.set_title("NSE Benchmark Indices Relative Performance (2022–2026)", fontsize=10.5, fontweight="bold")
    ax2.legend(fontsize=8.5, loc="upper left")
    ax2.grid(alpha=0.35)

    ax3 = fig.add_subplot(gs[2, :2])
    sec = holdings.groupby("sector", as_index=False)["weight_pct"].sum().sort_values("weight_pct", ascending=False).head(8)
    ax3.barh(sec.sort_values("weight_pct")["sector"], sec.sort_values("weight_pct")["weight_pct"], color=TEAL)
    ax3.set_xlabel("Aggregate Portfolio Weight Points (%)")
    ax3.set_title("Top 8 Aggregate Equity Sector Weights", fontsize=10.5, fontweight="bold")
    ax3.tick_params(axis="y", labelsize=8.5)
    ax3.grid(axis="x", linestyle="--", alpha=0.4)

    ax4 = fig.add_subplot(gs[2, 2:])
    hhi_top = hhi.sort_values("sector_hhi", ascending=False).head(10).sort_values("sector_hhi")
    colors = ["#DC2626" if v > 2500 else AMBER for v in hhi_top["sector_hhi"]]
    ax4.barh([_short_scheme(x, 22) for x in hhi_top["scheme_name"]], hhi_top["sector_hhi"], color=colors)
    ax4.axvline(2500, color="#DC2626", linestyle="--", linewidth=1.2, label="High Conc. (>2500)")
    ax4.set_xlabel("Herfindahl-Hirschman Index (HHI)")
    ax4.set_title("Most Sector-Concentrated Equity Schemes (HHI)", fontsize=10.5, fontweight="bold")
    ax4.tick_params(axis="y", labelsize=7.5)
    ax4.legend(fontsize=8, loc="lower right")
    ax4.grid(axis="x", linestyle="--", alpha=0.4)

    fig.savefig(out_path, dpi=150)
    plt.close(fig)


def generate_dashboard_exports() -> Path:
    DASHBOARD_DIR.mkdir(parents=True, exist_ok=True)
    pages = [
        ("page1_industry_overview.png", build_page1),
        ("page2_fund_performance.png", build_page2),
        ("page3_investor_analytics.png", build_page3),
        ("page4_sip_market_trends.png", build_page4),
    ]
    png_paths = []
    for fname, fn in pages:
        p = DASHBOARD_DIR / fname
        fn(p)
        png_paths.append(p)
        print(f"Exported {p.relative_to(PROJECT_ROOT)}")

    pdf_path = DASHBOARD_DIR / "Dashboard.pdf"
    page_size = landscape((16 * 72, 9 * 72))
    c = canvas.Canvas(str(pdf_path), pagesize=page_size)
    pw, ph = page_size
    for p in png_paths:
        c.drawImage(str(p), 0, 0, width=pw, height=ph)
        c.showPage()
    c.save()
    print(f"Saved 4-page dashboard PDF -> {pdf_path.relative_to(PROJECT_ROOT)}")
    return pdf_path


if __name__ == "__main__":
    generate_dashboard_exports()
