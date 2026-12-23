"""Day 1 data ingestion, profiling, fund master exploration, and AMFI code validation."""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Dict, List, Tuple

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent.parent
RAW_DATA_DIR = PROJECT_ROOT / "data" / "raw"
REPORTS_DIR = PROJECT_ROOT / "reports"

PROVIDED_DATASETS: List[str] = [
    "01_fund_master.csv",
    "02_nav_history.csv",
    "03_aum_by_fund_house.csv",
    "04_monthly_sip_inflows.csv",
    "05_category_inflows.csv",
    "06_industry_folio_count.csv",
    "07_scheme_performance.csv",
    "08_investor_transactions.csv",
    "09_portfolio_holdings.csv",
    "10_benchmark_indices.csv",
]


def detect_anomalies(name: str, df: pd.DataFrame) -> List[str]:
    """Identify common data quality anomalies in a loaded DataFrame."""
    notes: List[str] = []

    null_counts = df.isnull().sum()
    cols_with_nulls = null_counts[null_counts > 0]
    if not cols_with_nulls.empty:
        null_str = ", ".join(f"{col}: {cnt}" for col, cnt in cols_with_nulls.items())
        notes.append(f"Missing values -> {null_str}")

    dup_count = int(df.duplicated().sum())
    if dup_count > 0:
        notes.append(f"Exact duplicate rows: {dup_count}")

    if "nav" in df.columns:
        bad_nav = df[pd.to_numeric(df["nav"], errors="coerce") <= 0]
        if not bad_nav.empty:
            notes.append(f"Non-positive NAV values: {len(bad_nav)}")

    if "amount_inr" in df.columns:
        bad_amt = df[pd.to_numeric(df["amount_inr"], errors="coerce") <= 0]
        if not bad_amt.empty:
            notes.append(f"Non-positive transaction amounts: {len(bad_amt)}")

    if "expense_ratio_pct" in df.columns:
        er = pd.to_numeric(df["expense_ratio_pct"], errors="coerce")
        out_of_range = df[(er < 0) | (er > 3.0)]
        if not out_of_range.empty:
            notes.append(f"Expense ratio outside [0, 3.0]%: {len(out_of_range)}")

    for col in df.columns:
        if "date" in col.lower() and df[col].dtype == object:
            parsed = pd.to_datetime(df[col], errors="coerce")
            unparseable = int(parsed.isna().sum() - df[col].isna().sum())
            if unparseable > 0:
                notes.append(f"Unparseable dates in '{col}': {unparseable}")

    if not notes:
        notes.append("No obvious structural anomalies detected.")
    return notes


def load_all_datasets(
    raw_dir: Path = RAW_DATA_DIR, allow_partial: bool = False
) -> Tuple[Dict[str, pd.DataFrame], List[str]]:
    """Load provided CSV datasets and print shape, dtypes, head, and anomalies."""
    missing = [fname for fname in PROVIDED_DATASETS if not (raw_dir / fname).exists()]
    if missing and not allow_partial:
        raise FileNotFoundError(
            f"Missing {len(missing)} provided CSV dataset(s) in {raw_dir}: {', '.join(missing)}"
        )

    datasets: Dict[str, pd.DataFrame] = {}
    for fname in PROVIDED_DATASETS:
        fpath = raw_dir / fname
        if not fpath.exists():
            print("=" * 80)
            print(f"DATASET: {fname} [MISSING]")
            continue

        df = pd.read_csv(fpath)
        datasets[fname] = df

        print("=" * 80)
        print(f"DATASET: {fname}")
        print(f"Shape: {df.shape}")
        print("\nDtypes:")
        print(df.dtypes)
        print("\nHead(5):")
        print(df.head())
        print("\nAnomalies:")
        for note in detect_anomalies(fname, df):
            print(f"  - {note}")

    return datasets, missing


def explore_fund_master(fund_master: pd.DataFrame) -> List[str]:
    """Print and return summary lines exploring 01_fund_master.csv."""
    lines: List[str] = ["\n=== FUND MASTER EXPLORATION ==="]
    lines.append(f"Total schemes: {len(fund_master)}")

    if "amfi_code" in fund_master.columns:
        codes = fund_master["amfi_code"].astype(str).str.strip()
        lengths = codes.str.len().value_counts().to_dict()
        lines.append(f"AMFI code count: {codes.nunique()} unique | digit lengths: {lengths}")
        lines.append(f"Sample AMFI codes: {codes.head(10).tolist()}")

    explore_cols = [
        ("fund_house", "Unique Fund Houses"),
        ("category", "Unique Categories"),
        ("sub_category", "Unique Sub-Categories"),
        ("risk_category", "Unique Risk Grades (risk_category)"),
        ("risk_grade", "Unique Risk Grades (risk_grade)"),
        ("plan", "Plans"),
        ("sebi_category_code", "SEBI Category Codes"),
    ]
    for col, label in explore_cols:
        if col in fund_master.columns:
            uniq = sorted(fund_master[col].dropna().astype(str).unique().tolist())
            lines.append(f"{label} ({len(uniq)}): {uniq}")

    output = "\n".join(lines)
    print(output)
    return lines


def validate_amfi_codes(datasets: Dict[str, pd.DataFrame], missing: List[str] | None = None) -> List[str]:
    """Validate that every AMFI code in fund_master exists across linked tables."""
    lines: List[str] = ["\n=== AMFI CODE VALIDATION & DATA QUALITY SUMMARY ==="]
    if missing:
        lines.append(f"WARNING - Missing CSV datasets ({len(missing)}): {missing}")

    fund_master = datasets["01_fund_master.csv"]
    master_codes = set(fund_master["amfi_code"].astype(str).str.strip())
    lines.append(f"fund_master unique AMFI codes: {len(master_codes)}")

    nav_history = datasets.get("02_nav_history.csv")
    if nav_history is not None:
        nav_codes = set(nav_history["amfi_code"].astype(str).str.strip())
        missing_in_nav = sorted(master_codes - nav_codes)
        extra_in_nav = sorted(nav_codes - master_codes)
        lines.append(f"nav_history unique AMFI codes: {len(nav_codes)}")
        lines.append(f"Codes in fund_master missing from nav_history: {len(missing_in_nav)} -> {missing_in_nav}")
        lines.append(f"Extra codes in nav_history not in fund_master: {len(extra_in_nav)} -> {extra_in_nav}")
    else:
        lines.append("02_nav_history.csv is MISSING: cannot validate fund_master against nav_history yet.")

    for table_name in [
        "07_scheme_performance.csv",
        "08_investor_transactions.csv",
        "09_portfolio_holdings.csv",
    ]:
        df = datasets.get(table_name)
        if df is not None and "amfi_code" in df.columns:
            t_codes = set(df["amfi_code"].astype(str).str.strip())
            orphan_codes = sorted(t_codes - master_codes)
            unmatched_master = sorted(master_codes - t_codes)
            lines.append(
                f"{table_name}: {len(t_codes)} unique codes | "
                f"orphan codes not in master={len(orphan_codes)} | "
                f"master codes absent={len(unmatched_master)} -> {unmatched_master}"
            )
        elif df is None:
            lines.append(f"{table_name}: MISSING (skipped AMFI code check)")

    lines.append("\nDataset Anomalies Overview:")
    for fname, df in datasets.items():
        anomalies = detect_anomalies(fname, df)
        lines.append(f"  {fname} ({df.shape[0]}x{df.shape[1]}): {'; '.join(anomalies)}")

    output = "\n".join(lines)
    print(output)
    return lines


def main() -> None:
    """CLI entrypoint to profile datasets, explore fund master, and validate AMFI codes."""
    parser = argparse.ArgumentParser(description="Ingest and validate Bluestock MF CSV datasets.")
    parser.add_argument(
        "--allow-partial",
        action="store_true",
        help="Profile available datasets even if some of the 10 CSVs are missing.",
    )
    args = parser.parse_args()

    datasets, missing = load_all_datasets(allow_partial=args.allow_partial)
    fm_lines = explore_fund_master(datasets["01_fund_master.csv"])
    val_lines = validate_amfi_codes(datasets, missing=missing)

    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    report_path = REPORTS_DIR / "day1_data_quality_summary.txt"
    report_path.write_text("\n".join(fm_lines + ["\n"] + val_lines), encoding="utf-8")
    print(f"\nSaved data quality summary to {report_path}")


if __name__ == "__main__":
    main()
