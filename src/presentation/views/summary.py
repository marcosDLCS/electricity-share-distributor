"""Executive community summary and 2-year monthly YoY views rendered with Rich."""

from __future__ import annotations

from typing import TYPE_CHECKING

from rich import box
from rich.panel import Panel
from rich.table import Table

from src.i18n import get_month_name, t
from src.presentation.console import console, format_kwh

if TYPE_CHECKING:
    from src.ingestion.schema import IngestionSummary
    from src.optimization.models import CommunityMonthlyMetrics, OptimizationResult
    from src.presentation.story_data import (
        ConsumptionHistoryData,
        GenerationHistoryData,
        MonthlySeriesYear,
        StoryReportContext,
    )


def _resolve_peak_consumption_label(
    opt_result: OptimizationResult | None,
    story_context: StoryReportContext | None,
    lang: str | None,
) -> str:
    """Return formatted peak consumption month label across all available history."""
    if story_context is not None and story_context.consumption_history.community:
        best: tuple[float, int, int] | None = None
        for yr, series in story_context.consumption_history.community.items():
            for m_idx, val in enumerate(series.values):
                if val is not None and (best is None or val > best[0]):
                    best = (val, yr, m_idx + 1)
        if best is not None:
            val, yr, m_int = best
            m_name = get_month_name(m_int, lang=lang, short=True)
            return f"{m_name} {yr} ({val:,.0f} kWh)"

    if opt_result is not None:
        active = [m for m in opt_result.monthly_results if m.has_data]
        if active:
            top_m = max(active, key=lambda m: m.total_consumption_kwh)
            m_clean = top_m.month.split("-")[-1]
            m_label = (
                get_month_name(int(m_clean), lang=lang, short=True)
                if m_clean.isdigit()
                else top_m.month
            )
            return f"{m_label} ({top_m.total_consumption_kwh:,.0f} kWh)"

    return "-"


def _format_yoy_pct(pct: float, lower_is_better: bool) -> str:
    """Format a YoY percentage change with semantic color polarity."""
    if abs(pct) < 0.05:
        return "[delta.neutral]0.0%[/delta.neutral]"
    sign = "+" if pct > 0.0 else ""
    is_good = (pct < 0.0) if lower_is_better else (pct > 0.0)
    token = "delta.saving" if is_good else "delta.increase"
    return f"[{token}]{sign}{pct:.1f}%[/{token}]"


def render_community_summary(
    summary: IngestionSummary,
    tot: CommunityMonthlyMetrics,
    lang: str | None = None,
    opt_result: OptimizationResult | None = None,
    story_context: StoryReportContext | None = None,
) -> None:
    """Render compact executive overview panel merging energy KPIs and workspace metadata."""
    solar_hours_gen = (
        tot.solar_hours_generation_kwh
        if tot.solar_hours_generation_kwh > 0
        else tot.total_generation_kwh
    )
    kpi_grid = Table.grid(expand=True, padding=(0, 2))
    kpi_grid.add_column(ratio=1)
    kpi_grid.add_column(ratio=1)
    kpi_grid.add_column(ratio=1)
    kpi_grid.add_row(
        f"[dimmed]🌞 {t('lbl_total_gen', lang=lang)}[/dimmed]\n"
        f"[solar]{format_kwh(tot.total_generation_kwh)}[/solar]\n"
        f"[dimmed]{t('lbl_solar_hours_gen', lang=lang)}: {format_kwh(solar_hours_gen)}[/dimmed]\n"
        f"[dimmed]{t('lbl_total_surplus', lang=lang)}: {format_kwh(tot.total_surplus_kwh)}[/dimmed]",
        f"[dimmed]⚡ {t('lbl_total_cons', lang=lang)}[/dimmed]\n"
        f"[metric]{format_kwh(tot.total_consumption_kwh)}[/metric]\n"
        f"[dimmed]{t('lbl_solar_hours_demand', lang=lang)}: {format_kwh(tot.solar_hours_consumption_kwh)}[/dimmed]\n"
        f"[dimmed]{t('col_cov_rate', lang=lang)}: {tot.solar_coverage_rate:.1f}%[/dimmed]",
        f"[dimmed]🏆 {t('lbl_total_sc', lang=lang)}[/dimmed]\n"
        f"[success]{format_kwh(tot.total_self_consumed_kwh)}[/success]\n"
        f"[dimmed]{t('col_sc_rate', lang=lang)}: {tot.self_consumption_rate:.1f}%[/dimmed]\n"
        f"[dimmed]{t('lbl_solar_hours_cov', lang=lang)}: {tot.solar_hours_coverage_rate:.1f}%[/dimmed]",
    )

    bylaw_str = ""
    if opt_result and opt_result.constraints and opt_result.constraints.is_active:
        parts: list[str] = []
        if opt_result.constraints.min_share is not None:
            parts.append(f"Min: {opt_result.constraints.min_share * 100:.1f}%")
        if opt_result.constraints.max_share is not None:
            parts.append(f"Max: {opt_result.constraints.max_share * 100:.1f}%")
        if parts:
            bylaw_str = f" [dimmed]•[/dimmed] [heatmap.mid]{' | '.join(parts)}[/heatmap.mid]"

    peak_str = _resolve_peak_consumption_label(opt_result, story_context, lang)

    meta_grid = Table.grid(expand=True, padding=(0, 2))
    meta_grid.add_column(ratio=1)
    meta_grid.add_column(ratio=1)
    meta_grid.add_row(
        f"[dimmed]{t('lbl_supply_points', lang=lang)}:[/dimmed] [success]{summary.cups_count} CUPS[/success]{bylaw_str}",
        f"[dimmed]{t('lbl_date_range', lang=lang)}:[/dimmed] [value]{summary.start_time[:10]} ➔ {summary.end_time[:10]}[/value]",
    )
    meta_grid.add_row(
        f"[dimmed]{t('lbl_peak_month', lang=lang)}:[/dimmed] [highlight]{peak_str}[/highlight]",
        f"[dimmed]{t('lbl_readings', lang=lang)}:[/dimmed] [value]{summary.total_hours:,} h[/value]",
    )

    container = Table.grid(expand=True, padding=(0, 0))
    container.add_column()
    container.add_row(kpi_grid)
    container.add_row("")
    container.add_row(meta_grid)

    console.print()
    console.print(
        Panel(
            container,
            title=f"[panel.title]{t('title_community_summary', lang=lang)}[/panel.title]",
            border_style="panel.border",
            box=box.ROUNDED,
            padding=(1, 2),
        )
    )
    console.print()


def render_monthly_yoy_table(
    series_by_year: dict[int, MonthlySeriesYear],
    title: str,
    value_style: str = "metric",
    lower_is_better: bool = True,
    lang: str | None = None,
) -> None:
    """Render an 80-column monthly total table for the last two years with YoY % change."""
    if not series_by_year:
        return

    display_years = sorted(series_by_year.keys())[-2:]
    year_col_width = 18 if len(display_years) == 2 else 39

    table = Table(
        title=f"[title]{title}[/title]",
        box=box.ROUNDED,
        header_style="table.header",
        border_style="panel.border",
        padding=(0, 1),
        show_lines=False,
    )
    table.add_column(t("col_month", lang=lang), style="value.strong", width=19, no_wrap=True)
    for yr in display_years:
        table.add_column(
            str(yr), justify="right", style=value_style, width=year_col_width, no_wrap=True
        )
    table.add_column(t("col_yoy_var", lang=lang), justify="right", width=10, no_wrap=True)

    has_incomplete = False
    comparable_months: list[int] = []

    for m_idx in range(12):
        month_num = m_idx + 1
        m_label = get_month_name(month_num, lang=lang, short=False)
        year_cells: list[str] = []
        month_complete = True

        for yr in display_years:
            yr_series = series_by_year[yr]
            val = yr_series.values[m_idx]
            status = yr_series.statuses[m_idx]
            if status == "no_data" or val is None:
                year_cells.append("[dimmed]-[/dimmed]")
                month_complete = False
            elif status == "incomplete":
                has_incomplete = True
                year_cells.append(f"[warning]{val:,.1f} kWh*[/warning]")
                month_complete = False
            else:
                year_cells.append(f"{val:,.1f} kWh")

        if month_complete:
            comparable_months.append(month_num)

        if len(display_years) == 2 and month_complete:
            prev_val = series_by_year[display_years[0]].values[m_idx]
            curr_val = series_by_year[display_years[1]].values[m_idx]
            if prev_val is not None and curr_val is not None and prev_val > 0.0:
                pct = ((curr_val - prev_val) / prev_val) * 100.0
                pct_cell = _format_yoy_pct(pct, lower_is_better=lower_is_better)
            else:
                pct_cell = "[dimmed]-[/dimmed]"
        else:
            pct_cell = "[dimmed]-[/dimmed]"

        table.add_row(m_label, *year_cells, pct_cell)

    table.add_section()
    total_word = t("lbl_total", lang=lang)
    if comparable_months:
        if len(comparable_months) == 12:
            total_label = total_word
        elif len(comparable_months) == 1:
            m_name = get_month_name(comparable_months[0], lang=lang, short=False)
            total_label = f"{total_word} ({m_name})"
        elif comparable_months == list(range(comparable_months[0], comparable_months[-1] + 1)):
            start_m = get_month_name(comparable_months[0], lang=lang, short=True)
            end_m = get_month_name(comparable_months[-1], lang=lang, short=True)
            total_label = f"{total_word} ({start_m}-{end_m})"
        else:
            total_label = f"{total_word} ({len(comparable_months)}m)"

        total_vals: list[float] = []
        total_cells: list[str] = []
        for yr in display_years:
            yr_vals = [series_by_year[yr].values[m - 1] for m in comparable_months]
            tot_val = sum(v for v in yr_vals if v is not None)
            total_vals.append(tot_val)
            total_cells.append(f"[value.strong]{tot_val:,.1f} kWh[/value.strong]")

        if len(display_years) == 2 and total_vals[0] > 0.0:
            tot_pct = ((total_vals[1] - total_vals[0]) / total_vals[0]) * 100.0
            tot_pct_cell = _format_yoy_pct(tot_pct, lower_is_better=lower_is_better)
        else:
            tot_pct_cell = "[dimmed]-[/dimmed]"
    else:
        total_label = total_word
        total_cells = []
        for yr in display_years:
            non_null = [v for v in series_by_year[yr].values if v is not None]
            if non_null:
                total_cells.append(f"[value.strong]{sum(non_null):,.1f} kWh[/value.strong]")
            else:
                total_cells.append("[dimmed]-[/dimmed]")
        tot_pct_cell = "[dimmed]-[/dimmed]"

    table.add_row(f"[value.strong]{total_label}[/value.strong]", *total_cells, tot_pct_cell)

    if has_incomplete:
        table.caption = f"[dimmed]{t('note_incomplete_month', lang=lang)}[/dimmed]"
        table.caption_justify = "left"

    console.print(table)
    console.print()


def render_monthly_consumption_yoy_table(
    consumption_history: ConsumptionHistoryData,
    lang: str | None = None,
) -> None:
    """Render the 2-year monthly community consumption table with YoY variation."""
    render_monthly_yoy_table(
        series_by_year=consumption_history.community,
        title=t("title_monthly_consumption_yoy", lang=lang),
        value_style="metric",
        lower_is_better=True,
        lang=lang,
    )


def render_monthly_generation_yoy_table(
    generation_history: GenerationHistoryData,
    lang: str | None = None,
) -> None:
    """Render the 2-year monthly PV generation table with YoY variation."""
    render_monthly_yoy_table(
        series_by_year=generation_history.by_year,
        title=t("title_monthly_generation_yoy", lang=lang),
        value_style="solar.muted",
        lower_is_better=False,
        lang=lang,
    )
