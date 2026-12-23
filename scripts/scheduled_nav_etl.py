"""Bonus Challenge B1: Scheduled weekday 8 PM mfapi.in live NAV ETL runner."""

from __future__ import annotations

import argparse
from datetime import datetime
from pathlib import Path
import sys

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from scripts.live_nav_fetch import DEFAULT_SCHEMES, save_scheme_nav

LOG_PATH = PROJECT_ROOT / "reports" / "etl_schedule.log"
CRON_EXPRESSION = "0 20 * * 1-5"


def run_scheduled_fetch() -> None:
    """Fetch live NAV snapshots for tracked schemes and append status to log."""
    LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    lines = [f"[{ts}] Starting scheduled mfapi.in NAV fetch"]

    for code, label in DEFAULT_SCHEMES.items():
        try:
            out_path = save_scheme_nav(code, label)
            lines.append(f"  OK: {code} -> {out_path.name}")
        except Exception as exc:
            lines.append(f"  ERROR: {code} -> {exc}")

    with LOG_PATH.open("a", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    print(f"Logged scheduled run to {LOG_PATH.relative_to(PROJECT_ROOT)}")


def print_schedule_instructions() -> None:
    """Print ready-to-use cron and Windows Task Scheduler definitions for weekday 8 PM runs."""
    script_path = Path(__file__).resolve()
    py_exe = sys.executable
    print("=== Weekday 8:00 PM Schedule Setup ===")
    print(f"Linux/macOS Cron ({CRON_EXPRESSION}):")
    print(f'  {CRON_EXPRESSION} "{py_exe}" "{script_path}" >> "{LOG_PATH}" 2>&1')
    print("\nWindows Task Scheduler (PowerShell / schtasks):")
    print(
        f'  schtasks /Create /TN "Bluestock_MF_Daily_NAV_ETL" /SC WEEKLY /D MON,TUE,WED,THU,FRI /ST 20:00 '
        f'/TR "\\"{py_exe}\\" \\"{script_path}\\"" /F'
    )


def main() -> None:
    """CLI entrypoint to execute or print the weekday 8 PM mfapi.in ETL schedule."""
    parser = argparse.ArgumentParser(description="Weekday 8 PM scheduled mfapi.in ETL runner.")
    parser.add_argument("--print-schedule", action="store_true", help="Print cron & Windows Task Scheduler commands.")
    args = parser.parse_args()

    if args.print_schedule:
        print_schedule_instructions()
    else:
        run_scheduled_fetch()


if __name__ == "__main__":
    main()
