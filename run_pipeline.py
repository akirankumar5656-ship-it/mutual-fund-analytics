"""Master runner for the Bluestock Mutual Fund Analytics Capstone Pipeline."""

import argparse
from pathlib import Path
import sys
import time

PROJECT_ROOT = Path(__file__).resolve().parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


def main() -> None:
    """Parse CLI flags and run the full end-to-end mutual fund analytics pipeline."""
    parser = argparse.ArgumentParser(description="Run the full Bluestock Mutual Fund Analytics Capstone pipeline.")
    parser.add_argument(
        "--include-live-nav",
        action="store_true",
        help="Also fetch live NAV feeds from api.mfapi.in before running ETL.",
    )
    args = parser.parse_args()

    t0 = time.perf_counter()
    print("=== Bluestock Mutual Fund Analytics Capstone — Master Pipeline ===")

    if args.include_live_nav:
        from scripts.live_nav_fetch import main as fetch_live_nav

        print("\n[0/7] Fetching live NAV data from api.mfapi.in...")
        fetch_live_nav()

    from scripts.data_ingestion import main as run_ingestion
    from scripts.etl_pipeline import run_etl
    from scripts.eda_charts import generate_all_charts
    from scripts.compute_metrics import run_performance_analytics
    from scripts.advanced_analytics import run_advanced_analytics
    from scripts.bonus_quant import run_markowitz_frontier, run_monte_carlo_5yr
    from scripts.email_report_generator import generate_weekly_html_report
    from scripts.generate_dashboard_pdf import generate_dashboard_exports
    from scripts.generate_reports import generate_all_reports

    print("\n[1/7] Running Day 1 Data Ingestion & AMFI Parity Audit...")
    run_ingestion()

    print("\n[2/7] Running Day 2 Cleaning & SQLite Star-Schema ETL...")
    run_etl()

    print("\n[3/7] Generating Day 3 EDA Charts...")
    generate_all_charts()

    print("\n[4/7] Computing Day 4 Performance Metrics & Composite Scorecard...")
    run_performance_analytics()

    print("\n[5/7] Computing Day 6 Advanced Risk, Cohort, Continuity & HHI Analytics...")
    run_advanced_analytics()

    print("\n[6/7] Running Bonus Quant Lab (Monte Carlo 5Y, Markowitz & Weekly HTML Brief)...")
    run_monte_carlo_5yr()
    run_markowitz_frontier()
    generate_weekly_html_report()

    print("\n[7/7] Exporting Dashboard (PDF + PNGs) & Final Report + 12-Slide PPTX...")
    generate_dashboard_exports()
    generate_all_reports()

    elapsed = time.perf_counter() - t0
    print(f"\nPipeline completed successfully in {elapsed:.1f}s.")
    print("Launch interactive dashboard with: streamlit run dashboard/app.py")


if __name__ == "__main__":
    main()
