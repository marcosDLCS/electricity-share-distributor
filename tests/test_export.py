"""Unit tests for report exports (monthly shares CSV, hourly shares CSV, and interactive HTML)."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest

from src.ingestion.schema import IngestionSummary
from src.optimization.models import (
    CommunityMonthlyMetrics,
    CupsMonthlyMetrics,
    HourlyOptimizationResult,
    HourlyProfileMatrix,
    OptimizationResult,
    OptimizationStrategy,
)
from src.presentation.export import (
    FORMULA_INJECTION_PREFIXES,
    ReportExporter,
    sanitize_formula_injection,
)
from src.presentation.views.common import MONTH_ABBR_EN, MONTH_ABBR_ES, format_month_abbr


def create_dummy_optimization_result() -> tuple[OptimizationResult, IngestionSummary]:
    cups_list = ["ES0021000000000001AA", "ES0021000000000002BB"]
    c1 = CupsMonthlyMetrics(
        cups="ES0021000000000001AA",
        use="Aerotermia",
        month="2026-05",
        beta=0.6,
        consumption_kwh=500.0,
        generation_allocated_kwh=600.0,
        self_consumed_kwh=480.0,
        surplus_kwh=120.0,
        grid_demand_kwh=20.0,
        self_consumption_rate=80.0,
        solar_coverage_rate=96.0,
    )
    c2 = CupsMonthlyMetrics(
        cups="ES0021000000000002BB",
        use="Garaje",
        month="2026-05",
        beta=0.4,
        consumption_kwh=300.0,
        generation_allocated_kwh=400.0,
        self_consumed_kwh=270.0,
        surplus_kwh=130.0,
        grid_demand_kwh=30.0,
        self_consumption_rate=67.5,
        solar_coverage_rate=90.0,
    )
    m1 = CommunityMonthlyMetrics(
        month="2026-05",
        strategy=OptimizationStrategy.OPTIMAL,
        total_generation_kwh=1000.0,
        total_consumption_kwh=800.0,
        total_self_consumed_kwh=750.0,
        total_surplus_kwh=250.0,
        total_grid_demand_kwh=50.0,
        self_consumption_rate=75.0,
        solar_coverage_rate=93.75,
        beta_sum=1.0,
        cups_metrics=[c1, c2],
    )

    hours = [f"{h:02d}" for h in range(24)]
    profile_matrix = HourlyProfileMatrix(
        cups_list=cups_list,
        hours=hours,
        matrix={
            cups_list[0]: dict.fromkeys(hours, 0.6),
            cups_list[1]: dict.fromkeys(hours, 0.4),
        },
        hourly_sums=dict.fromkeys(hours, 1.0),
        average_shares={cups_list[0]: 0.6, cups_list[1]: 0.4},
        average_sum=1.0,
    )
    ts_rows = []
    for h in hours:
        ts_rows.append(
            {
                "timestamp": f"2026-05-01 {h}:00:00",
                "hour": int(h),
                "cups": cups_list[0],
                "use": "Aerotermia",
                "consumption_kwh": 2.4,
                "generation_kwh": 5.0,
                "share_pct": "60%",
                "estimated_share_pct": "60%",
                "solar_efficiency": 75,
            }
        )
        ts_rows.append(
            {
                "timestamp": f"2026-05-01 {h}:00:00",
                "hour": int(h),
                "cups": cups_list[1],
                "use": "Garaje",
                "consumption_kwh": 1.6,
                "generation_kwh": 5.0,
                "share_pct": "40%",
                "estimated_share_pct": "40%",
                "solar_efficiency": 75,
            }
        )

    f1_c1 = CupsMonthlyMetrics(
        cups="ES0021000000000001AA",
        use="Aerotermia",
        month="05-1",
        beta=0.6,
        consumption_kwh=250.0,
        generation_allocated_kwh=300.0,
        self_consumed_kwh=240.0,
        surplus_kwh=60.0,
        grid_demand_kwh=10.0,
        self_consumption_rate=80.0,
        solar_coverage_rate=96.0,
    )
    f1_c2 = CupsMonthlyMetrics(
        cups="ES0021000000000002BB",
        use="Garaje",
        month="05-1",
        beta=0.4,
        consumption_kwh=150.0,
        generation_allocated_kwh=200.0,
        self_consumed_kwh=135.0,
        surplus_kwh=65.0,
        grid_demand_kwh=15.0,
        self_consumption_rate=67.5,
        solar_coverage_rate=90.0,
    )
    f1 = CommunityMonthlyMetrics(
        month="05-1",
        strategy=OptimizationStrategy.OPTIMAL,
        total_generation_kwh=500.0,
        total_consumption_kwh=400.0,
        total_self_consumed_kwh=375.0,
        total_surplus_kwh=125.0,
        total_grid_demand_kwh=25.0,
        self_consumption_rate=75.0,
        solar_coverage_rate=93.75,
        beta_sum=1.0,
        cups_metrics=[f1_c1, f1_c2],
    )

    result = OptimizationResult(
        strategy=OptimizationStrategy.OPTIMAL,
        monthly_results=[m1],
        total_summary=m1,
        baselines={},
        fortnight_results=[f1],
        hourly_result=HourlyOptimizationResult(
            profile_matrix=profile_matrix,
            time_series_df=pd.DataFrame(ts_rows),
        ),
        cups_uses={"ES0021000000000001AA": "Aerotermia", "ES0021000000000002BB": "Garaje"},
        current_self_consumed_kwh=480.0,
        monthly_share_self_consumed_kwh=750.0,
        fortnight_share_self_consumed_kwh=780.0,
        hourly_share_self_consumed_kwh=820.0,
    )

    summary = IngestionSummary(
        cups_count=2,
        cups_list=cups_list,
        start_time="2026-05-01 00:00:00",
        end_time="2026-05-31 23:00:00",
        total_hours=744,
        consumption_files_loaded=2,
        generation_files_loaded=1,
    )

    return result, summary


def test_export_monthly_shares_csv(tmp_path: Path) -> None:
    opt_result, _ = create_dummy_optimization_result()
    csv_path = ReportExporter(
        output_dir=tmp_path, timestamp="20260531_120000"
    ).export_monthly_shares_csv(opt_result, precision=1)
    assert csv_path.exists()
    assert csv_path.name == "20260531_120000_esd_monthly_shares.csv"

    df = pd.read_csv(csv_path, sep=";", decimal=",")
    assert len(df) == 2
    expected_cols = [
        "month",
        "cups",
        "use",
        "consumption_kwh",
        "generation_kwh",
        "share_pct",
        "self_consumed_kwh",
        "surplus_kwh",
        "grid_demand_kwh",
    ]
    assert list(df.columns) == expected_cols
    assert df.iloc[0]["use"] == "Aerotermia"
    assert df.iloc[0]["share_pct"] == "60,0%"
    assert df.iloc[0]["consumption_kwh"] == 500.0
    assert df.iloc[0]["generation_kwh"] == 1000.0
    assert df.iloc[0]["self_consumed_kwh"] == 480.0
    assert df.iloc[0]["surplus_kwh"] == 120.0
    assert df.iloc[0]["grid_demand_kwh"] == 20.0

    assert df.iloc[1]["use"] == "Garaje"
    assert df.iloc[1]["share_pct"] == "40,0%"
    assert df.iloc[1]["consumption_kwh"] == 300.0
    assert df.iloc[1]["generation_kwh"] == 1000.0
    assert df.iloc[1]["self_consumed_kwh"] == 270.0
    assert df.iloc[1]["surplus_kwh"] == 130.0
    assert df.iloc[1]["grid_demand_kwh"] == 30.0


def test_export_fortnight_shares_csv(tmp_path: Path) -> None:
    opt_result, _ = create_dummy_optimization_result()
    csv_path = ReportExporter(
        output_dir=tmp_path, timestamp="20260531_120000"
    ).export_fortnight_shares_csv(opt_result, precision=1)
    assert csv_path.exists()
    assert csv_path.name == "20260531_120000_esd_fortnight_shares.csv"

    df = pd.read_csv(csv_path, sep=";", decimal=",", dtype={"month": str, "fortnight": str})
    assert len(df) == 2
    expected_cols = [
        "month",
        "fortnight",
        "cups",
        "use",
        "consumption_kwh",
        "generation_kwh",
        "share_pct",
        "self_consumed_kwh",
        "surplus_kwh",
        "grid_demand_kwh",
    ]
    assert list(df.columns) == expected_cols
    assert df.iloc[0]["month"] == "05"
    assert df.iloc[0]["fortnight"] == "1"
    assert df.iloc[0]["use"] == "Aerotermia"
    assert df.iloc[0]["share_pct"] == "60,0%"
    assert df.iloc[0]["consumption_kwh"] == 250.0
    assert df.iloc[0]["generation_kwh"] == 500.0
    assert df.iloc[0]["self_consumed_kwh"] == 240.0
    assert df.iloc[0]["surplus_kwh"] == 60.0
    assert df.iloc[0]["grid_demand_kwh"] == 10.0

    assert df.iloc[1]["month"] == "05"
    assert df.iloc[1]["fortnight"] == "1"
    assert df.iloc[1]["use"] == "Garaje"
    assert df.iloc[1]["share_pct"] == "40,0%"


def test_export_monthly_shares_lite_csv(tmp_path: Path) -> None:
    opt_result, _ = create_dummy_optimization_result()
    csv_path = ReportExporter(
        output_dir=tmp_path, timestamp="20260531_120000"
    ).export_monthly_shares_lite_csv(opt_result, precision=1)
    assert csv_path.exists()
    assert csv_path.name == "20260531_120000_esd_monthly_shares_lite.csv"

    df = pd.read_csv(csv_path, sep=";", decimal=",", dtype=str).fillna("")
    assert len(df) == 2
    expected_cols = ["cups", "use", *[f"{m:02d}" for m in range(1, 13)]]
    assert list(df.columns) == expected_cols
    assert df.iloc[0]["cups"] == "ES0021000000000001AA"
    assert df.iloc[0]["use"] == "Aerotermia"
    assert df.iloc[0]["05"] == "60,0%"
    assert df.iloc[0]["01"] == ""

    assert df.iloc[1]["cups"] == "ES0021000000000002BB"
    assert df.iloc[1]["use"] == "Garaje"
    assert df.iloc[1]["05"] == "40,0%"


def test_export_fortnight_shares_lite_csv(tmp_path: Path) -> None:
    opt_result, _ = create_dummy_optimization_result()
    csv_path = ReportExporter(
        output_dir=tmp_path, timestamp="20260531_120000"
    ).export_fortnight_shares_lite_csv(opt_result, precision=1)
    assert csv_path.exists()
    assert csv_path.name == "20260531_120000_esd_fortnight_shares_lite.csv"

    df = pd.read_csv(csv_path, sep=";", decimal=",", dtype=str).fillna("")
    assert len(df) == 2
    expected_cols = ["cups", "use", *[f"{m:02d}-{f}" for m in range(1, 13) for f in (1, 2)]]
    assert list(df.columns) == expected_cols
    assert df.iloc[0]["cups"] == "ES0021000000000001AA"
    assert df.iloc[0]["use"] == "Aerotermia"
    assert df.iloc[0]["05-1"] == "60,0%"
    assert df.iloc[0]["05-2"] == ""

    assert df.iloc[1]["cups"] == "ES0021000000000002BB"
    assert df.iloc[1]["use"] == "Garaje"
    assert df.iloc[1]["05-1"] == "40,0%"


def test_export_all_filtering(tmp_path: Path) -> None:
    opt_result, meta = create_dummy_optimization_result()

    # CSV exports monthly_shares, monthly_shares_lite, monthly_generation, fortnight_generation, fortnight_shares, fortnight_shares_lite, and hourly_shares
    paths_csv = ReportExporter(output_dir=tmp_path).export_all(opt_result, meta, formats="csv")
    assert len(paths_csv) == 7
    assert all(p.suffix == ".csv" for p in paths_csv)
    file_names = [p.name for p in paths_csv]
    assert any("_esd_monthly_shares.csv" in n for n in file_names)
    assert any("_esd_monthly_shares_lite.csv" in n for n in file_names)
    assert any("_esd_monthly_generation.csv" in n for n in file_names)
    assert any("_esd_fortnight_generation.csv" in n for n in file_names)
    assert any("_esd_fortnight_shares.csv" in n for n in file_names)
    assert any("_esd_fortnight_shares_lite.csv" in n for n in file_names)
    assert any("_esd_hourly_shares.csv" in n for n in file_names)

    # HTML exports interactive_report.html
    paths_html = ReportExporter(output_dir=tmp_path).export_all(opt_result, meta, formats="html")
    assert len(paths_html) == 1
    assert paths_html[0].name.endswith("_esd_interactive_report.html")

    # All exports 7 CSVs + interactive_report.html
    paths_all = ReportExporter(output_dir=tmp_path).export_all(opt_result, meta, formats="all")
    assert len(paths_all) == 8

    # None / table
    paths_none = ReportExporter(output_dir=tmp_path).export_all(opt_result, meta, formats="table")
    assert len(paths_none) == 0


def test_export_hourly_files(tmp_path: Path) -> None:
    opt_result, meta = create_dummy_optimization_result()
    cups_list = ["ES0021000000000001AA", "ES0021000000000002BB"]
    hours = [f"{h:02d}" for h in range(24)]

    profile_matrix = HourlyProfileMatrix(
        cups_list=cups_list,
        hours=hours,
        matrix={
            cups_list[0]: dict.fromkeys(hours, 0.6),
            cups_list[1]: dict.fromkeys(hours, 0.4),
        },
        hourly_sums=dict.fromkeys(hours, 1.0),
        average_shares={cups_list[0]: 0.6, cups_list[1]: 0.4},
        average_sum=1.0,
    )
    ts_rows = []
    for h in hours:
        ts_rows.append(
            {
                "timestamp": f"2026-05-01 {h}:00:00",
                "hour": int(h),
                "cups": cups_list[0],
                "use": "Portal 1",
                "consumption_kwh": 2.4,
                "generation_kwh": 5.0,
                "share_pct": "60%",
                "estimated_share_pct": "60%",
                "solar_efficiency": 75,
            }
        )
        ts_rows.append(
            {
                "timestamp": f"2026-05-01 {h}:00:00",
                "hour": int(h),
                "cups": cups_list[1],
                "use": "Aerotermia",
                "consumption_kwh": 1.6,
                "generation_kwh": 5.0,
                "share_pct": "40%",
                "estimated_share_pct": "40%",
                "solar_efficiency": 75,
            }
        )
    ts_df = pd.DataFrame(ts_rows)
    opt_result.hourly_result = HourlyOptimizationResult(
        profile_matrix=profile_matrix,
        time_series_df=ts_df,
    )

    # Export hourly CSV file directly
    shares_path = ReportExporter(
        output_dir=tmp_path, timestamp="20260531_120000"
    ).export_hourly_shares_csv(opt_result)
    assert shares_path.exists()
    shares_content = shares_path.read_text(encoding="utf-8")
    assert (
        "timestamp;hour;cups;use;consumption_kwh;generation_kwh;share_pct;estimated_share_pct;solar_efficiency"
        in shares_content
    )
    assert "ES0021000000000001AA" in shares_content

    # Verify that within the same timestamp, Aerotermia appears before Portal 1
    lines = shares_content.strip().splitlines()
    assert len(lines) == 1 + (len(hours) * 2)
    assert "Aerotermia" in lines[1]
    assert "Portal 1" in lines[2]

    # export_all with formats='csv' should export 7 CSVs
    exported = ReportExporter(output_dir=tmp_path).export_all(opt_result, meta, formats="csv")
    assert len(exported) == 7
    file_names = [p.name for p in exported]
    assert any("_esd_monthly_shares.csv" in n for n in file_names)
    assert any("_esd_monthly_shares_lite.csv" in n for n in file_names)
    assert any("_esd_monthly_generation.csv" in n for n in file_names)
    assert any("_esd_fortnight_generation.csv" in n for n in file_names)
    assert any("_esd_fortnight_shares.csv" in n for n in file_names)
    assert any("_esd_fortnight_shares_lite.csv" in n for n in file_names)
    assert any("_esd_hourly_shares.csv" in n for n in file_names)


def test_export_csvs_semicolon_separator_comma_decimal(tmp_path: Path) -> None:
    """Verify that all CSV outputs use ';' as separator and ',' for decimals without thousand separators."""
    opt_result, meta = create_dummy_optimization_result()
    cups_list = ["ES0021000000000001AA", "ES0021000000000002BB"]
    hours = [f"{h:02d}" for h in range(24)]

    profile_matrix = HourlyProfileMatrix(
        cups_list=cups_list,
        hours=hours,
        matrix={
            cups_list[0]: dict.fromkeys(hours, 0.625),
            cups_list[1]: dict.fromkeys(hours, 0.375),
        },
        hourly_sums=dict.fromkeys(hours, 1.0),
        average_shares={cups_list[0]: 0.625, cups_list[1]: 0.375},
        average_sum=1.0,
    )
    ts_rows = []
    for h in hours:
        ts_rows.append(
            {
                "timestamp": f"2026-05-01 {h}:00:00",
                "hour": int(h),
                "cups": cups_list[0],
                "use": "Heating",
                "consumption_kwh": 1234.56,
                "generation_kwh": 5000.78,
                "share_pct": "62.5%",
                "estimated_share_pct": "62.5%",
                "solar_efficiency": 82,
            }
        )
    opt_result.hourly_result = HourlyOptimizationResult(
        profile_matrix=profile_matrix,
        time_series_df=pd.DataFrame(ts_rows),
    )

    csv_paths = ReportExporter(output_dir=tmp_path).export_all(
        opt_result, meta, formats="csv", precision=2
    )
    assert len(csv_paths) == 7

    for p in csv_paths:
        text = p.read_text(encoding="utf-8")
        lines = text.strip().splitlines()
        assert ";" in lines[0]
        for line in lines[1:]:
            assert ";" in line
            for part in line.split(";"):
                assert not (part.count(",") > 1 or ("," in part and "." in part))

    # Check monthly shares CSV specific values
    monthly_path = next(p for p in csv_paths if "_esd_monthly_shares.csv" in p.name)
    monthly_text = monthly_path.read_text(encoding="utf-8")
    assert "60,00%" in monthly_text
    assert "40,00%" in monthly_text

    # Check hourly shares CSV specific values
    shares_path = next(p for p in csv_paths if "_esd_hourly_shares.csv" in p.name)
    shares_text = shares_path.read_text(encoding="utf-8")
    assert "1234,56" in shares_text
    assert "5000,78" in shares_text
    assert "62,5%" in shares_text
    assert "82" in shares_text


def test_report_exporter_class(tmp_path: Path) -> None:
    opt_result, meta = create_dummy_optimization_result()
    out_dir = tmp_path / "custom_output"
    exporter = ReportExporter(
        output_dir=out_dir,
        delimiter=";",
        decimal_char=",",
        timestamp="20261025_120000",
    )
    assert exporter.output_dir == out_dir
    assert exporter.delimiter == ";"
    assert exporter.decimal_char == ","
    assert exporter.timestamp == "20261025_120000"

    # Test all exports via ReportExporter instance
    exported = exporter.export_all(opt_result, meta, formats="all", precision=1)
    assert len(exported) == 8
    for p in exported:
        assert p.exists()
        assert p.parent == out_dir
        assert p.name.startswith("20261025_120000")


def test_month_abbr_consolidation_and_formatter() -> None:
    """Ensure MONTH_ABBR_EN/ES contain 12 months ('01'..'12') and format_month_abbr resolves cleanly."""
    expected_en = [
        "Jan",
        "Feb",
        "Mar",
        "Apr",
        "May",
        "Jun",
        "Jul",
        "Aug",
        "Sep",
        "Oct",
        "Nov",
        "Dec",
    ]
    expected_es = [
        "Ene",
        "Feb",
        "Mar",
        "Abr",
        "May",
        "Jun",
        "Jul",
        "Ago",
        "Sep",
        "Oct",
        "Nov",
        "Dic",
    ]

    assert len(MONTH_ABBR_EN) == 12
    assert len(MONTH_ABBR_ES) == 12

    for i in range(1, 13):
        k = f"{i:02d}"
        assert MONTH_ABBR_EN[k] == expected_en[i - 1]
        assert MONTH_ABBR_ES[k] == expected_es[i - 1]
        assert format_month_abbr(k, lang="en") == expected_en[i - 1]
        assert format_month_abbr(k, lang="es") == expected_es[i - 1]
        assert format_month_abbr(i, lang="en") == expected_en[i - 1]
        assert format_month_abbr(i, lang="es") == expected_es[i - 1]
        assert format_month_abbr(f"2026-{k}", lang="en") == expected_en[i - 1]
        assert format_month_abbr(f"2026-{k}", lang="es") == expected_es[i - 1]


def test_sanitize_formula_injection_helper() -> None:
    """sanitize_formula_injection escapes dangerous spreadsheet prefixes while preserving safe values."""
    assert sanitize_formula_injection("=SUM(1,2)") == "'=SUM(1,2)"
    assert sanitize_formula_injection("+cmd|' /C calc'!A0") == "'+cmd|' /C calc'!A0"
    assert sanitize_formula_injection("-MinusUse") == "'-MinusUse"
    assert sanitize_formula_injection("@SUM(A1:A10)") == "'@SUM(A1:A10)"
    assert sanitize_formula_injection("\tTabbed") == "'\tTabbed"
    assert sanitize_formula_injection("\rCarriage") == "'\rCarriage"

    # Leading-whitespace bypass payloads
    assert sanitize_formula_injection(" =SUM(1,2)") == "' =SUM(1,2)"
    assert sanitize_formula_injection("  +cmd|' /C calc'!A0") == "'  +cmd|' /C calc'!A0"
    assert sanitize_formula_injection("   -MinusUse") == "'   -MinusUse"
    assert sanitize_formula_injection("\n@SUM(A1:A10)") == "'\n@SUM(A1:A10)"
    assert sanitize_formula_injection(" \t=1+1") == "' \t=1+1"

    assert sanitize_formula_injection("Aerotermia") == "Aerotermia"
    assert sanitize_formula_injection("Garaje") == "Garaje"
    assert sanitize_formula_injection("Community Lighting") == "Community Lighting"
    assert sanitize_formula_injection("Ascensor 1") == "Ascensor 1"
    assert sanitize_formula_injection("   ") == "   "
    assert sanitize_formula_injection("'=1+1") == "'=1+1"
    assert sanitize_formula_injection("") == ""

    assert sanitize_formula_injection(None) is None
    assert sanitize_formula_injection(123) == 123
    assert sanitize_formula_injection(45.67) == 45.67
    assert sanitize_formula_injection(True) is True

    assert set(FORMULA_INJECTION_PREFIXES) == {"=", "+", "-", "@", "\t", "\r"}


def test_formula_injection_neutralized_in_monthly_and_hourly_shares_csv(tmp_path: Path) -> None:
    """Monthly shares and hourly shares CSV exports prefix formula-starting use labels with single quote."""
    c1 = CupsMonthlyMetrics(
        cups="ES0021000000000001AA",
        use="=2+2",
        month="2026-05",
        beta=0.6,
        consumption_kwh=500.0,
        generation_allocated_kwh=600.0,
        self_consumed_kwh=480.0,
        surplus_kwh=120.0,
        grid_demand_kwh=20.0,
        self_consumption_rate=80.0,
        solar_coverage_rate=96.0,
    )
    c2 = CupsMonthlyMetrics(
        cups="ES0021000000000002BB",
        use="@SUM(B1:B10)",
        month="2026-05",
        beta=0.4,
        consumption_kwh=300.0,
        generation_allocated_kwh=400.0,
        self_consumed_kwh=270.0,
        surplus_kwh=130.0,
        grid_demand_kwh=30.0,
        self_consumption_rate=67.5,
        solar_coverage_rate=90.0,
    )
    m1 = CommunityMonthlyMetrics(
        month="2026-05",
        strategy=OptimizationStrategy.OPTIMAL,
        total_generation_kwh=1000.0,
        total_consumption_kwh=800.0,
        total_self_consumed_kwh=750.0,
        total_surplus_kwh=250.0,
        total_grid_demand_kwh=50.0,
        self_consumption_rate=75.0,
        solar_coverage_rate=93.75,
        beta_sum=1.0,
        cups_metrics=[c1, c2],
    )

    time_series_df = pd.DataFrame(
        [
            {
                "timestamp": "2026-05-01 12:00:00",
                "cups": "ES0021000000000001AA",
                "use": "+cmd|' /C calc'!A0",
                "share_pct": "60.00",
                "estimated_share_pct": "60.00",
            },
            {
                "timestamp": "2026-05-01 12:00:00",
                "cups": "ES0021000000000002BB",
                "use": "Normal Use",
                "share_pct": "40.00",
                "estimated_share_pct": "40.00",
            },
        ]
    )

    profile_matrix = HourlyProfileMatrix(
        hours=[f"{h:02d}" for h in range(24)],
        cups_list=["ES0021000000000001AA", "ES0021000000000002BB"],
        matrix={"ES0021000000000001AA": {"12": 0.6}, "ES0021000000000002BB": {"12": 0.4}},
        hourly_sums={"12": 1.0},
        average_shares={"ES0021000000000001AA": 0.6, "ES0021000000000002BB": 0.4},
        average_sum=1.0,
        cups_uses={"ES0021000000000001AA": "-MinusFormula", "ES0021000000000002BB": "Normal Use"},
    )

    result = OptimizationResult(
        strategy=OptimizationStrategy.OPTIMAL,
        monthly_results=[m1],
        total_summary=m1,
        baselines={},
        hourly_result=HourlyOptimizationResult(
            time_series_df=time_series_df,
            profile_matrix=profile_matrix,
        ),
        cups_uses={"ES0021000000000001AA": "=2+2", "ES0021000000000002BB": "@SUM(B1:B10)"},
    )

    exporter = ReportExporter(output_dir=tmp_path, timestamp="20260531_test")

    # 1. Test export_monthly_shares_csv
    monthly_csv = exporter.export_monthly_shares_csv(result)
    raw_text = monthly_csv.read_text(encoding="utf-8")
    assert "'=2+2" in raw_text
    assert "'@SUM(B1:B10)" in raw_text

    df_monthly = pd.read_csv(monthly_csv, sep=";", decimal=",")
    assert set(df_monthly["use"].tolist()) == {"'=2+2", "'@SUM(B1:B10)"}

    # 2. Test export_hourly_shares_csv
    shares_csv = exporter.export_hourly_shares_csv(result)
    df_shares = pd.read_csv(shares_csv, sep=";")
    assert (
        df_shares[df_shares["cups"] == "ES0021000000000001AA"]["use"].iloc[0]
        == "'+cmd|' /C calc'!A0"
    )
    assert df_shares[df_shares["cups"] == "ES0021000000000002BB"]["use"].iloc[0] == "Normal Use"


def test_formula_injection_neutralized_in_curated_csv_and_excel(tmp_path: Path) -> None:
    """Curated CSV and Excel exports escape formula injection in the use column."""
    import openpyxl

    from src.curation.models import (
        CuratedCupsReading,
        CuratedDataset,
        CuratedHourRecord,
        CuratedSummary,
    )

    rec = CuratedHourRecord(
        timestamp="2026-05-01 12:00:00",
        generation=15.0,
        cups=[
            CuratedCupsReading(
                id="ES0021000000000001AA",
                use="=1+1",
                consumption=6.0,
                primary=True,
                self_consumption=10.0,
                exported_energy=5.0,
                imported_energy=0.0,
            ),
            CuratedCupsReading(
                id="ES0021000000000002BB",
                use="Aerotermia",
                consumption=4.0,
            ),
        ],
    )

    dataset = CuratedDataset(
        records=[rec],
        summary=CuratedSummary(
            total_hours=1,
            reconciled_hours_count=0,
            recovered_kwh=0.0,
            total_generation_kwh=15.0,
            total_consumption_kwh=10.0,
            start_time="2026-05-01 12:00:00",
            end_time="2026-05-01 12:00:00",
            cups_count=2,
            primary_cups="ES0021000000000001AA",
        ),
        cups_configs={},
    )

    exporter = ReportExporter(output_dir=tmp_path, timestamp="20260531_curated")

    # 1. Curated CSV export
    csv_file = exporter.export_curated_dataset(dataset)
    raw_csv = csv_file.read_text(encoding="utf-8")
    assert "'=1+1" in raw_csv
    assert "Aerotermia" in raw_csv

    df_csv = pd.read_csv(csv_file, sep=";", decimal=",")
    assert df_csv[df_csv["cups_id"] == "ES0021000000000001AA"]["use"].iloc[0] == "'=1+1"
    assert df_csv[df_csv["cups_id"] == "ES0021000000000002BB"]["use"].iloc[0] == "Aerotermia"

    # 2. Curated Excel export
    excel_file = exporter.export_curated_excel(dataset)
    assert excel_file.exists()

    wb = openpyxl.load_workbook(excel_file)
    ws = wb.active
    assert ws is not None

    headers = [cell.value for cell in ws[1]]
    use_col_idx = headers.index("use") + 1

    val_row2 = ws.cell(row=2, column=use_col_idx).value
    assert val_row2 == "'=1+1"

    val_row3 = ws.cell(row=3, column=use_col_idx).value
    assert val_row3 == "Aerotermia"


def test_export_interactive_html_includes_total_footer(tmp_path: Path) -> None:
    """Ensure ReportExporter.export_interactive_html produces 4-way progression, Chapter 1 <tfoot>, and 100.0%."""
    opt_result, meta = create_dummy_optimization_result()
    html_path = ReportExporter(output_dir=tmp_path).export_interactive_html(
        opt_result, meta, precision=2
    )
    assert html_path.exists()
    content = html_path.read_text(encoding="utf-8")
    assert "Fortnight Share (24 Periods)" in content
    assert "<tfoot>" in content
    assert "COMMUNITY TOTAL" in content
    assert "100.0%" in content
    assert 'id="ch-tables"' not in content


def test_formula_injection_neutralized_across_all_string_columns_and_lite_exports(
    tmp_path: Path,
) -> None:
    """Leading-whitespace and multi-column formula payloads are neutralized across all CSV/Excel exports."""
    import openpyxl

    from src.curation.models import (
        CuratedCupsReading,
        CuratedDataset,
        CuratedHourRecord,
        CuratedSummary,
    )

    cups_formula = " =CUPS_FORMULA"
    c1 = CupsMonthlyMetrics(
        cups=cups_formula,
        use=" =2+2",
        month="2026-05",
        beta=0.6,
        consumption_kwh=500.0,
        generation_allocated_kwh=600.0,
        self_consumed_kwh=480.0,
        surplus_kwh=120.0,
        grid_demand_kwh=20.0,
        self_consumption_rate=80.0,
        solar_coverage_rate=96.0,
    )
    c2 = CupsMonthlyMetrics(
        cups="ES0021000000000002BB",
        use="  +SUM(A1:A2)",
        month="2026-05",
        beta=0.4,
        consumption_kwh=300.0,
        generation_allocated_kwh=400.0,
        self_consumed_kwh=270.0,
        surplus_kwh=130.0,
        grid_demand_kwh=30.0,
        self_consumption_rate=67.5,
        solar_coverage_rate=90.0,
    )
    m1 = CommunityMonthlyMetrics(
        month="2026-05",
        strategy=OptimizationStrategy.OPTIMAL,
        total_generation_kwh=1000.0,
        total_consumption_kwh=800.0,
        total_self_consumed_kwh=750.0,
        total_surplus_kwh=250.0,
        total_grid_demand_kwh=50.0,
        self_consumption_rate=75.0,
        solar_coverage_rate=93.75,
        beta_sum=1.0,
        cups_metrics=[c1, c2],
    )
    f1 = CommunityMonthlyMetrics(
        month="2026-05-1",
        strategy=OptimizationStrategy.OPTIMAL,
        total_generation_kwh=500.0,
        total_consumption_kwh=400.0,
        total_self_consumed_kwh=375.0,
        total_surplus_kwh=125.0,
        total_grid_demand_kwh=25.0,
        self_consumption_rate=75.0,
        solar_coverage_rate=93.75,
        beta_sum=1.0,
        cups_metrics=[c1, c2],
    )
    time_series_df = pd.DataFrame(
        [
            {
                "timestamp": "2026-05-01 12:00:00",
                "cups": cups_formula,
                "use": "\t@cmd|' /C calc'!A0",
                "share_pct": "60.00",
                "estimated_share_pct": "60.00",
            },
            {
                "timestamp": "2026-05-01 12:00:00",
                "cups": "ES0021000000000002BB",
                "use": "Normal Use",
                "share_pct": "40.00",
                "estimated_share_pct": "40.00",
            },
        ]
    )
    profile_matrix = HourlyProfileMatrix(
        hours=[f"{h:02d}" for h in range(24)],
        cups_list=[cups_formula, "ES0021000000000002BB"],
        matrix={cups_formula: {"12": 0.6}, "ES0021000000000002BB": {"12": 0.4}},
        hourly_sums={"12": 1.0},
        average_shares={cups_formula: 0.6, "ES0021000000000002BB": 0.4},
        average_sum=1.0,
        cups_uses={cups_formula: " =2+2", "ES0021000000000002BB": "  +SUM(A1:A2)"},
    )
    result = OptimizationResult(
        strategy=OptimizationStrategy.OPTIMAL,
        monthly_results=[m1],
        fortnight_results=[f1],
        total_summary=m1,
        baselines={},
        hourly_result=HourlyOptimizationResult(
            time_series_df=time_series_df,
            profile_matrix=profile_matrix,
        ),
        cups_list=[cups_formula, "ES0021000000000002BB"],
        cups_uses={cups_formula: " =2+2", "ES0021000000000002BB": "  +SUM(A1:A2)"},
    )

    exporter = ReportExporter(output_dir=tmp_path, timestamp="20260531_all")
    for csv_path in (
        exporter.export_monthly_shares_csv(result),
        exporter.export_monthly_shares_lite_csv(result),
        exporter.export_fortnight_shares_csv(result),
        exporter.export_fortnight_shares_lite_csv(result),
    ):
        df = pd.read_csv(csv_path, sep=";", decimal=",")
        assert "' =CUPS_FORMULA" in df["cups"].tolist()
        assert "' =2+2" in df["use"].tolist()
        assert "'  +SUM(A1:A2)" in df["use"].tolist()

    df_hourly = pd.read_csv(exporter.export_hourly_shares_csv(result), sep=";")
    assert "' =CUPS_FORMULA" in df_hourly["cups"].tolist()
    assert "'\t@cmd|' /C calc'!A0" in df_hourly["use"].tolist()

    # Curated CSV & Excel must escape string columns (including leading whitespace) without touching negative floats
    rec = CuratedHourRecord(
        timestamp="2026-05-01 12:00:00",
        generation=15.0,
        cups=[
            CuratedCupsReading(
                id=" =CUPS_ID",
                use=" =LeadingSpaceFormula",
                consumption=6.0,
                primary=True,
                self_consumption=10.0,
                exported_energy=5.0,
                imported_energy=0.0,
            ),
        ],
        temperature=-3.5,
        cloud_cover=20,
    )
    curated_ds = CuratedDataset(
        records=[rec],
        summary=CuratedSummary(
            total_hours=1,
            reconciled_hours_count=0,
            recovered_kwh=0.0,
            total_generation_kwh=15.0,
            total_consumption_kwh=6.0,
            start_time="2026-05-01 12:00:00",
            end_time="2026-05-01 12:00:00",
            cups_count=1,
            primary_cups=" =CUPS_ID",
        ),
        cups_configs={},
    )
    curated_csv = exporter.export_curated_dataset(curated_ds)
    df_curated = pd.read_csv(curated_csv, sep=";", decimal=",")
    assert df_curated["cups_id"].iloc[0] == "' =CUPS_ID"
    assert df_curated["use"].iloc[0] == "' =LeadingSpaceFormula"
    assert df_curated["temperature"].iloc[0] == -3.5

    curated_xlsx = exporter.export_curated_excel(curated_ds)
    wb = openpyxl.load_workbook(curated_xlsx)
    ws = wb.active
    assert ws is not None
    headers = [cell.value for cell in ws[1]]
    assert ws.cell(row=2, column=headers.index("cups_id") + 1).value == "' =CUPS_ID"
    assert ws.cell(row=2, column=headers.index("use") + 1).value == "' =LeadingSpaceFormula"
    assert ws.cell(row=2, column=headers.index("temperature") + 1).value == -3.5


def test_streaming_excel_export_styling_and_linearity(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Verify write_only streaming Excel export preserves styling and reuses prebuilt DataFrames."""
    import openpyxl

    from src.curation.models import (
        CuratedCupsReading,
        CuratedDataset,
        CuratedHourRecord,
        CuratedSummary,
    )

    records = [
        CuratedHourRecord(
            timestamp=f"2026-05-01 {hour:02d}:00:00",
            generation=10.0,
            cups=[
                CuratedCupsReading(
                    id="ES0021000000000001AA",
                    use="Pool",
                    consumption=4.0,
                    self_consumption=3.0,
                    exported_energy=2.0,
                    imported_energy=1.0,
                ),
                CuratedCupsReading(
                    id="ES0021000000000002BB",
                    use="Lift",
                    consumption=2.0,
                    self_consumption=2.0,
                    exported_energy=3.0,
                    imported_energy=0.0,
                ),
            ],
            temperature=18.5,
            cloud_cover=10,
        )
        for hour in range(3)
    ]
    curated_ds = CuratedDataset(
        records=records,
        summary=CuratedSummary(
            total_hours=3,
            reconciled_hours_count=0,
            recovered_kwh=0.0,
            total_generation_kwh=30.0,
            total_consumption_kwh=18.0,
            start_time="2026-05-01 00:00:00",
            end_time="2026-05-01 02:00:00",
            cups_count=2,
            primary_cups=None,
        ),
        cups_configs={},
    )
    prebuilt_df = curated_ds.to_dataframe()
    monkeypatch.setattr(
        curated_ds,
        "to_dataframe",
        lambda: (_ for _ in ()).throw(AssertionError("to_dataframe should not run again")),
    )

    exporter = ReportExporter(output_dir=tmp_path, timestamp="20260531_stream")
    xlsx_path = exporter.export_curated_excel(curated_ds, df=prebuilt_df)

    wb = openpyxl.load_workbook(xlsx_path)
    ws = wb.active
    assert ws is not None
    assert ws.freeze_panes == "A2"
    assert ws.auto_filter.ref == "A1:U7"
    assert ws.views.sheetView[0].showGridLines is True
    assert ws.column_dimensions["A"].width == 21
    assert ws.cell(row=1, column=1).fill.start_color.rgb == "002B4C7E"
    assert ws.cell(row=2, column=7).value in ("✅", "❌")
    assert ws.cell(row=2, column=12).value in ("✅", "❌")

    # Hour 00 (rows 2-3): plain, Hour 01 (rows 4-5): tinted, Hour 02 (rows 6-7): plain
    assert (
        ws.cell(row=2, column=1).fill.start_color.rgb
        == ws.cell(row=3, column=1).fill.start_color.rgb
    )
    assert ws.cell(row=4, column=1).fill.start_color.rgb == "00F4F6F9"
    assert (
        ws.cell(row=4, column=1).fill.start_color.rgb
        == ws.cell(row=5, column=1).fill.start_color.rgb
    )
    assert (
        ws.cell(row=6, column=1).fill.start_color.rgb
        == ws.cell(row=2, column=1).fill.start_color.rgb
    )
    assert (
        ws.cell(row=4, column=1).fill.start_color.rgb
        != ws.cell(row=2, column=1).fill.start_color.rgb
    )


def test_export_monthly_generation_csv_multi_year_from_generation_df(tmp_path: Path) -> None:
    """Monthly generation CSV aggregates all available year-months from generation_df."""
    dec_hours = pd.date_range("2025-12-22 00:00:00", "2025-12-31 23:00:00", freq="h")
    jan_hours = pd.date_range("2026-01-01 00:00:00", "2026-01-31 23:00:00", freq="h")
    nov_hours = pd.date_range("2026-11-01 00:00:00", "2026-11-05 23:00:00", freq="h")

    rows = (
        [{"timestamp": dt.strftime("%Y-%m-%d %H:%M:%S"), "generation": "1,25"} for dt in dec_hours]
        + [{"timestamp": dt.strftime("%Y-%m-%d %H:%M:%S"), "generation": "2,5"} for dt in jan_hours]
        + [{"timestamp": dt.strftime("%Y-%m-%d %H:%M:%S"), "generation": "3,0"} for dt in nov_hours]
    )
    gen_df = pd.DataFrame(rows)

    csv_path = ReportExporter(
        output_dir=tmp_path, timestamp="20261211_120000"
    ).export_monthly_generation_csv(generation_df=gen_df)

    assert csv_path.exists()
    assert csv_path.name == "20261211_120000_esd_monthly_generation.csv"

    df = pd.read_csv(csv_path, sep=";", decimal=",", dtype={"month": str, "period": str})
    assert list(df.columns) == [
        "year",
        "month",
        "period",
        "generation_kwh",
        "daily_avg_kwh",
        "days_observed",
        "days_in_month",
        "hours_observed",
        "complete_month",
    ]
    assert list(df["period"]) == ["2025-12", "2026-01", "2026-11"]

    # 2025-12: 10 days * 24h * 1.25 = 300.0 kWh (incomplete)
    assert df.iloc[0]["year"] == 2025
    assert df.iloc[0]["month"] == "12"
    assert df.iloc[0]["generation_kwh"] == 300.0
    assert df.iloc[0]["daily_avg_kwh"] == 30.0
    assert df.iloc[0]["days_observed"] == 10
    assert df.iloc[0]["days_in_month"] == 31
    assert df.iloc[0]["hours_observed"] == 240
    assert bool(df.iloc[0]["complete_month"]) is False

    # 2026-01: 31 days * 24h * 2.5 = 1860.0 kWh (complete)
    assert df.iloc[1]["year"] == 2026
    assert df.iloc[1]["month"] == "01"
    assert df.iloc[1]["generation_kwh"] == 1860.0
    assert df.iloc[1]["daily_avg_kwh"] == 60.0
    assert df.iloc[1]["days_observed"] == 31
    assert df.iloc[1]["days_in_month"] == 31
    assert df.iloc[1]["hours_observed"] == 744
    assert bool(df.iloc[1]["complete_month"]) is True

    # 2026-11: 5 days * 24h * 3.0 = 360.0 kWh (incomplete)
    assert df.iloc[2]["year"] == 2026
    assert df.iloc[2]["month"] == "11"
    assert df.iloc[2]["generation_kwh"] == 360.0
    assert df.iloc[2]["daily_avg_kwh"] == 72.0
    assert df.iloc[2]["days_observed"] == 5
    assert df.iloc[2]["days_in_month"] == 30
    assert df.iloc[2]["hours_observed"] == 120
    assert bool(df.iloc[2]["complete_month"]) is False


def test_export_monthly_generation_csv_fallbacks_and_empty(tmp_path: Path) -> None:
    """Monthly generation CSV falls back cleanly to aligned_dataset, opt_result, or empty header."""
    from src.ingestion.schema import AlignedDataset

    opt_result, summary = create_dummy_optimization_result()

    # 1. Fallback to aligned_dataset when generation_df is None
    dates = pd.date_range("2026-05-01 00:00:00", "2026-05-31 23:00:00", freq="h")
    aln_df = pd.DataFrame(
        {"generation_kwh": [1.5] * len(dates)},
        index=dates.strftime("%Y-%m-%d %H:%M:%S"),
    )
    aligned = AlignedDataset(
        data=aln_df,
        cups_list=summary.cups_list,
        metadata=summary,
        monthly_groups={"2026-05": aln_df},
    )
    p_aln = ReportExporter(
        output_dir=tmp_path, timestamp="20260531_aln"
    ).export_monthly_generation_csv(
        opt_result=opt_result,
        ingestion_summary=summary,
        aligned_dataset=aligned,
    )
    df_aln = pd.read_csv(p_aln, sep=";", decimal=",", dtype={"month": str, "period": str})
    assert len(df_aln) == 1
    assert df_aln.iloc[0]["period"] == "2026-05"
    assert df_aln.iloc[0]["generation_kwh"] == 1116.0
    assert bool(df_aln.iloc[0]["complete_month"]) is True

    # 2. Fallback to opt_result.monthly_results when generation_df and aligned_dataset are None
    p_opt = ReportExporter(
        output_dir=tmp_path, timestamp="20260531_opt"
    ).export_monthly_generation_csv(
        opt_result=opt_result,
        ingestion_summary=summary,
    )
    df_opt = pd.read_csv(p_opt, sep=";", decimal=",", dtype={"month": str, "period": str})
    assert len(df_opt) == 1
    assert df_opt.iloc[0]["period"] == "2026-05"
    assert df_opt.iloc[0]["generation_kwh"] == 1000.0
    assert df_opt.iloc[0]["days_observed"] == 31
    assert df_opt.iloc[0]["hours_observed"] == 744
    assert bool(df_opt.iloc[0]["complete_month"]) is True

    # 3. Empty inputs produce valid header-only CSV
    p_empty = ReportExporter(
        output_dir=tmp_path, timestamp="20260531_empty"
    ).export_monthly_generation_csv()
    df_empty = pd.read_csv(p_empty, sep=";", decimal=",")
    assert df_empty.empty
    assert list(df_empty.columns) == [
        "year",
        "month",
        "period",
        "generation_kwh",
        "daily_avg_kwh",
        "days_observed",
        "days_in_month",
        "hours_observed",
        "complete_month",
    ]


def test_export_generation_csvs_daylight_only_huawei_completeness(tmp_path: Path) -> None:
    """Daylight-only PV months/fortnights (nighttime NaN) export complete=True while outages export False."""
    rows: list[dict[str, object]] = []
    # Full Jan 2026: 31/31 days with 11 daylight hours/day (08:00-18:00), nighttime NaN
    for day in range(1, 32):
        for hr in range(24):
            val = "2,0" if 8 <= hr <= 18 else None
            rows.append({"timestamp": f"2026-01-{day:02d} {hr:02d}:00:00", "generation": val})
    # Outage Sep 2026: only days 1..11 have daylight readings
    for day in range(1, 31):
        for hr in range(24):
            val = "3,0" if (day <= 11 and 8 <= hr <= 18) else None
            rows.append({"timestamp": f"2026-09-{day:02d} {hr:02d}:00:00", "generation": val})

    gen_df = pd.DataFrame(rows)
    exporter = ReportExporter(output_dir=tmp_path, timestamp="20261214_190000")

    m_csv = exporter.export_monthly_generation_csv(generation_df=gen_df)
    m_df = pd.read_csv(m_csv, sep=";", decimal=",", dtype={"month": str, "period": str})
    assert list(m_df["period"]) == ["2026-01", "2026-09"]
    assert bool(m_df.iloc[0]["complete_month"]) is True
    assert bool(m_df.iloc[1]["complete_month"]) is False

    f_csv = exporter.export_fortnight_generation_csv(generation_df=gen_df)
    f_df = pd.read_csv(f_csv, sep=";", decimal=",", dtype={"month": str, "period": str})
    f_complete = dict(zip(f_df["period"], f_df["complete_fortnight"], strict=True))
    assert bool(f_complete["2026-01-1"]) is True
    assert bool(f_complete["2026-01-2"]) is True
    assert bool(f_complete["2026-09-1"]) is False


def test_export_fortnight_generation_csv_multi_year_from_generation_df(tmp_path: Path) -> None:
    """Fortnight generation CSV splits each month into days 1-15 and 16-end across all years."""
    dec_fn2_hours = pd.date_range("2025-12-22 00:00:00", "2025-12-31 23:00:00", freq="h")
    jan_hours = pd.date_range("2026-01-01 00:00:00", "2026-01-31 23:00:00", freq="h")
    feb_fn1_hours = pd.date_range("2026-02-01 00:00:00", "2026-02-05 23:00:00", freq="h")

    rows = (
        [
            {"timestamp": dt.strftime("%Y-%m-%d %H:%M:%S"), "generation": "1,0"}
            for dt in dec_fn2_hours
        ]
        + [{"timestamp": dt.strftime("%Y-%m-%d %H:%M:%S"), "generation": "2,0"} for dt in jan_hours]
        + [
            {"timestamp": dt.strftime("%Y-%m-%d %H:%M:%S"), "generation": "3,0"}
            for dt in feb_fn1_hours
        ]
    )
    gen_df = pd.DataFrame(rows)

    csv_path = ReportExporter(
        output_dir=tmp_path, timestamp="20261212_120000"
    ).export_fortnight_generation_csv(generation_df=gen_df)

    assert csv_path.exists()
    assert csv_path.name == "20261212_120000_esd_fortnight_generation.csv"

    df = pd.read_csv(csv_path, sep=";", decimal=",", dtype={"month": str, "period": str})
    assert list(df.columns) == [
        "year",
        "month",
        "fortnight",
        "period",
        "generation_kwh",
        "daily_avg_kwh",
        "days_observed",
        "days_in_fortnight",
        "hours_observed",
        "complete_fortnight",
    ]
    assert list(df["period"]) == ["2025-12-2", "2026-01-1", "2026-01-2", "2026-02-1"]

    # 2025-12-2: 10 days (22..31 of 16..31) * 24h * 1.0 = 240.0 kWh (incomplete)
    assert df.iloc[0]["year"] == 2025
    assert df.iloc[0]["month"] == "12"
    assert df.iloc[0]["fortnight"] == 2
    assert df.iloc[0]["generation_kwh"] == 240.0
    assert df.iloc[0]["daily_avg_kwh"] == 24.0
    assert df.iloc[0]["days_observed"] == 10
    assert df.iloc[0]["days_in_fortnight"] == 16
    assert df.iloc[0]["hours_observed"] == 240
    assert bool(df.iloc[0]["complete_fortnight"]) is False

    # 2026-01-1: 15 days * 24h * 2.0 = 720.0 kWh (complete)
    assert df.iloc[1]["fortnight"] == 1
    assert df.iloc[1]["generation_kwh"] == 720.0
    assert df.iloc[1]["daily_avg_kwh"] == 48.0
    assert df.iloc[1]["days_observed"] == 15
    assert df.iloc[1]["days_in_fortnight"] == 15
    assert df.iloc[1]["hours_observed"] == 360
    assert bool(df.iloc[1]["complete_fortnight"]) is True

    # 2026-01-2: 16 days * 24h * 2.0 = 768.0 kWh (complete)
    assert df.iloc[2]["fortnight"] == 2
    assert df.iloc[2]["generation_kwh"] == 768.0
    assert df.iloc[2]["daily_avg_kwh"] == 48.0
    assert df.iloc[2]["days_observed"] == 16
    assert df.iloc[2]["days_in_fortnight"] == 16
    assert df.iloc[2]["hours_observed"] == 384
    assert bool(df.iloc[2]["complete_fortnight"]) is True

    # 2026-02-1: 5 days * 24h * 3.0 = 360.0 kWh (incomplete)
    assert df.iloc[3]["fortnight"] == 1
    assert df.iloc[3]["generation_kwh"] == 360.0
    assert df.iloc[3]["days_observed"] == 5
    assert df.iloc[3]["days_in_fortnight"] == 15
    assert bool(df.iloc[3]["complete_fortnight"]) is False


def test_export_fortnight_generation_csv_fallbacks_and_empty(tmp_path: Path) -> None:
    """Fortnight generation CSV falls back cleanly to aligned_dataset, opt_result, or empty header."""
    from src.ingestion.schema import AlignedDataset
    from src.optimization.models import CommunityMonthlyMetrics

    opt_result, summary = create_dummy_optimization_result()

    # 1. Fallback to aligned_dataset when generation_df is None
    dates = pd.date_range("2026-05-01 00:00:00", "2026-05-31 23:00:00", freq="h")
    aln_df = pd.DataFrame(
        {"generation_kwh": [1.5] * len(dates)},
        index=dates.strftime("%Y-%m-%d %H:%M:%S"),
    )
    aligned = AlignedDataset(
        data=aln_df,
        cups_list=summary.cups_list,
        metadata=summary,
        monthly_groups={"2026-05": aln_df},
    )
    p_aln = ReportExporter(
        output_dir=tmp_path, timestamp="20260531_fn_aln"
    ).export_fortnight_generation_csv(
        opt_result=opt_result,
        ingestion_summary=summary,
        aligned_dataset=aligned,
    )
    df_aln = pd.read_csv(p_aln, sep=";", decimal=",", dtype={"month": str, "period": str})
    assert list(df_aln["period"]) == ["2026-05-1", "2026-05-2"]
    assert df_aln.iloc[0]["generation_kwh"] == 540.0
    assert df_aln.iloc[1]["generation_kwh"] == 576.0
    assert bool(df_aln.iloc[0]["complete_fortnight"]) is True
    assert bool(df_aln.iloc[1]["complete_fortnight"]) is True

    # 2. Fallback to opt_result.fortnight_results when generation_df and aligned_dataset are None
    opt_result.fortnight_results = [
        CommunityMonthlyMetrics(
            month="05-1",
            strategy="optimal",
            total_consumption_kwh=400.0,
            total_generation_kwh=450.0,
            total_self_consumed_kwh=350.0,
            total_surplus_kwh=100.0,
            total_grid_demand_kwh=50.0,
            self_consumption_rate=77.8,
            solar_coverage_rate=87.5,
            beta_sum=1.0,
            cups_metrics=[],
            has_data=True,
        ),
        CommunityMonthlyMetrics(
            month="05-2",
            strategy="optimal",
            total_consumption_kwh=400.0,
            total_generation_kwh=550.0,
            total_self_consumed_kwh=380.0,
            total_surplus_kwh=170.0,
            total_grid_demand_kwh=20.0,
            self_consumption_rate=69.1,
            solar_coverage_rate=95.0,
            beta_sum=1.0,
            cups_metrics=[],
            has_data=True,
        ),
    ]
    p_opt = ReportExporter(
        output_dir=tmp_path, timestamp="20260531_fn_opt"
    ).export_fortnight_generation_csv(
        opt_result=opt_result,
        ingestion_summary=summary,
    )
    df_opt = pd.read_csv(p_opt, sep=";", decimal=",", dtype={"month": str, "period": str})
    assert list(df_opt["period"]) == ["2026-05-1", "2026-05-2"]
    assert df_opt.iloc[0]["generation_kwh"] == 450.0
    assert df_opt.iloc[0]["days_in_fortnight"] == 15
    assert df_opt.iloc[1]["generation_kwh"] == 550.0
    assert df_opt.iloc[1]["days_in_fortnight"] == 16

    # 3. Empty inputs produce valid header-only CSV
    p_empty = ReportExporter(
        output_dir=tmp_path, timestamp="20260531_fn_empty"
    ).export_fortnight_generation_csv()
    df_empty = pd.read_csv(p_empty, sep=";", decimal=",")
    assert df_empty.empty
    assert list(df_empty.columns) == [
        "year",
        "month",
        "fortnight",
        "period",
        "generation_kwh",
        "daily_avg_kwh",
        "days_observed",
        "days_in_fortnight",
        "hours_observed",
        "complete_fortnight",
    ]


def test_export_preserves_full_precision_by_default_and_rounds_on_request(tmp_path: Path) -> None:
    """Verify CSV exporters preserve unrounded kWh floats by default and round only when decimals is passed."""
    c1 = "ES0021000000000001AA"
    # Choose values with >2 decimals where rounding each term breaks exact conservation
    cons_kwh = 10.1234
    gen_kwh = 15.6789
    sc_kwh = 8.4567
    surplus_kwh = gen_kwh - sc_kwh
    grid_kwh = cons_kwh - sc_kwh
    sc_rate = (sc_kwh / gen_kwh) * 100.0
    cov_rate = (sc_kwh / cons_kwh) * 100.0

    m_metrics = CupsMonthlyMetrics(
        cups=c1,
        use="Aerotermia",
        month="05",
        beta=1.0,
        consumption_kwh=cons_kwh,
        generation_allocated_kwh=gen_kwh,
        self_consumed_kwh=sc_kwh,
        surplus_kwh=surplus_kwh,
        grid_demand_kwh=grid_kwh,
        self_consumption_rate=sc_rate,
        solar_coverage_rate=cov_rate,
    )
    comm_m = CommunityMonthlyMetrics(
        month="05",
        strategy=OptimizationStrategy.OPTIMAL,
        total_consumption_kwh=cons_kwh,
        total_generation_kwh=gen_kwh,
        total_self_consumed_kwh=sc_kwh,
        total_surplus_kwh=surplus_kwh,
        total_grid_demand_kwh=grid_kwh,
        self_consumption_rate=sc_rate,
        solar_coverage_rate=cov_rate,
        beta_sum=1.0,
        cups_metrics=[m_metrics],
        has_data=True,
    )
    fn_metrics = CupsMonthlyMetrics(
        cups=c1,
        use="Aerotermia",
        month="05-1",
        beta=1.0,
        consumption_kwh=cons_kwh,
        generation_allocated_kwh=gen_kwh,
        self_consumed_kwh=sc_kwh,
        surplus_kwh=surplus_kwh,
        grid_demand_kwh=grid_kwh,
        self_consumption_rate=sc_rate,
        solar_coverage_rate=cov_rate,
    )
    comm_fn = CommunityMonthlyMetrics(
        month="05-1",
        strategy=OptimizationStrategy.OPTIMAL,
        total_consumption_kwh=cons_kwh,
        total_generation_kwh=gen_kwh,
        total_self_consumed_kwh=sc_kwh,
        total_surplus_kwh=surplus_kwh,
        total_grid_demand_kwh=grid_kwh,
        self_consumption_rate=sc_rate,
        solar_coverage_rate=cov_rate,
        beta_sum=1.0,
        cups_metrics=[fn_metrics],
        has_data=True,
    )
    opt_res = OptimizationResult(
        strategy=OptimizationStrategy.OPTIMAL,
        monthly_results=[comm_m],
        total_summary=comm_m,
        baselines={},
        fortnight_results=[comm_fn],
        cups_uses={c1: "Aerotermia"},
    )

    gen_dates = pd.date_range("2026-05-01 00:00:00", periods=48, freq="h")  # 2 days
    per_hour_gen = 0.123456
    gen_df = pd.DataFrame(
        {
            "timestamp": gen_dates.strftime("%Y-%m-%d %H:%M:%S"),
            "generation": [per_hour_gen] * len(gen_dates),
        }
    )
    expected_gen_sum = 48 * per_hour_gen
    expected_daily_avg = expected_gen_sum / 2.0

    exporter = ReportExporter(output_dir=tmp_path, timestamp="20260531_prec")

    # Default (decimals=None): full precision and exact conservation
    m_csv = exporter.export_monthly_shares_csv(opt_res)
    df_m = pd.read_csv(m_csv, sep=";", decimal=",")
    assert df_m.iloc[0]["consumption_kwh"] == pytest.approx(cons_kwh, abs=1e-12)
    assert df_m.iloc[0]["generation_kwh"] == pytest.approx(gen_kwh, abs=1e-12)
    assert df_m.iloc[0]["self_consumed_kwh"] + df_m.iloc[0]["grid_demand_kwh"] == pytest.approx(
        cons_kwh, abs=1e-12
    )

    fn_csv = exporter.export_fortnight_shares_csv(opt_res)
    df_fn = pd.read_csv(fn_csv, sep=";", decimal=",")
    assert df_fn.iloc[0]["consumption_kwh"] == pytest.approx(cons_kwh, abs=1e-12)
    assert df_fn.iloc[0]["self_consumed_kwh"] + df_fn.iloc[0]["grid_demand_kwh"] == pytest.approx(
        cons_kwh, abs=1e-12
    )

    mg_csv = exporter.export_monthly_generation_csv(generation_df=gen_df)
    df_mg = pd.read_csv(mg_csv, sep=";", decimal=",")
    assert df_mg.iloc[0]["generation_kwh"] == pytest.approx(expected_gen_sum, abs=1e-12)
    assert df_mg.iloc[0]["daily_avg_kwh"] == pytest.approx(expected_daily_avg, abs=1e-12)

    fg_csv = exporter.export_fortnight_generation_csv(generation_df=gen_df)
    df_fg = pd.read_csv(fg_csv, sep=";", decimal=",")
    assert df_fg.iloc[0]["generation_kwh"] == pytest.approx(expected_gen_sum, abs=1e-12)
    assert df_fg.iloc[0]["daily_avg_kwh"] == pytest.approx(expected_daily_avg, abs=1e-12)

    # Explicit decimals=2: rounded output when requested
    m_csv_r = exporter.export_monthly_shares_csv(opt_res, timestamp="20260531_r2", decimals=2)
    df_mr = pd.read_csv(m_csv_r, sep=";", decimal=",")
    assert df_mr.iloc[0]["consumption_kwh"] == round(cons_kwh, 2)
    assert df_mr.iloc[0]["generation_kwh"] == round(gen_kwh, 2)

    mg_csv_r = exporter.export_monthly_generation_csv(
        generation_df=gen_df, timestamp="20260531_r2", decimals=2
    )
    df_mgr = pd.read_csv(mg_csv_r, sep=";", decimal=",")
    assert df_mgr.iloc[0]["generation_kwh"] == round(expected_gen_sum, 2)
    assert df_mgr.iloc[0]["daily_avg_kwh"] == round(expected_daily_avg, 2)


def test_export_dataset_unified_and_fast_csv_preserves_dots_in_strings(tmp_path: Path) -> None:
    """Verify ReportExporter.export_dataset and _write_csv_fast fallback when text contains dots."""
    from src.curation.models import (
        ConsumptionDataset,
        ConsumptionSummary,
        CuratedCupsReading,
        CuratedDataset,
        CuratedHourRecord,
        CuratedSummary,
        GenerationDataset,
        GenerationRecord,
        GenerationSummary,
    )

    exporter = ReportExporter(output_dir=tmp_path, timestamp="20260531_unified")

    gen_ds = GenerationDataset(
        records=[GenerationRecord(timestamp="2026-05-01 12:00:00", generation=5.25)],
        summary=GenerationSummary(
            total_hours=1,
            source_files_count=1,
            total_generation_kwh=5.25,
            total_consumption_kwh=0.0,
            total_self_consumption_kwh=0.0,
            total_exported_kwh=0.0,
            total_imported_kwh=0.0,
            start_time="2026-05-01 12:00:00",
            end_time="2026-05-01 12:00:00",
        ),
    )
    g_csv, g_xlsx = exporter.export_dataset(gen_ds, base_name="generation", export_excel=False)
    assert g_csv.exists()
    assert not g_xlsx.exists()

    cons_ds = ConsumptionDataset(
        records=[],
        summary=ConsumptionSummary(
            total_records=0,
            total_hours=0,
            cups_count=0,
            cups_list=[],
            source_files_count=0,
            total_consumption_kwh=0.0,
            start_time="",
            end_time="",
        ),
    )
    c_csv, c_xlsx = exporter.export_dataset(cons_ds, base_name="consumption", export_excel=True)
    assert c_csv.exists()
    assert c_xlsx.exists()

    cur_ds = CuratedDataset(
        records=[
            CuratedHourRecord(
                timestamp="2026-05-01 12:00:00",
                generation=5.25,
                cups=[
                    CuratedCupsReading(
                        id="ES0021000000000001AA",
                        use="Portal 1.A",
                        consumption=1.234,
                        raw_consumption=1.234,
                    )
                ],
                total_consumption=1.234,
            )
        ],
        summary=CuratedSummary(
            total_hours=1,
            reconciled_hours_count=0,
            recovered_kwh=0.0,
            total_generation_kwh=5.25,
            total_consumption_kwh=1.234,
            start_time="2026-05-01 12:00:00",
            end_time="2026-05-01 12:00:00",
            cups_count=1,
            primary_cups=None,
        ),
        cups_configs={},
    )
    esd_csv, esd_xlsx = exporter.export_dataset(cur_ds, base_name="esd", export_excel=False)
    assert esd_csv.exists()
    assert not esd_xlsx.exists()
    raw_text = esd_csv.read_text(encoding="utf-8")
    assert "Portal 1.A" in raw_text
    assert "1,234" in raw_text
