"""Top-level HTML document renderer for the bilingual community storytelling report."""

from __future__ import annotations

from collections.abc import Mapping
from html import escape
from typing import TYPE_CHECKING, Final

from src.config import get_language, get_precision
from src.presentation.console import format_kwh
from src.presentation.story.charts import (
    render_active_cups_table,
    render_impact_comparison_cards,
    render_monthly_balance_data_table,
    render_monthly_balance_svg,
    render_seasonal_spotlight,
)
from src.presentation.story.i18n import build_story_i18n
from src.presentation.story.scripts import render_story_script
from src.presentation.story.styles import STORY_CSS_STYLES, STORY_FAVICON_DATA_URI
from src.presentation.story_data import (
    StoryReportContext,
    build_story_context,
    calculate_hourly_prevision,
    story_context_to_json_payload,
)
from src.version import get_version

if TYPE_CHECKING:
    from src.ingestion.schema import AlignedDataset, IngestionSummary
    from src.optimization.models import OptimizationResult


GLOSSARY_CARD_COUNT: Final[int] = 12


def build_glossary_cards_html(ui: Mapping[str, object]) -> str:
    """Render the localized Chapter 6 glossary cards with new-tab external links."""
    cards: list[str] = []
    for idx in range(1, GLOSSARY_CARD_COUNT + 1):
        term = str(ui[f"g{idx}_term"])
        desc = str(ui[f"g{idx}_desc"])
        link_label = str(ui[f"g{idx}_link_label"])
        link_url = escape(str(ui[f"g{idx}_link_url"]))
        cards.append(
            f'<article class="glossary-card">'
            f'<h3 data-i18n="g{idx}_term">{term}</h3>'
            f'<p data-i18n="g{idx}_desc">{desc}</p>'
            f'<a class="glossary-link" href="{link_url}" '
            f'data-i18n-href="g{idx}_link_url" data-i18n="g{idx}_link_label" '
            f'target="_blank" rel="noopener noreferrer">{link_label}</a>'
            f"</article>"
        )
    return "\n                ".join(cards)


def generate_story_html_report(
    opt_result: OptimizationResult,
    ingestion_summary: IngestionSummary,
    lang: str | None = None,
    precision: int | None = None,
    story_context: StoryReportContext | None = None,
    aligned_dataset: AlignedDataset | None = None,
) -> str:
    """Generate an accessible, bilingual, self-contained HTML storytelling report for neighbours."""
    active_lang = "es" if (lang or get_language() or "en").lower().startswith("es") else "en"
    is_es = active_lang == "es"
    prec = get_precision() if precision is None else precision
    version = get_version()

    i18n_catalog = build_story_i18n(version)
    ui = i18n_catalog[active_lang]

    ctx = story_context or build_story_context(
        opt_result=opt_result,
        ingestion_summary=ingestion_summary,
        aligned_dataset=aligned_dataset,
    )
    h_prev = calculate_hourly_prevision(opt_result)

    hourly_mode_badge = ui["mode_simulated"] if h_prev["is_simulated"] else ui["mode_modeled"]

    monthly_rate = float(h_prev["monthly_sc_rate"])
    fortnight_rate = float(h_prev["fortnight_sc_rate"])
    hourly_rate = float(h_prev["hourly_sc_rate"])
    bar3_base_w = min(monthly_rate, fortnight_rate)
    bar3_fort_w = max(0.0, fortnight_rate - bar3_base_w)
    bar4_base_w = min(monthly_rate, hourly_rate)
    bar4_fort_w = max(0.0, min(fortnight_rate, hourly_rate) - bar4_base_w)
    bar4_hour_w = max(0.0, hourly_rate - bar4_base_w - bar4_fort_w)

    primary_item = next((c for c in ctx.active_cups if c.primary), None)
    primary_display_raw = (
        (primary_item.use or primary_item.cups)
        if primary_item
        else str(h_prev.get("primary_name") or "")
    )
    primary_display = escape(primary_display_raw)
    gain_total_kwh = float(h_prev["gain_total_kwh"])
    gain_total_pct = float(h_prev["gain_total_pct"])

    active_cups_table = render_active_cups_table(ctx, ui)
    seasonal_spotlight_html = render_seasonal_spotlight(ctx, ui)
    svg_monthly_chart = render_monthly_balance_svg(opt_result, is_es)
    monthly_balance_table_html = render_monthly_balance_data_table(opt_result, ui, is_es)
    impact_cards_html = render_impact_comparison_cards(ctx, opt_result, ui)

    fake_zero_step1_html = ui["fake_zero_step1_tpl"].format(primary=primary_display)
    recovered_banner = ""
    if ctx.consumption_history.recovered_kwh > 0:
        recovered_banner = (
            f"<div class='recovered-pill-banner'><span data-i18n='fake_zero_recovered'>{ui['fake_zero_recovered']}</span> "
            f"<span>{format_kwh(ctx.consumption_history.recovered_kwh)} ({ctx.consumption_history.reconciled_hours_count:,} h)</span></div>"
        )

    if gain_total_kwh > 0:
        extra_co2_kg = gain_total_kwh * 0.20
        co2_str = (
            f"{extra_co2_kg / 1000.0:.2f} t CO₂"
            if extra_co2_kg >= 1000.0
            else f"{extra_co2_kg:,.0f} kg CO₂"
        )
        home_months_str = f"{(gain_total_kwh / 3300.0) * 12.0:.1f}"
        prev_uplift_impact_html = (
            "<div class='prev-impact-note' id='prev-uplift-impact'>"
            f"{ui['prev_uplift_impact_tpl'].format(co2=co2_str, home_months=home_months_str)}"
            "</div>"
        )
    else:
        prev_uplift_impact_html = (
            "<div class='prev-impact-note' id='prev-uplift-impact' style='display:none;'></div>"
        )

    telemetry_anomaly_html = ""
    if ctx.generation_history.telemetry_anomaly_hours > 0:
        telemetry_anomaly_html = (
            "<div class='callout' id='gen-telemetry-anomaly' role='status'>"
            "<span aria-hidden='true'>⚠️</span>"
            "<div>"
            f"<h3 data-i18n='gen_telemetry_anomaly_title'>{ui['gen_telemetry_anomaly_title']}</h3>"
            f"<p id='gen-telemetry-anomaly-body'>{escape(ui['gen_telemetry_anomaly_body_tpl'].format(count=ctx.generation_history.telemetry_anomaly_hours))}</p>"
            "</div>"
            "</div>"
        )

    has_monthly_shares = any(m.has_data for m in opt_result.monthly_results)
    monthly_shares_subsection = ""
    if has_monthly_shares:
        monthly_shares_subsection = f"""
            <div class="subsection" id="monthly-shares-subsection">
                <h3 class="sub-title" data-i18n="shares_chart_title">{ui["shares_chart_title"]}</h3>
                <p class="sub-desc" data-i18n="shares_chart_sub">{ui["shares_chart_sub"]}</p>
                <div class="chart-card-box">
                    <div class="chart-container">
                        <svg id="monthly-shares-chart-svg" class="chart-svg chart-shares-svg" role="img" aria-label="{escape(str(ui["shares_chart_title"]))}" xmlns="http://www.w3.org/2000/svg"></svg>
                    </div>
                    <div id="shares-chart-legend" class="chart-legend"></div>
                    <details class="chart-data-details" id="shares-data-details">
                        <summary data-i18n="tbl_toggle_data">{ui["tbl_toggle_data"]}</summary>
                        <div id="shares-data-table-wrap" class="table-wrap"></div>
                    </details>
                </div>
            </div>"""

    story_payload = story_context_to_json_payload(ctx, opt_result, prec)
    spotlight_meta = {
        "has_both": (
            ctx.seasonal_spotlight.winter is not None and ctx.seasonal_spotlight.summer is not None
        ),
        "use": ctx.seasonal_spotlight.top_mover_use or ctx.seasonal_spotlight.top_mover_cups,
        "winter_pct": f"{ctx.seasonal_spotlight.top_mover_winter_pct:.1f}",
        "summer_pct": f"{ctx.seasonal_spotlight.top_mover_summer_pct:.1f}",
    }

    script_block = render_story_script(
        active_lang=active_lang,
        primary_display_raw=primary_display_raw,
        i18n_catalog=i18n_catalog,
        story_payload=story_payload,
        h_prev=h_prev,
        spotlight_meta=spotlight_meta,
    )

    return f"""<!DOCTYPE html>
<html lang="{active_lang}" data-theme="light" data-font-scale="md">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{escape(ui["doc_title"])}</title>
    <link rel="icon" type="image/svg+xml" href="{STORY_FAVICON_DATA_URI}">
    <style>{STORY_CSS_STYLES}</style>
</head>
<body>
    <a href="#main-content" class="skip-link" data-i18n="skip_to_content">{ui["skip_to_content"]}</a>
    <div id="reading-progress" aria-hidden="true"></div>

    <nav class="story-nav" aria-label="{escape(ui["nav_aria"])}">
        <div class="nav-inner">
            <div class="chapter-links">
                <a class="nav-pill" href="#ch-supplies" aria-current="location" data-i18n="nav_ch1">{ui["nav_ch1"]}</a>
                <a class="nav-pill" href="#ch-consumption" data-i18n="nav_ch2">{ui["nav_ch2"]}</a>
                <a class="nav-pill" href="#ch-weather" data-i18n="nav_ch3">{ui["nav_ch3"]}</a>
                <a class="nav-pill" href="#ch-generation" data-i18n="nav_ch4">{ui["nav_ch4"]}</a>
                <a class="nav-pill" href="#ch-impact" data-i18n="nav_ch_impact">{ui["nav_ch_impact"]}</a>
                <a class="nav-pill" href="#ch-sharing" data-i18n="nav_ch5">{ui["nav_ch5"]}</a>
                <a class="nav-pill" href="#ch-glossary" data-i18n="nav_ch6">{ui["nav_ch6"]}</a>
            </div>
            <div class="controls-group">
                <div class="seg-group" role="group" aria-label="Language">
                    <button type="button" class="btn-seg {"active" if is_es else ""}" id="btn-lang-es" aria-pressed="{"true" if is_es else "false"}" onclick="setLang('es')">ES</button>
                    <button type="button" class="btn-seg {"active" if not is_es else ""}" id="btn-lang-en" aria-pressed="{"true" if not is_es else "false"}" onclick="setLang('en')">EN</button>
                </div>
                <div class="seg-group" role="group" aria-label="Theme">
                    <button type="button" class="btn-seg active" id="btn-theme-light" aria-pressed="true" onclick="setTheme('light')" data-i18n-title="theme_light" data-i18n-aria="theme_light" title="{escape(ui["theme_light"])}" aria-label="{escape(ui["theme_light"])}">☀️</button>
                    <button type="button" class="btn-seg" id="btn-theme-dark" aria-pressed="false" onclick="setTheme('dark')" data-i18n-title="theme_dark" data-i18n-aria="theme_dark" title="{escape(ui["theme_dark"])}" aria-label="{escape(ui["theme_dark"])}">🌙</button>
                    <button type="button" class="btn-seg" id="btn-theme-hc" aria-pressed="false" onclick="setTheme('high-contrast')" data-i18n-title="theme_hc" data-i18n-aria="theme_hc" title="{escape(ui["theme_hc"])}" aria-label="{escape(ui["theme_hc"])}">◐</button>
                </div>
                <div class="seg-group" role="group" aria-label="Text size">
                    <button type="button" class="btn-seg" id="btn-font-dec" onclick="adjustFont(-1)" data-i18n-aria="font_dec_label" aria-label="{escape(ui["font_dec_label"])}">A-</button>
                    <button type="button" class="btn-seg" id="btn-font-reset" onclick="adjustFont('reset')" data-i18n-aria="font_reset_label" aria-label="{escape(ui["font_reset_label"])}">A</button>
                    <button type="button" class="btn-seg" id="btn-font-inc" onclick="adjustFont(1)" data-i18n-aria="font_inc_label" aria-label="{escape(ui["font_inc_label"])}">A+</button>
                </div>
                <button type="button" class="btn-tool" id="btn-print" onclick="window.print()" data-i18n="btn_print">{ui["btn_print"]}</button>
            </div>
        </div>
    </nav>

    <main id="main-content" class="container">
        <!-- Hero -->
        <header class="story-hero">
            <span class="hero-eyebrow" data-i18n="hero_eyebrow">{ui["hero_eyebrow"]}</span>
            <h1 data-i18n="title">{ui["title"]}</h1>
            <p class="hero-sub" data-i18n="subtitle">{ui["subtitle"]}</p>
        </header>

        <!-- Chapter 1: Active Supplies -->
        <section id="ch-supplies" class="story-section" aria-labelledby="ch1-heading">
            <div class="chapter-head">
                <span class="chapter-badge" data-i18n="ch1_badge">{ui["ch1_badge"]}</span>
                <h2 id="ch1-heading" class="chapter-title" data-i18n="ch1_title">{ui["ch1_title"]}</h2>
                <p class="chapter-intro" data-i18n="ch1_intro">{ui["ch1_intro"]}</p>
            </div>
            {active_cups_table}
            <div class="callout callout-sc">
                <span>🏡</span>
                <p data-i18n="ch1_note">{ui["ch1_note"]}</p>
            </div>
        </section>

        <!-- Chapter 2: Community Consumption -->
        <section id="ch-consumption" class="story-section" aria-labelledby="ch2-heading">
            <div class="chapter-head">
                <span class="chapter-badge" data-i18n="ch2_badge">{ui["ch2_badge"]}</span>
                <h2 id="ch2-heading" class="chapter-title" data-i18n="ch2_title">{ui["ch2_title"]}</h2>
                <p class="chapter-intro" data-i18n="ch2_intro">{ui["ch2_intro"]}</p>
            </div>

            <div class="callout" id="cons-dynamic-insight" aria-live="polite"></div>

            <div class="chart-card-box">
                <div class="chart-controls-row">
                    <div class="seg-group" role="tablist" aria-label="Consumption chart view">
                        <button type="button" role="tab" aria-selected="true" class="btn-seg active" id="btn-cons-community" onclick="setConsMode('community')" data-i18n="cons_mode_community">{ui["cons_mode_community"]}</button>
                        <button type="button" role="tab" aria-selected="false" class="btn-seg" id="btn-cons-single" onclick="setConsMode('single')" data-i18n="cons_mode_single">{ui["cons_mode_single"]}</button>
                        <button type="button" role="tab" aria-selected="false" class="btn-seg" id="btn-cons-compare" onclick="setConsMode('compare')" data-i18n="cons_mode_compare">{ui["cons_mode_compare"]}</button>
                    </div>
                </div>
                <div id="cons-subcontrols" class="subcontrols-bar"></div>
                <div class="chart-container">
                    <svg id="consumption-chart-svg" class="chart-svg chart-line-svg" role="img" aria-labelledby="ch2-heading" xmlns="http://www.w3.org/2000/svg"></svg>
                </div>
                <div id="cons-chart-legend" class="chart-legend"></div>
                <div id="cons-chart-stats" class="chart-stats-strip"></div>
                <details class="chart-data-details" id="cons-data-details">
                    <summary data-i18n="tbl_toggle_data">{ui["tbl_toggle_data"]}</summary>
                    <div id="cons-data-table-wrap" class="table-wrap"></div>
                </details>
            </div>

            <div class="fake-zero-box">
                <div class="fake-zero-head">
                    <h3 style="font-size:1.05rem;margin-bottom:0.4rem;" data-i18n="fake_zero_title">{ui["fake_zero_title"]}</h3>
                    <p data-i18n="fake_zero_desc">{ui["fake_zero_desc"]}</p>
                    {recovered_banner}
                </div>
                <div class="fake-zero-steps">
                    <div class="fz-step-card step-solar">
                        <h4 data-i18n="fake_zero_step1_title">{ui["fake_zero_step1_title"]}</h4>
                        <p id="fake-zero-step1-desc">{fake_zero_step1_html}</p>
                    </div>
                    <div class="fz-step-card">
                        <h4 data-i18n="fake_zero_step2_title">{ui["fake_zero_step2_title"]}</h4>
                        <p data-i18n="fake_zero_step2_desc">{ui["fake_zero_step2_desc"]}</p>
                    </div>
                    <div class="fz-step-card step-sc">
                        <h4 data-i18n="fake_zero_step3_title">{ui["fake_zero_step3_title"]}</h4>
                        <p data-i18n="fake_zero_step3_desc">{ui["fake_zero_step3_desc"]}</p>
                    </div>
                </div>
                <div class="fake-zero-diagram-wrap">
                    <svg id="fake-zero-diagram" viewBox="0 0 820 265" class="chart-svg" role="img" aria-labelledby="fake-zero-diagram-title" xmlns="http://www.w3.org/2000/svg">
                        <title id="fake-zero-diagram-title">{escape(ui["fake_zero_title"])}</title>
                        <rect x="10" y="10" width="530" height="245" rx="14" class="fz-zone fz-zone-home"/>
                        <text x="28" y="34" class="fz-zone-lbl" data-i18n="fz_zone_home">{escape(ui["fz_zone_home"])}</text>
                        <rect x="554" y="10" width="256" height="245" rx="14" class="fz-zone fz-zone-grid"/>
                        <text x="572" y="34" class="fz-zone-lbl" data-i18n="fz_zone_grid">{escape(ui["fz_zone_grid"])}</text>

                        <rect x="26" y="86" width="186" height="122" rx="12" class="fz-box-panels"/>
                        <text x="119" y="114" text-anchor="middle" font-size="22">☀️</text>
                        <text x="119" y="139" text-anchor="middle" class="fz-box-title" data-i18n="fz_svg_panels">{escape(ui["fz_svg_panels"])}</text>
                        <rect x="55" y="152" width="128" height="26" rx="13" class="fz-pill-solar-bg"/>
                        <text x="119" y="169" text-anchor="middle" class="fz-pill-solar" data-i18n="fz_svg_panels_val">{escape(ui["fz_svg_panels_val"])}</text>
                        <text x="119" y="196" text-anchor="middle" class="fz-box-sub" data-i18n="fz_svg_panels_sub">{escape(ui["fz_svg_panels_sub"])}</text>

                        <path d="M 212 147 L 248 147" stroke="#d97706" stroke-width="3" stroke-linecap="round"/>
                        <circle cx="248" cy="147" r="6" fill="#d97706"/>

                        <path d="M 248 147 C 272 147, 276 94, 312 94" fill="none" stroke="#059669" stroke-width="3" stroke-linecap="round"/>
                        <polygon points="310,88 320,94 310,100" fill="#059669"/>
                        <rect x="236" y="54" width="68" height="22" rx="11" class="fz-flow-pill-sc"/>
                        <text x="270" y="69" text-anchor="middle" class="fz-flow-txt-sc" data-i18n="fz_svg_flow_sc">{escape(ui["fz_svg_flow_sc"])}</text>

                        <rect x="322" y="48" width="204" height="96" rx="12" class="fz-box-primary"/>
                        <text x="424" y="75" text-anchor="middle" font-size="20">🏢</text>
                        <text x="424" y="99" text-anchor="middle" class="fz-box-title" data-i18n="fz_svg_primary">{escape(ui["fz_svg_primary"])}</text>
                        <text x="424" y="122" text-anchor="middle" class="fz-box-sub-sc" data-i18n="fz_svg_primary_val">{escape(ui["fz_svg_primary_val"])}</text>

                        <path d="M 248 147 C 274 147, 286 188, 336 188 L 564 188" fill="none" stroke="#0284c7" stroke-width="2.6" stroke-dasharray="6 4"/>
                        <polygon points="562,182 572,188 562,194" fill="#0284c7"/>
                        <rect x="336" y="156" width="176" height="22" rx="11" class="fz-flow-pill-exp"/>
                        <text x="424" y="171" text-anchor="middle" class="fz-flow-txt-exp" data-i18n="fz_svg_flow_exp">{escape(ui["fz_svg_flow_exp"])}</text>
                        <text x="424" y="212" text-anchor="middle" class="fz-note-dim" data-i18n="fz_svg_no_grid">{escape(ui["fz_svg_no_grid"])}</text>

                        <rect x="574" y="64" width="218" height="172" rx="12" class="fz-box-meter"/>
                        <text x="683" y="94" text-anchor="middle" font-size="22">📟</text>
                        <text x="683" y="119" text-anchor="middle" class="fz-box-title" data-i18n="fz_svg_meter">{escape(ui["fz_svg_meter"])}</text>
                        <rect x="588" y="133" width="190" height="30" rx="8" class="fz-pill-alert-bg"/>
                        <text x="683" y="152" text-anchor="middle" class="fz-pill-alert" data-i18n="fz_svg_meter_zero">{escape(ui["fz_svg_meter_zero"])}</text>
                        <text x="683" y="185" text-anchor="middle" class="fz-box-sub" data-i18n="fz_svg_meter_cap1">{escape(ui["fz_svg_meter_cap1"])}</text>
                        <text x="683" y="203" text-anchor="middle" class="fz-box-sub" data-i18n="fz_svg_meter_cap2">{escape(ui["fz_svg_meter_cap2"])}</text>
                    </svg>
                </div>
            </div>
        </section>

        <!-- Chapter 3: Local Weather -->
        <section id="ch-weather" class="story-section" aria-labelledby="ch3-weather-heading">
            <div class="chapter-head">
                <span class="chapter-badge" data-i18n="ch3_badge">{ui["ch3_badge"]}</span>
                <h2 id="ch3-weather-heading" class="chapter-title" data-i18n="ch3_title">{ui["ch3_title"]}</h2>
                <p class="chapter-intro" data-i18n="ch3_intro">{ui["ch3_intro"]}</p>
            </div>
            <div class="callout" id="weather-dynamic-insight" aria-live="polite" style="display:none;"></div>
            <div class="chart-card-box">
                <div class="chart-controls-row">
                    <div class="seg-group" role="tablist" aria-label="Weather metric">
                        <button type="button" role="tab" aria-selected="true" class="btn-seg active" id="btn-weather-temp" onclick="setWeatherMetric('temp')" data-i18n="weather_mode_temp">{ui["weather_mode_temp"]}</button>
                        <button type="button" role="tab" aria-selected="false" class="btn-seg" id="btn-weather-clear" onclick="setWeatherMetric('clear')" data-i18n="weather_mode_clear">{ui["weather_mode_clear"]}</button>
                        <button type="button" role="tab" aria-selected="false" class="btn-seg" id="btn-weather-days" onclick="setWeatherMetric('days')" data-i18n="weather_mode_days">{ui["weather_mode_days"]}</button>
                    </div>
                </div>
                <div id="weather-subcontrols" class="subcontrols-bar"></div>
                <div class="chart-container">
                    <svg id="weather-chart-svg" class="chart-svg chart-line-svg" role="img" aria-labelledby="ch3-weather-heading" xmlns="http://www.w3.org/2000/svg"></svg>
                </div>
                <div id="weather-chart-legend" class="chart-legend"></div>
                <div id="weather-sky-breakdown" class="sky-breakdown-card" style="display:none;"></div>
                <div id="weather-chart-stats" class="chart-stats-strip"></div>
                <details class="chart-data-details" id="weather-data-details">
                    <summary data-i18n="tbl_toggle_data">{ui["tbl_toggle_data"]}</summary>
                    <div id="weather-data-table-wrap" class="table-wrap"></div>
                </details>
            </div>
            <div id="weather-energy-insights" class="weather-insights-grid" style="display:none;"></div>
        </section>

        <!-- Chapter 4: Solar Generation -->
        <section id="ch-generation" class="story-section" aria-labelledby="ch4-gen-heading">
            <div class="chapter-head">
                <span class="chapter-badge" data-i18n="ch4_badge">{ui["ch4_badge"]}</span>
                <h2 id="ch4-gen-heading" class="chapter-title" data-i18n="ch4_title">{ui["ch4_title"]}</h2>
                <p class="chapter-intro" data-i18n="ch4_intro">{ui["ch4_intro"]}</p>
            </div>
            <div class="callout callout-solar" id="gen-dynamic-insight" aria-live="polite" style="display:none;"></div>
            {telemetry_anomaly_html}
            <div class="chart-card-box">
                <div id="gen-subcontrols" class="subcontrols-bar"></div>
                <div class="chart-container">
                    <svg id="generation-chart-svg" class="chart-svg chart-line-svg" role="img" aria-labelledby="ch4-gen-heading" xmlns="http://www.w3.org/2000/svg"></svg>
                </div>
                <div id="gen-chart-legend" class="chart-legend"></div>
                <div id="gen-chart-stats" class="chart-stats-strip"></div>
                <details class="chart-data-details" id="gen-data-details">
                    <summary data-i18n="tbl_toggle_data">{ui["tbl_toggle_data"]}</summary>
                    <div id="gen-data-table-wrap" class="table-wrap"></div>
                </details>
            </div>
        </section>

        <!-- Chapter 5: Real-World & Emissions Impact -->
        <section id="ch-impact" class="story-section" aria-labelledby="ch-impact-heading">
            <div class="chapter-head">
                <span class="chapter-badge" data-i18n="ch_imp_badge">{ui["ch_imp_badge"]}</span>
                <h2 id="ch-impact-heading" class="chapter-title" data-i18n="ch_imp_title">{ui["ch_imp_title"]}</h2>
                <p class="chapter-intro" data-i18n="ch_imp_intro">{ui["ch_imp_intro"]}</p>
            </div>
            <div id="impact-subcontrols" class="subcontrols-bar" style="display:none;"></div>
            <div id="impact-cards-grid" class="impact-cards-grid">
                {impact_cards_html}
            </div>
        </section>

        <!-- Chapter 6: Sharing the Sun -->
        <section id="ch-sharing" class="story-section" aria-labelledby="ch5-share-heading">
            <div class="chapter-head">
                <span class="chapter-badge" data-i18n="ch5_badge">{ui["ch5_badge"]}</span>
                <h2 id="ch5-share-heading" class="chapter-title" data-i18n="ch5_title">{ui["ch5_title"]}</h2>
            </div>

            <div class="callout callout-solar">
                <span>⚖️</span>
                <div>
                    <h3 data-i18n="why_equal_title">{ui["why_equal_title"]}</h3>
                    <p data-i18n="why_equal_desc">{ui["why_equal_desc"]}</p>
                </div>
            </div>

            {seasonal_spotlight_html}
            {monthly_shares_subsection}

            <div class="subsection">
                <h3 class="sub-title" data-i18n="chart_traj_title">{ui["chart_traj_title"]}</h3>
                <p class="sub-desc" data-i18n="chart_traj_sub">{ui["chart_traj_sub"]}</p>
                <div class="chart-legend monthly-balance-legend" aria-label="Chart legend">
                    <span class="legend-item"><span class="legend-bar-swatch" style="background:#9a3412;"></span><span data-i18n="legend_bal_gen">{ui["legend_bal_gen"]}</span></span>
                    <span class="legend-item"><span class="legend-bar-swatch" style="background:#0369a1;"></span><span data-i18n="legend_bal_dem">{ui["legend_bal_dem"]}</span></span>
                    <span class="legend-item"><span class="legend-bar-swatch" style="background:#047857;"></span><span data-i18n="legend_bal_sc">{ui["legend_bal_sc"]}</span></span>
                </div>
                <div class="chart-container">{svg_monthly_chart}</div>
                {monthly_balance_table_html}
            </div>

            <div class="section-hourly-prevision">
                <div class="title-with-pill">
                    <h3 class="sub-title" style="margin-bottom:0;" data-i18n="prev_box_title">{ui["prev_box_title"]}</h3>
                    <span class="badge badge-ted" data-i18n="hourly_badge_ted">{ui["hourly_badge_ted"]}</span>
                    <span class="badge badge-mode" id="badge-hourly-mode" data-simulated="{"true" if h_prev["is_simulated"] else "false"}">{hourly_mode_badge}</span>
                </div>
                <p style="font-size:0.88rem;color:var(--text-muted);" data-i18n="prev_box_sub">{ui["prev_box_sub"]}</p>

                <div class="hourly-kpi-grid">
                    <div class="hourly-kpi-card">
                        <span class="hourly-kpi-label" data-i18n="prev_card1_title">{ui["prev_card1_title"]}</span>
                        <div class="hourly-kpi-val">{format_kwh(float(h_prev["single_sc_kwh"]))}</div>
                        <span class="hourly-kpi-sub"><span data-i18n="prev_card1_sub">{ui["prev_card1_sub"]}</span>: <strong>{float(h_prev["single_sc_rate"]):.1f}%</strong> · <span class="pill-dim" data-i18n="prev_card1_tag">{ui["prev_card1_tag"]}</span></span>
                    </div>
                    <div class="hourly-kpi-card">
                        <span class="hourly-kpi-label" data-i18n="prev_card2_title">{ui["prev_card2_title"]}</span>
                        <div class="hourly-kpi-val text-emerald">{format_kwh(float(h_prev["monthly_sc_kwh"]))}</div>
                        <span class="hourly-kpi-sub"><strong>{float(h_prev["monthly_sc_rate"]):.1f}%</strong> · <span class="pill-uplift-green">+{float(h_prev["gain_monthly_pct"]):.1f}% <span data-i18n="prev_card2_vs">{ui["prev_card2_vs"]}</span></span></span>
                    </div>
                    <div class="hourly-kpi-card">
                        <span class="hourly-kpi-label" data-i18n="prev_card_fortnight_title">{ui["prev_card_fortnight_title"]}</span>
                        <div class="hourly-kpi-val text-cyan">{format_kwh(float(h_prev["fortnight_sc_kwh"]))}</div>
                        <span class="hourly-kpi-sub"><strong>{float(h_prev["fortnight_sc_rate"]):.1f}%</strong> · <span class="pill-fortnight">+{float(h_prev["gain_fortnight_pct"]):.1f}% <span data-i18n="prev_card_fortnight_vs">{ui["prev_card_fortnight_vs"]}</span></span></span>
                    </div>
                    <div class="hourly-kpi-card card-highlight">
                        <span class="hourly-kpi-label" data-i18n="prev_card3_title">{ui["prev_card3_title"]}</span>
                        <div class="hourly-kpi-val text-amber">{format_kwh(float(h_prev["hourly_sc_kwh"]))}</div>
                        <span class="hourly-kpi-sub"><strong>{float(h_prev["hourly_sc_rate"]):.1f}%</strong> · <span class="pill-uplift">+{float(h_prev["gain_hourly_pct"]):.1f}% <span data-i18n="prev_card3_vs">{ui["prev_card3_vs"]}</span></span> · <span class="pill-dim" data-i18n="prev_card3_horizon">{ui["prev_card3_horizon"]}</span></span>
                    </div>
                </div>

                <div class="hourly-uplift-banner">
                    <div>
                        <span class="hourly-kpi-label" data-i18n="prev_card4_title">{ui["prev_card4_title"]}</span>
                        <span class="hourly-kpi-sub" data-i18n="prev_card4_sub">{ui["prev_card4_sub"]}</span>
                    </div>
                    <div class="hourly-uplift-metrics">
                        <span class="hourly-kpi-val text-cyan">+{gain_total_kwh:,.1f} kWh</span>
                        <span class="pill-cyan">+{gain_total_pct:.1f}%</span>
                    </div>
                </div>

                <div class="comparison-bar-container">
                    <div class="comp-bar-row">
                        <div class="comp-bar-meta"><span data-i18n="prev_comp_single">{ui["prev_comp_single"]}</span><span>{format_kwh(float(h_prev["single_sc_kwh"]))} ({float(h_prev["single_sc_rate"]):.1f}%)</span></div>
                        <div class="comp-bar-track"><div class="fill-single" style="width:{float(h_prev["single_sc_rate"]):.1f}%;"></div></div>
                    </div>
                    <div class="comp-bar-row">
                        <div class="comp-bar-meta"><span data-i18n="prev_comp_monthly">{ui["prev_comp_monthly"]}</span><span>{format_kwh(float(h_prev["monthly_sc_kwh"]))} ({float(h_prev["monthly_sc_rate"]):.1f}%)</span></div>
                        <div class="comp-bar-track"><div class="fill-monthly" style="width:{float(h_prev["monthly_sc_rate"]):.1f}%;"></div></div>
                    </div>
                    <div class="comp-bar-row">
                        <div class="comp-bar-meta"><span class="text-cyan" data-i18n="prev_comp_fortnight">{ui["prev_comp_fortnight"]}</span><span class="text-cyan">{format_kwh(float(h_prev["fortnight_sc_kwh"]))} ({float(h_prev["fortnight_sc_rate"]):.1f}%)</span></div>
                        <div class="comp-bar-track"><div class="fill-monthly" style="width:{bar3_base_w:.1f}%;"></div><div class="fill-fortnight" style="width:{bar3_fort_w:.1f}%;"></div></div>
                    </div>
                    <div class="comp-bar-row">
                        <div class="comp-bar-meta"><span class="text-amber" data-i18n="prev_comp_hourly">{ui["prev_comp_hourly"]}</span><span class="text-emerald">{format_kwh(float(h_prev["hourly_sc_kwh"]))} ({float(h_prev["hourly_sc_rate"]):.1f}%)</span></div>
                        <div class="comp-bar-track"><div class="fill-monthly" style="width:{bar4_base_w:.1f}%;"></div><div class="fill-fortnight" style="width:{bar4_fort_w:.1f}%;"></div><div class="fill-uplift" style="width:{bar4_hour_w:.1f}%;"></div></div>
                    </div>
                </div>

                <div class="callout">
                    <span>💡</span>
                    <p data-i18n="prev_note">{ui["prev_note"]}</p>
                </div>
                {prev_uplift_impact_html}
            </div>
        </section>

        <!-- Chapter 7: Glossary -->
        <section id="ch-glossary" class="story-section" aria-labelledby="ch6-heading">
            <div class="chapter-head">
                <span class="chapter-badge" data-i18n="ch6_badge">{ui["ch6_badge"]}</span>
                <h2 id="ch6-heading" class="chapter-title" data-i18n="ch6_title">{ui["ch6_title"]}</h2>
                <p class="chapter-intro" data-i18n="ch6_intro">{ui["ch6_intro"]}</p>
            </div>
            <div class="glossary-grid">
                {build_glossary_cards_html(ui)}
            </div>
        </section>

        <footer>
            <span data-i18n="footer_text">{ui["footer_text"]}</span>
        </footer>
    </main>

    <div id="tooltip" role="status" aria-live="polite"></div>

    <script>{script_block}</script>
</body>
</html>
"""
