"""SVG chart and HTML table/card renderers for the storytelling report."""

from __future__ import annotations

import json
import math
from html import escape
from typing import TYPE_CHECKING

from src.presentation.console import format_kwh
from src.presentation.story_data import parse_month_int
from src.presentation.views.common import MONTH_ABBR_EN, MONTH_ABBR_ES

if TYPE_CHECKING:
    from src.optimization.models import OptimizationResult
    from src.presentation.story.i18n import StoryI18nMap
    from src.presentation.story_data import SeasonalSpotlightSide, StoryReportContext


def _compute_nice_y_axis(max_val: float) -> tuple[float, float, int]:
    """Compute tight round Y-axis (y_max, step, n_steps) with ~8% headroom across 4 or 5 ticks."""
    target = max(float(max_val), 1.0) * 1.08
    multipliers = (1.0, 1.5, 2.0, 2.5, 3.0, 4.0, 5.0, 8.0, 10.0)
    best: tuple[float, float, int] | None = None
    for n_steps in (4, 5):
        raw_step = target / n_steps
        mag = 10.0 ** math.floor(math.log10(raw_step))
        for mult in multipliers:
            step = mult * mag
            y_max = step * n_steps
            if y_max + 1e-9 >= target:
                if best is None or y_max < best[0] - 1e-9:
                    best = (y_max, step, n_steps)
                break
    return best if best is not None else (target, target / 4.0, 4)


def render_monthly_balance_svg(
    opt_result: OptimizationResult,
    is_es: bool,
) -> str:
    """Render clean accessible SVG grouped bar chart comparing generation, demand, and self-consumption."""
    active_months = [m for m in opt_result.monthly_results if m.has_data]
    if not active_months:
        return (
            "<p class='no-data' data-i18n='chart_empty'>No monthly time-series data available.</p>"
        )

    abbr_map = MONTH_ABBR_ES if is_es else MONTH_ABBR_EN
    width = 960
    height = 350
    pad_left = 74
    pad_right = 28
    pad_top = 36
    pad_bottom = 50
    chart_w = width - pad_left - pad_right
    chart_h = height - pad_top - pad_bottom

    max_val = max(
        max(m.total_generation_kwh for m in active_months),
        max(m.total_consumption_kwh for m in active_months),
        1.0,
    )
    y_max, step, n_steps = _compute_nice_y_axis(max_val)
    use_mwh = y_max >= 15000.0 or (y_max >= 10000.0 and step >= 1000.0)
    n_months = len(active_months)
    slot_w = chart_w / n_months
    bar_w = min(18.0, slot_w * 0.22)
    spacing = 3.0

    svg_elements: list[str] = [
        f'<svg viewBox="0 0 {width} {height}" class="chart-svg chart-monthly-svg" role="img" '
        'aria-label="Monthly generation, demand and self-consumption chart" xmlns="http://www.w3.org/2000/svg">',
        "<defs>",
        '  <linearGradient id="gradGen" x1="0" y1="0" x2="0" y2="1">',
        '    <stop offset="0%" stop-color="#9a3412" stop-opacity="0.96"/>',
        '    <stop offset="100%" stop-color="#7c2d12" stop-opacity="0.72"/>',
        "  </linearGradient>",
        '  <linearGradient id="gradDem" x1="0" y1="0" x2="0" y2="1">',
        '    <stop offset="0%" stop-color="#0369a1" stop-opacity="0.96"/>',
        '    <stop offset="100%" stop-color="#075985" stop-opacity="0.72"/>',
        "  </linearGradient>",
        '  <linearGradient id="gradSc" x1="0" y1="0" x2="0" y2="1">',
        '    <stop offset="0%" stop-color="#047857" stop-opacity="0.98"/>',
        '    <stop offset="100%" stop-color="#065f46" stop-opacity="0.74"/>',
        "  </linearGradient>",
        "</defs>",
    ]

    for tier in range(n_steps + 1):
        tier_val = step * tier
        y_pos = pad_top + chart_h - (chart_h * (tier / n_steps))
        svg_elements.append(
            f'<line x1="{pad_left}" y1="{y_pos:.1f}" x2="{width - pad_right}" y2="{y_pos:.1f}" class="grid-line"/>'
        )
        if tier == 0:
            lbl_kwh = "0"
        elif use_mwh:
            mwh = tier_val / 1000.0
            lbl_kwh = f"{round(mwh):,} MWh" if abs(mwh - round(mwh)) < 1e-6 else f"{mwh:,.1f} MWh"
        else:
            lbl_kwh = f"{tier_val:,.0f} kWh"
        svg_elements.append(
            f'<text x="{pad_left - 10}" y="{y_pos + 4:.1f}" text-anchor="end" class="axis-label">{lbl_kwh}</text>'
        )

    for idx, m in enumerate(active_months):
        cx = pad_left + idx * slot_w + (slot_w / 2.0)
        m_int = parse_month_int(m.month)
        m_2d = f"{m_int:02d}"
        m_name = abbr_map.get(m.month, abbr_map.get(m_2d, m.month))

        h_gen = (m.total_generation_kwh / y_max) * chart_h
        h_dem = (m.total_consumption_kwh / y_max) * chart_h
        h_sc = (m.total_self_consumed_kwh / y_max) * chart_h

        y_gen = pad_top + chart_h - h_gen
        y_dem = pad_top + chart_h - h_dem
        y_sc = pad_top + chart_h - h_sc

        x_gen = cx - (bar_w * 1.5) - spacing
        x_dem = cx - (bar_w * 0.5)
        x_sc = cx + (bar_w * 0.5) + spacing

        tip_data = escape(
            json.dumps(
                {
                    "month": m_name,
                    "month_num": m_2d,
                    "gen": f"{m.total_generation_kwh:,.1f} kWh",
                    "dem": f"{m.total_consumption_kwh:,.1f} kWh",
                    "solar_dem": f"{m.solar_hours_consumption_kwh:,.1f} kWh",
                    "solar_cov": f"{m.solar_hours_coverage_rate:.1f}%",
                    "sc": f"{m.total_self_consumed_kwh:,.1f} kWh",
                    "surplus": f"{m.total_surplus_kwh:,.1f} kWh",
                    "cov": f"{m.solar_coverage_rate:.1f}%",
                    "eff": f"{m.self_consumption_rate:.1f}%",
                }
            ),
            quote=True,
        )

        svg_elements.append(
            f'<g class="chart-col" tabindex="0" data-month-idx="{m_int - 1}" data-tooltip="{tip_data}" '
            f'onmouseenter="showTooltip(event, this);syncCrosshair({m_int - 1})" '
            f'onfocus="showTooltip(event, this);syncCrosshair({m_int - 1})" '
            'onmouseleave="hideTooltip();clearCrosshair()" onblur="hideTooltip();clearCrosshair()">'
        )
        svg_elements.append(
            f'  <rect x="{cx - slot_w / 2:.1f}" y="{pad_top}" width="{slot_w:.1f}" height="{chart_h}" class="hover-bg"/>'
        )
        svg_elements.append(
            f'  <line x1="{cx:.1f}" y1="{pad_top}" x2="{cx:.1f}" y2="{pad_top + chart_h}" class="crosshair-line"/>'
        )
        svg_elements.append(
            f'  <rect x="{x_gen:.1f}" y="{y_gen:.1f}" width="{bar_w:.1f}" height="{h_gen:.1f}" rx="4" fill="url(#gradGen)"/>'
        )
        svg_elements.append(
            f'  <rect x="{x_dem:.1f}" y="{y_dem:.1f}" width="{bar_w:.1f}" height="{h_dem:.1f}" rx="4" fill="url(#gradDem)"/>'
        )
        svg_elements.append(
            f'  <rect x="{x_sc:.1f}" y="{y_sc:.1f}" width="{bar_w:.1f}" height="{h_sc:.1f}" rx="4" fill="url(#gradSc)"/>'
        )
        svg_elements.append(
            f'  <text x="{cx:.1f}" y="{height - pad_bottom + 22}" text-anchor="middle" class="x-label" data-month="{m_2d}">{escape(m_name)}</text>'
        )
        svg_elements.append("</g>")

    svg_elements.append("</svg>")
    return "\n".join(svg_elements)


def render_active_cups_table(
    ctx: StoryReportContext,
    ui: StoryI18nMap,
) -> str:
    """Render Chapter 1 active CUPS table (4 columns) with interactive service jump buttons."""
    rows: list[str] = []
    tot_cons = sum(item.annual_consumption_kwh for item in ctx.active_cups)
    has_primary = any(item.primary for item in ctx.active_cups)

    for idx, item in enumerate(ctx.active_cups, start=1):
        service_name = (
            escape(item.use)
            if item.use
            else f"<span data-i18n='default_service'>{ui['default_service']}</span>"
        )
        primary_badge = (
            f" <span class='primary-sun' data-i18n-title='ch1_primary_tip' "
            f"data-i18n-aria='ch1_primary_tip' title='{escape(str(ui['ch1_primary_tip']))}' "
            f"aria-label='{escape(str(ui['ch1_primary_tip']))}'>☀️</span>"
            if item.primary
            else ""
        )
        bar_w = max(0.0, min(100.0, item.consumption_share_pct))

        rows.append(
            "<tr>"
            f"<td class='num muted'>{idx}</td>"
            f"<td><button type='button' class='cups-jump-btn' data-cups='{escape(item.cups, quote=True)}' "
            f"onclick=\"jumpToCupsConsumption(this.getAttribute('data-cups'))\" "
            f"data-i18n-title='ch1_jump_tip' title='{escape(str(ui['ch1_jump_tip']))}'>"
            f"<span class='color-dot' style='background:{item.color};'></span>"
            f"<strong>{service_name}</strong><span class='jump-arrow' aria-hidden='true'> ↗</span>"
            f"</button>{primary_badge}</td>"
            f"<td><code class='cups-full'>{escape(item.cups)}</code></td>"
            f"<td class='num'><div><strong>{format_kwh(item.annual_consumption_kwh)}</strong> "
            f"<span class='muted'>({item.consumption_share_pct:.1f}%)</span></div>"
            f"<div class='mini-track'><div class='mini-fill' style='width:{bar_w:.1f}%;background:{item.color};'></div></div></td>"
            "</tr>"
        )

    tot_share_str = "100.0%" if tot_cons > 0 else "0.0%"
    primary_note = (
        f"<p class='table-footnote' data-i18n='ch1_primary_legend'>{ui['ch1_primary_legend']}</p>"
        if has_primary
        else ""
    )
    jump_note = f"<p class='table-footnote' data-i18n='ch1_jump_hint'>{ui['ch1_jump_hint']}</p>"
    return (
        "<div class='table-wrap'>"
        "<table id='activeCupsTable'>"
        "<thead><tr>"
        f"<th class='num' data-i18n='ch1_col_rank'>{ui['ch1_col_rank']}</th>"
        f"<th data-i18n='ch1_col_service'>{ui['ch1_col_service']}</th>"
        f"<th data-i18n='ch1_col_cups'>{ui['ch1_col_cups']}</th>"
        f"<th class='num'><span data-i18n='ch1_col_cons'>{ui['ch1_col_cons']}</span> ({escape(ctx.consumption_history.reference_period_label)})</th>"
        "</tr></thead>"
        f"<tbody>{''.join(rows)}</tbody>"
        "<tfoot><tr>"
        "<td></td>"
        f"<td colspan='2'><span class='total-label' data-i18n='ch1_total_label'>{ui['ch1_total_label']}</span></td>"
        f"<td class='num total-val'>{format_kwh(tot_cons)} ({tot_share_str})</td>"
        "</tr></tfoot>"
        f"</table></div>{primary_note}{jump_note}"
    )


def render_seasonal_spotlight(
    ctx: StoryReportContext,
    ui: StoryI18nMap,
) -> str:
    """Render Winter vs. Summer seasonal spotlight comparison cards."""
    sp = ctx.seasonal_spotlight
    if sp.winter is None and sp.summer is None:
        return ""

    def _render_side(side: SeasonalSpotlightSide) -> str:
        is_w = side.season == "winter"
        icon = "❄️" if is_w else "☀️"
        title_key = "spotlight_winter" if is_w else "spotlight_summer"
        months_full = ui["months_full"]
        m_name = (
            months_full.get(side.month_code, side.month_code)
            if isinstance(months_full, dict)
            else side.month_code
        )
        bars: list[str] = []
        for cups, use_val, pct, color in side.shares[:6]:
            lbl = escape(use_val or cups)
            bars.append(
                "<div class='spot-bar-row'>"
                f"<div class='spot-bar-head'><span>{lbl}</span><strong>{pct:.1f}%</strong></div>"
                f"<div class='spot-track'><div class='spot-fill' style='width:{min(100.0, max(0.0, pct)):.1f}%;background:{color};'></div></div>"
                "</div>"
            )
        return (
            f"<div class='spot-card spot-{side.season}'>"
            f"<div class='spot-header'><span class='spot-season'>{icon} <span data-i18n='{title_key}'>{ui[title_key]}</span></span>"
            f"<span class='spot-month' data-month-full='{side.month_code}'>{escape(m_name)}</span></div>"
            "<div class='spot-metrics'>"
            f"<div><span class='muted' data-i18n='spotlight_gen'>{ui['spotlight_gen']}</span><strong>{side.generation_kwh:,.0f} kWh</strong></div>"
            f"<div><span class='muted' data-i18n='spotlight_dem'>{ui['spotlight_dem']}</span><strong>{side.consumption_kwh:,.0f} kWh</strong></div>"
            f"<div><span class='muted' data-i18n='spotlight_sc'>{ui['spotlight_sc']}</span><strong class='text-emerald'>{side.self_consumed_kwh:,.0f} kWh</strong></div>"
            "</div>"
            f"<div class='spot-bars'>{''.join(bars)}</div>"
            "</div>"
        )

    cards_html: list[str] = []
    if sp.winter is not None:
        cards_html.append(_render_side(sp.winter))
    if sp.summer is not None:
        cards_html.append(_render_side(sp.summer))

    grid_cls = (
        "spotlight-grid single-season"
        if (sp.winter is None or sp.summer is None)
        else "spotlight-grid"
    )
    takeaway_html = ""
    if sp.winter is not None and sp.summer is not None and sp.top_mover_cups:
        mover_label = escape(sp.top_mover_use or sp.top_mover_cups)
        txt = str(ui["spotlight_mover_tpl"]).format(
            use=mover_label,
            w=f"{sp.top_mover_winter_pct:.1f}",
            s=f"{sp.top_mover_summer_pct:.1f}",
        )
        takeaway_html = f"<p class='spotlight-note' id='spotlight-dynamic-note'>{txt}</p>"
    elif sp.winter is None or sp.summer is None:
        takeaway_html = f"<p class='spotlight-note' data-i18n='spotlight_single_note'>{ui['spotlight_single_note']}</p>"

    return (
        "<div class='subsection'>"
        f"<h3 class='sub-title' data-i18n='spotlight_title'>{ui['spotlight_title']}</h3>"
        f"<div class='{grid_cls}'>{''.join(cards_html)}</div>"
        f"{takeaway_html}"
        "</div>"
    )


def render_monthly_balance_data_table(
    opt_result: OptimizationResult,
    ui: StoryI18nMap,
    is_es: bool,
) -> str:
    """Render collapsible WCAG-accessible HTML data table beneath the monthly balance SVG."""
    active_months = [m for m in opt_result.monthly_results if m.has_data]
    if not active_months:
        return ""

    months_full = ui.get("months_full")
    rows: list[str] = []
    for m in active_months:
        m_int = parse_month_int(m.month)
        m_2d = f"{m_int:02d}"
        m_label = (
            months_full.get(m_2d, m_2d)
            if isinstance(months_full, dict)
            else (MONTH_ABBR_ES if is_es else MONTH_ABBR_EN).get(m_2d, m.month)
        )
        rows.append(
            "<tr>"
            f"<th scope='row' data-month-full='{m_2d}'>{escape(str(m_label))}</th>"
            f"<td class='num'>{m.total_generation_kwh:,.1f}</td>"
            f"<td class='num'>{m.total_consumption_kwh:,.1f}</td>"
            f"<td class='num'>{m.total_self_consumed_kwh:,.1f}</td>"
            f"<td class='num'>{m.total_surplus_kwh:,.1f}</td>"
            f"<td class='num'>{m.self_consumption_rate:.1f}%</td>"
            "</tr>"
        )

    return (
        "<details class='chart-data-details' id='monthly-balance-details'>"
        f"<summary data-i18n='tbl_toggle_data'>{ui['tbl_toggle_data']}</summary>"
        "<div class='table-wrap'>"
        "<table>"
        "<thead><tr>"
        f"<th scope='col' data-i18n='tbl_col_month'>{ui['tbl_col_month']}</th>"
        f"<th scope='col' class='num' data-i18n='tbl_col_gen'>{ui['tbl_col_gen']}</th>"
        f"<th scope='col' class='num' data-i18n='tbl_col_dem'>{ui['tbl_col_dem']}</th>"
        f"<th scope='col' class='num' data-i18n='tbl_col_sc'>{ui['tbl_col_sc']}</th>"
        f"<th scope='col' class='num' data-i18n='tbl_col_surplus'>{ui['tbl_col_surplus']}</th>"
        f"<th scope='col' class='num' data-i18n='tbl_col_rate'>{ui['tbl_col_rate']}</th>"
        "</tr></thead>"
        f"<tbody>{''.join(rows)}</tbody>"
        "</table>"
        "</div>"
        "</details>"
    )


def render_impact_comparison_cards(
    ctx: StoryReportContext,
    opt_result: OptimizationResult,
    ui: StoryI18nMap,
) -> str:
    """Render 6 transparent real-world & emissions comparison cards for Chapter 5."""
    gen_hist = ctx.generation_history
    if gen_hist.years:
        focus_yr = (
            gen_hist.reference_year
            if gen_hist.reference_year in gen_hist.by_year
            else gen_hist.years[-1]
        )
        yr_label = str(focus_yr)
        yr_series = gen_hist.by_year.get(focus_yr)
        total_kwh = (
            sum(v for v in yr_series.values if v is not None)
            if yr_series is not None
            else opt_result.total_summary.total_generation_kwh
        )
    else:
        yr_label = ctx.consumption_history.reference_period_label or "Total"
        total_kwh = opt_result.total_summary.total_generation_kwh

    if total_kwh <= 0:
        return ""

    kwh_str = format_kwh(total_kwh)
    homes_yr = total_kwh / 3300.0
    homes_val = (
        f"{homes_yr:,.1f} {ui['gen_imp_homes_unit']}"
        if homes_yr >= 0.3
        else f"{homes_yr * 12.0:,.1f} {ui['gen_imp_home_months_unit']}"
    )
    co2_kg = total_kwh * 0.20
    co2_kg_str = f"{co2_kg:,.0f}"
    co2_val = f"{co2_kg / 1000.0:,.2f} t CO₂" if co2_kg >= 1000.0 else f"{co2_kg:,.0f} kg CO₂"
    trees_val = f"{round(co2_kg / 21.0):,} {ui['imp_trees_unit']}"
    ev_km = round(total_kwh * 6.0)
    ev_trips = f"{ev_km / 620.0:,.1f}"
    ev_val = f"{ev_km:,} km"
    petrol_val = f"{round(co2_kg / 2.31):,} {ui['imp_petrol_unit']}"
    flights_val = f"{co2_kg / 115.0:,.1f} {ui['imp_flights_unit']}"

    cards_spec = [
        (
            "",
            f"🏠 {ui['imp_homes_lbl']}",
            homes_val,
            str(ui["imp_homes_desc"]),
            str(ui["imp_homes_src"]).format(kwh=kwh_str),
        ),
        (
            "",
            f"🌱 {ui['imp_co2_lbl']}",
            co2_val,
            str(ui["imp_co2_desc"]),
            str(ui["imp_co2_src"]).format(kwh=kwh_str),
        ),
        (
            "",
            f"🌳 {ui['imp_trees_lbl']}",
            trees_val,
            str(ui["imp_trees_desc"]),
            str(ui["imp_trees_src"]).format(co2=co2_kg_str),
        ),
        (
            "impact-demand",
            f"🚗 {ui['imp_ev_lbl']}",
            ev_val,
            str(ui["imp_ev_desc"]).format(trips=ev_trips),
            str(ui["imp_ev_src"]).format(kwh=kwh_str),
        ),
        (
            "impact-solar",
            f"⛽ {ui['imp_petrol_lbl']}",
            petrol_val,
            str(ui["imp_petrol_desc"]),
            str(ui["imp_petrol_src"]).format(co2=co2_kg_str),
        ),
        (
            "impact-solar",
            f"✈️ {ui['imp_flights_lbl']}",
            flights_val,
            str(ui["imp_flights_desc"]),
            str(ui["imp_flights_src"]).format(co2=co2_kg_str),
        ),
    ]

    html_cards: list[str] = []
    for variant, title_txt, val_txt, desc_txt, method_txt in cards_spec:
        cls = f"impact-card {variant}".strip()
        html_cards.append(
            f'<article class="{cls}">'
            f'<div class="impact-card-head"><span>{escape(title_txt)}</span>'
            f'<span class="impact-year-pill">{escape(yr_label)}</span></div>'
            f'<div class="impact-card-val">{escape(val_txt)}</div>'
            f'<p class="impact-card-desc">{escape(desc_txt)}</p>'
            f'<div class="impact-card-method">{escape(method_txt)}</div>'
            "</article>"
        )
    return "\n                ".join(html_cards)
