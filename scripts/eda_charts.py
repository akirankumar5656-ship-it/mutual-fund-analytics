"""Day 3 Exploratory Data Analysis: Generate 16 publication-quality PNG charts and Plotly figures."""

from __future__ import annotations

from pathlib import Path
from typing import Dict

import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import seaborn as sns

PROJECT_ROOT = Path(__file__).resolve().parent.parent
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
CHARTS_DIR = PROJECT_ROOT / "reports" / "charts"

PALETTE_NAVY = "#0B3C5D"
PALETTE_BLUE = "#1D70B8"
PALETTE_TEAL = "#008080"
PALETTE_AMBER = "#E67E22"
PALETTE_RED = "#C0392B"
PALETTE_SLATE = "#5D6D7E"

SELECTED_10_CODES = [
    "125497",  # HDFC Top 100 Direct (Large Cap)
    "119551",  # SBI Bluechip Regular (Large Cap)
    "120504",  # ICICI Pru Bluechip Direct (Large Cap)
    "148567",  # Mirae Asset Large Cap Regular (Large Cap)
    "100033",  # HDFC Mid-Cap Opportunities (Mid Cap)
    "119094",  # Axis Midcap (Mid Cap)
    "119599",  # SBI Small Cap Direct (Small Cap)
    "120843",  # Kotak Flexicap (Flexi Cap)
    "118635",  # Nippon India ETF Nifty 50 BeES (Index/ETF)
    "120507",  # ICICI Pru Liquid Fund (Liquid)
]


def load_eda_data() -> Dict[str, pd.DataFrame]:
    """Load all cleaned CSV datasets for EDA."""
    return {
        "fund_master": pd.read_csv(PROCESSED_DIR / "clean_fund_master.csv", dtype={"amfi_code": str}),
        "nav": pd.read_csv(PROCESSED_DIR / "clean_nav.csv", dtype={"amfi_code": str}, parse_dates=["nav_date"]),
        "aum": pd.read_csv(PROCESSED_DIR / "clean_aum_by_fund_house.csv", parse_dates=["date"]),
        "sip": pd.read_csv(PROCESSED_DIR / "clean_monthly_sip_inflows.csv"),
        "cat_inflows": pd.read_csv(PROCESSED_DIR / "clean_category_inflows.csv"),
        "folios": pd.read_csv(PROCESSED_DIR / "clean_industry_folio_count.csv"),
        "perf": pd.read_csv(PROCESSED_DIR / "clean_performance.csv", dtype={"amfi_code": str}),
        "tx": pd.read_csv(PROCESSED_DIR / "clean_transactions.csv", dtype={"amfi_code": str}, parse_dates=["transaction_date"]),
        "holdings": pd.read_csv(PROCESSED_DIR / "clean_portfolio_holdings.csv", dtype={"amfi_code": str}),
    }


def _save(fig: plt.Figure, filename: str, out_dir: Path = CHARTS_DIR) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / filename
    fig.savefig(path, dpi=180, bbox_inches="tight")
    plt.close(fig)
    return path


# ---------------------------------------------------------------------------
# Plotly Interactive Builders (used in EDA_Analysis.ipynb)
# ---------------------------------------------------------------------------

def build_nav_trends_plotly(nav: pd.DataFrame, fund_master: pd.DataFrame) -> go.Figure:
    """Interactive Plotly line chart of indexed daily NAV (Base = 100) for all 40 schemes."""
    merged = nav.merge(fund_master[["amfi_code", "scheme_name", "sub_category"]], on="amfi_code")
    merged = merged.sort_values(["amfi_code", "nav_date"])
    merged["nav_indexed"] = merged.groupby("amfi_code")["nav"].transform(lambda s: (s / s.iloc[0]) * 100.0)

    fig = px.line(
        merged,
        x="nav_date",
        y="nav_indexed",
        color="sub_category",
        line_group="scheme_name",
        hover_name="scheme_name",
        hover_data={"nav": ":.2f", "nav_indexed": ":.1f", "sub_category": True},
        title="Daily NAV Trends Across All 40 Schemes (2022–2026, Indexed Base = 100)",
        labels={"nav_date": "Date", "nav_indexed": "Indexed NAV (Jan 2022 = 100)", "sub_category": "Sub-Category"},
    )
    fig.add_vrect(
        x0="2023-04-01", x1="2023-12-31",
        fillcolor="rgba(46, 204, 113, 0.14)", line_width=0,
        annotation_text="2023 Bull Run", annotation_position="top left",
    )
    fig.add_vrect(
        x0="2024-05-01", x1="2024-11-30",
        fillcolor="rgba(231, 76, 60, 0.12)", line_width=0,
        annotation_text="2024 Corrections", annotation_position="top left",
    )
    fig.update_layout(template="plotly_white", height=540, legend_title_text="Sub-Category")
    return fig


def build_sip_inflows_plotly(sip: pd.DataFrame) -> go.Figure:
    """Interactive Plotly line chart of monthly SIP inflows with Dec 2025 ₹31,002 Cr annotation."""
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=sip["month"],
            y=sip["sip_inflow_crore"],
            mode="lines+markers",
            name="Monthly SIP Inflow (₹ Cr)",
            line=dict(color=PALETTE_BLUE, width=2.8),
            marker=dict(size=6),
        )
    )
    peak = sip.loc[sip["sip_inflow_crore"].idxmax()]
    fig.add_annotation(
        x=peak["month"],
        y=peak["sip_inflow_crore"],
        text=f"All-Time High: ₹{int(peak['sip_inflow_crore']):,} Cr ({peak['month']})",
        showarrow=True,
        arrowhead=2,
        ax=-80,
        ay=-40,
        bgcolor="#FFF3CD",
        bordercolor=PALETTE_AMBER,
    )
    fig.update_layout(
        title="Monthly Mutual Fund SIP Inflows (Jan 2022 – Dec 2025)",
        xaxis_title="Month",
        yaxis_title="SIP Inflow (₹ Crore)",
        template="plotly_white",
        height=460,
    )
    return fig


def build_folio_growth_plotly(folios: pd.DataFrame) -> go.Figure:
    """Interactive Plotly line chart of mutual fund folio growth (13.26 Cr -> 26.12 Cr)."""
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=folios["month"], y=folios["total_folios_crore"], mode="lines+markers", name="Total Folios", line=dict(color=PALETTE_NAVY, width=3)))
    fig.add_trace(go.Scatter(x=folios["month"], y=folios["equity_folios_crore"], mode="lines+markers", name="Equity Folios", line=dict(color=PALETTE_BLUE, width=2)))
    fig.add_trace(go.Scatter(x=folios["month"], y=folios["debt_folios_crore"], mode="lines+markers", name="Debt Folios", line=dict(color=PALETTE_TEAL, width=2)))
    fig.add_trace(go.Scatter(x=folios["month"], y=folios["hybrid_folios_crore"], mode="lines+markers", name="Hybrid Folios", line=dict(color=PALETTE_AMBER, width=2)))

    for m_target, label in [("2022-01", "Start: 13.26 Cr"), ("2024-10", "Crossed 21.6 Cr"), ("2025-12", "Peak: 26.12 Cr")]:
        row = folios[folios["month"] == m_target].iloc[0]
        fig.add_annotation(x=row["month"], y=row["total_folios_crore"], text=label, showarrow=True, arrowhead=2, ay=-30)

    fig.update_layout(
        title="Industry Mutual Fund Folio Growth (Jan 2022 – Dec 2025)",
        xaxis_title="Month",
        yaxis_title="Investor Folios (Crore)",
        template="plotly_white",
        height=460,
    )
    return fig


# ---------------------------------------------------------------------------
# Static PNG Export Functions (16 charts)
# ---------------------------------------------------------------------------

def generate_all_charts(out_dir: Path = CHARTS_DIR) -> list[Path]:
    """Generate and export all 16 Day 3 EDA PNG charts."""
    sns.set_theme(style="whitegrid", context="notebook")
    data = load_eda_data()
    nav = data["nav"]
    fm = data["fund_master"]
    aum = data["aum"]
    sip = data["sip"]
    cat = data["cat_inflows"]
    folios = data["folios"]
    tx = data["tx"]
    holdings = data["holdings"]

    saved: list[Path] = []

    # 1. All 40 Schemes Daily NAV Trend (Indexed Base = 100)
    nav_m = nav.merge(fm[["amfi_code", "scheme_name", "sub_category"]], on="amfi_code").sort_values(["amfi_code", "nav_date"])
    nav_m["nav_indexed"] = nav_m.groupby("amfi_code")["nav"].transform(lambda s: (s / s.iloc[0]) * 100.0)

    fig, ax = plt.subplots(figsize=(13, 6))
    for _, grp in nav_m.groupby("amfi_code"):
        c = PALETTE_SLATE if grp["sub_category"].iloc[0] in {"Liquid", "Gilt", "Short Duration"} else PALETTE_BLUE
        a = 0.45 if c == PALETTE_SLATE else 0.35
        ax.plot(grp["nav_date"], grp["nav_indexed"], color=c, alpha=a, linewidth=1.1)
    mean_eq = nav_m[nav_m["sub_category"].isin(["Large Cap", "Mid Cap", "Small Cap", "Flexi Cap"])].groupby("nav_date")["nav_indexed"].mean()
    ax.plot(mean_eq.index, mean_eq.values, color=PALETTE_NAVY, linewidth=2.4, label="Equity Schemes Average (Indexed)")
    ax.axvspan(pd.Timestamp("2023-04-01"), pd.Timestamp("2023-12-31"), color="#2ECC71", alpha=0.14, label="2023 Bull Run")
    ax.axvspan(pd.Timestamp("2024-05-01"), pd.Timestamp("2024-11-30"), color="#E74C3C", alpha=0.12, label="2024 Corrections")
    ax.set_title("Daily NAV Trajectory Across All 40 Schemes (2022–2026, Base = 100)", fontweight="bold", pad=12)
    ax.set_xlabel("Date")
    ax.set_ylabel("Indexed NAV (Jan 2022 = 100)")
    ax.legend(loc="upper left")
    saved.append(_save(fig, "01_nav_trends_all_40.png", out_dir))

    # 2. Category-Average Indexed NAV Trends
    fig, ax = plt.subplots(figsize=(12, 5.8))
    cat_nav = nav_m.groupby(["nav_date", "sub_category"], as_index=False)["nav_indexed"].mean()
    top_cats = ["Small Cap", "Mid Cap", "Flexi Cap", "Large Cap", "ELSS", "Liquid", "Gilt"]
    for sub_cat in top_cats:
        sub = cat_nav[cat_nav["sub_category"] == sub_cat]
        ax.plot(sub["nav_date"], sub["nav_indexed"], linewidth=2.0, label=sub_cat)
    ax.set_title("Category-Average Indexed NAV Growth (2022–2026)", fontweight="bold", pad=12)
    ax.set_xlabel("Date")
    ax.set_ylabel("Indexed NAV (Base = 100)")
    ax.legend(ncol=2, loc="upper left", fontsize=9)
    saved.append(_save(fig, "02_nav_indexed_by_category.png", out_dir))

    # 3. AUM Growth Grouped Bar Chart (2022-2025) highlighting SBI at 12.5L Cr
    aum_yr = aum.sort_values("date").assign(year=lambda d: d["date"].dt.year).groupby(["year", "fund_house"], as_index=False).last()
    order_amc = aum_yr[aum_yr["year"] == 2025].sort_values("aum_lakh_crore", ascending=False)["fund_house"].tolist()
    fig, ax = plt.subplots(figsize=(13.5, 6))
    sns.barplot(
        data=aum_yr,
        x="fund_house",
        y="aum_lakh_crore",
        hue="year",
        order=order_amc,
        palette=["#85C1E9", "#3498DB", "#1B4F72", "#0B2545"],
        ax=ax,
    )
    ax.annotate("SBI MF Dominance:\n₹12.50L Cr (Dec 2025)", xy=(0.28, 12.50), xytext=(1.3, 12.0),
                arrowprops=dict(arrowstyle="->", color=PALETTE_RED, lw=1.6),
                fontsize=9.5, fontweight="bold", color=PALETTE_RED,
                bbox=dict(boxstyle="round,pad=0.3", fc="#FDEDEC", ec=PALETTE_RED))
    ax.set_title("AMC AUM Growth by Year (2022–2025 Year-End Snapshots)", fontweight="bold", pad=12)
    ax.set_xlabel("Fund House (AMC)")
    ax.set_ylabel("AUM (₹ Lakh Crore)")
    ax.tick_params(axis="x", rotation=28)
    ax.legend(title="Year")
    saved.append(_save(fig, "03_aum_growth_by_amc.png", out_dir))

    # 4. Top 10 AMC AUM Market Share (Dec 2025)
    aum_25 = aum_yr[aum_yr["year"] == 2025].sort_values("aum_lakh_crore", ascending=True).copy()
    aum_25["share_pct"] = aum_25["aum_lakh_crore"] / aum_25["aum_lakh_crore"].sum() * 100
    fig, ax = plt.subplots(figsize=(11, 5.5))
    colors = [PALETTE_NAVY if h in {"SBI Mutual Fund", "ICICI Prudential MF", "HDFC Mutual Fund"} else PALETTE_BLUE for h in aum_25["fund_house"]]
    bars = ax.barh(aum_25["fund_house"], aum_25["share_pct"], color=colors)
    for bar, val in zip(bars, aum_25["aum_lakh_crore"]):
        ax.text(bar.get_width() + 0.3, bar.get_y() + bar.get_height() / 2, f"{bar.get_width():.1f}% (₹{val:.2f}L Cr)", va="center", fontsize=8.5)
    ax.set_xlim(0, aum_25["share_pct"].max() * 1.28)
    ax.set_title("Top 10 AMC AUM Share Among Peer Set (Dec 2025)", fontweight="bold", pad=12)
    ax.set_xlabel("Share of Top-10 AMC AUM (%)")
    saved.append(_save(fig, "04_aum_market_share_2025.png", out_dir))

    # 5. Monthly SIP Inflow Time-Series (Jan 2022 - Dec 2025)
    fig, ax = plt.subplots(figsize=(13, 5.5))
    ax.plot(sip["month"], sip["sip_inflow_crore"], color=PALETTE_BLUE, marker="o", markersize=4, linewidth=2.3)
    ax.fill_between(range(len(sip)), sip["sip_inflow_crore"], color=PALETTE_BLUE, alpha=0.1)
    peak_idx = int(sip["sip_inflow_crore"].idxmax())
    peak_val = int(sip.loc[peak_idx, "sip_inflow_crore"])
    ax.annotate(
        f"All-Time High:\n₹{peak_val:,} Cr (Dec 2025)",
        xy=(peak_idx, peak_val),
        xytext=(peak_idx - 17, peak_val - 500),
        arrowprops=dict(arrowstyle="->", color=PALETTE_RED, lw=1.6),
        fontweight="bold",
        color=PALETTE_RED,
        bbox=dict(boxstyle="round,pad=0.3", fc="#FFF3CD", ec=PALETTE_AMBER),
    )
    ax.set_ylim(0, 34000)
    tick_idx = list(range(0, len(sip), 4))
    ax.set_xticks(tick_idx)
    ax.set_xticklabels(sip["month"].iloc[tick_idx], rotation=30)
    ax.yaxis.set_major_formatter(mticker.StrMethodFormatter("₹{x:,.0f}"))
    ax.set_title("Monthly Mutual Fund SIP Inflows (Jan 2022 – Dec 2025)", fontweight="bold", pad=12)
    ax.set_ylabel("SIP Inflow (₹ Crore)")
    saved.append(_save(fig, "05_monthly_sip_inflows.png", out_dir))

    # 6. Active SIP Accounts & SIP AUM Dual Panel
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.5, 5.2))
    ax1.plot(sip["month"], sip["active_sip_accounts_crore"], color=PALETTE_TEAL, linewidth=2.4)
    ax1.set_title("Active Contributing SIP Accounts (Crore)", fontweight="bold")
    ax1.set_ylabel("Accounts (Crore)")
    ax1.set_xticks(tick_idx)
    ax1.set_xticklabels(sip["month"].iloc[tick_idx], rotation=35)
    ax2.plot(sip["month"], sip["sip_aum_lakh_crore"], color=PALETTE_NAVY, linewidth=2.4)
    ax2.set_title("Total SIP Assets Under Management (₹ Lakh Cr)", fontweight="bold")
    ax2.set_ylabel("SIP AUM (₹ Lakh Crore)")
    ax2.set_xticks(tick_idx)
    ax2.set_xticklabels(sip["month"].iloc[tick_idx], rotation=35)
    fig.suptitle("Retail SIP Adoption & Asset Growth (2022–2025)", fontweight="bold", y=1.02)
    fig.tight_layout()
    saved.append(_save(fig, "06_sip_accounts_and_aum.png", out_dir))

    # 7. Category-wise Monthly Inflow Heatmap (FY 2024-25)
    heat_df = cat.pivot(index="category", columns="month", values="net_inflow_crore")
    heat_df = heat_df.loc[heat_df.sum(axis=1).sort_values(ascending=False).index]
    fig, ax = plt.subplots(figsize=(13, 6.8))
    sns.heatmap(heat_df, annot=True, fmt=".0f", cmap="YlGnBu", linewidths=0.4, cbar_kws={"label": "Net Inflow (₹ Cr)"}, ax=ax)
    ax.set_title("Category-Wise Monthly Net Inflows Heatmap (FY 2024–25, ₹ Crore)", fontweight="bold", pad=12)
    ax.set_xlabel("Month")
    ax.set_ylabel("Fund Category")
    saved.append(_save(fig, "07_category_inflow_heatmap.png", out_dir))

    # 8. Total FY 2024-25 Net Inflows by Category
    cat_tot = cat.groupby("category", as_index=False)["net_inflow_crore"].sum().sort_values("net_inflow_crore", ascending=True)
    fig, ax = plt.subplots(figsize=(11, 5.8))
    bars = ax.barh(cat_tot["category"], cat_tot["net_inflow_crore"], color=[PALETTE_AMBER if c in {"Liquid", "Short Duration", "Gilt"} else PALETTE_BLUE for c in cat_tot["category"]])
    for bar in bars:
        ax.text(bar.get_width() + 3000, bar.get_y() + bar.get_height() / 2, f"₹{bar.get_width():,.0f} Cr", va="center", fontsize=8.5)
    ax.set_xlim(0, cat_tot["net_inflow_crore"].max() * 1.18)
    ax.xaxis.set_major_formatter(mticker.StrMethodFormatter("{x:,.0f}"))
    ax.set_title("Total Net Inflows by Fund Category (FY 2024–25)", fontweight="bold", pad=12)
    ax.set_xlabel("Net Inflow (₹ Crore)")
    saved.append(_save(fig, "08_category_net_inflows_total.png", out_dir))

    # 9. Investor Demographics: Age Group Distribution Pie Chart
    inv = tx.drop_duplicates("investor_id")
    age_counts = inv["age_group"].value_counts().reindex(["18-25", "26-35", "36-45", "46-55", "56+"])
    fig, ax = plt.subplots(figsize=(7.5, 6.2))
    ax.pie(age_counts.values, labels=age_counts.index, autopct="%1.1f%%", startangle=140, colors=sns.color_palette("Blues", n_colors=5))
    ax.set_title("Investor Age Group Distribution (n = 5,000 Unique Investors)", fontweight="bold", pad=12)
    saved.append(_save(fig, "09_investor_age_distribution.png", out_dir))

    # 10. SIP Amount Box Plot by Age Group
    sip_tx = tx[tx["transaction_type"] == "SIP"].copy()
    fig, ax = plt.subplots(figsize=(10.5, 5.8))
    sns.boxplot(data=sip_tx, x="age_group", y="amount_inr", order=["18-25", "26-35", "36-45", "46-55", "56+"], hue="age_group", palette="Set2", legend=False, ax=ax)
    ax.yaxis.set_major_formatter(mticker.StrMethodFormatter("₹{x:,.0f}"))
    ax.set_title("SIP Transaction Amount Distribution by Investor Age Group", fontweight="bold", pad=12)
    ax.set_xlabel("Age Group")
    ax.set_ylabel("SIP Amount (INR)")
    saved.append(_save(fig, "10_sip_amount_by_age_group.png", out_dir))

    # 11. Investor Gender Split (Unique Investors & Avg Ticket by Transaction Type)
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.5, 5.2))
    g_counts = inv["gender"].value_counts()
    ax1.pie(g_counts.values, labels=g_counts.index, autopct="%1.1f%%", startangle=90, colors=[PALETTE_BLUE, PALETTE_AMBER])
    ax1.set_title("Unique Investor Gender Split (n = 5,000)", fontweight="bold")
    g_ticket = tx.groupby(["transaction_type", "gender"], as_index=False)["amount_inr"].mean()
    sns.barplot(data=g_ticket, x="transaction_type", y="amount_inr", hue="gender", palette=[PALETTE_AMBER, PALETTE_BLUE], ax=ax2)
    ax2.yaxis.set_major_formatter(mticker.StrMethodFormatter("₹{x:,.0f}"))
    ax2.set_title("Average Ticket Size by Gender & Transaction Type", fontweight="bold")
    ax2.set_xlabel("Transaction Type")
    ax2.set_ylabel("Average Amount (INR)")
    fig.tight_layout()
    saved.append(_save(fig, "11_investor_gender_split.png", out_dir))

    # 12. Geographic Distribution: Horizontal Bar Chart of SIP Amount by State
    state_sip = (sip_tx.groupby("state", as_index=False)["amount_inr"].sum()).assign(amount_cr=lambda d: d["amount_inr"] / 1e7).sort_values("amount_cr", ascending=True)
    fig, ax = plt.subplots(figsize=(10.5, 6))
    bars = ax.barh(state_sip["state"], state_sip["amount_cr"], color=PALETTE_TEAL)
    for bar in bars:
        ax.text(bar.get_width() + 0.03, bar.get_y() + bar.get_height() / 2, f"₹{bar.get_width():.2f} Cr", va="center", fontsize=8.5)
    ax.set_xlim(0, state_sip["amount_cr"].max() * 1.16)
    ax.set_title("Total SIP Transaction Amount by State (12 States)", fontweight="bold", pad=12)
    ax.set_xlabel("Total SIP Amount (₹ Crore)")
    saved.append(_save(fig, "12_sip_amount_by_state.png", out_dir))

    # 13. T30 vs B30 City Tier Pie Chart
    tier_amt = tx.groupby("city_tier")["amount_inr"].sum().reindex(["T30", "B30"])
    fig, ax = plt.subplots(figsize=(7.5, 6))
    ax.pie(tier_amt.values, labels=[f"{k}\n(₹{v/1e7:.1f} Cr)" for k, v in tier_amt.items()], autopct="%1.1f%%", startangle=110, colors=[PALETTE_NAVY, PALETTE_AMBER])
    ax.set_title("T30 vs B30 City Tier Share of Total Transaction Value", fontweight="bold", pad=12)
    saved.append(_save(fig, "13_city_tier_t30_vs_b30.png", out_dir))

    # 14. Folio Count Growth Line Chart (Jan 2022 - Dec 2025)
    fig, ax = plt.subplots(figsize=(12.5, 5.6))
    ax.plot(folios["month"], folios["total_folios_crore"], marker="o", linewidth=2.6, color=PALETTE_NAVY, label="Total Folios")
    ax.plot(folios["month"], folios["equity_folios_crore"], marker="s", linewidth=2.0, color=PALETTE_BLUE, label="Equity Folios")
    ax.plot(folios["month"], folios["debt_folios_crore"], marker="^", linewidth=1.8, color=PALETTE_TEAL, label="Debt Folios")
    ax.plot(folios["month"], folios["hybrid_folios_crore"], marker="d", linewidth=1.8, color=PALETTE_AMBER, label="Hybrid Folios")
    for idx_m, text, offset in [(0, "13.26 Cr\n(Jan 2022)", (0.5, 1.8)), (11, "21.62 Cr\n(Oct 2024)", (-2.2, 2.0)), (20, "26.12 Cr\n(Dec 2025)", (-2.8, -3.4))]:
        x_val = idx_m
        y_val = float(folios.loc[idx_m, "total_folios_crore"])
        ax.annotate(text, xy=(x_val, y_val), xytext=(x_val + offset[0], y_val + offset[1]),
                    arrowprops=dict(arrowstyle="->", color=PALETTE_RED, lw=1.3), fontsize=9, fontweight="bold", color=PALETTE_RED)
    ax.set_xticks(range(0, len(folios), 2))
    ax.set_xticklabels(folios["month"].iloc[::2], rotation=30)
    ax.set_title("Industry Mutual Fund Folio Growth & Asset Mix (Jan 2022 – Dec 2025)", fontweight="bold", pad=12)
    ax.set_ylabel("Investor Folios (Crore)")
    ax.legend(loc="upper left")
    saved.append(_save(fig, "14_folio_count_growth.png", out_dir))

    # 15. NAV Return Correlation Matrix (10 Selected Funds)
    sel_nav = nav[nav["amfi_code"].isin(SELECTED_10_CODES)].merge(fm[["amfi_code", "scheme_name"]], on="amfi_code")
    sel_nav["short_name"] = sel_nav["scheme_name"].str.split(" - ").str[0]
    ret_pivot = sel_nav.pivot(index="nav_date", columns="short_name", values="daily_return").dropna()
    corr_mat = ret_pivot.corr()
    fig, ax = plt.subplots(figsize=(11, 8.8))
    sns.heatmap(corr_mat, annot=True, fmt=".2f", cmap="RdBu_r", center=0, vmin=-0.2, vmax=1.0, linewidths=0.5, ax=ax)
    ax.set_title("Pairwise Daily Return Correlation Across 10 Selected Funds", fontweight="bold", pad=12)
    ax.set_xlabel("")
    ax.set_ylabel("")
    plt.xticks(rotation=35, ha="right")
    saved.append(_save(fig, "15_nav_correlation_matrix.png", out_dir))

    # 16. Sector Allocation Donut Chart Across All Equity Funds
    sec_df = holdings.groupby("sector", as_index=False)["weight_pct"].sum().sort_values("weight_pct", ascending=False)
    top_8 = sec_df.head(8).copy()
    others_w = float(sec_df.iloc[8:]["weight_pct"].sum())
    donut_df = pd.concat([top_8, pd.DataFrame([{"sector": "Other Sectors (6)", "weight_pct": others_w}])], ignore_index=True)
    donut_df["share_pct"] = donut_df["weight_pct"] / donut_df["weight_pct"].sum() * 100

    fig, ax = plt.subplots(figsize=(9, 7))
    wedges, texts, autotexts = ax.pie(
        donut_df["share_pct"],
        labels=donut_df["sector"],
        autopct="%1.1f%%",
        pctdistance=0.78,
        startangle=140,
        colors=sns.color_palette("tab20", n_colors=len(donut_df)),
        wedgeprops=dict(width=0.42, edgecolor="white"),
    )
    ax.set_title("Aggregate Sector Allocation Across All 34 Equity Mutual Funds (Dec 2025)", fontweight="bold", pad=12)
    saved.append(_save(fig, "16_sector_allocation_donut.png", out_dir))

    print(f"Exported {len(saved)} PNG charts to {out_dir.relative_to(PROJECT_ROOT)}")
    return saved


if __name__ == "__main__":
    generate_all_charts()
