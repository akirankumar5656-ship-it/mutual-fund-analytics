"""Bonus Challenges B3 & B4:
- B3: 5-Year Monte Carlo NAV Projection (GBM, 1,000 paths with percentile uncertainty bands)
- B4: Markowitz Efficient Frontier Portfolio Optimisation for 5 selected funds
"""

from __future__ import annotations

from pathlib import Path
from typing import Dict, List

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
from scipy.optimize import minimize

PROJECT_ROOT = Path(__file__).resolve().parent.parent
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
CHARTS_DIR = PROJECT_ROOT / "reports" / "charts"

TRADING_DAYS = 252
RISK_FREE_RATE = 0.065

DEFAULT_5_FUNDS: List[str] = [
    "148567",  # Mirae Asset Large Cap Fund - Regular - Growth
    "100033",  # HDFC Mid-Cap Opportunities Fund - Regular - Growth
    "120843",  # Kotak Flexicap Fund - Regular - Growth
    "119598",  # SBI Small Cap Fund - Regular Plan - Growth
    "120507",  # ICICI Pru Liquid Fund - Regular - Growth
]


def run_monte_carlo_5yr(
    scheme_code: str = "148567",
    n_sims: int = 1000,
    years: int = 5,
    seed: int = 42,
) -> pd.DataFrame:
    """Simulate 5-year daily NAV paths using Geometric Brownian Motion."""
    returns_df = pd.read_csv(PROCESSED_DIR / "returns_computed.csv", dtype={"amfi_code": str})
    fund_master = pd.read_csv(PROCESSED_DIR / "clean_fund_master.csv", dtype={"amfi_code": str})

    sub = returns_df[returns_df["amfi_code"] == scheme_code].dropna(subset=["daily_return"]).copy()
    scheme_name = fund_master.loc[fund_master["amfi_code"] == scheme_code, "scheme_name"].iloc[0]

    s0 = float(sub["nav"].iloc[-1])
    mu_daily = float(sub["daily_return"].mean())
    sigma_daily = float(sub["daily_return"].std(ddof=1))
    drift = mu_daily - 0.5 * (sigma_daily ** 2)

    n_steps = years * TRADING_DAYS
    rng = np.random.default_rng(seed)
    shocks = rng.normal(loc=drift, scale=sigma_daily, size=(n_steps, n_sims))

    paths = np.empty((n_steps + 1, n_sims), dtype=float)
    paths[0, :] = s0
    paths[1:, :] = s0 * np.exp(np.cumsum(shocks, axis=0))

    days = np.arange(n_steps + 1)
    summary = pd.DataFrame(
        {
            "trading_day": days,
            "year": np.round(days / TRADING_DAYS, 4),
            "p05": np.percentile(paths, 5, axis=1),
            "p25": np.percentile(paths, 25, axis=1),
            "p50_median": np.percentile(paths, 50, axis=1),
            "p75": np.percentile(paths, 75, axis=1),
            "p95": np.percentile(paths, 95, axis=1),
            "mean_nav": np.mean(paths, axis=1),
        }
    )
    summary.to_csv(PROCESSED_DIR / "monte_carlo_5yr.csv", index=False)

    sns.set_theme(style="whitegrid", context="notebook")
    fig, ax = plt.subplots(figsize=(12.5, 5.8))
    for j in range(min(40, n_sims)):
        ax.plot(summary["year"], paths[:, j], color="#85C1E9", alpha=0.22, linewidth=0.8)
    ax.fill_between(summary["year"], summary["p05"], summary["p95"], color="#2E86C1", alpha=0.16, label="5th–95th Percentile Band")
    ax.fill_between(summary["year"], summary["p25"], summary["p75"], color="#1D70B8", alpha=0.28, label="25th–75th Percentile Band")
    ax.plot(summary["year"], summary["p50_median"], color="#0B3C5D", linewidth=2.5, label=f"Median Projection (Year 5: ₹{summary['p50_median'].iloc[-1]:.1f})")

    ax.set_title(f"5-Year Monte Carlo NAV Projection ({n_sims:,} GBM Paths) — {scheme_name.split(' - ')[0]}", fontweight="bold", pad=12)
    ax.set_xlabel("Projection Horizon (Years)")
    ax.set_ylabel("Projected NAV (₹)")
    ax.legend(loc="upper left")
    CHARTS_DIR.mkdir(parents=True, exist_ok=True)
    fig.tight_layout()
    fig.savefig(CHARTS_DIR / "18_monte_carlo_5yr.png", dpi=180, bbox_inches="tight")
    plt.close(fig)

    print(
        f"[B3] Monte Carlo 5Y ({scheme_code}): Start=₹{s0:.2f} | "
        f"P05=₹{summary['p05'].iloc[-1]:.2f} | Median=₹{summary['p50_median'].iloc[-1]:.2f} | P95=₹{summary['p95'].iloc[-1]:.2f}"
    )
    return summary


def run_markowitz_frontier(
    fund_codes: List[str] | None = None,
    n_portfolios: int = 5000,
    seed: int = 42,
) -> Dict[str, pd.DataFrame]:
    """Compute Markowitz Efficient Frontier, Min-Variance, and Max-Sharpe portfolios."""
    codes = fund_codes or DEFAULT_5_FUNDS
    returns_df = pd.read_csv(PROCESSED_DIR / "returns_computed.csv", dtype={"amfi_code": str})
    fund_master = pd.read_csv(PROCESSED_DIR / "clean_fund_master.csv", dtype={"amfi_code": str})

    sub = returns_df[returns_df["amfi_code"].isin(codes)].dropna(subset=["daily_return"])
    pivot = sub.pivot(index="nav_date", columns="amfi_code", values="daily_return").dropna()
    pivot = pivot[codes]

    mu = pivot.mean().to_numpy() * TRADING_DAYS
    cov = pivot.cov().to_numpy() * TRADING_DAYS
    n_assets = len(codes)

    def port_stats(weights: np.ndarray) -> tuple[float, float, float]:
        """Return annualised return, volatility, and Sharpe ratio for a weight vector."""
        ret = float(weights @ mu)
        vol = float(np.sqrt(weights @ cov @ weights))
        sharpe = (ret - RISK_FREE_RATE) / vol if vol > 0 else 0.0
        return ret, vol, sharpe

    rng = np.random.default_rng(seed)
    sim_results = []
    for _ in range(n_portfolios):
        w = rng.random(n_assets)
        w /= w.sum()
        r, v, s = port_stats(w)
        sim_results.append((r * 100, v * 100, s))
    sim_df = pd.DataFrame(sim_results, columns=["return_pct", "volatility_pct", "sharpe"])

    bounds = tuple((0.0, 1.0) for _ in range(n_assets))
    constraints = ({"type": "eq", "fun": lambda w: np.sum(w) - 1.0},)
    w0 = np.full(n_assets, 1.0 / n_assets)

    opt_sharpe = minimize(lambda w: -port_stats(w)[2], w0, method="SLSQP", bounds=bounds, constraints=constraints)
    opt_minvar = minimize(lambda w: port_stats(w)[1], w0, method="SLSQP", bounds=bounds, constraints=constraints)

    max_sharpe_w = opt_sharpe.x
    min_var_w = opt_minvar.x
    ms_r, ms_v, ms_s = port_stats(max_sharpe_w)
    mv_r, mv_v, mv_s = port_stats(min_var_w)

    name_map = fund_master.set_index("amfi_code")["scheme_name"].to_dict()
    weights_df = pd.DataFrame(
        {
            "amfi_code": codes,
            "scheme_name": [name_map[c] for c in codes],
            "ann_return_pct": np.round(mu * 100, 2),
            "ann_vol_pct": np.round(np.sqrt(np.diag(cov)) * 100, 2),
            "max_sharpe_weight_pct": np.round(max_sharpe_w * 100, 2),
            "min_var_weight_pct": np.round(min_var_w * 100, 2),
        }
    )
    weights_df.to_csv(PROCESSED_DIR / "markowitz_weights.csv", index=False)

    sns.set_theme(style="whitegrid", context="notebook")
    fig, ax = plt.subplots(figsize=(11.5, 6.2))
    sc = ax.scatter(
        sim_df["volatility_pct"],
        sim_df["return_pct"],
        c=sim_df["sharpe"],
        cmap="viridis",
        alpha=0.55,
        s=14,
    )
    plt.colorbar(sc, ax=ax, label="Sharpe Ratio (Rf = 6.5%)")
    ax.scatter(ms_v * 100, ms_r * 100, marker="*", color="#E74C3C", s=340, edgecolor="black", label=f"Max Sharpe ({ms_s:.2f}: {ms_r*100:.1f}% ret, {ms_v*100:.1f}% vol)", zorder=5)
    ax.scatter(mv_v * 100, mv_r * 100, marker="D", color="#F39C12", s=140, edgecolor="black", label=f"Min Variance ({mv_s:.2f}: {mv_r*100:.1f}% ret, {mv_v*100:.1f}% vol)", zorder=5)

    offsets = [(-5, -14), (6, -12), (-10, 10), (6, 8), (-85, -12)]
    for idx, code in enumerate(codes):
        x_val = float(np.sqrt(cov[idx, idx]) * 100)
        y_val = float(mu[idx] * 100)
        ax.scatter(x_val, y_val, color="black", s=45, zorder=4)
        dx, dy = offsets[idx % len(offsets)]
        ax.annotate(
            name_map[code].split(" - ")[0],
            xy=(x_val, y_val),
            xytext=(dx, dy),
            textcoords="offset points",
            fontsize=8.2,
            bbox={"boxstyle": "round,pad=0.18", "fc": "white", "alpha": 0.75, "ec": "none"},
        )
    ax.set_xlim(-0.8, 28.5)

    ax.set_title("Markowitz Efficient Frontier (5 Selected Funds, 5,000 Simulated Portfolios)", fontweight="bold", pad=12)
    ax.set_xlabel("Annualised Volatility (%)")
    ax.set_ylabel("Annualised Expected Return (%)")
    ax.legend(loc="upper left", fontsize=8.5)
    fig.tight_layout()
    fig.savefig(CHARTS_DIR / "19_markowitz_frontier.png", dpi=180, bbox_inches="tight")
    plt.close(fig)

    print(f"[B4] Markowitz Max Sharpe={ms_s:.2f} (Ret={ms_r*100:.2f}%, Vol={ms_v*100:.2f}%) | MinVar Vol={mv_v*100:.2f}%")
    return {"weights": weights_df, "simulations": sim_df}


if __name__ == "__main__":
    run_monte_carlo_5yr()
    run_markowitz_frontier()
