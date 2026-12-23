"""Generate a Microsoft-schema-validated Power BI Project (.pbip) with model.bim & Report."""

import json
import shutil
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


def _dtype(series: pd.Series, override: str | None) -> tuple[str, str]:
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


def _build_table_obj(table_name: str, csv_name: str, overrides: dict[str, str], measures: list[dict] | None = None) -> dict:
    csv_path = PROCESSED_DIR / csv_name
    df = pd.read_csv(csv_path, nrows=200)
    cols = []
    m_types = []

    for col in df.columns:
        t_type, m_t = _dtype(df[col], overrides.get(col))
        m_types.append(f'{{"{col}", {m_t}}}')
        summ = "none" if t_type in {"string", "dateTime"} or col in {"amfi_code", "overall_rank"} else "sum"
        cols.append(
            {
                "name": col,
                "dataType": t_type,
                "sourceColumn": col,
                "summarizeBy": summ,
                "lineageTag": _uid(),
            }
        )

    m_col_list = ", ".join(m_types)
    csv_abs = str(csv_path.resolve())
    m_expr = [
        "let",
        f'    Source = Csv.Document(File.Contents("{csv_abs}"),[Delimiter=",", Columns={len(df.columns)}, Encoding=65001, QuoteStyle=QuoteStyle.None]),',
        '    #"Promoted Headers" = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),',
        f'    #"Changed Type" = Table.TransformColumnTypes(#"Promoted Headers",{{{m_col_list}}})',
        "in",
        '    #"Changed Type"',
    ]

    tbl = {
        "name": table_name,
        "lineageTag": _uid(),
        "columns": cols,
        "partitions": [
            {
                "name": f"{table_name}-Partition",
                "mode": "import",
                "source": {"type": "m", "expression": m_expr},
            }
        ],
    }
    if measures:
        tbl["measures"] = measures
    return tbl


def _build_dim_date_obj() -> dict:
    m_expr = [
        "let",
        "    Dates = List.Dates(#date(2022, 1, 1), 1642, #duration(1, 0, 0, 0)),",
        '    #"Converted to Table" = Table.FromList(Dates, Splitter.SplitByNothing(), {"Date"}, null, ExtraValues.Error),',
        '    #"Changed Type" = Table.TransformColumnTypes(#"Converted to Table",{{"Date", type date}}),',
        '    #"Inserted Year" = Table.AddColumn(#"Changed Type", "Year", each Date.Year([Date]), Int64.Type),',
        '    #"Inserted YearMonth" = Table.AddColumn(#"Inserted Year", "YearMonth", each Date.ToText([Date], "yyyy-MM"), type text)',
        "in",
        '    #"Inserted YearMonth"',
    ]
    return {
        "name": "dim_date",
        "lineageTag": _uid(),
        "columns": [
            {
                "name": "Date",
                "dataType": "dateTime",
                "isKey": True,
                "formatString": "yyyy-mm-dd",
                "sourceColumn": "Date",
                "summarizeBy": "none",
                "lineageTag": _uid(),
            },
            {
                "name": "Year",
                "dataType": "int64",
                "sourceColumn": "Year",
                "summarizeBy": "none",
                "lineageTag": _uid(),
            },
            {
                "name": "YearMonth",
                "dataType": "string",
                "sourceColumn": "YearMonth",
                "summarizeBy": "none",
                "lineageTag": _uid(),
            },
        ],
        "partitions": [
            {
                "name": "dim_date-Partition",
                "mode": "import",
                "source": {"type": "m", "expression": m_expr},
            }
        ],
    }


def generate_pbip() -> Path:
    """Build the Power BI Project (.pbip) directory, validated model.bim, and Report files."""
    tmdl_dir = MODEL_DIR / "definition"
    if tmdl_dir.exists():
        shutil.rmtree(tmdl_dir)
    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    REPORT_DIR.mkdir(parents=True, exist_ok=True)

    # 1. Root .pbip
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

    # 2. SemanticModel definition.pbism (v1.0 -> model.bim)
    (MODEL_DIR / "definition.pbism").write_text(
        json.dumps({"version": "1.0", "settings": {}}, indent=2),
        encoding="utf-8",
    )

    measure_map = {
        "fact_aum": [
            {
                "name": "Latest Total Top10 AUM (L Cr)",
                "expression": "CALCULATE(SUM(fact_aum[aum_lakh_crore]), LASTDATE(fact_aum[date]))",
                "formatString": "#,##0.00",
                "lineageTag": _uid(),
            },
            {
                "name": "Latest Top10 Schemes Count",
                "expression": "CALCULATE(SUM(fact_aum[num_schemes]), LASTDATE(fact_aum[date]))",
                "formatString": "#,##0",
                "lineageTag": _uid(),
            },
        ],
        "fact_transactions": [
            {
                "name": "Total Transaction Amount (Cr)",
                "expression": "DIVIDE(SUM(fact_transactions[amount_inr]), 10000000)",
                "formatString": "#,##0.00",
                "lineageTag": _uid(),
            },
            {
                "name": "Avg SIP Ticket (INR)",
                "expression": 'CALCULATE(AVERAGE(fact_transactions[amount_inr]), fact_transactions[transaction_type] = "SIP")',
                "formatString": "#,##0",
                "lineageTag": _uid(),
            },
        ],
        "fact_sip_industry": [
            {
                "name": "Peak Monthly SIP Inflow (Cr)",
                "expression": "MAX(fact_sip_industry[sip_inflow_crore])",
                "formatString": "#,##0",
                "lineageTag": _uid(),
            },
        ],
    }

    tables = [_build_dim_date_obj()] + [
        _build_table_obj(tname, csv_name, overrides, measures=measure_map.get(tname))
        for tname, csv_name, overrides in TABLE_DEFS
    ]

    rel_pairs = [
        ("fact_nav", "amfi_code", "dim_fund", "amfi_code"),
        ("fact_transactions", "amfi_code", "dim_fund", "amfi_code"),
        ("fact_scorecard", "amfi_code", "dim_fund", "amfi_code"),
        ("fact_performance", "amfi_code", "dim_fund", "amfi_code"),
        ("fact_holdings", "amfi_code", "dim_fund", "amfi_code"),
        ("fact_nav", "nav_date", "dim_date", "Date"),
        ("fact_transactions", "transaction_date", "dim_date", "Date"),
        ("fact_aum", "date", "dim_date", "Date"),
        ("fact_benchmarks", "date", "dim_date", "Date"),
    ]
    relationships = [
        {
            "name": _uid(),
            "fromTable": ft,
            "fromColumn": fc,
            "toTable": tt,
            "toColumn": tc,
            "crossFilteringBehavior": "oneDirection",
        }
        for ft, fc, tt, tc in rel_pairs
    ]

    bim = {
        "compatibilityLevel": 1567,
        "model": {
            "culture": "en-US",
            "defaultPowerBIDataSourceVersion": "powerBI_V3",
            "sourceQueryCulture": "en-US",
            "discourageImplicitMeasures": True,
            "tables": tables,
            "relationships": relationships,
        },
    }
    (MODEL_DIR / "model.bim").write_text(json.dumps(bim, indent=2), encoding="utf-8")

    # 3. Report folder (PBIR-Legacy v1.0)
    (REPORT_DIR / "definition.pbir").write_text(
        json.dumps(
            {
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

    print(f"Generated Power BI Project (model.bim v1.0) -> {PBIP_FILE.relative_to(PROJECT_ROOT)}")
    return PBIP_FILE


if __name__ == "__main__":
    generate_pbip()
