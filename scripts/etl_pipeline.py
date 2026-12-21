"""Day 2 ETL Pipeline: Clean all 10 raw CSVs and load the SQLite star schema."""

from __future__ import annotations

import re
import sqlite3
from pathlib import Path
from typing import Dict, Tuple

import pandas as pd
from sqlalchemy import create_engine, event, text

PROJECT_ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = PROJECT_ROOT / "data" / "raw"
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
DB_PATH = PROJECT_ROOT / "db" / "bluestock_mf.db"
SCHEMA_PATH = PROJECT_ROOT / "sql" / "schema.sql"

VALID_TX_TYPES = {"sip": "SIP", "lumpsum": "Lumpsum", "redemption": "Redemption"}
VALID_KYC = {"verified": "Verified", "pending": "Pending"}
VALID_TIERS = {"t30": "T30", "b30": "B30"}


def _strip_object_cols(df: pd.DataFrame) -> pd.DataFrame:
    """Trim leading/trailing whitespace from all string/object columns."""
    out = df.copy()
    for col in out.select_dtypes(include=["object", "string"]).columns:
        out[col] = out[col].astype(str).str.strip()
    return out


def clean_fund_master(raw_dir: Path = RAW_DIR) -> pd.DataFrame:
    """Clean 01_fund_master.csv."""
    df = pd.read_csv(raw_dir / "01_fund_master.csv", dtype={"amfi_code": str})
    df = _strip_object_cols(df)
    df["launch_date"] = pd.to_datetime(df["launch_date"], errors="raise").dt.strftime("%Y-%m-%d")
    for col in ["expense_ratio_pct", "exit_load_pct"]:
        df[col] = pd.to_numeric(df[col], errors="raise")
    for col in ["min_sip_amount", "min_lumpsum_amount"]:
        df[col] = pd.to_numeric(df[col], errors="raise").astype(int)
    df = df.drop_duplicates(subset=["amfi_code"]).sort_values("amfi_code").reset_index(drop=True)
    return df


def clean_nav_history(raw_dir: Path = RAW_DIR) -> pd.DataFrame:
    """Clean 02_nav_history.csv: datetime parse, sort, holiday ffill, dedup, NAV > 0."""
    df = pd.read_csv(raw_dir / "02_nav_history.csv", dtype={"amfi_code": str})
    df["amfi_code"] = df["amfi_code"].str.strip()
    df["date"] = pd.to_datetime(df["date"], errors="raise")
    df["nav"] = pd.to_numeric(df["nav"], errors="coerce")

    # Remove invalid or non-positive NAVs and duplicates
    df = df[df["nav"] > 0].copy()
    df = df.sort_values(["amfi_code", "date"]).drop_duplicates(subset=["amfi_code", "date"], keep="last")

    # Reindex each scheme to full business-day calendar to forward-fill any holiday gaps
    min_dt, max_dt = df["date"].min(), df["date"].max()
    b_days = pd.bdate_range(start=min_dt, end=max_dt)

    filled_frames = []
    for code, grp in df.groupby("amfi_code", sort=True):
        reindexed = grp.set_index("date").reindex(b_days)
        reindexed["amfi_code"] = code
        reindexed["nav"] = reindexed["nav"].ffill()
        reindexed = reindexed.dropna(subset=["nav"])
        reindexed["daily_return"] = reindexed["nav"].pct_change().round(6)
        reindexed = reindexed.reset_index().rename(columns={"index": "nav_date"})
        filled_frames.append(reindexed)

    clean_df = pd.concat(filled_frames, ignore_index=True)
    clean_df = clean_df[clean_df["nav"] > 0].copy()
    clean_df["nav_date"] = clean_df["nav_date"].dt.strftime("%Y-%m-%d")
    return clean_df[["amfi_code", "nav_date", "nav", "daily_return"]]


def clean_aum_by_fund_house(raw_dir: Path = RAW_DIR) -> pd.DataFrame:
    """Clean 03_aum_by_fund_house.csv."""
    df = pd.read_csv(raw_dir / "03_aum_by_fund_house.csv")
    df = _strip_object_cols(df)
    df["date"] = pd.to_datetime(df["date"], errors="raise").dt.strftime("%Y-%m-%d")
    df["aum_lakh_crore"] = pd.to_numeric(df["aum_lakh_crore"], errors="raise")
    df["aum_crore"] = pd.to_numeric(df["aum_crore"], errors="raise").astype(int)
    df["num_schemes"] = pd.to_numeric(df["num_schemes"], errors="raise").astype(int)
    df = df[(df["aum_lakh_crore"] > 0) & (df["aum_crore"] > 0) & (df["num_schemes"] > 0)]
    df = df.drop_duplicates(subset=["date", "fund_house"]).sort_values(["date", "fund_house"]).reset_index(drop=True)
    return df


def clean_monthly_sip_inflows(raw_dir: Path = RAW_DIR) -> pd.DataFrame:
    """Clean 04_monthly_sip_inflows.csv and flag registration spikes."""
    df = pd.read_csv(raw_dir / "04_monthly_sip_inflows.csv")
    df["month"] = pd.to_datetime(df["month"].astype(str).str.strip(), format="%Y-%m").dt.strftime("%Y-%m")
    df["sip_inflow_crore"] = pd.to_numeric(df["sip_inflow_crore"], errors="raise").astype(int)
    for col in ["active_sip_accounts_crore", "new_sip_accounts_lakh", "sip_aum_lakh_crore", "yoy_growth_pct"]:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    df = df.drop_duplicates(subset=["month"]).sort_values("month").reset_index(drop=True)
    df["is_new_sip_spike"] = (df["new_sip_accounts_lakh"] > 20.0).astype(int)
    return df


def clean_category_inflows(raw_dir: Path = RAW_DIR) -> pd.DataFrame:
    """Clean 05_category_inflows.csv."""
    df = pd.read_csv(raw_dir / "05_category_inflows.csv")
    df = _strip_object_cols(df)
    df["month"] = pd.to_datetime(df["month"], format="%Y-%m").dt.strftime("%Y-%m")
    df["net_inflow_crore"] = pd.to_numeric(df["net_inflow_crore"], errors="raise")
    df = df.drop_duplicates(subset=["month", "category"]).sort_values(["month", "category"]).reset_index(drop=True)
    return df


def clean_industry_folio_count(raw_dir: Path = RAW_DIR) -> pd.DataFrame:
    """Clean 06_industry_folio_count.csv."""
    df = pd.read_csv(raw_dir / "06_industry_folio_count.csv")
    df["month"] = pd.to_datetime(df["month"].astype(str).str.strip(), format="%Y-%m").dt.strftime("%Y-%m")
    num_cols = [
        "total_folios_crore",
        "equity_folios_crore",
        "debt_folios_crore",
        "hybrid_folios_crore",
        "others_folios_crore",
    ]
    for col in num_cols:
        df[col] = pd.to_numeric(df[col], errors="raise")
    df = df.drop_duplicates(subset=["month"]).sort_values("month").reset_index(drop=True)
    return df


def clean_scheme_performance(raw_dir: Path = RAW_DIR) -> pd.DataFrame:
    """Clean 07_scheme_performance.csv: numeric checks, expense ratio range, anomaly flags."""
    df = pd.read_csv(raw_dir / "07_scheme_performance.csv", dtype={"amfi_code": str})
    df = _strip_object_cols(df)

    float_cols = [
        "return_1yr_pct",
        "return_3yr_pct",
        "return_5yr_pct",
        "benchmark_3yr_pct",
        "alpha",
        "beta",
        "sharpe_ratio",
        "sortino_ratio",
        "std_dev_ann_pct",
        "max_drawdown_pct",
        "aum_crore",
        "expense_ratio_pct",
    ]
    for col in float_cols:
        df[col] = pd.to_numeric(df[col], errors="raise")
    df["morningstar_rating"] = pd.to_numeric(df["morningstar_rating"], errors="raise").astype(int)

    df["is_negative_sharpe"] = (df["sharpe_ratio"] < 0).astype(int)
    df["is_expense_out_of_range"] = (~df["expense_ratio_pct"].between(0.1, 2.5)).astype(int)
    df["is_high_sharpe_outlier"] = (df["sharpe_ratio"] > 3.0).astype(int)

    df = df.drop_duplicates(subset=["amfi_code"]).sort_values("amfi_code").reset_index(drop=True)
    return df


def _standardise_tx_type(val: str) -> str:
    cleaned = re.sub(r"[^a-z]", "", str(val).lower())
    if cleaned in VALID_TX_TYPES:
        return VALID_TX_TYPES[cleaned]
    if "sip" in cleaned:
        return "SIP"
    if "lump" in cleaned:
        return "Lumpsum"
    if "redemp" in cleaned or "redeem" in cleaned:
        return "Redemption"
    raise ValueError(f"Unexpected transaction_type: {val!r}")


def clean_investor_transactions(raw_dir: Path = RAW_DIR) -> pd.DataFrame:
    """Clean 08_investor_transactions.csv: enums, amount > 0, date format, KYC status."""
    df = pd.read_csv(raw_dir / "08_investor_transactions.csv", dtype={"amfi_code": str})
    df = _strip_object_cols(df)

    df["transaction_date"] = pd.to_datetime(df["transaction_date"], errors="raise").dt.strftime("%Y-%m-%d")
    df["transaction_type"] = df["transaction_type"].map(_standardise_tx_type)
    df["amount_inr"] = pd.to_numeric(df["amount_inr"], errors="coerce")
    df = df[df["amount_inr"] > 0].copy()

    df["annual_income_lakh"] = pd.to_numeric(df["annual_income_lakh"], errors="raise")
    df["kyc_status"] = df["kyc_status"].str.lower().map(VALID_KYC)
    if df["kyc_status"].isna().any():
        raise ValueError("Invalid kyc_status values found after enum mapping.")

    df["city_tier"] = df["city_tier"].str.lower().map(VALID_TIERS)
    if df["city_tier"].isna().any():
        raise ValueError("Invalid city_tier values found after enum mapping.")

    df = df.drop_duplicates().sort_values(["transaction_date", "investor_id", "amfi_code"]).reset_index(drop=True)
    df.insert(0, "tx_id", range(1, len(df) + 1))
    return df


def clean_portfolio_holdings(raw_dir: Path = RAW_DIR) -> pd.DataFrame:
    """Clean 09_portfolio_holdings.csv."""
    df = pd.read_csv(raw_dir / "09_portfolio_holdings.csv", dtype={"amfi_code": str})
    df = _strip_object_cols(df)
    df["portfolio_date"] = pd.to_datetime(df["portfolio_date"], errors="raise").dt.strftime("%Y-%m-%d")
    for col in ["weight_pct", "market_value_cr", "current_price_inr"]:
        df[col] = pd.to_numeric(df[col], errors="raise")
    df = df[(df["weight_pct"] > 0) & (df["market_value_cr"] > 0) & (df["current_price_inr"] > 0)]
    df = (
        df.drop_duplicates(subset=["amfi_code", "stock_symbol", "portfolio_date"])
        .sort_values(["amfi_code", "weight_pct"], ascending=[True, False])
        .reset_index(drop=True)
    )
    return df


def clean_benchmark_indices(raw_dir: Path = RAW_DIR) -> pd.DataFrame:
    """Clean 10_benchmark_indices.csv."""
    df = pd.read_csv(raw_dir / "10_benchmark_indices.csv")
    df = _strip_object_cols(df)
    df["date"] = pd.to_datetime(df["date"], errors="raise").dt.strftime("%Y-%m-%d")
    df["close_value"] = pd.to_numeric(df["close_value"], errors="raise")
    df = df[df["close_value"] > 0]
    df = df.drop_duplicates(subset=["date", "index_name"]).sort_values(["index_name", "date"]).reset_index(drop=True)
    return df


def build_dim_date(*date_series: pd.Series) -> pd.DataFrame:
    """Build calendar date dimension covering all dates present across fact tables."""
    all_dates = pd.concat([pd.to_datetime(s) for s in date_series], ignore_index=True)
    start_dt = min(all_dates.min(), pd.Timestamp("2022-01-01"))
    end_dt = max(all_dates.max(), pd.Timestamp("2026-05-31"))
    cal = pd.date_range(start=start_dt, end=end_dt, freq="D")

    dim_date = pd.DataFrame({"dt": cal})
    dim_date["date"] = dim_date["dt"].dt.strftime("%Y-%m-%d")
    dim_date["date_id"] = dim_date["dt"].dt.strftime("%Y%m%d").astype(int)
    dim_date["year"] = dim_date["dt"].dt.year
    dim_date["month"] = dim_date["dt"].dt.month
    dim_date["month_str"] = dim_date["dt"].dt.strftime("%Y-%m")
    dim_date["quarter"] = dim_date["dt"].dt.quarter
    dim_date["day_of_week"] = dim_date["dt"].dt.dayofweek
    dim_date["day_name"] = dim_date["dt"].dt.day_name()
    dim_date["is_weekday"] = (dim_date["day_of_week"] < 5).astype(int)
    return dim_date.drop(columns=["dt"])


def run_etl() -> Dict[str, Tuple[int, int]]:
    """Run all cleaning steps, export 10 processed CSVs, load SQLite DB, and verify counts."""
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)

    cleaned: Dict[str, Tuple[str, pd.DataFrame]] = {
        "dim_fund": ("clean_fund_master.csv", clean_fund_master()),
        "fact_nav": ("clean_nav.csv", clean_nav_history()),
        "fact_aum": ("clean_aum_by_fund_house.csv", clean_aum_by_fund_house()),
        "fact_sip_industry": ("clean_monthly_sip_inflows.csv", clean_monthly_sip_inflows()),
        "fact_category_inflows": ("clean_category_inflows.csv", clean_category_inflows()),
        "fact_folio_count": ("clean_industry_folio_count.csv", clean_industry_folio_count()),
        "fact_performance": ("clean_performance.csv", clean_scheme_performance()),
        "fact_transactions": ("clean_transactions.csv", clean_investor_transactions()),
        "fact_portfolio": ("clean_portfolio_holdings.csv", clean_portfolio_holdings()),
        "fact_benchmark_indices": ("clean_benchmark_indices.csv", clean_benchmark_indices()),
    }

    for _, (filename, df) in cleaned.items():
        out_path = PROCESSED_DIR / filename
        df.to_csv(out_path, index=False)
        print(f"Saved {out_path.relative_to(PROJECT_ROOT)} -> {df.shape}")

    dim_date_df = build_dim_date(
        cleaned["fact_nav"][1]["nav_date"],
        cleaned["fact_transactions"][1]["transaction_date"],
        cleaned["fact_aum"][1]["date"],
        cleaned["fact_portfolio"][1]["portfolio_date"],
        cleaned["fact_benchmark_indices"][1]["date"],
    )

    # Create schema via sqlite3 executescript (supports multi-statement DDL cleanly)
    schema_sql = SCHEMA_PATH.read_text(encoding="utf-8")
    with sqlite3.connect(DB_PATH) as conn:
        conn.executescript(schema_sql)

    # Load all tables via SQLAlchemy create_engine + df.to_sql()
    engine = create_engine(f"sqlite:///{DB_PATH.as_posix()}")

    @event.listens_for(engine, "connect")
    def _enable_sqlite_fk(dbapi_connection, _connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON;")
        cursor.close()

    load_order = [
        ("dim_fund", cleaned["dim_fund"][1]),
        ("dim_date", dim_date_df),
        ("fact_nav", cleaned["fact_nav"][1]),
        ("fact_transactions", cleaned["fact_transactions"][1]),
        ("fact_performance", cleaned["fact_performance"][1]),
        ("fact_aum", cleaned["fact_aum"][1]),
        ("fact_sip_industry", cleaned["fact_sip_industry"][1]),
        ("fact_category_inflows", cleaned["fact_category_inflows"][1]),
        ("fact_folio_count", cleaned["fact_folio_count"][1]),
        ("fact_portfolio", cleaned["fact_portfolio"][1]),
        ("fact_benchmark_indices", cleaned["fact_benchmark_indices"][1]),
    ]

    for table_name, df in load_order:
        df.to_sql(table_name, con=engine, if_exists="append", index=False, chunksize=5000)

    # Verify exact row counts match source DataFrames/CSVs
    verification: Dict[str, Tuple[int, int]] = {}
    print("\n=== SQLITE ROW COUNT VERIFICATION ===")
    with engine.connect() as conn:
        for table_name, df in load_order:
            db_count = int(conn.execute(text(f"SELECT COUNT(*) FROM {table_name}")).scalar_one())
            csv_count = len(df)
            verification[table_name] = (csv_count, db_count)
            status = "OK" if csv_count == db_count else "MISMATCH"
            print(f"  {table_name:24s} | source={csv_count:6d} | db={db_count:6d} | {status}")
            if csv_count != db_count:
                raise AssertionError(f"Row count mismatch on {table_name}: {csv_count} != {db_count}")

    return verification


if __name__ == "__main__":
    run_etl()
