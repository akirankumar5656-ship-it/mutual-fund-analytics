"""Day 6 Advanced Analytics & Risk Metrics.

Computes:
1. Historical VaR (95%) and Conditional VaR (CVaR) for all 40 schemes
2. Rolling 90-day Sharpe Ratio for 5 key funds + chart export
3. Investor Cohort Analysis by first transaction year
4. SIP Continuity Analysis for investors with 6+ SIPs (at-risk gap > 35 days)
5. Portfolio Sector HHI Concentration across all 34 equity funds
"""

from __future__ import annotations

from pathlib import Path
from typing import Dict

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns

PROJECT_ROOT = Path(__file__).resolve().parent.parent
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
REPORTS_DIR = PROJECT_ROOT / "reports"
CHARTS_DIR = REPORTS_DIR / "charts"

ROLLING_SHARPE_5_CODES = [
    "148567",  # Mirae Asset Large Cap
    "125497",  # HDFC Top 100 Direct
    "119551",  # SBI Bluechip Regular
    "120504",  # ICICI Pru Bluechip Direct
    "100033",  # HDFC Mid-Cap Opportunities
]


def compute_var_cvar(returns_df: pd.DataFrame, fund_master: pd.DataFrame) -> pd.DataFrame:
    """Compute Historical 95% VaR (5th percentile) and CVaR for all 40 schemes."""
    rows = []
    for code, grp in returns_df.dropna(subset=["daily_return"]).groupby("amfi_code", sort=True):
        rets = grp["daily_return"].to_numpy(dtype=float)
        var_95 = float(np.percentile(rets, 5))
        tail = rets[rets <= var_95]
        cvar_95 = float(tail.mean()) if len(tail) > 0 else var_95
        var_10d = var_95 * np.sqrt(10)

        rows.append(
            {
                "amfi_code": code,
                "trading_days": int(len(rets)),
                "var_95_daily_pct": round(var_95 * 100, 4),
                "cvar_95_daily_pct": round(cvar_95 * 100, 4),
                "var_95_10day_pct": round(var_10d * 100, 4),
                "tail_breach_days": int(len(tail)),
                "worst_day_pct": round(float(rets.min()) * 100, 4),
            }
        )

    out = pd.DataFrame(rows)
    meta = fund_master[["amfi_code", "scheme_name", "fund_house", "category", "sub_category", "plan", "risk_category"]]
    out = meta.merge(out, on="amfi_code").sort_values("var_95_daily_pct", ascending=True).reset_index(drop=True)
    return out


def plot_rolling_sharpe(
    returns_df: pd.DataFrame,
    fund_master: pd.DataFrame,
    out_path: Path = REPORTS_DIR / "rolling_sharpe_chart.png",
) -> Path:
    """Compute and plot 90-day rolling Sharpe Ratio over time for 5 key funds."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    sns.set_theme(style="whitegrid", context="notebook")

    sub = returns_df[returns_df["amfi_code"].isin(ROLLING_SHARPE_5_CODES)].copy()
    sub = sub.merge(fund_master[["amfi_code", "scheme_name"]], on="amfi_code").sort_values(["amfi_code", "nav_date"])
    sub["rolling_sharpe_90d"] = sub.groupby("amfi_code")["daily_return"].transform(
        lambda s: (s.rolling(90).mean() / s.rolling(90).std()) * np.sqrt(252)
    )

    fig, ax = plt.subplots(figsize=(13.5, 6))
    palette = ["#0B3C5D", "#1D70B8", "#008080", "#E67E22", "#8E44AD"]
    for idx, code in enumerate(ROLLING_SHARPE_5_CODES):
        fgrp = sub[sub["amfi_code"] == code].dropna(subset=["rolling_sharpe_90d"])
        label = fgrp["scheme_name"].iloc[0].split(" - ")[0]
        ax.plot(fgrp["nav_date"], fgrp["rolling_sharpe_90d"], linewidth=1.8, color=palette[idx], label=label)

    ax.axhline(0, color="#C0392B", linestyle="--", linewidth=1.2, alpha=0.8, label="Zero Sharpe Threshold")
    ax.axhline(1.0, color="#27AE60", linestyle=":", linewidth=1.2, alpha=0.8, label="Sharpe = 1.0")
    ax.set_title("Rolling 90-Day Annualised Sharpe Ratio (5 Key Equity Funds, 2022–2026)", fontweight="bold", pad=12)
    ax.set_xlabel("Date")
    ax.set_ylabel("Rolling 90-Day Sharpe Ratio")
    ax.legend(loc="upper left", ncol=2, fontsize=9)
    fig.tight_layout()
    fig.savefig(out_path, dpi=180, bbox_inches="tight")
    plt.close(fig)
    return out_path


def compute_cohort_analysis(tx_df: pd.DataFrame, fund_master: pd.DataFrame) -> pd.DataFrame:
    """Group investors by first transaction year and summarise SIP, total invested, and top fund."""
    tx = tx_df.copy()
    first_tx = tx.groupby("investor_id", as_index=False)["transaction_date"].min().rename(
        columns={"transaction_date": "first_tx_date"}
    )
    first_tx["cohort_year"] = first_tx["first_tx_date"].dt.year
    tx = tx.merge(first_tx[["investor_id", "cohort_year"]], on="investor_id")
    tx = tx.merge(fund_master[["amfi_code", "scheme_name", "sub_category"]], on="amfi_code")

    rows = []
    for yr, grp in tx.groupby("cohort_year", sort=True):
        sip_grp = grp[grp["transaction_type"] == "SIP"]
        inflow_grp = grp[grp["transaction_type"].isin(["SIP", "Lumpsum"])]
        redemp_amt = float(grp.loc[grp["transaction_type"] == "Redemption", "amount_inr"].sum())
        total_invested = float(inflow_grp["amount_inr"].sum())

        top_fund_by_amt = (
            inflow_grp.groupby(["amfi_code", "scheme_name"], as_index=False)["amount_inr"]
            .sum()
            .sort_values("amount_inr", ascending=False)
            .iloc[0]
        )
        top_cat = inflow_grp.groupby("sub_category")["amount_inr"].sum().idxmax()

        rows.append(
            {
                "cohort_year": int(yr),
                "unique_investors": int(grp["investor_id"].nunique()),
                "total_transactions": int(len(grp)),
                "sip_transactions": int(len(sip_grp)),
                "avg_sip_amount_inr": round(float(sip_grp["amount_inr"].mean()), 2) if not sip_grp.empty else 0.0,
                "median_sip_amount_inr": round(float(sip_grp["amount_inr"].median()), 2) if not sip_grp.empty else 0.0,
                "total_invested_cr": round(total_invested / 1e7, 2),
                "total_redemption_cr": round(redemp_amt / 1e7, 2),
                "net_invested_cr": round((total_invested - redemp_amt) / 1e7, 2),
                "avg_invested_per_investor_inr": round(total_invested / grp["investor_id"].nunique(), 2),
                "top_fund_amfi_code": str(top_fund_by_amt["amfi_code"]),
                "top_fund_name": str(top_fund_by_amt["scheme_name"]),
                "top_sub_category": str(top_cat),
            }
        )

    return pd.DataFrame(rows)


def compute_sip_continuity(tx_df: pd.DataFrame) -> pd.DataFrame:
    """Compute average SIP gap (days) for investors with 6+ SIPs and flag gap > 35 days as at-risk."""
    sip = tx_df[tx_df["transaction_type"] == "SIP"].sort_values(["investor_id", "transaction_date"]).copy()
    sip_counts = sip.groupby("investor_id").size()
    eligible_ids = sip_counts[sip_counts >= 6].index
    sip_6p = sip[sip["investor_id"].isin(eligible_ids)].copy()
    sip_6p["gap_days"] = sip_6p.groupby("investor_id")["transaction_date"].diff().dt.days

    summary = (
        sip_6p.groupby("investor_id", as_index=False)
        .agg(
            sip_count=("transaction_date", "count"),
            first_sip_date=("transaction_date", "min"),
            last_sip_date=("transaction_date", "max"),
            avg_gap_days=("gap_days", "mean"),
            max_gap_days=("gap_days", "max"),
            total_sip_inr=("amount_inr", "sum"),
            state=("state", "first"),
            city_tier=("city_tier", "first"),
            age_group=("age_group", "first"),
        )
    )
    summary["avg_gap_days"] = summary["avg_gap_days"].round(2)
    summary["first_sip_date"] = summary["first_sip_date"].dt.strftime("%Y-%m-%d")
    summary["last_sip_date"] = summary["last_sip_date"].dt.strftime("%Y-%m-%d")
    summary["at_risk_flag"] = (summary["avg_gap_days"] > 35.0).astype(int)
    summary["continuity_status"] = np.where(summary["at_risk_flag"] == 1, "at-risk", "consistent")
    return summary.sort_values("avg_gap_days", ascending=False).reset_index(drop=True)


def compute_sector_hhi(holdings_df: pd.DataFrame, fund_master: pd.DataFrame) -> pd.DataFrame:
    """Compute Herfindahl-Hirschman Index (HHI) of sector weights for each equity fund."""
    sec_weights = holdings_df.groupby(["amfi_code", "sector"], as_index=False)["weight_pct"].sum()

    rows = []
    for code, grp in sec_weights.groupby("amfi_code", sort=True):
        grp = grp.sort_values("weight_pct", ascending=False)
        hhi = float((grp["weight_pct"] ** 2).sum())
        if hhi > 2500:
            concentration = "High (>2500)"
        elif hhi >= 1500:
            concentration = "Moderate (1500-2500)"
        else:
            concentration = "Diversified (<1500)"

        rows.append(
            {
                "amfi_code": code,
                "num_sectors": int(len(grp)),
                "top_sector": str(grp.iloc[0]["sector"]),
                "top_sector_weight_pct": round(float(grp.iloc[0]["weight_pct"]), 2),
                "sector_hhi": round(hhi, 2),
                "normalized_hhi": round(hhi / 10000.0, 4),
                "concentration_tier": concentration,
            }
        )

    hhi_df = pd.DataFrame(rows)
    meta = fund_master[["amfi_code", "scheme_name", "fund_house", "sub_category", "plan"]]
    return meta.merge(hhi_df, on="amfi_code").sort_values("sector_hhi", ascending=False).reset_index(drop=True)


def plot_sector_hhi(hhi_df: pd.DataFrame, out_path: Path = CHARTS_DIR / "17_sector_hhi_concentration.png") -> Path:
    """Plot Sector HHI concentration across all 34 equity funds."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    sns.set_theme(style="whitegrid", context="notebook")
    df = hhi_df.sort_values("sector_hhi", ascending=True).copy()
    df["short_label"] = df["scheme_name"].str.split(" - ").str[0] + " (" + df["plan"].str[0] + ")"

    colors = [
        "#C0392B" if v > 2500 else ("#E67E22" if v >= 1500 else "#1D70B8")
        for v in df["sector_hhi"]
    ]
    fig, ax = plt.subplots(figsize=(11.5, 9.5))
    ax.barh(df["short_label"], df["sector_hhi"], color=colors)
    ax.axvline(2500, color="#C0392B", linestyle="--", linewidth=1.4, label="High Concentration Threshold (2,500)")
    ax.axvline(1500, color="#1D70B8", linestyle=":", linewidth=1.4, label="Moderate Threshold (1,500)")
    ax.set_title("Equity Fund Portfolio Sector Concentration (Herfindahl-Hirschman Index)", fontweight="bold", pad=12)
    ax.set_xlabel("Sector HHI = Σ(sector_weight_pct²)")
    ax.legend(loc="lower right")
    fig.tight_layout()
    fig.savefig(out_path, dpi=180, bbox_inches="tight")
    plt.close(fig)
    return out_path


def run_advanced_analytics() -> Dict[str, pd.DataFrame]:
    """Execute all Day 6 analyses and write CSVs and charts."""
    returns_df = pd.read_csv(PROCESSED_DIR / "returns_computed.csv", dtype={"amfi_code": str}, parse_dates=["nav_date"])
    fund_master = pd.read_csv(PROCESSED_DIR / "clean_fund_master.csv", dtype={"amfi_code": str})
    tx_df = pd.read_csv(PROCESSED_DIR / "clean_transactions.csv", dtype={"amfi_code": str}, parse_dates=["transaction_date"])
    holdings_df = pd.read_csv(PROCESSED_DIR / "clean_portfolio_holdings.csv", dtype={"amfi_code": str})

    var_cvar = compute_var_cvar(returns_df, fund_master)
    rolling_chart = plot_rolling_sharpe(returns_df, fund_master)
    cohorts = compute_cohort_analysis(tx_df, fund_master)
    sip_cont = compute_sip_continuity(tx_df)
    hhi_df = compute_sector_hhi(holdings_df, fund_master)
    hhi_chart = plot_sector_hhi(hhi_df)

    var_cvar.to_csv(PROCESSED_DIR / "var_cvar_report.csv", index=False)
    cohorts.to_csv(PROCESSED_DIR / "cohort_analysis.csv", index=False)
    sip_cont.to_csv(PROCESSED_DIR / "sip_continuity.csv", index=False)
    hhi_df.to_csv(PROCESSED_DIR / "sector_hhi.csv", index=False)

    print(f"Saved rolling Sharpe chart -> {rolling_chart.relative_to(PROJECT_ROOT)}")
    print(f"Saved sector HHI chart -> {hhi_chart.relative_to(PROJECT_ROOT)}")
    print("\nTop 5 Highest Tail Risk (Most Negative 95% VaR):")
    print(var_cvar[["amfi_code", "scheme_name", "sub_category", "var_95_daily_pct", "cvar_95_daily_pct"]].head(5).to_string(index=False))
    print("\nCohort Summary:")
    print(cohorts.to_string(index=False))
    at_risk_cnt = int(sip_cont["at_risk_flag"].sum())
    print(f"\nSIP Continuity (6+ SIPs): {len(sip_cont)} investors | at-risk (gap > 35d): {at_risk_cnt} ({at_risk_cnt/len(sip_cont)*100:.2f}%)")
    print("\nTop 5 Most Sector-Concentrated Funds (HHI):")
    print(hhi_df[["amfi_code", "scheme_name", "top_sector", "top_sector_weight_pct", "sector_hhi", "concentration_tier"]].head(5).to_string(index=False))

    return {
        "var_cvar": var_cvar,
        "cohorts": cohorts,
        "sip_continuity": sip_cont,
        "sector_hhi": hhi_df,
    }


if __name__ == "__main__":
    run_advanced_analytics()
