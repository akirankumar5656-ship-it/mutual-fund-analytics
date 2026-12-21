"""Day 4 Fund Performance & Risk Analytics Engine.

Computes daily returns, 1yr/3yr/full-period CAGR, Sharpe & Sortino ratios (Rf = 6.5%),
OLS Alpha & Beta vs Nifty 100, Maximum Drawdown with peak-to-trough date ranges,
Tracking Error vs Nifty 50 & Nifty 100, Composite Fund Scorecard (0-100), and
3-year benchmark comparison chart.
"""

from __future__ import annotations

from pathlib import Path
from typing import Dict

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.stats import linregress

PROJECT_ROOT = Path(__file__).resolve().parent.parent
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
REPORTS_DIR = PROJECT_ROOT / "reports"

TRADING_DAYS_PER_YEAR = 252
RISK_FREE_RATE_ANNUAL = 0.065  # 6.5% RBI repo rate proxy


def compute_daily_returns(nav_df: pd.DataFrame) -> pd.DataFrame:
    """Compute simple daily returns from NAV history for all schemes."""
    df = nav_df.copy()
    df["nav_date"] = pd.to_datetime(df["nav_date"])
    df = df.sort_values(["amfi_code", "nav_date"]).reset_index(drop=True)
    df["daily_return"] = df.groupby("amfi_code")["nav"].pct_change()
    return df


def compute_cagr_table(nav_df: pd.DataFrame, fund_master: pd.DataFrame, perf_df: pd.DataFrame) -> pd.DataFrame:
    """Compute 1yr, 3yr, and full-period (~4.56yr) CAGR plus 5yr check for all 40 funds."""
    rows = []
    for code, grp in nav_df.groupby("amfi_code", sort=True):
        grp = grp.sort_values("nav_date").reset_index(drop=True)
        n_obs = len(grp)
        n_ret_days = n_obs - 1
        nav_end = float(grp["nav"].iloc[-1])

        cagr_1yr = (nav_end / float(grp["nav"].iloc[-253])) ** (1.0 / 1.0) - 1.0 if n_obs > 252 else np.nan
        cagr_3yr = (nav_end / float(grp["nav"].iloc[-757])) ** (1.0 / 3.0) - 1.0 if n_obs > 756 else np.nan
        cagr_5yr = (nav_end / float(grp["nav"].iloc[-1261])) ** (1.0 / 5.0) - 1.0 if n_obs > 1260 else np.nan

        n_years_full = n_ret_days / TRADING_DAYS_PER_YEAR
        cagr_full = (nav_end / float(grp["nav"].iloc[0])) ** (1.0 / n_years_full) - 1.0

        rets = grp["daily_return"].dropna()
        ann_return = (1.0 + rets).prod() ** (TRADING_DAYS_PER_YEAR / len(rets)) - 1.0

        rows.append(
            {
                "amfi_code": code,
                "start_date": grp["nav_date"].iloc[0].strftime("%Y-%m-%d"),
                "end_date": grp["nav_date"].iloc[-1].strftime("%Y-%m-%d"),
                "trading_days": n_obs,
                "cagr_1yr_pct": round(cagr_1yr * 100, 2) if pd.notna(cagr_1yr) else np.nan,
                "cagr_3yr_pct": round(cagr_3yr * 100, 2) if pd.notna(cagr_3yr) else np.nan,
                "cagr_5yr_pct": round(cagr_5yr * 100, 2) if pd.notna(cagr_5yr) else np.nan,
                "cagr_full_period_pct": round(cagr_full * 100, 2),
                "full_period_years": round(n_years_full, 2),
                "annualised_return_pct": round(ann_return * 100, 2),
            }
        )

    cagr_df = pd.DataFrame(rows)
    meta = fund_master[["amfi_code", "scheme_name", "fund_house", "category", "sub_category", "plan", "expense_ratio_pct"]]
    perf_5yr = perf_df[["amfi_code", "return_5yr_pct"]].rename(columns={"return_5yr_pct": "reported_5yr_cagr_pct"})
    cagr_df = meta.merge(cagr_df, on="amfi_code").merge(perf_5yr, on="amfi_code")
    return cagr_df.sort_values("cagr_3yr_pct", ascending=False).reset_index(drop=True)


def compute_sharpe_sortino(nav_df: pd.DataFrame, rf_annual: float = RISK_FREE_RATE_ANNUAL) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Compute annualised Sharpe and Sortino ratios (Rf = 6.5%) for all 40 funds."""
    rf_daily = rf_annual / TRADING_DAYS_PER_YEAR
    sharpe_rows = []
    sortino_rows = []

    for code, grp in nav_df.groupby("amfi_code", sort=True):
        rets = grp["daily_return"].dropna()
        mean_ret = float(rets.mean())
        std_ret = float(rets.std(ddof=1))
        ann_ret_pct = mean_ret * TRADING_DAYS_PER_YEAR * 100
        ann_std_pct = std_ret * np.sqrt(TRADING_DAYS_PER_YEAR) * 100

        sharpe = ((mean_ret - rf_daily) / std_ret) * np.sqrt(TRADING_DAYS_PER_YEAR) if std_ret > 0 else np.nan

        neg_rets = rets[rets < 0]
        downside_std = float(neg_rets.std(ddof=1)) if len(neg_rets) > 1 else np.nan
        ann_downside_std_pct = downside_std * np.sqrt(TRADING_DAYS_PER_YEAR) * 100 if pd.notna(downside_std) else np.nan
        sortino = (
            ((mean_ret - rf_daily) / downside_std) * np.sqrt(TRADING_DAYS_PER_YEAR)
            if pd.notna(downside_std) and downside_std > 0
            else np.nan
        )

        sharpe_rows.append(
            {
                "amfi_code": code,
                "ann_mean_return_pct": round(ann_ret_pct, 2),
                "ann_std_dev_pct": round(ann_std_pct, 2),
                "sharpe_ratio": round(sharpe, 4),
            }
        )
        sortino_rows.append(
            {
                "amfi_code": code,
                "negative_return_days": int(len(neg_rets)),
                "ann_downside_std_pct": round(ann_downside_std_pct, 2) if pd.notna(ann_downside_std_pct) else np.nan,
                "sortino_ratio": round(sortino, 4) if pd.notna(sortino) else np.nan,
            }
        )

    sharpe_df = pd.DataFrame(sharpe_rows).sort_values("sharpe_ratio", ascending=False).reset_index(drop=True)
    sharpe_df["sharpe_rank"] = range(1, len(sharpe_df) + 1)

    sortino_df = pd.DataFrame(sortino_rows).sort_values("sortino_ratio", ascending=False).reset_index(drop=True)
    sortino_df["sortino_rank"] = range(1, len(sortino_df) + 1)
    return sharpe_df, sortino_df


def compute_alpha_beta(nav_df: pd.DataFrame, bm_df: pd.DataFrame, fund_master: pd.DataFrame) -> pd.DataFrame:
    """Regress fund daily returns on Nifty 100 daily returns (OLS) and compute tracking error."""
    bm = bm_df.copy()
    bm["date"] = pd.to_datetime(bm["date"])

    nifty100 = bm[bm["index_name"] == "NIFTY100"].sort_values("date").copy()
    nifty100["nifty100_ret"] = nifty100["close_value"].pct_change()

    nifty50 = bm[bm["index_name"] == "NIFTY50"].sort_values("date").copy()
    nifty50["nifty50_ret"] = nifty50["close_value"].pct_change()

    bm_rets = nifty100[["date", "nifty100_ret"]].merge(nifty50[["date", "nifty50_ret"]], on="date")

    rows = []
    for code, grp in nav_df.groupby("amfi_code", sort=True):
        merged = grp[["nav_date", "daily_return"]].merge(
            bm_rets, left_on="nav_date", right_on="date", how="inner"
        ).dropna(subset=["daily_return", "nifty100_ret", "nifty50_ret"])

        reg = linregress(merged["nifty100_ret"], merged["daily_return"])
        alpha_ann = float(reg.intercept) * TRADING_DAYS_PER_YEAR
        beta = float(reg.slope)

        te_100 = float((merged["daily_return"] - merged["nifty100_ret"]).std(ddof=1)) * np.sqrt(TRADING_DAYS_PER_YEAR)
        te_50 = float((merged["daily_return"] - merged["nifty50_ret"]).std(ddof=1)) * np.sqrt(TRADING_DAYS_PER_YEAR)

        rows.append(
            {
                "amfi_code": code,
                "alpha": round(alpha_ann, 4),
                "alpha_pct": round(alpha_ann * 100, 2),
                "beta": round(beta, 4),
                "r_squared": round(float(reg.rvalue) ** 2, 4),
                "p_value": round(float(reg.pvalue), 6),
                "tracking_error_nifty100_pct": round(te_100 * 100, 2),
                "tracking_error_nifty50_pct": round(te_50 * 100, 2),
            }
        )

    ab_df = pd.DataFrame(rows)
    ab_df = fund_master[["amfi_code", "scheme_name", "fund_house", "category", "sub_category", "plan"]].merge(
        ab_df, on="amfi_code"
    )
    return ab_df.sort_values("alpha_pct", ascending=False).reset_index(drop=True)


def compute_max_drawdown(nav_df: pd.DataFrame, fund_master: pd.DataFrame) -> pd.DataFrame:
    """Compute Maximum Drawdown and identify peak, trough, and recovery dates for each fund."""
    rows = []
    for code, grp in nav_df.groupby("amfi_code", sort=True):
        grp = grp.sort_values("nav_date").reset_index(drop=True)
        grp["running_max"] = grp["nav"].cummax()
        grp["drawdown"] = grp["nav"] / grp["running_max"] - 1.0

        trough_idx = int(grp["drawdown"].idxmin())
        trough_date = grp.loc[trough_idx, "nav_date"]
        trough_nav = float(grp.loc[trough_idx, "nav"])
        peak_nav = float(grp.loc[trough_idx, "running_max"])
        max_dd = float(grp.loc[trough_idx, "drawdown"])

        pre_trough = grp.loc[:trough_idx]
        peak_idx = int(pre_trough[pre_trough["nav"] == peak_nav].index[-1])
        peak_date = grp.loc[peak_idx, "nav_date"]

        post_trough = grp.loc[trough_idx + 1 :]
        rec_rows = post_trough[post_trough["nav"] >= peak_nav]
        if not rec_rows.empty:
            recovery_date = rec_rows.iloc[0]["nav_date"].strftime("%Y-%m-%d")
        else:
            recovery_date = "Not Recovered"

        rows.append(
            {
                "amfi_code": code,
                "max_drawdown_pct": round(max_dd * 100, 2),
                "peak_date": peak_date.strftime("%Y-%m-%d"),
                "trough_date": trough_date.strftime("%Y-%m-%d"),
                "recovery_date": recovery_date,
                "peak_to_trough_days": int((trough_date - peak_date).days),
                "peak_nav": round(peak_nav, 4),
                "trough_nav": round(trough_nav, 4),
            }
        )

    dd_df = pd.DataFrame(rows)
    dd_df = fund_master[["amfi_code", "scheme_name", "category", "sub_category", "plan"]].merge(dd_df, on="amfi_code")
    return dd_df.sort_values("max_drawdown_pct", ascending=True).reset_index(drop=True)


def build_fund_scorecard(
    fund_master: pd.DataFrame,
    cagr_df: pd.DataFrame,
    sharpe_df: pd.DataFrame,
    sortino_df: pd.DataFrame,
    ab_df: pd.DataFrame,
    dd_df: pd.DataFrame,
) -> pd.DataFrame:
    """Build 0-100 composite scorecard across all 40 funds."""
    sc = (
        fund_master[["amfi_code", "scheme_name", "fund_house", "category", "sub_category", "plan", "risk_category", "expense_ratio_pct"]]
        .merge(cagr_df[["amfi_code", "cagr_1yr_pct", "cagr_3yr_pct", "cagr_full_period_pct"]], on="amfi_code")
        .merge(sharpe_df[["amfi_code", "ann_std_dev_pct", "sharpe_ratio"]], on="amfi_code")
        .merge(sortino_df[["amfi_code", "sortino_ratio"]], on="amfi_code")
        .merge(ab_df[["amfi_code", "alpha_pct", "beta", "tracking_error_nifty100_pct", "tracking_error_nifty50_pct"]], on="amfi_code")
        .merge(dd_df[["amfi_code", "max_drawdown_pct", "peak_date", "trough_date"]], on="amfi_code")
    )

    # Percentile ranks on 0-100 scale (higher = better)
    sc["rank_3yr_return"] = sc["cagr_3yr_pct"].rank(pct=True, ascending=True) * 100.0
    sc["rank_sharpe"] = sc["sharpe_ratio"].rank(pct=True, ascending=True) * 100.0
    sc["rank_alpha"] = sc["alpha_pct"].rank(pct=True, ascending=True) * 100.0
    sc["rank_expense_inv"] = sc["expense_ratio_pct"].rank(pct=True, ascending=False) * 100.0
    # max_drawdown_pct is negative (e.g. -5% > -35% -> ascending=True gives smallest drawdown highest score)
    sc["rank_max_dd_inv"] = sc["max_drawdown_pct"].rank(pct=True, ascending=True) * 100.0

    sc["composite_score"] = (
        0.30 * sc["rank_3yr_return"]
        + 0.25 * sc["rank_sharpe"]
        + 0.20 * sc["rank_alpha"]
        + 0.15 * sc["rank_expense_inv"]
        + 0.10 * sc["rank_max_dd_inv"]
    ).round(2)

    sc = sc.sort_values("composite_score", ascending=False).reset_index(drop=True)
    sc.insert(0, "overall_rank", range(1, len(sc) + 1))
    return sc


def plot_benchmark_comparison(
    nav_df: pd.DataFrame, bm_df: pd.DataFrame, scorecard_df: pd.DataFrame, out_path: Path = REPORTS_DIR / "benchmark_chart.png"
) -> Path:
    """Plot top 5 funds vs Nifty 50 and Nifty 100 over the trailing 3 years (base 100)."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    top5 = scorecard_df.head(5).copy()
    top5_codes = top5["amfi_code"].tolist()

    bm = bm_df.copy()
    bm["date"] = pd.to_datetime(bm["date"])

    all_dates = sorted(nav_df["nav_date"].unique())
    start_3yr = all_dates[-757]  # 756 trading-day horizon (~3 years)

    nav_3yr = nav_df[(nav_df["amfi_code"].isin(top5_codes)) & (nav_df["nav_date"] >= start_3yr)].copy()
    bm_3yr = bm[(bm["index_name"].isin(["NIFTY50", "NIFTY100"])) & (bm["date"] >= start_3yr)].copy()

    fig, (ax1, ax2) = plt.subplots(
        1, 2, figsize=(16, 6.5), gridspec_kw={"width_ratios": [2.2, 1.0]}
    )
    plt.style.use("seaborn-v0_8-whitegrid")

    colors = ["#0B3C5D", "#1D70B8", "#008080", "#E67E22", "#8E44AD"]
    for idx, row in top5.iterrows():
        code = row["amfi_code"]
        sub = nav_3yr[nav_3yr["amfi_code"] == code].sort_values("nav_date")
        base_nav = float(sub["nav"].iloc[0])
        indexed = (sub["nav"] / base_nav) * 100.0
        short_name = row["scheme_name"].split(" - ")[0]
        ax1.plot(
            sub["nav_date"],
            indexed,
            linewidth=2.1,
            color=colors[idx],
            label=f"#{row['overall_rank']} {short_name} ({row['cagr_3yr_pct']:.1f}% CAGR)",
        )

    for idx_name, style, color in [("NIFTY50", "--", "#2C3E50"), ("NIFTY100", "-.", "#C0392B")]:
        bsub = bm_3yr[bm_3yr["index_name"] == idx_name].sort_values("date")
        base_val = float(bsub["close_value"].iloc[0])
        ax1.plot(
            bsub["date"],
            (bsub["close_value"] / base_val) * 100.0,
            linestyle=style,
            linewidth=2.2,
            color=color,
            label=f"Benchmark: {idx_name}",
        )

    ax1.set_title("3-Year Cumulative Growth: Top 5 Scored Funds vs Nifty 50 & Nifty 100 (Base = 100)", fontsize=12, fontweight="bold", pad=12)
    ax1.set_xlabel("Date", fontsize=10)
    ax1.set_ylabel("Indexed Value (Start = 100)", fontsize=10)
    ax1.legend(loc="upper left", fontsize=8.5, frameon=True)
    ax1.grid(True, alpha=0.35)

    # Right panel: 3Y Tracking Error vs Nifty 50 & Nifty 100 for Top 5 Funds
    y_pos = np.arange(len(top5))
    labels = [f"#{r['overall_rank']} {r['scheme_name'].split(' - ')[0]}" for _, r in top5.iterrows()]
    h = 0.35
    ax2.barh(y_pos - h / 2, top5["tracking_error_nifty100_pct"], height=h, color="#1D70B8", label="vs NIFTY 100")
    ax2.barh(y_pos + h / 2, top5["tracking_error_nifty50_pct"], height=h, color="#7F8C8D", label="vs NIFTY 50")
    ax2.set_yticks(y_pos)
    ax2.set_yticklabels(labels, fontsize=9)
    ax2.invert_yaxis()
    max_te = float(
        max(
            top5["tracking_error_nifty100_pct"].max(),
            top5["tracking_error_nifty50_pct"].max(),
        )
    )
    ax2.set_xlim(0, max_te * 1.2)
    ax2.set_xlabel("Annualised Tracking Error (%)", fontsize=10)
    ax2.set_title("Tracking Error vs Benchmarks", fontsize=12, fontweight="bold", pad=26)
    ax2.legend(loc="lower center", bbox_to_anchor=(0.5, 1.01), ncol=2, fontsize=8.5, frameon=False)
    ax2.grid(True, axis="x", alpha=0.35)

    for i, (_, r) in enumerate(top5.iterrows()):
        ax2.text(r["tracking_error_nifty100_pct"] + 0.25, i - h / 2, f"{r['tracking_error_nifty100_pct']:.1f}%", va="center", fontsize=8)
        ax2.text(r["tracking_error_nifty50_pct"] + 0.25, i + h / 2, f"{r['tracking_error_nifty50_pct']:.1f}%", va="center", fontsize=8)

    fig.tight_layout()
    fig.savefig(out_path, dpi=180, bbox_inches="tight")
    plt.close(fig)
    return out_path


def run_performance_analytics() -> Dict[str, pd.DataFrame]:
    """Execute full Day 4 analytics pipeline and save all output CSVs and chart."""
    nav_raw = pd.read_csv(PROCESSED_DIR / "clean_nav.csv", dtype={"amfi_code": str})
    fund_master = pd.read_csv(PROCESSED_DIR / "clean_fund_master.csv", dtype={"amfi_code": str})
    bm_df = pd.read_csv(PROCESSED_DIR / "clean_benchmark_indices.csv")
    perf_df = pd.read_csv(PROCESSED_DIR / "clean_performance.csv", dtype={"amfi_code": str})

    returns_df = compute_daily_returns(nav_raw)
    cagr_df = compute_cagr_table(returns_df, fund_master, perf_df)
    sharpe_df, sortino_df = compute_sharpe_sortino(returns_df)
    ab_df = compute_alpha_beta(returns_df, bm_df, fund_master)
    dd_df = compute_max_drawdown(returns_df, fund_master)
    scorecard_df = build_fund_scorecard(fund_master, cagr_df, sharpe_df, sortino_df, ab_df, dd_df)

    # Export CSV deliverables
    returns_out = returns_df.copy()
    returns_out["nav_date"] = returns_out["nav_date"].dt.strftime("%Y-%m-%d")
    returns_out.to_csv(PROCESSED_DIR / "returns_computed.csv", index=False)
    cagr_df.to_csv(PROCESSED_DIR / "cagr_report.csv", index=False)
    sharpe_df.to_csv(PROCESSED_DIR / "sharpe_values.csv", index=False)
    sortino_df.to_csv(PROCESSED_DIR / "sortino_values.csv", index=False)
    ab_df.to_csv(PROCESSED_DIR / "alpha_beta.csv", index=False)
    dd_df.to_csv(PROCESSED_DIR / "max_drawdown.csv", index=False)
    scorecard_df.to_csv(PROCESSED_DIR / "fund_scorecard.csv", index=False)

    chart_path = plot_benchmark_comparison(returns_df, bm_df, scorecard_df)
    print(f"Saved benchmark comparison chart -> {chart_path.relative_to(PROJECT_ROOT)}")
    print("\nTop 10 Funds by Composite Scorecard:")
    cols = [
        "overall_rank",
        "amfi_code",
        "scheme_name",
        "sub_category",
        "cagr_3yr_pct",
        "sharpe_ratio",
        "alpha_pct",
        "expense_ratio_pct",
        "max_drawdown_pct",
        "composite_score",
    ]
    print(scorecard_df[cols].head(10).to_string(index=False))

    return {
        "returns": returns_df,
        "cagr": cagr_df,
        "sharpe": sharpe_df,
        "sortino": sortino_df,
        "alpha_beta": ab_df,
        "max_drawdown": dd_df,
        "scorecard": scorecard_df,
    }


if __name__ == "__main__":
    run_performance_analytics()
