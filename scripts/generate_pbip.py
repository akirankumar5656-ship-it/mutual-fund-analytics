"""Generate a native Power BI Project (.pbip) with TMDL semantic model and Bluestock Report."""

import json
from pathlib import Path
import uuid
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent.parent
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
DASHBOARD_DIR = PROJECT_ROOT / "dashboard"

MODEL_DIR = DASHBOARD_DIR / "bluestock_mf_dashboard.SemanticModel"
REPORT_DIR = DASHBOARD_DIR / "bluestock_mf_dashboard.Report"
PBIP_FILE = DASHBOARD_DIR / "bluestock_mf_dashboard.pbip"

TABLE_DEFS = [
    ("dim_fund", "clean_fund_master.csv", {"amfi_code": "string"}),
    ("fact_nav", "clean_nav.csv", {"amfi_code": "string", "nav_date": "dateTime"}),
    ("fact_transactions", "clean_transactions.csv", {"amfi_code": "string", "transaction_date": "dateTime"}),
    ("fact_scorecard", "fund_scorecard.csv", {"amfi_code": "string"}),
    ("fact_performance", "clean_performance.csv", {"amfi_code": "string"}),
    ("fact_aum", "clean_aum_by_fund_house.csv", {"date": "dateTime"}),
    ("fact_sip_industry", "clean_monthly_sip_inflows.csv", {}),
    ("fact_category_inflows", "clean_category_inflows.csv", {}),
    ("fact_folio_count", "clean_industry_folio_count.csv", {}),
    ("fact_benchmarks", "clean_benchmark_indices.csv", {"date": "dateTime"}),
    ("fact_holdings", "clean_portfolio_holdings.csv", {"amfi_code": "string", "portfolio_date": "dateTime"}),
]


def _uid() -> str:
    return str(uuid.uuid4())


def _tmdl_dtype(series: pd.Series, override: str | None) -> tuple[str, str]:
    if override == "dateTime":
        return "dateTime", "type date"
    if override == "string":
        return "string", "type text"
    if pd.api.types.is_integer_dtype(series):
        return "int64", "Int64.Type"
    if pd.api.types.is_float_dtype(series):
        return "double", "type number"
    if pd.api.types.is_bool_dtype(series):
        return "boolean", "type logical"
    return "string", "type text"


def _build_table_tmdl(table_name: str, csv_name: str, overrides: dict[str, str], measures: list[str] | None = None) -> str:
    csv_path = PROCESSED_DIR / csv_name
    df = pd.read_csv(csv_path, nrows=200)
    lines = [f"table {table_name}", f"\tlineageTag: {_uid()}", ""]
    m_types = []

    for col in df.columns:
        tmdl_t, m_t = _tmdl_dtype(df[col], overrides.get(col))
        m_types.append(f'{{"{col}", {m_t}}}')
        summ = "none" if tmdl_t in {"string", "dateTime"} or col in {"amfi_code", "overall_rank"} else "sum"
        lines.extend(
            [
                f"\tcolumn {col}",
                f"\t\tdataType: {tmdl_t}",
                f"\t\tsummarizeBy: {summ}",
                f"\t\tsourceColumn: {col}",
                f"\t\tlineageTag: {_uid()}",
                "",
            ]
        )

    if measures:
        for m_line in measures:
            lines.append(m_line)
        lines.append("")

    m_col_list = ", ".join(m_types)
    lines.extend(
        [
            f"\tpartition '{table_name}-Partition' = m",
            "\t\tmode: import",
            "\t\tsource =",
            "\t\t\tlet",
            f'\t\t\t\tSource = Csv.Document(File.Contents("{str(csv_path.resolve())}"),[Delimiter=",", Columns={len(df.columns)}, Encoding=65001, QuoteStyle=QuoteStyle.None]),',
            '\t\t\t\t#"Promoted Headers" = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),',
            f'\t\t\t\t#"Changed Type" = Table.TransformColumnTypes(#"Promoted Headers",{{{m_col_list}}})',
            "\t\t\tin",
            '\t\t\t\t#"Changed Type"',
            "",
        ]
    )
    return "\n".join(lines)


def _build_dim_date_tmdl() -> str:
    return "\n".join(
        [
            "table dim_date",
            f"\tlineageTag: {_uid()}",
            "",
            "\tcolumn Date",
            "\t\tdataType: dateTime",
            "\t\tisKey",
            "\t\tformatString: yyyy-mm-dd",
            "\t\tsummarizeBy: none",
            "\t\tsourceColumn: [Date]",
            f"\t\tlineageTag: {_uid()}",
            "",
            "\tcolumn Year",
            "\t\tdataType: int64",
            "\t\tsummarizeBy: none",
            "\t\texpression: YEAR(dim_date[Date])",
            f"\t\tlineageTag: {_uid()}",
            "",
            "\tcolumn YearMonth",
            "\t\tdataType: string",
            "\t\tsummarizeBy: none",
            '\t\texpression: FORMAT(dim_date[Date], "yyyy-MM")',
            f"\t\tlineageTag: {_uid()}",
            "",
            "\tpartition 'dim_date-Partition' = calculated",
            "\t\tmode: import",
            '\t\tsource = CALENDAR(DATE(2022, 1, 1), DATE(2026, 6, 30))',
            "",
        ]
    )


def generate_pbip() -> Path:
    tables_dir = MODEL_DIR / "definition" / "tables"
    tables_dir.mkdir(parents=True, exist_ok=True)
    REPORT_DIR.mkdir(parents=True, exist_ok=True)

    # 1. Root .pbip pointer
    PBIP_FILE.write_text(
        json.dumps(
            {
                "$schema": "https://developer.microsoft.com/json-schemas/fabric/pbip/pbipProperties/1.0.0/schema.json",
                "version": "1.0",
                "artifacts": [{"report": {"path": "bluestock_mf_dashboard.Report"}}],
                "settings": {"enableAutoRecovery": True},
            },
            indent=2,
        ),
        encoding="utf-8",
    )

    # 2. SemanticModel definition.pbism + database.tmdl + model.tmdl
    (MODEL_DIR / "definition.pbism").write_text(
        json.dumps(
            {
                "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/semanticModel/definitionProperties/1.0.0/schema.json",
                "version": "4.0",
                "settings": {},
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    (MODEL_DIR / "definition" / "database.tmdl").write_text(
        "database SemanticModel\n\tcompatibilityLevel: 1567\n",
        encoding="utf-8",
    )

    aum_measures = [
        "\tmeasure 'Latest Total Top10 AUM (L Cr)' = CALCULATE(SUM(fact_aum[aum_lakh_crore]), LASTDATE(fact_aum[date]))\n\t\tformatString: #,##0.00\n\t\tlineageTag: " + _uid(),
        "\tmeasure 'Latest Top10 Schemes Count' = CALCULATE(SUM(fact_aum[num_schemes]), LASTDATE(fact_aum[date]))\n\t\tformatString: #,##0\n\t\tlineageTag: " + _uid(),
    ]
    tx_measures = [
        "\tmeasure 'Total Transaction Amount (Cr)' = DIVIDE(SUM(fact_transactions[amount_inr]), 10000000)\n\t\tformatString: #,##0.00\n\t\tlineageTag: " + _uid(),
        "\tmeasure 'Avg SIP Ticket (INR)' = CALCULATE(AVERAGE(fact_transactions[amount_inr]), fact_transactions[transaction_type] = \"SIP\")\n\t\tformatString: #,##0\n\t\tlineageTag: " + _uid(),
    ]
    sip_measures = [
        "\tmeasure 'Peak Monthly SIP Inflow (Cr)' = MAX(fact_sip_industry[sip_inflow_crore])\n\t\tformatString: #,##0\n\t\tlineageTag: " + _uid(),
    ]

    measure_map = {
        "fact_aum": aum_measures,
        "fact_transactions": tx_measures,
        "fact_sip_industry": sip_measures,
    }

    table_refs = ["dim_date"]
    (tables_dir / "dim_date.tmdl").write_text(_build_dim_date_tmdl(), encoding="utf-8")

    for tname, csv_name, overrides in TABLE_DEFS:
        tmdl_text = _build_table_tmdl(tname, csv_name, overrides, measures=measure_map.get(tname))
        (tables_dir / f"{tname}.tmdl").write_text(tmdl_text, encoding="utf-8")
        table_refs.append(tname)

    model_lines = [
        "model Model",
        "\tculture: en-US",
        "\tdefaultPowerBIDataSourceVersion: powerBI_V3",
        "\tsourceQueryCulture: en-US",
        "\tdiscourageImplicitMeasures",
        "",
    ] + [f"\tref table {t}" for t in table_refs]
    (MODEL_DIR / "definition" / "model.tmdl").write_text("\n".join(model_lines) + "\n", encoding="utf-8")

    # 3. Relationships on amfi_code and date
    rel_pairs = [
        ("fact_nav.amfi_code", "dim_fund.amfi_code", "oneDirection"),
        ("fact_transactions.amfi_code", "dim_fund.amfi_code", "oneDirection"),
        ("fact_scorecard.amfi_code", "dim_fund.amfi_code", "oneDirection"),
        ("fact_performance.amfi_code", "dim_fund.amfi_code", "oneDirection"),
        ("fact_holdings.amfi_code", "dim_fund.amfi_code", "oneDirection"),
        ("fact_nav.nav_date", "dim_date.Date", "oneDirection"),
        ("fact_transactions.transaction_date", "dim_date.Date", "oneDirection"),
        ("fact_aum.date", "dim_date.Date", "oneDirection"),
        ("fact_benchmarks.date", "dim_date.Date", "oneDirection"),
    ]
    rel_lines = []
    for frm, to, cfb in rel_pairs:
        rel_lines.extend(
            [
                f"relationship {_uid()}",
                f"\tfromColumn: {frm}",
                f"\ttoColumn: {to}",
                f"\tcrossFilteringBehavior: {cfb}",
                "",
            ]
        )
    (MODEL_DIR / "definition" / "relationships.tmdl").write_text("\n".join(rel_lines), encoding="utf-8")

    # 4. Report folder (PBIR-Legacy v1.0 with 4 sections + NAV Drill-Through)
    (REPORT_DIR / "definition.pbir").write_text(
        json.dumps(
            {
                "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definitionProperties/1.0.0/schema.json",
                "version": "1.0",
                "datasetReference": {"byPath": {"path": "../bluestock_mf_dashboard.SemanticModel"}},
            },
            indent=2,
        ),
        encoding="utf-8",
    )

    sections = [
        {"name": "ReportSection1", "displayName": "Page 1 - Industry Overview", "ordinal": 0, "width": 1280, "height": 720, "visualContainers": []},
        {"name": "ReportSection2", "displayName": "Page 2 - Fund Performance", "ordinal": 1, "width": 1280, "height": 720, "visualContainers": []},
        {"name": "ReportSection3", "displayName": "Page 3 - Investor Analytics", "ordinal": 2, "width": 1280, "height": 720, "visualContainers": []},
        {"name": "ReportSection4", "displayName": "Page 4 - SIP & Market Trends", "ordinal": 3, "width": 1280, "height": 720, "visualContainers": []},
        {"name": "ReportSection5", "displayName": "NAV Detail Drill-Through", "ordinal": 4, "width": 1280, "height": 720, "visualContainers": []},
    ]
    (REPORT_DIR / "report.json").write_text(
        json.dumps(
            {
                "config": '{"version":"5.55","themeCollection":{"baseTheme":{"name":"CY24SU06","version":"5.55","type":2}}}',
                "layoutOptimization": 0,
                "sections": sections,
            },
            indent=2,
        ),
        encoding="utf-8",
    )

    print(f"Generated Power BI Project -> {PBIP_FILE.relative_to(PROJECT_ROOT)}")
    return PBIP_FILE


if __name__ == "__main__":
    generate_pbip()
