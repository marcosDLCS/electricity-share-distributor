"""Unit tests for presentation layer, formatting, and terminal view helpers."""

from __future__ import annotations

from pathlib import Path

import pytest

from src.presentation.views.matrix import _format_heatmap_cell


def test_format_heatmap_cell_styling() -> None:
    """Verify that _format_heatmap_cell applies semantic CUSTOM_THEME heatmap tokens."""
    assert _format_heatmap_cell(None, "—") == "[dimmed]—[/dimmed]"

    res_zero = _format_heatmap_cell(0.0, "0.0%")
    assert "[heatmap.zero]0.0%[/heatmap.zero]" in res_zero

    res_five = _format_heatmap_cell(0.05, "5.0%")
    assert "[heatmap.zero]5.0%[/heatmap.zero]" in res_five

    res_ten = _format_heatmap_cell(0.10, "10.0%")
    assert "[heatmap.low]10.0%[/heatmap.low]" in res_ten

    res_thirty = _format_heatmap_cell(0.35, "35.0%")
    assert "[heatmap.mid]35.0%[/heatmap.mid]" in res_thirty

    res_seventy = _format_heatmap_cell(0.75, "75.0%")
    assert "[heatmap.high]75.0%[/heatmap.high]" in res_seventy


def test_render_community_summary_output() -> None:
    """Verify render_community_summary renders 6 KPIs, merged metadata, and drops 4-way table."""
    from src.ingestion.schema import IngestionSummary
    from src.optimization.models import CommunityMonthlyMetrics, OptimizationResult
    from src.presentation.console import console
    from src.presentation.story_data import (
        ConsumptionHistoryData,
        FortnightMatrixData,
        GenerationHistoryData,
        MonthlySeriesYear,
        SeasonalSpotlight,
        StoryReportContext,
    )
    from src.presentation.views.summary import render_community_summary

    summary = IngestionSummary(
        cups_count=2,
        cups_list=["ES0021000000000001AA", "ES0021000000000002BB"],
        consumption_files_loaded=2,
        generation_files_loaded=1,
        start_time="2026-05-01 00:00:00",
        end_time="2026-05-31 23:00:00",
        total_hours=744,
        missing_hours_count=0,
    )

    tot = CommunityMonthlyMetrics(
        month="Total",
        strategy="optimal",
        total_consumption_kwh=1500.0,
        total_generation_kwh=2000.0,
        solar_hours_generation_kwh=2000.0,
        solar_hours_consumption_kwh=1200.0,
        total_self_consumed_kwh=1100.0,
        total_surplus_kwh=900.0,
        total_grid_demand_kwh=400.0,
        self_consumption_rate=55.0,
        solar_coverage_rate=73.3,
        solar_hours_coverage_rate=91.7,
        beta_sum=1.0,
        cups_metrics=[],
        has_data=True,
    )

    opt_result = OptimizationResult(
        strategy="optimal",
        monthly_results=[tot],
        total_summary=tot,
        cups_list=summary.cups_list,
        cups_uses={"ES0021000000000001AA": "Aerotermia", "ES0021000000000002BB": "Garaje"},
        current_self_consumed_kwh=800.0,
        monthly_share_self_consumed_kwh=1100.0,
        hourly_share_self_consumed_kwh=1250.0,
    )

    cons_2026 = MonthlySeriesYear(
        year=2026,
        values=[None, None, None, None, 1500.0] + [None] * 7,
        statuses=["no_data", "no_data", "no_data", "no_data", "complete"] + ["no_data"] * 7,
        days=[(0, 31)] * 12,
        annual_total_kwh=1500.0,
        complete_months_count=1,
    )
    story_ctx = StoryReportContext(
        active_cups=[],
        consumption_history=ConsumptionHistoryData(
            years=[2026],
            cups_order=summary.cups_list,
            community={2026: cons_2026},
            by_cups={},
            reference_period_label="2026",
            reconciled_hours_count=0,
            recovered_kwh=0.0,
        ),
        generation_history=GenerationHistoryData(
            years=[],
            by_year={},
            solar_hours_demand_by_month=[None] * 12,
        ),
        seasonal_spotlight=SeasonalSpotlight(
            winter=None,
            summer=None,
            top_mover_cups="",
            top_mover_use="",
            top_mover_winter_pct=0.0,
            top_mover_summer_pct=0.0,
        ),
        fortnight_matrix=FortnightMatrixData(
            cups_list=[],
            cups_uses={},
            periods=[],
            matrix={},
            period_sums={},
            has_fortnight_data=False,
        ),
        has_multi_year_consumption=False,
        has_multi_year_generation=False,
    )

    with console.capture() as capture:
        render_community_summary(
            summary, tot, lang="en", opt_result=opt_result, story_context=story_ctx
        )

    output = capture.get()
    # Check 6 core energy KPIs
    assert "2,000.00 kWh" in output
    assert "1,500.00 kWh" in output
    assert "1,200.00 kWh" in output
    assert "1,100.00 kWh" in output
    assert "900.00 kWh" in output
    # Check merged metadata fields (CUPS, date range, peak month, readings)
    assert "2 CUPS" in output
    assert "2026-05-01" in output
    assert "2026-05-31" in output
    assert "May 2026 (1,500 kWh)" in output
    assert "744 h" in output
    # Check 4-way progression table is removed from console overview
    assert "Current (No Share)" not in output
    assert "Monthly Share (RD 244/2019)" not in output
    assert "Hourly Share (Order TED)" not in output


def test_decluttered_views_80col_en_es(tmp_path: object, monkeypatch: object) -> None:
    """Verify doctor, community summary, and export footer render cleanly <= 80 cols in EN/ES."""
    from io import StringIO
    from pathlib import Path

    from rich.console import Console

    from src.ingestion.doctor import DoctorReport, OverlapCheckResult, SeriesCheckResult
    from src.ingestion.schema import IngestionSummary
    from src.optimization.models import CommunityMonthlyMetrics, OptimizationResult
    from src.presentation.console import CUSTOM_THEME
    from src.presentation.views import common as common_view
    from src.presentation.views import doctor as doctor_view
    from src.presentation.views import summary as summary_view

    buf = StringIO()
    con = Console(file=buf, width=80, force_terminal=False, theme=CUSTOM_THEME)
    monkeypatch.setattr(doctor_view, "console", con)  # type: ignore[attr-defined]
    monkeypatch.setattr(summary_view, "console", con)  # type: ignore[attr-defined]
    monkeypatch.setattr(common_view, "console", con)  # type: ignore[attr-defined]

    report = DoctorReport(
        consumption_results=[
            SeriesCheckResult(
                identifier="ES0021000000000001AA",
                source_type="consumption",
                files_count=1,
                use="Aerotermia",
                is_primary=True,
                total_records=744,
                expected_hours=744,
                missing_hours=0,
                status="ok",
                notes=["All checks passed: zero gaps, no duplicates."],
            )
        ],
        generation_result=SeriesCheckResult(
            identifier="Huawei",
            source_type="generation",
            files_count=1,
            total_records=744,
            expected_hours=744,
            missing_hours=0,
            status="ok",
            notes=["All checks passed."],
        ),
        weather_result=SeriesCheckResult(
            identifier="Weather",
            source_type="weather",
            files_count=1,
            total_records=744,
            expected_hours=744,
            missing_hours=0,
            status="ok",
            notes=["All checks passed."],
        ),
        overlap=OverlapCheckResult(
            common_start="2026-05-01",
            common_end="2026-05-31",
            common_hours=744,
            cups_count=1,
        ),
        overall_status="ok",
        can_calculate=True,
    )

    summary = IngestionSummary(
        cups_count=1,
        cups_list=["ES0021000000000001AA"],
        consumption_files_loaded=1,
        generation_files_loaded=1,
        start_time="2026-05-01 00:00:00",
        end_time="2026-05-31 23:00:00",
        total_hours=744,
    )
    tot = CommunityMonthlyMetrics(
        month="Total",
        strategy="optimal",
        total_consumption_kwh=500.0,
        total_generation_kwh=800.0,
        solar_hours_generation_kwh=800.0,
        solar_hours_consumption_kwh=450.0,
        total_self_consumed_kwh=400.0,
        total_surplus_kwh=400.0,
        total_grid_demand_kwh=100.0,
        self_consumption_rate=50.0,
        solar_coverage_rate=80.0,
        solar_hours_coverage_rate=88.9,
        beta_sum=1.0,
        cups_metrics=[],
        has_data=True,
    )
    opt_res = OptimizationResult(
        strategy="optimal",
        monthly_results=[tot],
        total_summary=tot,
        cups_list=["ES0021000000000001AA"],
        cups_uses={"ES0021000000000001AA": "Aerotermia"},
        current_self_consumed_kwh=300.0,
        monthly_share_self_consumed_kwh=400.0,
    )

    for lang in ("en", "es"):
        buf.truncate(0)
        buf.seek(0)
        doctor_view.render_doctor_report(report, lang=lang)
        doc_out = buf.getvalue()
        assert "Diagnosis" not in doc_out
        assert "Diagnóstico │" not in doc_out
        assert "All checks…" not in doc_out
        assert "Open-Meteo Weather" in doc_out or "Met. Open-Meteo" in doc_out
        assert max(len(line) for line in doc_out.splitlines()) <= 80

        buf.truncate(0)
        buf.seek(0)
        summary_view.render_community_summary(summary, tot, lang=lang, opt_result=opt_res)
        common_view.render_export_success([Path(str(tmp_path)) / "report.csv"], lang=lang)
        sum_out = buf.getvalue()
        assert "✔" in sum_out
        assert max(len(line) for line in sum_out.splitlines()) <= 80


def test_unified_semantic_theme_and_rounded_framing_en_es(
    tmp_path: Path, monkeypatch: object
) -> None:
    """Enforce zero raw color literals or box.DOUBLE across views and clean 80-col EN/ES rendering."""
    import re
    from io import StringIO

    from rich.console import Console

    from src.curation.models import (
        CuratedCupsReading,
        CuratedDataset,
        CuratedHourRecord,
        CuratedSummary,
    )
    from src.domain.models import SupplyPoint
    from src.optimization.models import (
        CommunityMonthlyMetrics,
        CupsMonthlyMetrics,
        OptimizationResult,
    )
    from src.presentation.console import CUSTOM_THEME
    from src.presentation.views import common as common_view
    from src.presentation.views import curate as curate_view
    from src.presentation.views import matrix as matrix_view
    from src.presentation.views import summary as summary_view

    views_dir = Path("src/presentation/views")
    raw_color_re = re.compile(
        r"(\[(?:bold |dim )?(?:bright_)?(?:cyan|yellow|green|red|white|magenta|black|blue)\]|"
        r"\[dim\]|"
        r'(?:style|border_style|header_style)\s*=\s*"(?:bold |dim )?(?:bright_)?(?:cyan|yellow|green|red|white|magenta|black|blue|dim|bold)")'
    )
    for py_file in sorted(views_dir.glob("*.py")):
        src = py_file.read_text(encoding="utf-8")
        assert "box.DOUBLE" not in src, f"box.DOUBLE found in {py_file.name}"
        matches = raw_color_re.findall(src)
        assert not matches, f"Raw Rich style/color literal(s) in {py_file.name}: {matches}"

    buf = StringIO()
    con = Console(file=buf, width=80, force_terminal=False, theme=CUSTOM_THEME)
    for mod in (common_view, curate_view, matrix_view, summary_view):
        monkeypatch.setattr(mod, "console", con)  # type: ignore[attr-defined]

    cups_a = "ES0021000000000001AA"
    cups_b = "ES0021000000000002BB"
    months_sample = [
        CommunityMonthlyMetrics(
            month=m_str,
            strategy="optimal",
            total_consumption_kwh=500.0,
            total_generation_kwh=800.0,
            solar_hours_generation_kwh=800.0,
            solar_hours_consumption_kwh=450.0,
            total_self_consumed_kwh=400.0,
            total_surplus_kwh=400.0,
            total_grid_demand_kwh=100.0,
            self_consumption_rate=50.0,
            solar_coverage_rate=80.0,
            solar_hours_coverage_rate=88.9,
            beta_sum=1.0,
            cups_metrics=[
                CupsMonthlyMetrics(
                    cups=cups_a,
                    month=m_str,
                    beta=0.7,
                    consumption_kwh=350.0,
                    generation_allocated_kwh=560.0,
                    self_consumed_kwh=280.0,
                    surplus_kwh=280.0,
                    grid_demand_kwh=70.0,
                    self_consumption_rate=50.0,
                    solar_coverage_rate=80.0,
                ),
                CupsMonthlyMetrics(
                    cups=cups_b,
                    month=m_str,
                    beta=0.3,
                    consumption_kwh=150.0,
                    generation_allocated_kwh=240.0,
                    self_consumed_kwh=120.0,
                    surplus_kwh=120.0,
                    grid_demand_kwh=30.0,
                    self_consumption_rate=50.0,
                    solar_coverage_rate=80.0,
                ),
            ],
            has_data=True,
        )
        for m_str in ("01", "02", "03", "04", "05", "06")
    ]
    opt_res = OptimizationResult(
        strategy="optimal",
        monthly_results=months_sample,
        total_summary=months_sample[0],
        cups_list=[cups_a, cups_b],
        cups_uses={cups_a: "Aerotermia", cups_b: "Garaje"},
    )
    curated_ds = CuratedDataset(
        records=[
            CuratedHourRecord(
                timestamp="2026-05-01 12:00:00",
                generation=8.0,
                total_consumption=10.0,
                cups=[
                    CuratedCupsReading(
                        id=cups_a,
                        use="Aerotermia",
                        consumption=7.0,
                        self_consumption=5.0,
                        exported_energy=3.0,
                        imported_energy=2.0,
                    ),
                    CuratedCupsReading(id=cups_b, use="Garaje", consumption=3.0),
                ],
            )
        ],
        summary=CuratedSummary(
            total_hours=1,
            reconciled_hours_count=1,
            recovered_kwh=2.0,
            total_generation_kwh=8.0,
            total_consumption_kwh=10.0,
            cups_count=2,
            cups_reconciled_hours={cups_a: 1, cups_b: 0},
            cups_total_consumption={cups_a: 7.0, cups_b: 3.0},
            start_time="2026-05-01 12:00:00",
            end_time="2026-05-01 12:00:00",
            primary_cups=cups_a,
        ),
        cups_configs={
            cups_a: SupplyPoint(cups=cups_a, use="Aerotermia", primary=True),
            cups_b: SupplyPoint(cups=cups_b, use="Garaje", primary=False),
        },
    )

    from src.presentation.story_data import (
        ConsumptionHistoryData,
        GenerationHistoryData,
        MonthlySeriesYear,
    )

    sample_series = {
        2025: MonthlySeriesYear(
            year=2025,
            values=[1000.0] * 10 + [None, None],
            statuses=["complete"] * 10 + ["no_data", "no_data"],
            days=[(30, 30)] * 12,
            annual_total_kwh=10000.0,
            complete_months_count=10,
        ),
        2026: MonthlySeriesYear(
            year=2026,
            values=[900.0] * 9 + [500.0, None, None],
            statuses=["complete"] * 9 + ["incomplete", "no_data", "no_data"],
            days=[(30, 30)] * 12,
            annual_total_kwh=8600.0,
            complete_months_count=9,
        ),
    }
    cons_hist = ConsumptionHistoryData(
        years=[2025, 2026],
        cups_order=[cups_a, cups_b],
        community=sample_series,
        by_cups={},
        reference_period_label="2026",
        reconciled_hours_count=0,
        recovered_kwh=0.0,
    )
    gen_hist = GenerationHistoryData(
        years=[2025, 2026],
        by_year=sample_series,
        solar_hours_demand_by_month=[None] * 12,
    )

    for lang in ("en", "es"):
        buf.truncate(0)
        buf.seek(0)
        common_view.render_help(lang=lang)
        common_view.render_version(lang=lang)
        summary_view.render_monthly_consumption_yoy_table(cons_hist, lang=lang)
        summary_view.render_monthly_generation_yoy_table(gen_hist, lang=lang)
        matrix_view.render_coefficients_matrix_table(opt_res, lang=lang, precision=0)
        curate_view.render_curate_summary(curated_ds, Path(str(tmp_path)) / "esd.csv", lang=lang)
        rendered = buf.getvalue()
        assert rendered.strip()
        assert max(len(line) for line in rendered.splitlines()) <= 80


def test_render_monthly_yoy_tables_and_edge_cases(monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify 2-year windowing, missing/incomplete dashes, base=0, polarity, and 80-col EN/ES."""
    from io import StringIO

    from rich.console import Console

    from src.presentation.console import CUSTOM_THEME
    from src.presentation.story_data import (
        ConsumptionHistoryData,
        GenerationHistoryData,
        MonthlySeriesYear,
    )
    from src.presentation.views import summary as summary_view

    buf = StringIO()
    con = Console(
        file=buf, width=80, force_terminal=True, color_system="standard", theme=CUSTOM_THEME
    )
    monkeypatch.setattr(summary_view, "console", con)

    # 3 years provided -> only last 2 (2025 & 2026) should render
    y2024 = MonthlySeriesYear(
        year=2024,
        values=[500.0] * 12,
        statuses=["complete"] * 12,
        days=[(30, 30)] * 12,
        annual_total_kwh=6000.0,
        complete_months_count=12,
    )
    # Jan: 1000 -> 900 (-10.0%), Feb: 0 -> 100 (-), Mar: complete -> incomplete* (-), Apr+: no_data (-)
    y2025 = MonthlySeriesYear(
        year=2025,
        values=[1000.0, 0.0, 800.0] + [None] * 9,
        statuses=["complete", "complete", "complete"] + ["no_data"] * 9,
        days=[(31, 31), (28, 28), (31, 31)] + [(0, 30)] * 9,
        annual_total_kwh=1800.0,
        complete_months_count=3,
    )
    y2026 = MonthlySeriesYear(
        year=2026,
        values=[900.0, 100.0, 400.0] + [None] * 9,
        statuses=["complete", "complete", "incomplete"] + ["no_data"] * 9,
        days=[(31, 31), (28, 28), (15, 31)] + [(0, 30)] * 9,
        annual_total_kwh=1400.0,
        complete_months_count=2,
    )

    cons_hist = ConsumptionHistoryData(
        years=[2024, 2025, 2026],
        cups_order=[],
        community={2024: y2024, 2025: y2025, 2026: y2026},
        by_cups={},
        reference_period_label="2026",
        reconciled_hours_count=0,
        recovered_kwh=0.0,
    )
    summary_view.render_monthly_consumption_yoy_table(cons_hist, lang="en")
    out_en = buf.getvalue()
    assert "2024" not in out_en
    assert "2025" in out_en
    assert "2026" in out_en
    assert "January" in out_en
    assert "February" in out_en
    assert "December" in out_en
    assert "900.0 kWh" in out_en
    assert "-10.0%" in out_en
    assert "400.0 kWh*" in out_en
    assert "* Incomplete month (excluded from %)" in out_en
    assert "Total (" not in out_en
    # Plain column sums across all months (including incomplete March): 1,800.0 vs 1,400.0 kWh -> -22.2%
    assert "1,800.0 kWh" in out_en
    assert "1,400.0 kWh" in out_en
    assert "-22.2%" in out_en

    # Strictly comparable complete series across both years computes Total Var %
    buf.truncate(0)
    buf.seek(0)
    comp_2025 = MonthlySeriesYear(
        year=2025,
        values=[1000.0, 1000.0] + [None] * 10,
        statuses=["complete", "complete"] + ["no_data"] * 10,
        days=[(31, 31), (28, 28)] + [(0, 30)] * 10,
        annual_total_kwh=2000.0,
        complete_months_count=2,
    )
    comp_2026 = MonthlySeriesYear(
        year=2026,
        values=[900.0, 900.0] + [None] * 10,
        statuses=["complete", "complete"] + ["no_data"] * 10,
        days=[(31, 31), (28, 28)] + [(0, 30)] * 10,
        annual_total_kwh=1800.0,
        complete_months_count=2,
    )
    summary_view.render_monthly_consumption_yoy_table(
        ConsumptionHistoryData(
            years=[2025, 2026],
            cups_order=[],
            community={2025: comp_2025, 2026: comp_2026},
            by_cups={},
            reference_period_label="2026",
            reconciled_hours_count=0,
            recovered_kwh=0.0,
        ),
        lang="en",
    )
    out_comp = buf.getvalue()
    assert "2,000.0 kWh" in out_comp
    assert "1,800.0 kWh" in out_comp
    assert "-10.0%" in out_comp

    # Single year generation table -> '-' in Var % column, and Spanish rendering <= 80 cols
    buf.truncate(0)
    buf.seek(0)
    gen_hist = GenerationHistoryData(
        years=[2026],
        by_year={2026: y2026},
        solar_hours_demand_by_month=[None] * 12,
    )
    summary_view.render_monthly_generation_yoy_table(gen_hist, lang="es")
    out_es = buf.getvalue()
    assert "Generación Solar Mensual" in out_es
    assert "Enero" in out_es
    assert "Septiembre" in out_es
    assert "Diciembre" in out_es
    assert "900.0 kWh" in out_es
    assert "1,400.0 kWh" in out_es
    assert "* Mes incompleto (excluido del %)" in out_es
    assert "-" in out_es

    # Verify plain-text width <= 80 cols and exact equal 78-col width across both tables
    con_plain = Console(file=StringIO(), width=80, force_terminal=False, theme=CUSTOM_THEME)
    monkeypatch.setattr(summary_view, "console", con_plain)
    summary_view.render_monthly_consumption_yoy_table(cons_hist, lang="en")
    cons_lines = con_plain.file.getvalue().splitlines()  # type: ignore[attr-defined]

    con_gen_1yr = Console(file=StringIO(), width=80, force_terminal=False, theme=CUSTOM_THEME)
    monkeypatch.setattr(summary_view, "console", con_gen_1yr)
    summary_view.render_monthly_generation_yoy_table(gen_hist, lang="es")
    gen_1yr_lines = con_gen_1yr.file.getvalue().splitlines()  # type: ignore[attr-defined]

    con_gen_2yr = Console(file=StringIO(), width=80, force_terminal=False, theme=CUSTOM_THEME)
    monkeypatch.setattr(summary_view, "console", con_gen_2yr)
    summary_view.render_monthly_generation_yoy_table(
        GenerationHistoryData(
            years=[2025, 2026],
            by_year={2025: y2025, 2026: y2026},
            solar_hours_demand_by_month=[None] * 12,
        ),
        lang="es",
    )
    gen_2yr_lines = con_gen_2yr.file.getvalue().splitlines()  # type: ignore[attr-defined]

    cons_widths = {len(ln) for ln in cons_lines if ln.startswith("╭")}
    gen_1yr_widths = {len(ln) for ln in gen_1yr_lines if ln.startswith("╭")}
    gen_2yr_widths = {len(ln) for ln in gen_2yr_lines if ln.startswith("╭")}
    assert cons_widths == gen_1yr_widths == gen_2yr_widths == {78}
    assert max(len(ln) for ln in cons_lines + gen_1yr_lines + gen_2yr_lines) <= 80


def test_render_export_success_one_per_line(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Verify render_export_success prints one bullet per line cleanly within 80 columns."""
    from io import StringIO

    from rich.console import Console

    from src.presentation.console import CUSTOM_THEME
    from src.presentation.views import common as common_view

    buf = StringIO()
    con = Console(file=buf, width=80, force_terminal=False, theme=CUSTOM_THEME)
    monkeypatch.setattr(common_view, "console", con)

    paths = [
        tmp_path / "20261212_120000_esd_monthly_shares.csv",
        tmp_path / "20261212_120000_esd_interactive_report.html",
    ]
    common_view.render_export_success(paths, lang="en")
    out = buf.getvalue()
    assert "Generated files" in out
    assert "• 20261212_120000_esd_monthly_shares.csv" in out
    assert "• 20261212_120000_esd_interactive_report.html" in out
    assert max(len(line) for line in out.splitlines()) <= 80


def test_matrix_human_readable_facility_names_and_cups_caption_80col(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify 80-col matrix prints human-readable use names, masked fallback when unnamed, and CUPS caption."""
    from io import StringIO

    from rich.console import Console

    from src.optimization.models import (
        CommunityMonthlyMetrics,
        CupsMonthlyMetrics,
        OptimizationResult,
    )
    from src.presentation.console import CUSTOM_THEME
    from src.presentation.views import matrix as matrix_view

    cups_named = "ES0021000000000001AA"
    cups_unnamed = "ES0021000000000002BB"
    months_sample = [
        CommunityMonthlyMetrics(
            month=f"{m:02d}",
            strategy="optimal",
            total_consumption_kwh=500.0,
            total_generation_kwh=800.0,
            total_self_consumed_kwh=400.0,
            total_surplus_kwh=400.0,
            total_grid_demand_kwh=100.0,
            self_consumption_rate=50.0,
            solar_coverage_rate=80.0,
            beta_sum=1.0,
            cups_metrics=[
                CupsMonthlyMetrics(
                    cups=cups_named,
                    month=f"{m:02d}",
                    beta=0.75,
                    consumption_kwh=375.0,
                    generation_allocated_kwh=600.0,
                    self_consumed_kwh=300.0,
                    surplus_kwh=300.0,
                    grid_demand_kwh=75.0,
                    self_consumption_rate=50.0,
                    solar_coverage_rate=80.0,
                    use="Aerotermia",
                ),
                CupsMonthlyMetrics(
                    cups=cups_unnamed,
                    month=f"{m:02d}",
                    beta=0.25,
                    consumption_kwh=125.0,
                    generation_allocated_kwh=200.0,
                    self_consumed_kwh=100.0,
                    surplus_kwh=100.0,
                    grid_demand_kwh=25.0,
                    self_consumption_rate=50.0,
                    solar_coverage_rate=80.0,
                    use="",
                ),
            ],
            has_data=True,
        )
        for m in range(1, 13)
    ]
    opt_res = OptimizationResult(
        strategy="optimal",
        monthly_results=months_sample,
        total_summary=months_sample[0],
        cups_list=[cups_named, cups_unnamed],
        cups_uses={cups_named: "Aerotermia", cups_unnamed: ""},
    )

    for lang, expected_hdr, expected_ref in (
        ("en", "Facility", "CUPS Ref:"),
        ("es", "Servicio", "Ref. CUPS:"),
    ):
        buf = StringIO()
        con = Console(file=buf, width=80, force_terminal=False, theme=CUSTOM_THEME)
        monkeypatch.setattr(matrix_view, "console", con)
        matrix_view.render_coefficients_matrix_table(opt_res, lang=lang, precision=0)
        out = buf.getvalue()
        assert expected_hdr in out
        assert "Aerotermia" in out
        assert "00000002BB" in out
        assert expected_ref in out
        assert "Aerotermia (…00000001AA)" in out
        assert max(len(line) for line in out.splitlines()) <= 80


def test_plain_mode_and_no_color_accessibility_en_es(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify NO_COLOR, TERM=dumb, ESD_PLAIN, and plain mode disable ANSI and render <=80 col ASCII."""
    from src.ingestion.doctor import (
        DoctorReport,
        GapInterval,
        OverlapCheckResult,
        SeriesCheckResult,
    )
    from src.ingestion.schema import IngestionSummary
    from src.optimization.models import (
        CommunityMonthlyMetrics,
        CupsMonthlyMetrics,
        OptimizationResult,
    )
    from src.presentation import console as con_mod
    from src.presentation.story_data import (
        ConsumptionHistoryData,
        GenerationHistoryData,
        MonthlySeriesYear,
    )
    from src.presentation.views import common as common_view
    from src.presentation.views import doctor as doctor_view
    from src.presentation.views import matrix as matrix_view
    from src.presentation.views import summary as summary_view

    # Env detection checks
    monkeypatch.setenv("NO_COLOR", "1")
    monkeypatch.setenv("ESD_PLAIN", "1")
    con_mod.configure_console(plain=None, no_color=None)
    assert con_mod.is_no_color() is True
    assert con_mod.is_plain_mode() is True

    monkeypatch.delenv("NO_COLOR", raising=False)
    monkeypatch.delenv("ESD_PLAIN", raising=False)
    monkeypatch.setenv("TERM", "dumb")
    con_mod.configure_console(plain=None, no_color=None)
    assert con_mod.is_no_color() is True
    assert con_mod.is_plain_mode() is False

    report = DoctorReport(
        consumption_results=[
            SeriesCheckResult(
                identifier="ES0021000000000001AA",
                source_type="consumption",
                files_count=1,
                use="Aerotermia",
                is_primary=True,
                total_records=744,
                expected_hours=744,
                missing_hours=0,
                status="ok",
                notes=[],
            )
        ],
        generation_result=SeriesCheckResult(
            identifier="Huawei",
            source_type="generation",
            files_count=1,
            total_records=700,
            expected_hours=744,
            missing_hours=44,
            status="warning",
            gaps=[
                GapInterval(
                    start_time="2026-07-10 00:00", end_time="2026-07-11 19:00", missing_hours=44
                )
            ],
            notes=["1 inverter telemetry outage(s) detected (>=48h zero generation, 72h total)."],
        ),
        weather_result=SeriesCheckResult(
            identifier="Weather",
            source_type="weather",
            files_count=1,
            total_records=744,
            expected_hours=744,
            missing_hours=0,
            status="ok",
            notes=[],
        ),
        overlap=OverlapCheckResult(
            common_start="2026-07-01 00:00:00",
            common_end="2026-07-31 23:00:00",
            common_hours=744,
            cups_count=1,
        ),
        overall_status="warning",
        can_calculate=True,
    )

    months_sample = [
        CommunityMonthlyMetrics(
            month=f"{m:02d}",
            strategy="optimal",
            total_consumption_kwh=500.0,
            total_generation_kwh=800.0,
            solar_hours_generation_kwh=800.0,
            solar_hours_consumption_kwh=450.0,
            total_self_consumed_kwh=400.0,
            total_surplus_kwh=400.0,
            total_grid_demand_kwh=100.0,
            self_consumption_rate=50.0,
            solar_coverage_rate=80.0,
            solar_hours_coverage_rate=88.9,
            beta_sum=1.0,
            cups_metrics=[
                CupsMonthlyMetrics(
                    cups="ES0021000000000001AA",
                    month=f"{m:02d}",
                    beta=1.0,
                    consumption_kwh=500.0,
                    generation_allocated_kwh=800.0,
                    self_consumed_kwh=400.0,
                    surplus_kwh=400.0,
                    grid_demand_kwh=100.0,
                    self_consumption_rate=50.0,
                    solar_coverage_rate=80.0,
                    use="Aerotermia",
                )
            ],
            has_data=True,
        )
        for m in range(1, 13)
    ]
    opt_res = OptimizationResult(
        strategy="optimal",
        monthly_results=months_sample,
        total_summary=months_sample[0],
        cups_list=["ES0021000000000001AA"],
        cups_uses={"ES0021000000000001AA": "Aerotermia"},
    )
    ingest = IngestionSummary(
        cups_count=1,
        cups_list=["ES0021000000000001AA"],
        consumption_files_loaded=1,
        generation_files_loaded=1,
        start_time="2026-07-01 00:00:00",
        end_time="2026-07-31 23:00:00",
        total_hours=744,
    )
    yr2025 = MonthlySeriesYear(
        year=2025,
        values=[1000.0] + [None] * 11,
        statuses=["complete"] + ["no_data"] * 11,
        days=[(31, 31)] + [(0, 30)] * 11,
        annual_total_kwh=1000.0,
        complete_months_count=1,
    )
    yr2026 = MonthlySeriesYear(
        year=2026,
        values=[900.0] + [None] * 11,
        statuses=["complete"] + ["no_data"] * 11,
        days=[(31, 31)] + [(0, 30)] * 11,
        annual_total_kwh=900.0,
        complete_months_count=1,
    )
    cons_hist = ConsumptionHistoryData(
        years=[2025, 2026],
        cups_order=["ES0021000000000001AA"],
        community={2025: yr2025, 2026: yr2026},
        by_cups={},
        reference_period_label="2026",
        reconciled_hours_count=0,
        recovered_kwh=0.0,
    )
    gen_hist = GenerationHistoryData(
        years=[2025, 2026],
        by_year={2025: yr2025, 2026: yr2026},
        solar_hours_demand_by_month=[None] * 12,
    )

    try:
        con_mod.configure_console(plain=True, no_color=True)
        monkeypatch.setattr(con_mod.console, "width", 80)
        for lang in ("en", "es"):
            with con_mod.console.capture() as capture:
                doctor_view.render_doctor_report(report, lang=lang)
                summary_view.render_community_summary(
                    ingest, months_sample[0], lang=lang, opt_result=opt_res
                )
                summary_view.render_monthly_consumption_yoy_table(cons_hist, lang=lang)
                summary_view.render_monthly_generation_yoy_table(gen_hist, lang=lang)
                matrix_view.render_coefficients_matrix_table(opt_res, lang=lang, precision=0)
                common_view.render_export_success(
                    [Path("20261212_esd_monthly_shares.csv")], lang=lang
                )

            rendered = capture.get()
            assert "\x1b[" not in rendered
            assert "+-" in rendered
            assert "[OK]" in rendered
            assert "[WARN]" in rendered
            assert "-10.0%" in rendered
            assert "▲" not in rendered
            assert "▼" not in rendered
            assert "╭" not in rendered
            assert "✓" not in rendered
            if lang == "en":
                non_ascii = [ch for ch in rendered if ord(ch) >= 128]
                assert non_ascii == [], (
                    f"Unexpected non-ASCII chars in EN plain output: {set(non_ascii)}"
                )
            assert max(len(line) for line in rendered.splitlines()) <= 80
    finally:
        con_mod.configure_console(plain=None, no_color=None)


def test_cli_plain_flag_enables_ascii_output(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify esd --plain -V and esd doctor --plain run cleanly in pure 80-col ASCII."""
    from typer.testing import CliRunner

    from src.cli import app

    cli_runner = CliRunner()
    ver_res = cli_runner.invoke(app, ["--plain", "--version"])
    assert ver_res.exit_code == 0
    assert "\x1b[" not in ver_res.output
    assert "+-" in ver_res.output
    assert all(ord(ch) < 128 for ch in ver_res.output)

    monkeypatch.chdir(tmp_path)
    init_res = cli_runner.invoke(app, ["init", "--demo", "--plain"])
    assert init_res.exit_code == 0
    doc_res = cli_runner.invoke(app, ["doctor", "--plain"])
    assert doc_res.exit_code == 0
    assert "[WARN]" in doc_res.output
    assert all(ord(ch) < 128 for ch in doc_res.output)
    assert max(len(line) for line in doc_res.output.splitlines()) <= 80
