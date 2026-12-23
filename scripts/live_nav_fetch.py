"""Fetch live and historical mutual fund NAV data from the mfapi.in REST API."""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Dict

import pandas as pd
import requests

BASE_URL = "https://api.mfapi.in/mf/{scheme_code}"
PROJECT_ROOT = Path(__file__).resolve().parent.parent
RAW_DATA_DIR = PROJECT_ROOT / "data" / "raw"

DEFAULT_SCHEMES: Dict[str, str] = {
    "125497": "Prompt label: HDFC Top 100 Direct",
    "119551": "Prompt label: SBI Bluechip",
    "120503": "Prompt label: ICICI Bluechip",
    "118632": "Prompt label: Nippon Large Cap",
    "119092": "Prompt label: Axis Bluechip",
    "120841": "Prompt label: Kotak Bluechip",
}


def fetch_scheme_nav(scheme_code: str, timeout: int = 30) -> pd.DataFrame:
    """Fetch NAV history JSON for a single AMFI scheme code from mfapi.in."""
    url = BASE_URL.format(scheme_code=scheme_code)
    response = requests.get(url, timeout=timeout)
    response.raise_for_status()
    payload = response.json()

    if payload.get("status") != "SUCCESS" or not payload.get("data"):
        raise ValueError(f"Unexpected mfapi.in payload for scheme {scheme_code}: {payload.get('status')}")

    meta = payload.get("meta", {})
    df = pd.DataFrame(payload["data"])
    df["amfi_code"] = str(meta.get("scheme_code", scheme_code))
    df["scheme_name"] = meta.get("scheme_name", "")
    df["fund_house"] = meta.get("fund_house", "")
    df["scheme_category"] = meta.get("scheme_category", "")
    df["scheme_type"] = meta.get("scheme_type", "")

    # Preserve raw date string alongside ISO-parsed date and numeric nav
    df["nav"] = pd.to_numeric(df["nav"], errors="coerce")
    df["parsed_date"] = pd.to_datetime(df["date"], format="%d-%m-%Y", errors="coerce")
    df = df.sort_values("parsed_date").reset_index(drop=True)

    cols = [
        "amfi_code",
        "scheme_name",
        "fund_house",
        "scheme_category",
        "scheme_type",
        "date",
        "parsed_date",
        "nav",
    ]
    return df[cols]


def save_scheme_nav(scheme_code: str, label: str = "", output_dir: Path = RAW_DATA_DIR) -> Path:
    """Fetch a scheme's NAV data and save it as a raw CSV file."""
    output_dir.mkdir(parents=True, exist_ok=True)
    df = fetch_scheme_nav(scheme_code)
    out_path = output_dir / f"live_nav_{scheme_code}.csv"
    df.to_csv(out_path, index=False)

    latest_row = df.dropna(subset=["parsed_date"]).iloc[-1]
    note = f" ({label})" if label else ""
    print(
        f"[{scheme_code}]{note} -> API scheme: {df['scheme_name'].iloc[0]} | "
        f"rows={len(df)} | range={df['parsed_date'].min().date()} to {df['parsed_date'].max().date()} | "
        f"latest_nav={latest_row['nav']} ({latest_row['parsed_date'].date()}) -> {out_path.name}"
    )
    return out_path


def main() -> None:
    """CLI entrypoint to fetch live NAV histories from mfapi.in."""
    parser = argparse.ArgumentParser(description="Fetch live mutual fund NAVs from mfapi.in")
    parser.add_argument(
        "--codes",
        nargs="*",
        help="Optional AMFI scheme codes to fetch (defaults to HDFC Top 100 + 5 key large-cap schemes)",
    )
    args = parser.parse_args()

    if args.codes:
        targets = {str(code): f"scheme_{code}" for code in args.codes}
    else:
        targets = DEFAULT_SCHEMES

    for code, slug in targets.items():
        try:
            save_scheme_nav(code, slug)
        except Exception as exc:
            print(f"[ERROR] Failed to fetch scheme {code}: {exc}")


if __name__ == "__main__":
    main()
