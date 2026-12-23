"""Day 6 Simple Fund Recommendation Engine based on Investor Risk Appetite & Sharpe Ratio."""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Dict, List

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SCORECARD_PATH = PROJECT_ROOT / "data" / "processed" / "fund_scorecard.csv"

RISK_MAPPING: Dict[str, List[str]] = {
    "low": ["Low"],
    "moderate": ["Moderate"],
    "moderately high": ["Moderately High"],
    "high": ["High"],
    "very high": ["Very High"],
}


def recommend_funds(
    risk_appetite: str,
    top_n: int = 3,
    include_adjacent: bool = False,
    scorecard_path: Path = SCORECARD_PATH,
) -> pd.DataFrame:
    """Return top N funds ranked by Sharpe ratio within the matching risk_grade."""
    key = risk_appetite.strip().lower()
    if key not in RISK_MAPPING:
        raise ValueError(
            f"Unsupported risk appetite {risk_appetite!r}. Choose from: Low, Moderate, Moderately High, High, Very High."
        )

    allowed_grades = list(RISK_MAPPING[key])
    if include_adjacent:
        if key == "moderate":
            allowed_grades = ["Moderate", "Moderately High"]
        elif key == "high":
            allowed_grades = ["High", "Very High"]

    sc = pd.read_csv(scorecard_path, dtype={"amfi_code": str})
    filtered = sc[sc["risk_category"].isin(allowed_grades)].copy()
    filtered = filtered.sort_values(["sharpe_ratio", "composite_score"], ascending=[False, False]).head(top_n)

    cols = [
        "amfi_code",
        "scheme_name",
        "fund_house",
        "sub_category",
        "plan",
        "risk_category",
        "sharpe_ratio",
        "cagr_3yr_pct",
        "alpha_pct",
        "expense_ratio_pct",
        "max_drawdown_pct",
        "composite_score",
    ]
    out = filtered[cols].reset_index(drop=True)
    out.insert(0, "rec_rank", range(1, len(out) + 1))
    return out


def main() -> None:
    """CLI entrypoint to print top Sharpe-ranked mutual funds by risk appetite."""
    parser = argparse.ArgumentParser(description="Recommend top mutual funds by Sharpe ratio for a risk profile.")
    parser.add_argument(
        "--risk",
        default="ALL",
        help="Investor risk appetite: Low, Moderate, High (or ALL to print all three profiles).",
    )
    parser.add_argument("--top", type=int, default=3, help="Number of funds to recommend per risk profile.")
    parser.add_argument(
        "--include-adjacent",
        action="store_true",
        help="Include Moderately High under Moderate and Very High under High.",
    )
    args = parser.parse_args()

    profiles = ["Low", "Moderate", "High"] if args.risk.upper() == "ALL" else [args.risk]
    for profile in profiles:
        recs = recommend_funds(profile, top_n=args.top, include_adjacent=args.include_adjacent)
        print(f"\n=== Top {args.top} Fund Recommendations | Risk Appetite: {profile.title()} ===")
        print(recs.to_string(index=False))


if __name__ == "__main__":
    main()
