"""Unit tests for standalone interactive HTML report generation."""

from __future__ import annotations

from pathlib import Path

import pytest

from src.ingestion.schema import IngestionSummary
from src.optimization.models import (
    CommunityMonthlyMetrics,
    CupsMonthlyMetrics,
    OptimizationResult,
    OptimizationStrategy,
)
from src.presentation.export import ReportExporter
from src.presentation.html_report import generate_interactive_html_report


def _create_mock_optimization_result() -> tuple[OptimizationResult, IngestionSummary]:
    """Create a minimal mock OptimizationResult and IngestionSummary for testing."""
    cups_list = ["ES0021000000000001AA", "ES0021000000000002BB"]
    cups_uses = {"ES0021000000000001AA": "Aerotermia", "ES0021000000000002BB": "Garaje"}

    cm1 = CupsMonthlyMetrics(
        cups="ES0021000000000001AA",
        month="05",
        beta=0.70,
        consumption_kwh=1000.0,
        generation_allocated_kwh=1400.0,
        self_consumed_kwh=800.0,
        surplus_kwh=600.0,
        grid_demand_kwh=200.0,
        self_consumption_rate=57.1,
        solar_coverage_rate=80.0,
        use="Aerotermia",
    )
    cm2 = CupsMonthlyMetrics(
        cups="ES0021000000000002BB",
        month="05",
        beta=0.30,
        consumption_kwh=400.0,
        generation_allocated_kwh=600.0,
        self_consumed_kwh=300.0,
        surplus_kwh=300.0,
        grid_demand_kwh=100.0,
        self_consumption_rate=50.0,
        solar_coverage_rate=75.0,
        use="Garaje",
    )

    monthly_metrics = CommunityMonthlyMetrics(
        month="05",
        strategy=OptimizationStrategy.OPTIMAL.value,
        total_consumption_kwh=1400.0,
        total_generation_kwh=2000.0,
        total_self_consumed_kwh=1100.0,
        total_surplus_kwh=900.0,
        total_grid_demand_kwh=300.0,
        self_consumption_rate=55.0,
        solar_coverage_rate=78.6,
        beta_sum=1.0,
        cups_metrics=[cm1, cm2],
        has_data=True,
    )

    total_summary = CommunityMonthlyMetrics(
        month="Total",
        strategy=OptimizationStrategy.OPTIMAL.value,
        total_consumption_kwh=1400.0,
        total_generation_kwh=2000.0,
        total_self_consumed_kwh=1100.0,
        total_surplus_kwh=900.0,
        total_grid_demand_kwh=300.0,
        self_consumption_rate=55.0,
        solar_coverage_rate=78.6,
        beta_sum=1.0,
        cups_metrics=[cm1, cm2],
        has_data=True,
    )

    opt_result = OptimizationResult(
        strategy=OptimizationStrategy.OPTIMAL.value,
        monthly_results=[monthly_metrics],
        total_summary=total_summary,
        cups_list=cups_list,
        cups_uses=cups_uses,
    )

    summary = IngestionSummary(
        cups_count=2,
        cups_list=cups_list,
        consumption_files_loaded=2,
        generation_files_loaded=1,
        start_time="2026-05-01 00:00:00",
        end_time="2026-05-31 23:00:00",
        total_hours=744,
        missing_hours_count=0,
    )

    return opt_result, summary


def test_generate_interactive_html_report_structure() -> None:
    """Verify that generated HTML storytelling report contains 6 accessible chapters, clean hero, and bilingual UI."""
    import re

    opt_result, summary = _create_mock_optimization_result()
    opt_result.primary_cups = "ES0021000000000001AA"
    html_en = generate_interactive_html_report(opt_result, summary, lang="en")

    # Document type and basic tags
    assert "<!DOCTYPE html>" in html_en
    assert "<html" in html_en
    assert "</html>" in html_en

    # Offline asset & external link checks: zero external scripts/stylesheets, only inline SVG favicon & glossary links
    assert '<script src="http' not in html_en
    assert '<script src="//' not in html_en
    link_tags = re.findall(r"<link\b[^>]*>", html_en)
    assert len(link_tags) == 1
    favicon_tag = link_tags[0]
    assert 'rel="icon"' in favicon_tag
    assert 'type="image/svg+xml"' in favicon_tag
    assert 'href="data:image/svg+xml,' in favicon_tag
    assert "http://" not in favicon_tag and "https://" not in favicon_tag
    assert "stylesheet" not in favicon_tag.lower()
    external_links = re.findall(r"<a\b[^>]*href=\"https?://[^\"]+\"[^>]*>", html_en)
    assert len(external_links) == 12
    assert all(
        'class="glossary-link"' in tag
        and 'target="_blank"' in tag
        and 'rel="noopener noreferrer"' in tag
        and "data-i18n-href=" in tag
        for tag in external_links
    )

    # Clean hero header: short eyebrow (without RD 244/2019), title, subtitle; no KPI summary cards or badges
    hero_match = re.search(r"<header class=\"story-hero\">(.*?)</header>", html_en, flags=re.S)
    assert hero_match is not None
    hero_html = hero_match.group(1)
    assert "Homeowners Association" in hero_html
    assert "RD 244/2019" not in hero_html
    assert "Our Community's Solar Story" in html_en
    assert "hero-kpi-grid" not in html_en
    assert "badges-wrap" not in html_en
    assert 'id="badge-rd"' not in html_en

    # Sticky 7-chapter stepper, reading progress bar, and accessibility controls (tables omitted from glossary)
    assert "reading-progress" in html_en
    assert "skip-link" in html_en
    assert "story-nav" in html_en
    assert 'id="executive-takeaways"' not in html_en
    assert 'id="data-provenance-strip"' not in html_en
    assert 'id="ch-supplies"' in html_en
    assert 'id="ch-consumption"' in html_en
    assert 'id="ch-weather"' in html_en
    assert 'id="ch-generation"' in html_en
    assert 'id="ch-impact"' in html_en
    assert 'id="ch-sharing"' in html_en
    assert 'id="ch-glossary"' in html_en
    assert html_en.index('id="ch-generation"') < html_en.index('id="ch-impact"')
    assert html_en.index('id="ch-impact"') < html_en.index('id="ch-sharing"')
    assert 'id="ch-tables"' not in html_en
    assert "matrixTable" not in html_en
    assert "fortnightTable" not in html_en
    assert 'id="sim-box"' not in html_en
    assert "btn-theme-light" in html_en
    assert "btn-theme-dark" in html_en
    assert "btn-theme-hc" in html_en
    assert "btn-font-dec" in html_en
    assert "btn-font-reset" in html_en
    assert "btn-font-inc" in html_en

    # Chapter 1: Active CUPS 4-column table (no Avg Solar Share, interactive service jump buttons)
    assert "activeCupsTable" in html_en
    assert "Avg Solar Share" not in html_en
    assert "ch1_col_beta" not in html_en
    assert "cups-jump-btn" in html_en
    assert "jumpToCupsConsumption" in html_en
    assert "primary-sun" in html_en
    assert "ch1_primary_legend" in html_en
    assert "ch1_jump_hint" in html_en
    assert "ES0021000000000001AA" in html_en
    assert "ES0021000000000002BB" in html_en
    assert "Aerotermia" in html_en
    assert "Garaje" in html_en

    # Chapter 2, 3 & 4: Interactive charts, redesigned Y-split Fake Zero diagram, weather insights & solar impact
    assert "consumption-chart-svg" in html_en
    assert "btn-cons-community" in html_en
    assert "btn-cons-single" in html_en
    assert "btn-cons-compare" in html_en
    assert "fake-zero-box" in html_en
    assert "fake-zero-steps" in html_en
    assert 'id="fake-zero-diagram"' in html_en
    assert "+10 kWh solar" in html_en
    assert "Uses 6 kWh in reality" in html_en
    assert "Grid import reads: 0 kWh" in html_en
    assert "weather-chart-svg" in html_en
    assert "weather-dynamic-insight" in html_en
    assert "btn-weather-temp" in html_en
    assert "btn-weather-clear" in html_en
    assert "btn-weather-days" in html_en
    assert "weather-sky-breakdown" in html_en
    assert "weather-energy-insights" in html_en
    assert "generation-chart-svg" in html_en
    assert "gen-subcontrols" in html_en
    assert "gen-dynamic-insight" in html_en
    assert "gen-impact-strip" not in html_en

    # Chapter 5: Dedicated real-world & emissions comparisons (6 transparent benchmark cards)
    assert 'id="impact-cards-grid"' in html_en
    assert html_en.count('<article class="impact-card') == 6
    assert html_en.split("<script>", 1)[0].count('class="impact-card-method"') == 6
    assert "Equivalent Homes" in html_en
    assert "CO₂ Emissions Avoided" in html_en
    assert "Mature Trees Equivalent" in html_en
    assert "EV Driving Equivalent" in html_en
    assert "Petrol Saved" in html_en
    assert "Short-Haul Flights Offset" in html_en

    # Chapter 6: Didactic sharing story, spotlight, monthly chart, and 4-way progression
    assert "chart-monthly-svg" in html_en
    assert "monthly-balance-legend" in html_en
    assert "Solar Generation" in html_en
    assert "Community Demand" in html_en
    assert "Collective Self-Consumption" in html_en
    assert "Solar Generation (amber)" not in html_en
    assert "monthly-shares-subsection" not in html_en
    assert "monthly-shares-chart-svg" not in html_en
    assert "shares-chart-legend" not in html_en
    assert "shares-data-details" not in html_en
    assert "Overlay Daylight Demand" not in html_en
    assert "toggle_daylight_demand" not in html_en
    assert "spotlight-grid" in html_en
    assert "section-hourly-prevision" in html_en
    assert "hourly-uplift-banner" in html_en
    assert "TED/1247/2021" in html_en
    assert "No Share (Single CUPS)" in html_en
    assert "Monthly Share (RD 244/2019)" in html_en
    assert "Fortnight Share (24 Periods)" in html_en
    assert "Hourly Share (Order TED)" in html_en
    assert "Total Collective Uplift" in html_en
    assert "No Collective Share (Single CUPS)" in html_en
    assert "Fixed Monthly Share (RD 244/2019)" in html_en
    assert "Fortnight Share (24 Half-Month Periods)" in html_en
    assert "Dynamic Hourly Share (Order TED/1247/2021)" in html_en
    assert "prev-uplift-impact" in html_en

    # Chapter 7: Plain-language Glossary (renumbered after Impact chapter; 12 cards + localized links)
    assert "glossary-grid" in html_en
    assert html_en.count('class="glossary-card"') == 12
    assert "7. Glossary" in html_en
    assert "Chapter 7" in html_en
    assert "Chapter 8" not in html_en
    assert "Hare-Niemeyer" not in html_en
    assert "Day Types" in html_en
    assert "en.wikipedia.org/wiki/Kilowatt-hour" in html_en

    # Bilingual language selector and JS engine
    assert "btn-lang-es" in html_en
    assert "btn-lang-en" in html_en
    assert "setLang" in html_en
    assert "showLineTooltip" in html_en
    assert "showWeatherTooltip" in html_en
    assert "STORY_DATA" in html_en

    # Chapter 1 table summary footer
    assert "<tfoot>" in html_en
    assert "</tfoot>" in html_en
    assert "COMMUNITY TOTAL" in html_en
    assert "100.0%" in html_en
    assert "total-label" in html_en
    assert "total-val" in html_en

    # English chapter titles
    assert "Meet Our Community Supplies (Active CUPS)" in html_en
    assert "How Our Community CUPS Consume Energy" in html_en
    assert "Local Weather Across the Analyzed Years" in html_en
    assert "How Our Roof Produces Solar Energy" in html_en

    # Bilingual natural Spanish generation
    html_es = generate_interactive_html_report(opt_result, summary, lang="es")
    assert "zonas comunes" not in html_es.lower()
    assert "zona común" not in html_es.lower()
    assert "CUPS comunitarios" in html_es
    hero_es = re.search(r"<header class=\"story-hero\">(.*?)</header>", html_es, flags=re.S)
    assert hero_es is not None
    assert "Comunidad de propietarios · Autoconsumo colectivo" in hero_es.group(1)
    assert "RD 244/2019" not in hero_es.group(1)
    assert "La energía solar de nuestra comunidad, explicada paso a paso" in html_es
    assert "Los contadores de nuestra comunidad (CUPS activos)" in html_es
    assert "Reparto solar medio" not in html_es
    assert "Cuándo y cuánto consumen nuestros CUPS comunitarios" in html_es
    assert "+10 kWh solares" in html_es
    assert "Consume 6 kWh reales" in html_es
    assert "Compra registrada: 0 kWh" in html_es
    assert "El tiempo en nuestra finca en los años analizados" in html_es
    assert "Tipos de día" in html_es
    assert "Días de cielo y lluvia" not in html_es
    assert "es.wikipedia.org/wiki/Kilovatio_hora" in html_es
    assert html_es.count('class="glossary-card"') == 12
    assert "Cuánta electricidad producen nuestras placas" in html_es
    assert "Producción solar" in html_es
    assert "Demanda comunitaria" in html_es
    assert "Autoconsumo colectivo" in html_es
    assert "Producción solar (ámbar)" not in html_es
    assert "Sin reparto (1 solo CUPS)" in html_es
    assert "Reparto mensual (RD 244/2019)" in html_es
    assert "Reparto quincenal (24 quincenas)" in html_es
    assert "Reparto horario (Orden TED)" in html_es
    assert "Ganancia colectiva total" in html_es
    assert "Sin reparto colectivo (1 solo CUPS)" in html_es
    assert "Reparto mensual fijo (RD 244/2019)" in html_es
    assert "Reparto horario dinámico (Orden TED/1247/2021)" in html_es
    assert "7. Glosario" in html_es
    assert "Capítulo 7" in html_es
    assert "Capítulo 8" not in html_es
    assert 'id="ch-tables"' not in html_es
    assert "Hare-Niemeyer" not in html_es


def test_prevision_four_way_progression_fallback_and_ordering() -> None:
    """Verify _calculate_hourly_prevision computes monotonic 4-way fallback metrics when optional fields are 0."""
    from src.presentation.html_report import _calculate_hourly_prevision

    opt_result, _ = _create_mock_optimization_result()
    prev = _calculate_hourly_prevision(opt_result)

    assert prev["single_sc_kwh"] == 800.0
    assert prev["monthly_sc_kwh"] == 1100.0
    assert prev["fortnight_sc_kwh"] == 1100.0
    assert prev["hourly_sc_kwh"] == 1100.0
    assert prev["has_fortnight"] is False
    assert prev["is_simulated"] is False

    # Physical progression invariant: single <= monthly <= fortnight <= hourly
    assert prev["single_sc_kwh"] <= prev["monthly_sc_kwh"]
    assert prev["monthly_sc_kwh"] <= prev["fortnight_sc_kwh"]
    assert prev["fortnight_sc_kwh"] <= prev["hourly_sc_kwh"]

    assert prev["single_sc_rate"] <= prev["monthly_sc_rate"]
    assert prev["monthly_sc_rate"] <= prev["fortnight_sc_rate"]
    assert prev["fortnight_sc_rate"] <= prev["hourly_sc_rate"]

    # Step-by-step and cumulative gains
    assert round(prev["gain_monthly_kwh"], 1) == round(
        prev["monthly_sc_kwh"] - prev["single_sc_kwh"], 1
    )
    assert round(prev["gain_fortnight_kwh"], 1) == round(
        prev["fortnight_sc_kwh"] - prev["single_sc_kwh"], 1
    )
    assert round(prev["gain_hourly_kwh"], 1) == round(
        prev["hourly_sc_kwh"] - prev["monthly_sc_kwh"], 1
    )
    assert round(prev["gain_total_kwh"], 1) == round(
        prev["hourly_sc_kwh"] - prev["single_sc_kwh"], 1
    )


def test_prevision_reads_four_way_metrics_directly_from_opt_result() -> None:
    """Verify _calculate_hourly_prevision reads 4-way kWh directly without re-parsing time_series_df strings."""
    import pandas as pd

    from src.optimization.models import HourlyOptimizationResult, HourlyProfileMatrix
    from src.presentation.html_report import _calculate_hourly_prevision

    opt_result, _ = _create_mock_optimization_result()
    opt_result.current_self_consumed_kwh = 720.0
    opt_result.monthly_share_self_consumed_kwh = 1100.0
    opt_result.fortnight_share_self_consumed_kwh = 1240.0
    opt_result.hourly_share_self_consumed_kwh = 1360.0

    # Inject deliberately conflicting formatted strings in time_series_df to verify they are NOT re-parsed
    df = pd.DataFrame(
        [
            {
                "timestamp": "2026-05-01 12:00:00",
                "cups": "ES0021000000000001AA",
                "consumption_kwh": "1,0",
                "generation_kwh": "10,0",
                "share_pct": "1.0%",
                "estimated_share_pct": "1.0%",
            }
        ]
    )
    opt_result.hourly_result = HourlyOptimizationResult(
        profile_matrix=HourlyProfileMatrix(
            cups_list=opt_result.cups_list,
            hours=[f"{h:02d}" for h in range(24)],
            matrix={c: {} for c in opt_result.cups_list},
            hourly_sums={},
            average_shares={},
            average_sum=1.0,
        ),
        time_series_df=df,
    )

    prev = _calculate_hourly_prevision(opt_result)
    assert prev["has_fortnight"] is True
    assert prev["is_simulated"] is True
    assert prev["single_sc_kwh"] == 720.0
    assert prev["monthly_sc_kwh"] == 1100.0
    assert prev["fortnight_sc_kwh"] == 1240.0
    assert prev["hourly_sc_kwh"] == 1360.0

    # Exact self-consumption rates against 2,000 kWh generation: 36%, 55%, 62%, 68%
    assert prev["single_sc_rate"] == 36.0
    assert prev["monthly_sc_rate"] == 55.0
    assert prev["fortnight_sc_rate"] == 62.0
    assert prev["hourly_sc_rate"] == 68.0

    # Step gains
    assert prev["gain_monthly_kwh"] == 380.0
    assert prev["gain_fortnight_kwh"] == 520.0
    assert prev["gain_fortnight_vs_monthly_kwh"] == 140.0
    assert prev["gain_hourly_kwh"] == 260.0
    assert prev["gain_total_kwh"] == 640.0


def test_html_i18n_dictionary_parity() -> None:
    """Verify unified EN/ES HTML report dictionary has complete top-level and month key parity."""
    from src.presentation.html_report import _build_html_i18n

    catalog = _build_html_i18n(version="2026.11.018")
    assert set(catalog.keys()) == {"es", "en"}
    assert set(catalog["es"].keys()) == set(catalog["en"].keys())
    assert set(catalog["es"]["months"].keys()) == set(catalog["en"]["months"].keys())
    assert set(catalog["es"]["months_full"].keys()) == set(catalog["en"]["months_full"].keys())
    assert "2026.11.018" in catalog["es"]["footer_text"]
    assert "2026.11.018" in catalog["en"]["footer_text"]


def test_export_interactive_html_file(tmp_path: Path) -> None:
    """Verify that ReportExporter exports the HTML report to disk."""
    opt_result, summary = _create_mock_optimization_result()
    exporter = ReportExporter(output_dir=tmp_path, timestamp="20261025_150000")

    # 1. Direct method call
    html_file = exporter.export_interactive_html(opt_result, summary)
    assert html_file.exists()
    assert html_file.name == "20261025_150000_esd_interactive_report.html"
    content = html_file.read_text(encoding="utf-8")
    assert "<!DOCTYPE html>" in content

    # 2. export_all with formats='html'
    exported_html_only = exporter.export_all(opt_result, summary, formats="html")
    assert len(exported_html_only) == 1
    assert exported_html_only[0].suffix == ".html"

    # 3. export_all with formats='all'
    exported_all = exporter.export_all(opt_result, summary, formats="all")
    assert any(p.suffix == ".html" for p in exported_all)

    # 4. Custom timestamp exporter
    p_custom = ReportExporter(
        output_dir=tmp_path, timestamp="20261025_150001"
    ).export_interactive_html(opt_result, summary)
    assert p_custom.exists()


def test_prevision_reads_primary_cups_directly_without_disk_read(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify _calculate_hourly_prevision reads opt_result.primary_cups directly without calling DataCurator."""
    from src.curation.curator import DataCurator
    from src.presentation.html_report import _calculate_hourly_prevision

    opt_result, _ = _create_mock_optimization_result()
    opt_result.primary_cups = "ES0021000000000002BB"
    opt_result.cups_uses = {"ES0021000000000002BB": "Custom Primary"}

    def fail_load_cups_config(*args: object, **kwargs: object) -> object:
        raise AssertionError(
            "DataCurator.load_cups_config should not be called when primary_cups is present"
        )

    monkeypatch.setattr(DataCurator, "load_cups_config", fail_load_cups_config)

    prev = _calculate_hourly_prevision(opt_result)
    assert prev["primary_cups"] == "ES0021000000000002BB"
    assert prev["primary_name"] == "Custom Primary"


def test_prevision_no_disk_read_or_keyword_heuristic_when_primary_none(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify _calculate_hourly_prevision never reads cups.json or uses keyword heuristics when primary_cups is None."""
    from src.curation.curator import DataCurator
    from src.presentation.html_report import _calculate_hourly_prevision

    opt_result, _ = _create_mock_optimization_result()
    opt_result.primary_cups = None
    # Put keyword-like name on the second CUPS to prove keyword heuristics are absent
    opt_result.cups_uses = {
        "ES0021000000000001AA": "Garaje",
        "ES0021000000000002BB": "Aerotermia Principal",
    }

    def fail_load_cups_config(*args: object, **kwargs: object) -> object:
        raise AssertionError("DataCurator.load_cups_config must not be called by html_report")

    monkeypatch.setattr(DataCurator, "load_cups_config", fail_load_cups_config)

    prev = _calculate_hourly_prevision(opt_result)
    assert prev["primary_cups"] == "ES0021000000000001AA"
    assert prev["primary_name"] == "Garaje"


def test_active_cups_table_four_columns_and_reference_year() -> None:
    """Chapter 1 renders 4 columns using the last complete 12-month year as Ref. Consumption."""
    import calendar
    import re

    import pandas as pd

    from src.domain.models import SupplyPoint
    from src.presentation.story_data import build_story_context

    opt_result, summary = _create_mock_optimization_result()
    c1, c2 = opt_result.cups_list
    cups_configs = {
        c1: SupplyPoint(cups=c1, use="Aerotermia", primary=True),
        c2: SupplyPoint(cups=c2, use="Garaje"),
    }

    rows = []
    # Complete 2024 and 2025, partial 2026 (only 1 month)
    for yr in (2024, 2025):
        for m in range(1, 13):
            for ts in _build_hourly_timestamps(yr, m, calendar.monthrange(yr, m)[1]):
                rows.append({"timestamp": ts, "cups_id": c1, "consumption": 3.0})
                rows.append({"timestamp": ts, "cups_id": c2, "consumption": 1.0})
    for ts in _build_hourly_timestamps(2026, 1, 31):
        rows.append({"timestamp": ts, "cups_id": c1, "consumption": 4.0})
        rows.append({"timestamp": ts, "cups_id": c2, "consumption": 1.0})

    ctx = build_story_context(
        opt_result=opt_result,
        ingestion_summary=summary,
        cups_configs=cups_configs,
        consumption_df=pd.DataFrame(rows),
    )
    assert ctx.consumption_history.reference_period_label == "2025"
    assert ctx.consumption_history.reference_year_is_complete is True

    html = generate_interactive_html_report(opt_result, summary, lang="en", story_context=ctx)
    tbl_match = re.search(r"<table id='activeCupsTable'>(.*?)</table>", html, flags=re.S)
    assert tbl_match is not None
    tbl_html = tbl_match.group(1)
    assert len(re.findall(r"<th[\s>]", tbl_html)) == 4
    assert "(2025)" in tbl_html
    assert "Avg Solar Share" not in tbl_html
    assert "COMMUNITY TOTAL" in tbl_html
    assert "100.0%" in tbl_html

    html_es = generate_interactive_html_report(opt_result, summary, lang="es", story_context=ctx)
    assert "TOTAL COMUNIDAD" in html_es
    assert "Reparto solar medio" not in html_es


def _build_hourly_timestamps(year: int, month: int, n_days: int) -> list[str]:
    """Generate hourly YYYY-MM-DD HH:MM:SS timestamps for the first n_days of a month."""
    return [
        f"{year:04d}-{month:02d}-{day:02d} {hour:02d}:00:00"
        for day in range(1, n_days + 1)
        for hour in range(24)
    ]


def test_story_data_active_cups_filtering_and_sorting() -> None:
    """Only CUPS present in cups_configs appear in Chapter 1 and Chapter 2 consumption history."""
    import pandas as pd

    from src.domain.models import SupplyPoint
    from src.presentation.story_data import build_story_context

    opt_result, summary = _create_mock_optimization_result()
    c1 = "ES0021000000000001AA"
    c2 = "ES0021000000000002BB"
    c_ignored = "ES0021000000000099ZZ"

    cups_configs = {
        c1: SupplyPoint(cups=c1, use="Aerotermia", primary=True, min_share=0.2),
        c2: SupplyPoint(cups=c2, use="Garaje", max_share=0.5),
    }

    ts_list = _build_hourly_timestamps(2025, 1, 31)
    rows = []
    for ts in ts_list:
        rows.append({"timestamp": ts, "cups_id": c1, "consumption": 3.0})
        rows.append({"timestamp": ts, "cups_id": c2, "consumption": 1.0})
        rows.append({"timestamp": ts, "cups_id": c_ignored, "consumption": 9.0})
    cons_df = pd.DataFrame(rows)

    ctx = build_story_context(
        opt_result=opt_result,
        ingestion_summary=summary,
        cups_configs=cups_configs,
        consumption_df=cons_df,
    )

    assert [c.cups for c in ctx.active_cups] == [c1, c2]
    assert c_ignored not in ctx.consumption_history.by_cups
    assert ctx.active_cups[0].primary is True
    assert ctx.active_cups[0].consumption_share_pct == 75.0
    assert ctx.active_cups[1].consumption_share_pct == 25.0

    html_out = generate_interactive_html_report(opt_result, summary, lang="en", story_context=ctx)
    assert c1 in html_out
    assert c2 in html_out
    assert c_ignored not in html_out


def test_story_data_multi_year_consumption_and_incomplete_detection() -> None:
    """Multi-year consumption tracks complete vs incomplete [Inc] vs missing months accurately."""
    import calendar

    import pandas as pd

    from src.domain.models import SupplyPoint
    from src.presentation.story_data import build_story_context

    opt_result, summary = _create_mock_optimization_result()
    c1 = "ES0021000000000001AA"
    c2 = "ES0021000000000002BB"
    cups_configs = {
        c1: SupplyPoint(cups=c1, use="Aerotermia", primary=True),
        c2: SupplyPoint(cups=c2, use="Garaje"),
    }

    rows: list[dict[str, object]] = []
    for yr in (2024, 2025):
        for m in range(1, 13):
            n_days = calendar.monthrange(yr, m)[1]
            for ts in _build_hourly_timestamps(yr, m, n_days):
                rows.append({"timestamp": ts, "cups_id": c1, "consumption": 2.0})
                rows.append({"timestamp": ts, "cups_id": c2, "consumption": 1.0})

    # Partial 2026: Jan complete (31d), Feb incomplete (10d), Mar absent (no_data)
    for ts in _build_hourly_timestamps(2026, 1, 31):
        rows.append({"timestamp": ts, "cups_id": c1, "consumption": 2.5})
        rows.append({"timestamp": ts, "cups_id": c2, "consumption": 1.0})
    for ts in _build_hourly_timestamps(2026, 2, 10):
        rows.append({"timestamp": ts, "cups_id": c1, "consumption": 2.5})
        rows.append({"timestamp": ts, "cups_id": c2, "consumption": 1.0})

    cons_df = pd.DataFrame(rows)
    ctx = build_story_context(
        opt_result=opt_result,
        ingestion_summary=summary,
        cups_configs=cups_configs,
        consumption_df=cons_df,
    )

    ch = ctx.consumption_history
    assert ctx.has_multi_year_consumption is True
    assert ch.years == [2024, 2025, 2026]
    assert ch.reference_period_label == "2025"
    assert ch.community[2025].complete_months_count == 12
    assert ch.community[2026].statuses[0] == "complete"
    assert ch.community[2026].statuses[1] == "incomplete"
    assert ch.community[2026].days[1] == (10, 28)
    assert ch.community[2026].statuses[2] == "no_data"
    assert ch.community[2026].values[2] is None


def test_story_data_primary_cups_behind_the_meter_reconciliation() -> None:
    """Primary CUPS behind-the-meter fake zeros are reconciled without altering pre-solar years."""
    import pandas as pd

    from src.domain.models import SupplyPoint
    from src.ingestion.schema import AlignedDataset
    from src.presentation.story_data import build_story_context

    opt_result, summary = _create_mock_optimization_result()
    c1 = "ES0021000000000001AA"
    c2 = "ES0021000000000002BB"
    cups_configs = {
        c1: SupplyPoint(cups=c1, use="Aerotermia", primary=True),
        c2: SupplyPoint(cups=c2, use="Garaje"),
    }

    # Pre-solar 2024-05 (raw = 5.0/h), Solar 2025-05 (raw DATADIS fake zero 0.0/h)
    ts_2024 = _build_hourly_timestamps(2024, 5, 31)
    ts_2025 = _build_hourly_timestamps(2025, 5, 31)
    rows = []
    for ts in ts_2024:
        rows.append({"timestamp": ts, "cups_id": c1, "consumption": 5.0})
        rows.append({"timestamp": ts, "cups_id": c2, "consumption": 1.0})
    for ts in ts_2025:
        rows.append({"timestamp": ts, "cups_id": c1, "consumption": 0.0})
        rows.append({"timestamp": ts, "cups_id": c2, "consumption": 2.0})
    cons_df = pd.DataFrame(rows)

    aligned_df = pd.DataFrame(
        {
            c1: [8.0] * len(ts_2025),
            c2: [2.0] * len(ts_2025),
            "generation_kwh": [10.0] * len(ts_2025),
        },
        index=ts_2025,
    )
    aligned = AlignedDataset(
        data=aligned_df,
        cups_list=[c1, c2],
        metadata=summary,
        monthly_groups={"2025-05": aligned_df},
        cups_uses={c1: "Aerotermia", c2: "Garaje"},
        primary_cups=c1,
    )

    ctx = build_story_context(
        opt_result=opt_result,
        ingestion_summary=summary,
        cups_configs=cups_configs,
        consumption_df=cons_df,
        aligned_dataset=aligned,
    )

    expected_hours = len(ts_2025)
    assert ctx.consumption_history.reconciled_hours_count == expected_hours
    assert ctx.consumption_history.recovered_kwh == round(8.0 * expected_hours, 2)
    # 2024 untouched, 2025 updated for primary CUPS
    assert ctx.consumption_history.by_cups[c1][2024].values[4] == round(5.0 * 744, 2)
    assert ctx.consumption_history.by_cups[c1][2025].values[4] == round(8.0 * 744, 2)
    assert ctx.consumption_history.by_cups[c2][2025].values[4] == round(2.0 * 744, 2)


def test_story_data_multi_year_generation_and_incomplete_detection() -> None:
    """Multi-year generation history preserves complete, incomplete [Inc], and missing months."""
    import pandas as pd

    from src.presentation.story_data import build_story_context

    opt_result, summary = _create_mock_optimization_result()
    gen_rows = [
        {"timestamp": ts, "generation": 4.0} for ts in _build_hourly_timestamps(2025, 6, 30)
    ]
    gen_rows.extend(
        {"timestamp": ts, "generation": 3.5} for ts in _build_hourly_timestamps(2026, 6, 12)
    )
    gen_df = pd.DataFrame(gen_rows)

    ctx = build_story_context(
        opt_result=opt_result,
        ingestion_summary=summary,
        generation_df=gen_df,
    )

    assert ctx.has_multi_year_generation is True
    assert ctx.generation_history.years == [2025, 2026]
    assert ctx.generation_history.by_year[2025].statuses[5] == "complete"
    assert ctx.generation_history.by_year[2026].statuses[5] == "incomplete"
    assert ctx.generation_history.by_year[2026].days[5] == (12, 30)
    assert ctx.generation_history.by_year[2025].statuses[0] == "no_data"


def test_story_seasonal_spotlight_contrasting_and_single_month() -> None:
    """Spotlight selects contrasting Winter/Summer months and falls back gracefully on 1 month."""
    from src.presentation.story_data import build_story_context

    opt_single, summary = _create_mock_optimization_result()
    ctx_single = build_story_context(opt_single, summary)
    assert ctx_single.seasonal_spotlight.winter is None
    assert ctx_single.seasonal_spotlight.summer is not None
    assert ctx_single.seasonal_spotlight.summer.month_code == "05"
    html_single = generate_interactive_html_report(
        opt_single, summary, lang="en", story_context=ctx_single
    )
    assert "spotlight_single_note" in html_single

    # Contrasting Jan (Winter: Heating 85% / Pool 15%) and Jul (Summer: Heating 25% / Pool 75%)
    c1, c2 = "ES0021000000000001AA", "ES0021000000000002BB"
    jan = CommunityMonthlyMetrics(
        month="01",
        strategy=OptimizationStrategy.OPTIMAL.value,
        total_consumption_kwh=2000.0,
        total_generation_kwh=600.0,
        total_self_consumed_kwh=550.0,
        total_surplus_kwh=50.0,
        total_grid_demand_kwh=1450.0,
        self_consumption_rate=91.7,
        solar_coverage_rate=27.5,
        beta_sum=1.0,
        cups_metrics=[
            CupsMonthlyMetrics(
                c1, "01", 0.85, 1800.0, 510.0, 480.0, 30.0, 1320.0, 94.1, 26.7, use="Aerotermia"
            ),
            CupsMonthlyMetrics(
                c2, "01", 0.15, 200.0, 90.0, 70.0, 20.0, 130.0, 77.8, 35.0, use="Piscina"
            ),
        ],
        has_data=True,
    )
    jul = CommunityMonthlyMetrics(
        month="07",
        strategy=OptimizationStrategy.OPTIMAL.value,
        total_consumption_kwh=1600.0,
        total_generation_kwh=3000.0,
        total_self_consumed_kwh=1400.0,
        total_surplus_kwh=1600.0,
        total_grid_demand_kwh=200.0,
        self_consumption_rate=46.7,
        solar_coverage_rate=87.5,
        beta_sum=1.0,
        cups_metrics=[
            CupsMonthlyMetrics(
                c1, "07", 0.25, 400.0, 750.0, 350.0, 400.0, 50.0, 46.7, 87.5, use="Aerotermia"
            ),
            CupsMonthlyMetrics(
                c2, "07", 0.75, 1200.0, 2250.0, 1050.0, 1200.0, 150.0, 46.7, 87.5, use="Piscina"
            ),
        ],
        has_data=True,
    )
    opt_multi = OptimizationResult(
        strategy=OptimizationStrategy.OPTIMAL.value,
        monthly_results=[jan, jul],
        total_summary=opt_single.total_summary,
        cups_list=[c1, c2],
        cups_uses={c1: "Aerotermia", c2: "Piscina"},
    )
    ctx_multi = build_story_context(opt_multi, summary)
    assert ctx_multi.seasonal_spotlight.winter is not None
    assert ctx_multi.seasonal_spotlight.summer is not None
    assert ctx_multi.seasonal_spotlight.winter.month_code == "01"
    assert ctx_multi.seasonal_spotlight.summer.month_code == "07"
    assert (
        ctx_multi.seasonal_spotlight.top_mover_winter_pct
        != ctx_multi.seasonal_spotlight.top_mover_summer_pct
    )


def test_story_fortnight_matrix_data_and_chapter6_omitted() -> None:
    """Fortnight matrix builder computes 24-period coefficients while Chapter 6 tables are omitted from HTML."""
    from src.presentation.story_data import build_fortnight_matrix

    opt_result, summary = _create_mock_optimization_result()

    # 1. Without fortnight_results -> builds 24 periods mirroring monthly schedules
    fn_fallback = build_fortnight_matrix(opt_result)
    assert fn_fallback.has_fortnight_data is False
    assert len(fn_fallback.periods) == 24
    assert fn_fallback.period_sums["05-1"] == 1.0
    assert fn_fallback.period_sums["05-2"] == 1.0

    # 2. With real fortnight_results -> preserves explicit half-month allocations & hides ch-tables in HTML
    c1, c2 = opt_result.cups_list
    f1 = CommunityMonthlyMetrics(
        month="05-1",
        strategy=OptimizationStrategy.OPTIMAL.value,
        total_consumption_kwh=700.0,
        total_generation_kwh=1000.0,
        total_self_consumed_kwh=600.0,
        total_surplus_kwh=400.0,
        total_grid_demand_kwh=100.0,
        self_consumption_rate=60.0,
        solar_coverage_rate=85.7,
        beta_sum=1.0,
        cups_metrics=[
            CupsMonthlyMetrics(
                c1, "05-1", 0.65, 500.0, 650.0, 420.0, 230.0, 80.0, 64.6, 84.0, use="Aerotermia"
            ),
            CupsMonthlyMetrics(
                c2, "05-1", 0.35, 200.0, 350.0, 180.0, 170.0, 20.0, 51.4, 90.0, use="Garaje"
            ),
        ],
        has_data=True,
    )
    opt_result.fortnight_results = [f1]
    fn_real = build_fortnight_matrix(opt_result)
    assert fn_real.has_fortnight_data is True
    assert fn_real.matrix[c1]["05-1"] == 0.65
    assert fn_real.period_sums["05-1"] == 1.0

    html_out = generate_interactive_html_report(opt_result, summary, lang="en", precision=2)
    assert 'id="ch-tables"' not in html_out
    assert "matrixTable" not in html_out
    assert "fortnightTable" not in html_out


def test_story_html_escaping_prevents_script_breakout() -> None:
    """Malicious HTML/script sequences in CUPS use labels are escaped in HTML and embedded JSON."""
    opt_result, summary = _create_mock_optimization_result()
    payload = "</script><img src=x onerror=alert(1)> & Co"
    opt_result.cups_uses["ES0021000000000001AA"] = payload
    opt_result.total_summary.cups_metrics[0] = CupsMonthlyMetrics(
        cups="ES0021000000000001AA",
        month="Total",
        beta=0.70,
        consumption_kwh=1000.0,
        generation_allocated_kwh=1400.0,
        self_consumed_kwh=800.0,
        surplus_kwh=600.0,
        grid_demand_kwh=200.0,
        self_consumption_rate=57.1,
        solar_coverage_rate=80.0,
        use=payload,
    )

    html_doc = generate_interactive_html_report(opt_result, summary, lang="en")
    assert "</script><img" not in html_doc
    assert "&lt;/script&gt;&lt;img" in html_doc
    assert "<\\/script>" in html_doc


def test_calculation_service_multi_year_story_integration(tmp_path: Path) -> None:
    """CalculationService reads multi-year curated consumption/generation and cached weather CSVs into story HTML."""
    import json
    import re

    curated_dir = tmp_path / "curated"
    output_dir = tmp_path / "output"
    weather_dir = tmp_path / "weather"
    cups_file = tmp_path / "cups.json"
    curated_dir.mkdir()
    output_dir.mkdir()
    weather_dir.mkdir()

    c1 = "ES0021000000000001AA"
    c2 = "ES0021000000000002BB"
    cups_file.write_text(
        json.dumps(
            [
                {
                    "cups": c1,
                    "use": "Aerotermia",
                    "primary": True,
                    "latitude": 40.4168,
                    "longitude": -3.7038,
                },
                {"cups": c2, "use": "Garaje"},
            ]
        ),
        encoding="utf-8",
    )

    cons_lines = ["timestamp;year;month;day;hour;day_of_week;is_weekend;cups_id;use;consumption"]
    for yr in (2024, 2025):
        for d in range(1, 4):
            cons_lines.append(
                f"{yr}-05-{d:02d} 12:00:00;{yr};5;{d};12;Thursday;False;{c1};Aerotermia;6,0"
            )
            cons_lines.append(
                f"{yr}-05-{d:02d} 12:00:00;{yr};5;{d};12;Thursday;False;{c2};Garaje;2,0"
            )
    (curated_dir / "consumption.csv").write_text("\n".join(cons_lines) + "\n", encoding="utf-8")

    gen_lines = [
        "timestamp;year;month;day;hour;day_of_week;is_weekend;generation;consumption;self_consumption;exported_energy;imported_energy"
    ]
    for yr in (2024, 2025):
        for d in range(1, 4):
            gen_lines.append(
                f"{yr}-05-{d:02d} 12:00:00;{yr};5;{d};12;Thursday;False;10,0;6,0;6,0;4,0;0,0"
            )
    (curated_dir / "generation.csv").write_text("\n".join(gen_lines) + "\n", encoding="utf-8")

    # Year 2024 uses cached weather CSV; 2025 intentionally differs in CSV to assert esd.csv precedence
    for yr, base_t, cloud, code in ((2024, 19.5, 15, 1), (2025, 9.9, 99, 63)):
        w_lines = ["timestamp,temperature,cloud_cover,weather_code,is_day"]
        for d in range(1, 4):
            w_lines.append(f"{yr}-05-{d:02d} 12:00:00,{base_t},{cloud},{code},1")
        (weather_dir / f"{yr}_40.4168_-3.7038_weather.csv").write_text(
            "\n".join(w_lines) + "\n", encoding="utf-8"
        )

    esd_lines = [
        "timestamp;year;month;day;hour;day_of_week;is_weekend;cups_id;use;consumption;community_demand;generation;self_consumption;exported_energy;imported_energy;temperature;cloud_cover;weather_code;is_day"
    ]
    for d in range(1, 4):
        esd_lines.append(
            f"2025-05-{d:02d} 12:00:00;2025;5;{d};12;Thursday;False;{c1};Aerotermia;6,0;8,0;10,0;6,0;4,0;0,0;22,0;10;0;True"
        )
        esd_lines.append(
            f"2025-05-{d:02d} 12:00:00;2025;5;{d};12;Thursday;False;{c2};Garaje;2,0;8,0;10,0;0,0;0,0;0,0;22,0;10;0;True"
        )
    esd_csv = curated_dir / "esd.csv"
    esd_csv.write_text("\n".join(esd_lines) + "\n", encoding="utf-8")

    from src.services.calculation_service import CalculationRequest, CalculationService

    res = CalculationService.execute(
        CalculationRequest(
            consumption_dir=tmp_path / "missing_cons",
            generation_dir=tmp_path / "missing_gen",
            curated_dir=esd_csv,
            output_dir=output_dir,
            weather_dir=weather_dir,
            cups_config_path=cups_file,
            strategy=OptimizationStrategy.OPTIMAL,
            precision=1,
        )
    )

    html_files = [p for p in res.exported_paths if p.suffix == ".html"]
    assert len(html_files) == 1
    content = html_files[0].read_text(encoding="utf-8")
    assert '"years": [2024, 2025]' in content
    assert c1 in content
    assert c2 in content
    assert "Aerotermia" in content
    assert "Garaje" in content
    story_match = re.search(r"const STORY_DATA = (.+?);\n", content)
    assert story_match is not None
    story_data = json.loads(story_match.group(1))
    assert story_data["weather"]["has_data"] is True
    assert story_data["weather"]["years"] == [2024, 2025]
    assert story_data["weather"]["by_year"]["2024"]["temp_avg"][4] == 19.5
    assert story_data["weather"]["by_year"]["2025"]["temp_avg"][4] == 22.0
    assert story_data["weather"]["by_year"]["2025"]["clear_sky_pct"][4] == 90.0
    assert story_data["weather"]["by_year"]["2025"]["monthly_sunny_days"][4] == 3
    assert story_data["weather"]["by_year"]["2025"]["sunny_days"] == 3
    assert story_data["weather"]["by_year"]["2025"]["rainy_days"] == 0
    assert "insights" in story_data["weather"]
    assert "hero-kpi-grid" not in content


def test_story_data_weather_multi_year_and_analyzed_years_filter() -> None:
    """Weather history scopes strictly to analyzed years, computes enriched metrics, insights, and [Inc]."""
    import pandas as pd

    from src.presentation.story_data import build_story_context

    opt_result, summary = _create_mock_optimization_result()
    c1, c2 = opt_result.cups_list

    cons_rows = []
    # Cold Jan (2024 & 2025) high demand, partial Feb 2025, mild May 2025 low demand
    for yr in (2024, 2025):
        for ts in _build_hourly_timestamps(yr, 1, 31):
            cons_rows.append({"timestamp": ts, "cups_id": c1, "consumption": 6.0})
            cons_rows.append({"timestamp": ts, "cups_id": c2, "consumption": 2.0})
        for ts in _build_hourly_timestamps(yr, 2, 10):
            cons_rows.append({"timestamp": ts, "cups_id": c1, "consumption": 3.0})
            cons_rows.append({"timestamp": ts, "cups_id": c2, "consumption": 1.0})
    for ts in _build_hourly_timestamps(2025, 4, 30):
        cons_rows.append({"timestamp": ts, "cups_id": c1, "consumption": 2.0})
        cons_rows.append({"timestamp": ts, "cups_id": c2, "consumption": 2.0})
    for ts in _build_hourly_timestamps(2025, 5, 31):
        cons_rows.append({"timestamp": ts, "cups_id": c1, "consumption": 2.0})
        cons_rows.append({"timestamp": ts, "cups_id": c2, "consumption": 2.0})
    cons_df = pd.DataFrame(cons_rows)

    # Include 2023 (outside analyzed years), 2024 frost Jan, 2025 rainy Jan + partly Feb + mild Apr + warm May
    w_rows = []
    for ts in _build_hourly_timestamps(2023, 1, 31):
        w_rows.append({"timestamp": ts, "temperature": 5.0, "cloud_cover": 50, "weather_code": 2})
    for ts in _build_hourly_timestamps(2024, 1, 31):
        w_rows.append({"timestamp": ts, "temperature": -1.0, "cloud_cover": 20, "weather_code": 0})
    for ts in _build_hourly_timestamps(2025, 1, 31):
        w_rows.append({"timestamp": ts, "temperature": 8.0, "cloud_cover": 80, "weather_code": 61})
    for ts in _build_hourly_timestamps(2025, 2, 10):
        w_rows.append({"timestamp": ts, "temperature": 11.0, "cloud_cover": 50, "weather_code": 2})
    for ts in _build_hourly_timestamps(2025, 4, 30):
        w_rows.append({"timestamp": ts, "temperature": 18.0, "cloud_cover": 35, "weather_code": 2})
    for ts in _build_hourly_timestamps(2025, 5, 31):
        w_rows.append({"timestamp": ts, "temperature": 31.0, "cloud_cover": 10, "weather_code": 0})
    weather_df = pd.DataFrame(w_rows)

    ctx = build_story_context(
        opt_result=opt_result,
        ingestion_summary=summary,
        consumption_df=cons_df,
        weather_df=weather_df,
    )

    wh = ctx.weather_history
    assert wh.has_data is True
    assert wh.years == [2024, 2025]
    assert 2023 not in wh.by_year
    assert wh.by_year[2024].temp_avg[0] == -1.0
    assert wh.by_year[2024].clear_sky_pct[0] == 80.0
    assert wh.by_year[2024].sunny_days == 31
    assert wh.by_year[2024].observed_days == 31
    assert wh.by_year[2024].frost_days == 31
    assert wh.by_year[2024].cold_days == 31
    assert wh.by_year[2024].statuses[0] == "complete"
    assert wh.by_year[2025].statuses[1] == "incomplete"
    assert wh.by_year[2025].rainy_days == 31
    assert wh.by_year[2025].partly_cloudy_days == 40
    assert wh.by_year[2025].sunny_days == 31
    assert wh.by_year[2025].hot_days == 31
    assert wh.by_year[2025].observed_days == 102
    assert wh.by_year[2025].monthly_rainy_days[0] == 31
    assert wh.by_year[2025].monthly_partly_days[1] == 10
    assert wh.by_year[2025].monthly_partly_days[3] == 30
    assert wh.by_year[2025].monthly_sunny_days[4] == 31
    assert wh.by_year[2025].abs_min_temp == 8.0
    assert wh.by_year[2025].abs_max_temp == 31.0

    # Weather-energy insights: cold Jan vs mild Apr (18°C)
    assert wh.insights is not None
    assert wh.insights.sunniest_month_code == "05"
    assert wh.insights.cloudiest_month_code == "01"
    assert wh.insights.peak_solar_month_code == "05"
    assert wh.insights.cold_month_avg_kwh == 5952.0
    assert wh.insights.mild_month_avg_kwh == 2880.0
    assert wh.insights.cold_vs_mild_ratio == 2.07


def test_story_data_weather_fallback_to_aligned_and_empty() -> None:
    """Weather falls back to aligned_dataset columns when weather_df is None, and disables gracefully if absent."""
    import pandas as pd

    from src.ingestion.schema import AlignedDataset
    from src.presentation.story_data import build_story_context

    opt_result, summary = _create_mock_optimization_result()
    c1, c2 = opt_result.cups_list

    # 1. Empty fallback when neither weather_df nor aligned weather columns exist
    ctx_empty = build_story_context(opt_result, summary)
    assert ctx_empty.weather_history.has_data is False
    assert ctx_empty.weather_history.years == []

    # 2. AlignedDataset fallback
    ts_list = _build_hourly_timestamps(2026, 5, 31)
    df_aln = pd.DataFrame(
        {
            c1: [5.0] * len(ts_list),
            c2: [2.0] * len(ts_list),
            "generation_kwh": [8.0] * len(ts_list),
            "temperature": [21.5] * len(ts_list),
            "cloud_cover": [25.0] * len(ts_list),
        },
        index=ts_list,
    )
    aligned = AlignedDataset(
        data=df_aln,
        cups_list=[c1, c2],
        metadata=summary,
        monthly_groups={"2026-05": df_aln},
        cups_uses={c1: "Aerotermia", c2: "Garaje"},
        primary_cups=c1,
    )
    ctx_aln = build_story_context(opt_result, summary, aligned_dataset=aligned)
    assert ctx_aln.weather_history.has_data is True
    assert ctx_aln.weather_history.years == [2026]
    assert ctx_aln.weather_history.by_year[2026].temp_avg[4] == 21.5
    assert ctx_aln.weather_history.by_year[2026].clear_sky_pct[4] == 75.0
    assert ctx_aln.weather_history.by_year[2026].has_weather_codes is False


def test_story_embedded_json_and_js_integrity() -> None:
    """Validate embedded I18N, STORY_DATA, PREVISION_CTX, and SPOTLIGHT_META JSON and theme button mapping."""
    import json
    import re

    import pandas as pd

    from src.domain.models import SupplyPoint
    from src.presentation.story_data import build_story_context

    opt_result, summary = _create_mock_optimization_result()
    c1, c2 = opt_result.cups_list
    cups_configs = {
        c1: SupplyPoint(cups=c1, use="Aerotermia", primary=True),
        c2: SupplyPoint(cups=c2, use="Garaje"),
    }
    rows = []
    for yr in (2024, 2025):
        for ts in _build_hourly_timestamps(yr, 5, 31):
            rows.append({"timestamp": ts, "cups_id": c1, "consumption": 3.0})
            rows.append({"timestamp": ts, "cups_id": c2, "consumption": 1.0})
    cons_df = pd.DataFrame(rows)

    ctx = build_story_context(
        opt_result=opt_result,
        ingestion_summary=summary,
        cups_configs=cups_configs,
        consumption_df=cons_df,
    )
    html_doc = generate_interactive_html_report(opt_result, summary, lang="en", story_context=ctx)

    for var_name in ("I18N", "STORY_DATA", "PREVISION_CTX", "SPOTLIGHT_META"):
        m = re.search(rf"const {var_name} = (.+?);\n", html_doc)
        assert m is not None, f"Missing embedded JS constant {var_name}"
        parsed = json.loads(m.group(1))
        assert isinstance(parsed, dict)

    story_match = re.search(r"const STORY_DATA = (.+?);\n", html_doc)
    assert story_match is not None
    story_data = json.loads(story_match.group(1))
    assert story_data["consumption"]["years"] == [2024, 2025]
    assert story_data["consumption"]["reference_year"] == 2025
    assert "reference_year_is_complete" in story_data["consumption"]
    assert set(story_data["consumption"]["community"].keys()) == {"2024", "2025"}
    assert "weather" in story_data
    assert set(story_data["weather"].keys()) == {"has_data", "years", "by_year", "insights"}
    assert len(story_data["cups"]) == 2

    i18n_match = re.search(r"const I18N = (.+?);\n", html_doc)
    assert i18n_match is not None
    i18n_data = json.loads(i18n_match.group(1))
    assert set(i18n_data.keys()) == {"es", "en"}
    assert set(i18n_data["es"].keys()) == set(i18n_data["en"].keys())

    # Theme button mapping properly targets high-contrast button ID 'btn-theme-hc'
    assert "'high-contrast': 'btn-theme-hc'" in html_doc
    assert "el.namespaceURI === 'http://www.w3.org/2000/svg'" in html_doc
    assert "data-i18n-title" in html_doc
    assert "data-i18n-aria" in html_doc
    assert "data-i18n-href" in html_doc


def test_story_data_weather_daylight_classification_and_esd_precedence() -> None:
    """Day types classify strictly by max daytime weather_code (is_day / 08-19 fallback), prioritizing esd.csv."""
    import pandas as pd

    from src.ingestion.schema import AlignedDataset
    from src.presentation.story_data import build_story_context

    opt_result, summary = _create_mock_optimization_result()
    c1, c2 = opt_result.cups_list

    # 1) Explicit is_day flag across 5 days in 2026-05:
    # Day 1: night rain (03:00 code=65, is_day=False) + sunny day (12:00 code=0, is_day=True) -> Sunny
    # Day 2: partly cloudy day (12:00 code=2, is_day=True) -> Partly cloudy
    # Day 3: overcast day (12:00 code=3, is_day=True) -> Overcast
    # Day 4: daytime fog (12:00 code=45, is_day=True) -> Overcast
    # Day 5: daytime rain (12:00 code=61, is_day=True) -> Rainy
    aln_rows = []
    aln_idx = []
    day_specs = [
        (1, [(3, 65, False, 90.0), (12, 0, True, 10.0)]),
        (2, [(3, 65, False, 80.0), (12, 2, True, 50.0)]),
        (3, [(12, 3, True, 90.0)]),
        (4, [(12, 45, True, 95.0)]),
        (5, [(12, 61, True, 85.0)]),
    ]
    for day_num, hours in day_specs:
        for hr, wcode, is_d, cloud in hours:
            ts = f"2026-05-{day_num:02d} {hr:02d}:00:00"
            aln_idx.append(ts)
            aln_rows.append(
                {
                    c1: 4.0,
                    c2: 1.0,
                    "generation_kwh": 6.0,
                    "temperature": 20.0,
                    "cloud_cover": cloud,
                    "weather_code": wcode,
                    "is_day": is_d,
                }
            )
    df_aln = pd.DataFrame(aln_rows, index=aln_idx)
    df_aln["weather_code"] = df_aln["weather_code"].astype("Int64")
    df_aln["is_day"] = df_aln["is_day"].astype("boolean")

    aligned = AlignedDataset(
        data=df_aln,
        cups_list=[c1, c2],
        metadata=summary,
        monthly_groups={"2026-05": df_aln},
        cups_uses={c1: "Aerotermia", c2: "Garaje"},
        primary_cups=c1,
    )

    # Supplement weather_df contains:
    # - Overlapping Day 1 12:00 with conflicting rain (code=63, temp=5.0) -> must be IGNORED in favor of esd.csv
    # - Pre-solar 2024-05-01 without is_day (None fallback to 08:00-19:00):
    #   02:00 rain (code=65) + 12:00 sunny (code=1) -> must classify as Sunny via 08-19 fallback!
    sup_df = pd.DataFrame(
        {
            "timestamp": [
                "2026-05-01 12:00:00",
                "2024-05-01 02:00:00",
                "2024-05-01 12:00:00",
            ],
            "temperature": [5.0, 12.0, 23.0],
            "cloud_cover": [99, 80, 10],
            "weather_code": [63, 65, 1],
        }
    )
    cons_df = pd.DataFrame(
        [
            {"timestamp": "2024-05-01 12:00:00", "cups_id": c1, "consumption": 3.0},
            {"timestamp": "2026-05-01 12:00:00", "cups_id": c1, "consumption": 4.0},
        ]
    )

    ctx = build_story_context(
        opt_result=opt_result,
        ingestion_summary=summary,
        consumption_df=cons_df,
        weather_df=sup_df,
        aligned_dataset=aligned,
    )
    wh = ctx.weather_history
    assert wh.years == [2024, 2026]

    # 2026: 1 sunny (Day 1 despite night rain!), 1 partly cloudy (Day 2), 2 overcast (Days 3+4), 1 rainy (Day 5)
    yr26 = wh.by_year[2026]
    assert yr26.sunny_days == 1
    assert yr26.partly_cloudy_days == 1
    assert yr26.cloudy_days == 2
    assert yr26.rainy_days == 1
    assert yr26.monthly_sunny_days[4] == 1
    assert yr26.monthly_partly_days[4] == 1
    assert yr26.monthly_cloudy_days[4] == 2
    assert yr26.monthly_rainy_days[4] == 1
    # Overlapped 2026-05-01 12:00 used esd.csv temperature (20.0), not weather_df (5.0)
    assert yr26.temp_avg[4] == 20.0

    # 2024 pre-solar supplemented from weather_df without is_day -> 08-19 fallback ignores 02:00 rain
    yr24 = wh.by_year[2024]
    assert yr24.sunny_days == 1
    assert yr24.rainy_days == 0
    assert yr24.annual_avg_clear_pct == 90.0


def test_html_report_flags_generation_telemetry_anomalies_non_destructively() -> None:
    """Render non-destructive inverter telemetry notice when gen < exported hours exist."""
    import pandas as pd

    from src.presentation.story_data import build_story_context

    opt_result, summary = _create_mock_optimization_result()
    c1 = opt_result.cups_list[0]
    gen_df = pd.DataFrame(
        {
            "timestamp": ["2026-05-01 12:00:00", "2026-05-01 13:00:00"],
            "generation": [27.84, 56.33],
            "exported_energy": [49.74, 38.69],
        }
    )
    cons_df = pd.DataFrame(
        {
            "timestamp": ["2026-05-01 12:00:00", "2026-05-01 13:00:00"],
            "cups_id": [c1, c1],
            "consumption": [2.0, 2.0],
        }
    )

    ctx = build_story_context(
        opt_result=opt_result,
        ingestion_summary=summary,
        consumption_df=cons_df,
        generation_df=gen_df,
    )
    assert ctx.generation_history.telemetry_anomaly_hours == 1

    html_en = generate_interactive_html_report(opt_result, summary, lang="en", story_context=ctx)
    assert "gen-telemetry-anomaly" in html_en
    assert "1 hour(s) reported PV generation lower than grid export" in html_en

    html_es = generate_interactive_html_report(opt_result, summary, lang="es", story_context=ctx)
    assert "1 hora(s) registraron producción FV inferior a la energía exportada" in html_es


def test_story_submodules_and_facade_parity() -> None:
    """Verify modularized src.presentation.story submodules and story_report/html_report facade parity."""
    from src.presentation import html_report, story_report
    from src.presentation.story import charts, i18n, renderer, scripts, styles

    assert story_report.build_story_i18n is i18n.build_story_i18n
    assert story_report.generate_story_html_report is renderer.generate_story_html_report
    assert story_report._CSS_STYLES == styles.STORY_CSS_STYLES
    assert story_report._SCRIPT_BODY == scripts.STORY_SCRIPT_BODY
    assert story_report._safe_json_for_script is scripts.safe_json_for_script
    assert story_report._render_monthly_balance_svg is charts.render_monthly_balance_svg
    assert story_report._render_active_cups_table is charts.render_active_cups_table
    assert story_report._render_seasonal_spotlight is charts.render_seasonal_spotlight
    assert story_report._build_glossary_cards_html is renderer.build_glossary_cards_html

    opt_result, summary = _create_mock_optimization_result()
    html_facade = html_report.generate_interactive_html_report(opt_result, summary, lang="en")
    html_modular = renderer.generate_story_html_report(opt_result, summary, lang="en")
    assert html_facade == html_modular


def _wcag_contrast_ratio(hex_fg: str, hex_bg: str) -> float:
    """Compute exact WCAG 2.1 relative-luminance contrast ratio between two #RRGGBB colors."""

    def _luminance(hex_color: str) -> float:
        raw = hex_color.lstrip("#")
        channels = [int(raw[i : i + 2], 16) / 255.0 for i in (0, 2, 4)]
        lin = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
        return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]

    l1 = _luminance(hex_fg)
    l2 = _luminance(hex_bg)
    return (max(l1, l2) + 0.05) / (min(l1, l2) + 0.05)


def test_html_report_impact_chapter_no_hero_pills_and_wcag_a11y() -> None:
    """Verify hero pills removed, Chapter 5 impact comparisons, WCAG 2.1 AA contrast & a11y."""
    import re

    from src.presentation.story.styles import STORY_CSS_STYLES

    opt_result, summary = _create_mock_optimization_result()
    opt_result.primary_cups = "ES0021000000000001AA"

    for lang_code, expected_imp_title, expected_trees_lbl, expected_tbl_lbl in (
        (
            "en",
            "What Our Solar Energy Means in Real-World Impact",
            "Mature Trees Equivalent",
            "View accessible data table",
        ),
        (
            "es",
            "Qué significa nuestra energía solar en la vida real",
            "Árboles maduros equivalentes",
            "Ver tabla de datos accesible",
        ),
    ):
        html_doc = generate_interactive_html_report(opt_result, summary, lang=lang_code)
        assert 'id="executive-takeaways"' not in html_doc
        assert 'id="data-provenance-strip"' not in html_doc
        assert 'id="ch-impact"' in html_doc
        assert html_doc.index('id="ch-generation"') < html_doc.index('id="ch-impact"')
        assert html_doc.index('id="ch-impact"') < html_doc.index('id="ch-sharing"')
        assert expected_imp_title in html_doc
        assert expected_trees_lbl in html_doc
        assert html_doc.count('<article class="impact-card') == 6
        assert html_doc.split("<script>", 1)[0].count('class="impact-card-method"') == 6

        for details_id in (
            "cons-data-details",
            "weather-data-details",
            "gen-data-details",
            "monthly-balance-details",
        ):
            assert details_id in html_doc
        assert "shares-data-details" not in html_doc
        assert expected_tbl_lbl in html_doc

        assert 'id="patDem"' not in html_doc
        assert 'id="patSc"' not in html_doc
        assert "renderLegendSwatchSvg" in html_doc
        assert "syncCrosshair" in html_doc
        assert "clearCrosshair" in html_doc
        assert 'data-month-idx="4"' in html_doc
        assert "initKeyboardA11y" in html_doc
        assert "ArrowRight" in html_doc
        assert "Escape" in html_doc
        assert "STORY_DATA.generation" in html_doc
        assert "STORY.generation" not in html_doc
        assert "size: A4 portrait" in html_doc
        assert "break-inside: avoid" in html_doc
        assert "animation-duration: 0.01ms !important" in html_doc
        assert "transition-duration: 0.01ms !important" in html_doc

    root_block = STORY_CSS_STYLES.split('[data-theme="dark"]')[0]
    dark_block = STORY_CSS_STYLES.split('[data-theme="dark"]')[1].split(
        '[data-theme="high-contrast"]'
    )[0]
    hc_block = STORY_CSS_STYLES.split('[data-theme="high-contrast"]')[1]

    token_re = re.compile(r"(--[a-z-]+):\s*(#[0-9a-fA-F]{6})\b")
    light_tokens = dict(token_re.findall(root_block))
    dark_tokens = dict(token_re.findall(dark_block))
    hc_tokens = dict(token_re.findall(hc_block))

    for fg_key in (
        "--text-main",
        "--text-muted",
        "--text-dim",
        "--accent-solar",
        "--accent-demand",
        "--accent-sc",
        "--accent-purple",
        "--accent-danger",
    ):
        for bg_hex in (light_tokens["--bg-surface"], light_tokens["--bg-subtle"]):
            ratio = _wcag_contrast_ratio(light_tokens[fg_key], bg_hex)
            assert ratio >= 4.5, f"Light {fg_key} ({light_tokens[fg_key]}) vs {bg_hex}: {ratio:.2f}"
        for bg_hex in (dark_tokens["--bg-surface"], dark_tokens["--bg-subtle"]):
            ratio = _wcag_contrast_ratio(dark_tokens[fg_key], bg_hex)
            assert ratio >= 4.5, f"Dark {fg_key} ({dark_tokens[fg_key]}) vs {bg_hex}: {ratio:.2f}"

    for fg_hex in ("#ffffff", "#f1f5f9", "#e2e8f0", "#ffd43b", "#38bdf8", "#4ade80", "#e879f9"):
        ratio = _wcag_contrast_ratio(fg_hex, hc_tokens["--bg-surface"])
        assert ratio >= 7.0, f"High-Contrast {fg_hex} vs #0a0a0a: {ratio:.2f}"


def test_story_favicon_svg_is_valid_offline_vector() -> None:
    """Verify inline SVG favicon parses cleanly as valid XML and encodes cleanly into a data URI."""
    import xml.etree.ElementTree as ET
    from urllib.parse import unquote

    from src.presentation.story.styles import STORY_FAVICON_DATA_URI, STORY_FAVICON_SVG

    root = ET.fromstring(STORY_FAVICON_SVG)
    assert root.tag.endswith("svg")
    assert root.attrib.get("viewBox") == "0 0 64 64"

    assert STORY_FAVICON_DATA_URI.startswith("data:image/svg+xml,")
    encoded_body = STORY_FAVICON_DATA_URI.removeprefix("data:image/svg+xml,")
    assert not any(ch in encoded_body for ch in ("#", "<", ">", '"'))
    assert unquote(encoded_body) == STORY_FAVICON_SVG


def test_solid_lines_hollow_incomplete_dots_and_conditional_legends() -> None:
    """Verify all data lines are solid, incomplete months mark only the dot, and legends stay minimal."""
    from src.presentation.story_data import SOLAR_YEAR_PALETTE, STROKE_DASHES

    assert STROKE_DASHES == ("",)
    assert SOLAR_YEAR_PALETTE[0] != "#0369a1"
    for hex_col in SOLAR_YEAR_PALETTE:
        for bg_hex in ("#ffffff", "#f3f1ea"):
            ratio = _wcag_contrast_ratio(hex_col, bg_hex)
            assert ratio >= 4.5, f"Solar palette {hex_col} vs {bg_hex}: {ratio:.2f}"

    opt_result, summary = _create_mock_optimization_result()
    html_doc = generate_interactive_html_report(opt_result, summary, lang="en")
    script_section = html_doc.split("<script>", 1)[1]

    # No dashed-line overrides anywhere and no extra dashed halo ring
    assert "incSeg ? '5 4'" not in script_section
    assert "forceDash" not in script_section
    assert 'r="7.5"' not in script_section
    assert "hasIncompleteStatus" in script_section
    assert "renderIncompleteDotLegendSwatch" in script_section
    assert "t.legend_complete" not in script_section
    # Ch. 4 uses clean monthly bar chart with explicit day-count labels for incomplete months
    assert "renderGenerationBarSvg" in script_section
    assert "renderGenerationLegend" in script_section
    assert "bar-inc-lbl" in html_doc
    assert "legend-bar-inc" in html_doc
    # Subtle single-series gradient fill & hover dot highlight
    assert "linearGradient" in script_section
    assert "chart-pt chart-pt-inc" in script_section


def test_chapter5_cumulative_all_time_impact_no_year_selector() -> None:
    """Chapter 5 sums solar generation across all available years without a year selector."""
    import calendar
    import re

    import pandas as pd

    from src.presentation.story_data import build_story_context

    opt_result, summary = _create_mock_optimization_result()

    # Multi-year solar: full 2025 (43,800 kWh) + Jan 2026 (4,464 kWh) = 48,264 kWh
    gen_rows: list[dict[str, object]] = []
    for m in range(1, 13):
        n_days = calendar.monthrange(2025, m)[1]
        for ts in _build_hourly_timestamps(2025, m, n_days):
            gen_rows.append({"timestamp": ts, "generation": 5.0})
    for ts in _build_hourly_timestamps(2026, 1, 31):
        gen_rows.append({"timestamp": ts, "generation": 6.0})

    ctx = build_story_context(opt_result, summary, generation_df=pd.DataFrame(gen_rows))
    html_doc = generate_interactive_html_report(opt_result, summary, lang="en", story_context=ctx)
    assert 'id="impact-subcontrols"' not in html_doc
    assert "setImpactYear" not in html_doc
    impact_section = html_doc.split('id="ch-impact"', 1)[1].split("</section>", 1)[0]
    pills = re.findall(r'class="impact-year-pill">([^<]+)</span>', impact_section)
    assert len(pills) == 6
    assert all(p == "2025–2026" for p in pills)
    assert "48,264.00 kWh" in impact_section

    # Single-year solar: Jan 2026 only (4,464 kWh) -> pill shows "2026"
    single_rows = [
        {"timestamp": ts, "generation": 6.0} for ts in _build_hourly_timestamps(2026, 1, 31)
    ]
    ctx_single = build_story_context(opt_result, summary, generation_df=pd.DataFrame(single_rows))
    html_single = generate_interactive_html_report(
        opt_result, summary, lang="en", story_context=ctx_single
    )
    impact_single = html_single.split('id="ch-impact"', 1)[1].split("</section>", 1)[0]
    pills_single = re.findall(r'class="impact-year-pill">([^<]+)</span>', impact_single)
    assert len(pills_single) == 6
    assert all(p == "2026" for p in pills_single)
    assert "4,464.00 kWh" in impact_single


def test_story_data_generation_daylight_only_months_complete() -> None:
    """Huawei-style daylight-only PV months (nighttime NaN) classify as complete while outages are incomplete."""
    import pandas as pd

    from src.presentation.story_data import build_story_context

    opt_result, summary = _create_mock_optimization_result()
    gen_rows: list[dict[str, object]] = []

    # 2025-12 startup: days 22..31 (10/31 days), daylight 08..18 (11h/day = 110h) -> incomplete
    for day in range(22, 32):
        for hr in range(24):
            val = 3.0 if 8 <= hr <= 18 else float("nan")
            gen_rows.append({"timestamp": f"2025-12-{day:02d} {hr:02d}:00:00", "generation": val})

    # 2026-01 full month: days 1..31 (31/31 days), daylight 08..18 (11h/day = 341h) -> complete
    for day in range(1, 32):
        for hr in range(24):
            val = 4.0 if 8 <= hr <= 18 else float("nan")
            gen_rows.append({"timestamp": f"2026-01-{day:02d} {hr:02d}:00:00", "generation": val})

    # 2026-09 outage month: only days 1..11 have daylight readings (11/30 days, 121h) -> incomplete
    for day in range(1, 31):
        for hr in range(24):
            val = 5.0 if (day <= 11 and 8 <= hr <= 18) else float("nan")
            gen_rows.append({"timestamp": f"2026-09-{day:02d} {hr:02d}:00:00", "generation": val})

    ctx = build_story_context(opt_result, summary, generation_df=pd.DataFrame(gen_rows))
    gh = ctx.generation_history
    assert gh.by_year[2025].statuses[11] == "incomplete"
    assert gh.by_year[2025].days[11] == (10, 31)
    assert gh.by_year[2026].statuses[0] == "complete"
    assert gh.by_year[2026].days[0] == (31, 31)
    assert gh.by_year[2026].statuses[8] == "incomplete"
    assert gh.by_year[2026].days[8] == (11, 30)


def test_audit_fixes_ch2_ch3_and_ch6_layout() -> None:
    """Verify Ch.2 callout/compare stats, Ch.3 day-types table/year selector, and Ch.6 clean layout."""
    opt_result, summary = _create_mock_optimization_result()
    html_en = generate_interactive_html_report(opt_result, summary, lang="en")
    script_section = html_en.split("<script>", 1)[1]

    # Ch.2 callout wraps inline elements inside <p> and Compare Services has aggregate stats
    assert 'consIns.innerHTML = `<span aria-hidden="true">💡</span><p>' in script_section
    assert "stat_compare_total" in script_section
    assert "stat_monthly_avg" in script_section

    # Ch.3 Day Types uses single-year selector and dedicated day-counts table
    assert "setWeatherDaysYear" in script_section
    assert "renderWeatherDaysDataTable" in script_section

    # Ch.6 4-card + uplift banner without Solar Split or legacy forbidden IDs
    assert 'id="monthly-shares-chart-svg"' not in html_en
    assert 'id="shares-chart-legend"' not in html_en
    assert 'class="hourly-uplift-banner"' in html_en
    assert 'id="ch-tables"' not in html_en
    assert "matrixTable" not in html_en
    assert "fortnightTable" not in html_en
    assert 'id="sim-box"' not in html_en


def test_tight_nice_y_axis_scaling() -> None:
    """Verify _compute_nice_y_axis produces tight round ceilings without squashing curves."""
    from src.presentation.story.charts import _compute_nice_y_axis

    y_max_1, step_1, n_1 = _compute_nice_y_axis(2100.0)
    assert (y_max_1, step_1, n_1) == (2500.0, 500.0, 5)

    y_max_2, step_2, n_2 = _compute_nice_y_axis(4500.0)
    assert (y_max_2, step_2, n_2) == (5000.0, 1000.0, 5)

    y_max_3, step_3, n_3 = _compute_nice_y_axis(9200.0)
    assert (y_max_3, step_3, n_3) == (10000.0, 2500.0, 4)

    for sample in (120.0, 480.0, 1350.0, 2100.0, 3800.0, 7200.0, 14200.0, 26000.0):
        ym, st, ns = _compute_nice_y_axis(sample)
        assert ym >= sample * 1.079
        assert ym == pytest.approx(st * ns)
        assert sample / ym >= 0.72, f"Squashed Y-axis for {sample}: y_max={ym}"
