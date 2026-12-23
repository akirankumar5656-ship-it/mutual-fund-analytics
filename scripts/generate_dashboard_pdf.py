"""Export 4-page Power-BI-style Executive Dashboard PNGs and Dashboard.pdf."""

from pathlib import Path
import matplotlib.pyplot as plt
import matplotlib.gridspec as gridspec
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
    fig.text(0.975, 0.955, "BLUESTOCK FINTECH | MF ANALYTICS", fontsize=10, fontweight="bold", color=BLUE, ha="right")


def _short_scheme(name: str, max_len: int = 24) -> str:
    s = str(name).replace(" Mutual Fund", "").replace(" Fund - ", " ").replace("Regular Plan", "Reg").replace("Direct Plan", "Dir")
    return s if len(s) <= max_len else s[: max_len - 1] + "…"


def build_page1(out_path: Path) -> None:
    """Render Page 1 (Industry Overview) dashboard PNG."""
    aum = pd.read_csv(PROCESSED_DIR / "clean_aum_by_fund_house.csv")
    aum["date_dt"] = pd.to_datetime(aum["date"])
    folios = pd.read_csv(PROCESSED_DIR / "clean_industry_folio_count.csv").sort_values("month")
    sip = pd.read_csv(PROCESSED_DIR / "clean_monthly_sip_inflows.csv").sort_values("month")

    fig = plt.figure(figsize=(16, 9), dpi=150)
    _page_header(
        fig,
        "Page 1: Indian Mutual Fund Industry Overview (2022–2025)",
        "Slicers: Fiscal Year (2022–2025) | AMC Fund House | Top-10 AMC Dataset Totals",
    )
    gs = gridspec.GridSpec(3, 4, figure=fig, top=0.89, bottom=0.08, left=0.14, right=0.97, hspace=0.45, wspace=0.35, height_ratios=[0.9, 2.0, 2.0])

    latest_aum = aum[aum["date"] == aum["date"].max()]
    _add_kpi_card(fig.add_subplot(gs[0, 0]), "Top-10 AMC AUM (Dec 2025)", f"₹{latest_aum['aum_lakh_crore'].sum():.2f}L Cr", "AMFI Industry ~₹81L Cr", BLUE)
    _add_kpi_card(fig.add_subplot(gs[0, 1]), "Monthly SIP Peak (Dec 2025)", f"₹{sip['sip_inflow_crore'].max():,.0f} Cr", "+169% vs Jan 2022", TEAL)
    _add_kpi_card(fig.add_subplot(gs[0, 2]), "Total Industry Folios", f"{folios['total_folios_crore'].iloc[-1]:.2f} Cr", "2.0x Growth from 13.26 Cr", AMBER)
    _add_kpi_card(fig.add_subplot(gs[0, 3]), "Top-10 AMC Schemes", f"{int(latest_aum['num_schemes'].sum()):,}", "40 Core Schemes Tracked", SLATE)

    # Line chart: Industry AUM trend 2022-2025
    ax1 = fig.add_subplot(gs[1:, :2])
    trend = aum.groupby("date_dt", as_index=False)["aum_lakh_crore"].sum().sort_values("date_dt")
    ax1.plot(trend["date_dt"], trend["aum_lakh_crore"], marker="o", linewidth=2.8, color=BLUE)
    ax1.fill_between(trend["date_dt"], trend["aum_lakh_crore"], alpha=0.12, color=BLUE)
    for dt_v, val in zip(trend["date_dt"], trend["aum_lakh_crore"]):
        ax1.annotate(f"₹{val:.1f}L Cr", (dt_v, val), textcoords="offset points", xytext=(0, 8), ha="center", fontsize=8.5, fontweight="bold")
    ax1.set_ylabel("Aggregate Top-10 AMC AUM (₹ Lakh Crore)")
    ax1.set_xlabel("Reporting Period")
    ax1.set_title("Industry Top-10 AMC AUM Trend (2022–2025)", fontsize=11, fontweight="bold")
    ax1.grid(alpha=0.35)

    # Bar chart: AUM by AMC (Latest Dec 2025)
    ax2 = fig.add_subplot(gs[1:, 2:])
    latest_sorted = latest_aum.sort_values("aum_lakh_crore", ascending=True)
    ax2.barh([x.replace(" Mutual Fund", " MF") for x in latest_sorted["fund_house"]], latest_sorted["aum_lakh_crore"], color=BLUE)
    for idx, val in enumerate(latest_sorted["aum_lakh_crore"]):
        ax2.text(val + 0.15, idx, f"₹{val:.2f}L", va="center", fontsize=8.5, fontweight="bold")
    ax2.set_xlim(0, latest_sorted["aum_lakh_crore"].max() * 1.18)
    ax2.set_xlabel("AUM (₹ Lakh Crore)")
    ax2.set_title("AUM by AMC (Dec 2025 — SBI ₹12.50L Cr Leader)", fontsize=11, fontweight="bold")
    ax2.grid(axis="x", linestyle="--", alpha=0.4)

    fig.savefig(out_path, dpi=150)
    plt.close(fig)


def build_page2(out_path: Path) -> None:
    """Render Page 2 (Fund Performance & Scorecard) dashboard PNG."""
    sc = pd.read_csv(PROCESSED_DIR / "fund_scorecard.csv").sort_values("composite_score", ascending=False)
    perf = pd.read_csv(PROCESSED_DIR / "clean_performance.csv")
    sc["aum_crore"] = sc["amfi_code"].map(perf.set_index("amfi_code")["aum_crore"].to_dict()).fillna(5000.0)
    nav = pd.read_csv(PROCESSED_DIR / "clean_nav.csv", parse_dates=["nav_date"])
    bench = pd.read_csv(PROCESSED_DIR / "clean_benchmark_indices.csv", parse_dates=["date"])

    fig = plt.figure(figsize=(16, 9), dpi=150)
    _page_header(
        fig,
        "Page 2: Mutual Fund Performance, Scorecard & Benchmark Comparison",
        "Slicers: Fund House | Category (Equity / Debt) | Plan (Direct / Regular) | Drill-Through -> NAV Detail",
    )
    gs = gridspec.GridSpec(3, 4, figure=fig, top=0.89, bottom=0.08, left=0.06, right=0.97, hspace=0.45, wspace=0.30, height_ratios=[0.9, 1.9, 1.9])

    leader = sc.iloc[0]
    _add_kpi_card(fig.add_subplot(gs[0, 0]), "#1 Composite Fund", _short_scheme(leader["scheme_name"], 22), f"Score: {leader['composite_score']:.2f} / 100", BLUE, val_size=13)
    _add_kpi_card(fig.add_subplot(gs[0, 1]), "Highest 3Y CAGR", f"{sc['cagr_3yr_pct'].max():.2f}%", _short_scheme(sc.loc[sc["cagr_3yr_pct"].idxmax(), "scheme_name"], 24), TEAL)
    _add_kpi_card(fig.add_subplot(gs[0, 2]), "Top Sharpe Ratio", f"{sc['sharpe_ratio'].max():.2f}", "Rf = 6.5% (RBI Repo Proxy)", AMBER)
    _add_kpi_card(fig.add_subplot(gs[0, 3]), "Top Jensen Alpha", f"+{sc['alpha_pct'].max():.2f}%", "OLS vs NIFTY100 Daily Returns", SLATE)

    # Scatter plot: Return (X) vs Risk/StdDev (Y), Bubble size = AUM
    ax1 = fig.add_subplot(gs[1, :2])
    for rg, grp in sc.groupby("risk_category"):
        ax1.scatter(grp["cagr_3yr_pct"], grp["ann_std_dev_pct"], s=grp["aum_crore"].clip(lower=1500) / 180, alpha=0.8, label=rg)
    ax1.set_xlabel("3-Year CAGR Return (%)")
    ax1.set_ylabel("Annualized StdDev / Risk (%)")
    ax1.set_title("Return (X) vs Risk/StdDev (Y) — Bubble = AUM", fontsize=10.5, fontweight="bold")
    ax1.legend(fontsize=7.5, ncol=2)
    ax1.grid(alpha=0.35)

    # NAV line vs Benchmark
    ax2 = fig.add_subplot(gs[1, 2:])
    top5 = sc.head(5)
    top5_map = top5.set_index(top5["amfi_code"].astype(str))["scheme_name"].to_dict()
    nav["amfi_code_str"] = nav["amfi_code"].astype(str)
    cutoff = nav["nav_date"].max() - pd.DateOffset(years=3)
    sub_nav = nav[(nav["amfi_code_str"].isin(list(top5_map.keys()))) & (nav["nav_date"] >= cutoff)].sort_values("nav_date")
    sub_nav["scheme_name"] = sub_nav["amfi_code_str"].map(top5_map)
    for sname, grp in sub_nav.groupby("scheme_name"):
        ax2.plot(grp["nav_date"], grp["nav"] / grp["nav"].iloc[0] * 100.0, linewidth=1.5, label=_short_scheme(sname, 18))
    bench_sub = bench[(bench["date"] >= cutoff) & (bench["index_name"].isin(["NIFTY50", "NIFTY100"]))].sort_values("date")
    for bname, grp in bench_sub.groupby("index_name"):
        ax2.plot(grp["date"], grp["close_value"] / grp["close_value"].iloc[0] * 100.0, linestyle="--", linewidth=2.0, color="#111827" if "100" in bname else "#DC2626", label=bname)
    ax2.set_ylabel("Indexed (Base=100)")
    ax2.set_title("NAV Line vs Benchmarks (NIFTY 50 & NIFTY 100)", fontsize=10.5, fontweight="bold")
    ax2.legend(fontsize=6.8, loc="upper left", ncol=2)
    ax2.grid(alpha=0.35)

    # Fund Scorecard Table (Top 8)
    ax3 = fig.add_subplot(gs[2, :])
    ax3.axis("off")
    top8 = sc.head(8)
    col_labels = ["Rank", "AMFI", "Scheme Name", "Category", "Plan", "3Y CAGR", "Sharpe", "Alpha", "Max DD", "Score"]
    cell_text = [
        [
            f"#{int(r['overall_rank'])}",
            str(r["amfi_code"]),
            _short_scheme(r["scheme_name"], 26),
            str(r["sub_category"]),
            str(r["plan"]),
            f"{r['cagr_3yr_pct']:.2f}%",
            f"{r['sharpe_ratio']:.2f}",
            f"{r['alpha_pct']:.2f}%",
            f"{r['max_drawdown_pct']:.2f}%",
            f"{r['composite_score']:.2f}",
        ]
        for _, r in top8.iterrows()
    ]
    col_widths = [0.05, 0.07, 0.26, 0.11, 0.07, 0.09, 0.07, 0.08, 0.09, 0.07]
    tbl = ax3.table(cellText=cell_text, colLabels=col_labels, colWidths=col_widths, loc="center", cellLoc="center")
    tbl.auto_set_font_size(False)
    tbl.set_fontsize(8.0)
    tbl.scale(1.0, 1.35)
    for (r_i, _), cell in tbl.get_celld().items():
        if r_i == 0:
            cell.set_facecolor(NAVY)
            cell.set_text_props(color="white", weight="bold")
        elif r_i % 2 == 0:
            cell.set_facecolor("#F1F5F9")
    ax3.set_title("Composite Fund Scorecard Leaderboard (Top 8 Schemes — Drill-Through Target)", fontsize=10.5, fontweight="bold", pad=6)

    fig.savefig(out_path, dpi=150)
    plt.close(fig)


def build_page3(out_path: Path) -> None:
    """Render Page 3 (Investor Analytics) dashboard PNG."""
    txns = pd.read_csv(PROCESSED_DIR / "clean_transactions.csv", parse_dates=["transaction_date"])
    cont = pd.read_csv(PROCESSED_DIR / "sip_continuity.csv")

    fig = plt.figure(figsize=(16, 9), dpi=150)
    _page_header(
        fig,
        "Page 3: Investor Analytics — State, Age, Transaction Split & Monthly Volume",
        "Slicers: State (12 States) | Age Group | City Tier (T30 / B30)",
    )
    gs = gridspec.GridSpec(3, 4, figure=fig, top=0.89, bottom=0.08, left=0.11, right=0.97, hspace=0.46, wspace=0.34, height_ratios=[0.9, 1.8, 1.8])

    total_cr = txns["amount_inr"].sum() / 1e7
    avg_sip = txns.loc[txns["transaction_type"] == "SIP", "amount_inr"].mean()
    kyc_pct = (txns["kyc_status"] == "Verified").mean() * 100
    at_risk_pct = (cont["continuity_status"] == "at-risk").mean() * 100

    _add_kpi_card(fig.add_subplot(gs[0, 0]), "Gross Transaction Volume", f"₹{total_cr:,.2f} Cr", "32,778 Txns | 5,000 Investors", BLUE)
    _add_kpi_card(fig.add_subplot(gs[0, 1]), "Average SIP Installment", f"₹{avg_sip:,.0f}", "Across 19,716 SIP Txns", TEAL)
    _add_kpi_card(fig.add_subplot(gs[0, 2]), "KYC Verified Rate", f"{kyc_pct:.2f}%", "T30 65.9% | B30 34.1%", AMBER)
    _add_kpi_card(fig.add_subplot(gs[0, 3]), "At-Risk SIP Investors", f"{at_risk_pct:.1f}%", "Avg SIP Gap > 35 Days (6+ SIPs)", "#DC2626")

    # Transaction Amount by State
    ax1 = fig.add_subplot(gs[1:, :2])
    st_agg = txns.groupby("state", as_index=False)["amount_inr"].sum().assign(cr=lambda d: d["amount_inr"] / 1e7).sort_values("cr")
    ax1.barh(st_agg["state"], st_agg["cr"], color=BLUE)
    ax1.set_xlabel("Transaction Amount (₹ Crore)")
    ax1.set_title("Transaction Amount by State (12 States)", fontsize=10.5, fontweight="bold")
    ax1.grid(axis="x", linestyle="--", alpha=0.4)

    # Donut: SIP/Lumpsum/Redemption Split
    ax2 = fig.add_subplot(gs[1, 2])
    tx_split = txns.groupby("transaction_type")["amount_inr"].sum() / 1e7
    ax2.pie(tx_split.values, labels=[f"{k}\n₹{v:.0f}Cr" for k, v in tx_split.items()], autopct="%1.1f%%", colors=[BLUE, TEAL, AMBER], wedgeprops={"width": 0.48})
    ax2.set_title("SIP / Lumpsum / Redemption Split", fontsize=10.5, fontweight="bold")

    # Bar: Age Group vs Avg SIP Amount
    ax3 = fig.add_subplot(gs[1, 3])
    age_sip = txns[txns["transaction_type"] == "SIP"].groupby("age_group")["amount_inr"].mean()
    ax3.bar(age_sip.index, age_sip.values, color=TEAL)
    ax3.set_ylabel("Avg SIP (₹)")
    ax3.set_title("Age Group vs Avg SIP Amount", fontsize=10.5, fontweight="bold")
    ax3.tick_params(axis="x", labelsize=8)
    ax3.grid(axis="y", linestyle="--", alpha=0.4)

    # Line: Monthly Transaction Volume
    ax4 = fig.add_subplot(gs[2, 2:])
    monthly = txns.assign(ym=txns["transaction_date"].dt.to_period("M").astype(str)).groupby("ym", as_index=False)["amount_inr"].sum().assign(cr=lambda d: d["amount_inr"] / 1e7).sort_values("ym")
    ax4.plot(monthly["ym"], monthly["cr"], marker="o", linewidth=2.2, color=BLUE)
    ticks = list(range(0, len(monthly), 3))
    ax4.set_xticks(ticks)
    ax4.set_xticklabels(monthly["ym"].iloc[ticks], rotation=20, fontsize=8)
    ax4.set_ylabel("Volume (₹ Cr)")
    ax4.set_title("Monthly Investor Transaction Volume Trend (2024–2025)", fontsize=10.5, fontweight="bold")
    ax4.grid(alpha=0.35)

    fig.savefig(out_path, dpi=150)
    plt.close(fig)


def build_page4(out_path: Path) -> None:
    """Render Page 4 (SIP & Market Trends) dashboard PNG."""
    sip = pd.read_csv(PROCESSED_DIR / "clean_monthly_sip_inflows.csv").sort_values("month")
    bench = pd.read_csv(PROCESSED_DIR / "clean_benchmark_indices.csv", parse_dates=["date"])
    cat = pd.read_csv(PROCESSED_DIR / "clean_category_inflows.csv")

    fig = plt.figure(figsize=(16, 9), dpi=150)
    _page_header(
        fig,
        "Page 4: SIP & Market Trends — Dual-Axis Nifty 50, Category Heatmap & FY25 Leaders",
        "Slicers: Calendar Year (2022–2025) | Flow Category | Benchmark Index",
    )
    gs = gridspec.GridSpec(3, 4, figure=fig, top=0.89, bottom=0.08, left=0.11, right=0.97, hspace=0.48, wspace=0.62, height_ratios=[0.9, 1.85, 1.85])

    top5_cat = cat.groupby("category", as_index=False)["net_inflow_crore"].sum().sort_values("net_inflow_crore", ascending=False).head(5)
    _add_kpi_card(fig.add_subplot(gs[0, 0]), "SIP Peak (Dec 2025)", f"₹{sip['sip_inflow_crore'].max():,.0f} Cr", "+169% vs Jan 2022 ₹11,517 Cr", BLUE)
    _add_kpi_card(fig.add_subplot(gs[0, 1]), "Active SIP Accounts", f"{sip['active_sip_accounts_crore'].iloc[-1]:.2f} Cr", "Up from 4.91 Cr Jan 2022", TEAL)
    _add_kpi_card(fig.add_subplot(gs[0, 2]), "#1 FY25 Inflow Category", str(top5_cat.iloc[0]["category"]), f"₹{top5_cat.iloc[0]['net_inflow_crore']:,.0f} Cr Net", AMBER)
    _add_kpi_card(fig.add_subplot(gs[0, 3]), "#2 FY25 Inflow Category", str(top5_cat.iloc[1]["category"]), f"₹{top5_cat.iloc[1]['net_inflow_crore']:,.0f} Cr Net", SLATE)

    # Dual-axis: SIP inflow (bar) + Nifty 50 (line) 2022-2025
    ax1 = fig.add_subplot(gs[1, :])
    nifty = bench[bench["index_name"] == "NIFTY50"].copy()
    nifty["ym"] = nifty["date"].dt.to_period("M").astype(str)
    nifty_m = nifty.groupby("ym", as_index=False)["close_value"].mean()
    dual = sip.merge(nifty_m, left_on="month", right_on="ym", how="left")
    x_idx = range(len(dual))
    ax1.bar(x_idx, dual["sip_inflow_crore"], color="#93C5FD", label="Monthly SIP Inflow (₹ Cr)")
    ax1.set_ylabel("Monthly SIP Inflow (₹ Cr)", color=BLUE)
    ax1_r = ax1.twinx()
    ax1_r.plot(x_idx, dual["close_value"], color=NAVY, linewidth=2.2, label="NIFTY 50 Level")
    ax1_r.set_ylabel("NIFTY 50 Monthly Mean Close", color=NAVY)
    ticks = list(range(0, len(dual), 4))
    ax1.set_xticks(ticks)
    ax1.set_xticklabels(dual["month"].iloc[ticks], rotation=15, fontsize=8)
    ax1.set_title("Dual-Axis: Monthly SIP Inflow (Bar) + NIFTY 50 Level (Line, 2022–2025)", fontsize=10.5, fontweight="bold")
    ax1.grid(axis="y", linestyle="--", alpha=0.3)

    # Category Inflow Heatmap
    ax2 = fig.add_subplot(gs[2, :2])
    piv = cat.pivot_table(index="category", columns="month", values="net_inflow_crore", aggfunc="sum").fillna(0)
    im = ax2.imshow(piv.values, aspect="auto", cmap="RdYlGn")
    ax2.set_yticks(range(len(piv.index)))
    ax2.set_yticklabels(piv.index, fontsize=7.5)
    m_ticks = list(range(0, len(piv.columns), 2))
    ax2.set_xticks(m_ticks)
    ax2.set_xticklabels([piv.columns[i] for i in m_ticks], rotation=20, fontsize=7.5)
    ax2.set_title("Category Net Inflow Heatmap (FY25 Monthly Flows)", fontsize=10.5, fontweight="bold")
    fig.colorbar(im, ax=ax2, fraction=0.035, pad=0.02)

    # Top 5 categories by net inflow FY25
    ax3 = fig.add_subplot(gs[2, 2:])
    t5_plot = top5_cat.sort_values("net_inflow_crore")
    ax3.barh(t5_plot["category"], t5_plot["net_inflow_crore"], color=TEAL)
    for idx, val in enumerate(t5_plot["net_inflow_crore"]):
        ax3.text(val + 5000, idx, f"₹{val:,.0f}", va="center", fontsize=8.5, fontweight="bold")
    ax3.set_xlim(0, t5_plot["net_inflow_crore"].max() * 1.22)
    ax3.set_xlabel("Cumulative Net Inflow (₹ Crore)")
    ax3.set_title("Top 5 Categories by Net Inflow (FY25)", fontsize=10.5, fontweight="bold")
    ax3.grid(axis="x", linestyle="--", alpha=0.4)

    fig.savefig(out_path, dpi=150)
    plt.close(fig)


def generate_dashboard_exports() -> Path:
    """Export all 4 dashboard page PNGs and combine them into dashboard/Dashboard.pdf."""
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
