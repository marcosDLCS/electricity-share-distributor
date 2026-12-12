"""Client-side JavaScript engine and JSON payload helpers for the storytelling report."""

from __future__ import annotations

import json
from typing import Final


def safe_json_for_script(payload: object) -> str:
    """Serialize data to JSON safe for embedding directly inside HTML <script> tags."""
    return json.dumps(payload, ensure_ascii=False).replace("</", "<\\/")


STORY_SCRIPT_BODY: Final[str] = """
        let currentLang = __INIT_LANG__;
        const PRIMARY_DISPLAY = __PRIMARY_JSON__;
        const I18N = __I18N_JSON__;
        const STORY_DATA = __STORY_JSON__;
        const PREVISION_CTX = __PREV_JSON__;
        const SPOTLIGHT_META = __SPOT_JSON__;

        const FONT_SCALES = ['sm', 'md', 'lg', 'xl'];
        const THEME_BTNS = { light: 'btn-theme-light', dark: 'btn-theme-dark', 'high-contrast': 'btn-theme-hc' };
        let fontIdx = 1;
        let consMode = 'community';
        let consSelectedYears = [];
        let consSelectedCups = '';
        let consCompareYear = '';
        let consCompareCups = [];
        let genSelectedYears = [];
        let genOverlayDemand = false;
        let weatherMetric = 'temp';
        let weatherSelectedYears = [];

        function escapeHtml(val) {
            return String(val ?? '')
                .replace(/&/g, '&amp;')
                .replace(/</g, '&lt;')
                .replace(/>/g, '&gt;')
                .replace(/"/g, '&quot;')
                .replace(/'/g, '&#39;');
        }

        function fmtNum(val, dec) {
            return Number(val).toLocaleString(currentLang === 'es' ? 'es-ES' : 'en-US', {
                minimumFractionDigits: dec,
                maximumFractionDigits: dec
            });
        }

        function fmtCo2(kg) {
            if (kg >= 1000) return fmtNum(kg / 1000, 2) + ' t CO₂';
            return fmtNum(kg, 0) + ' kg CO₂';
        }

        function fmtKwh(val) {
            if (val === null || val === undefined || isNaN(val)) return '—';
            return fmtNum(val, 1) + ' kWh';
        }

        function fmtTick(val) {
            if (val >= 10000) return (val / 1000).toFixed(1) + ' MWh';
            return Math.round(val).toLocaleString(currentLang === 'es' ? 'es-ES' : 'en-US') + ' kWh';
        }

        function niceCeiling(maxVal) {
            if (!maxVal || maxVal <= 0) return 100;
            const raw = maxVal * 1.14;
            const mag = Math.pow(10, Math.floor(Math.log10(raw)));
            const norm = raw / mag;
            const step = norm <= 1.2 ? 1.2 : norm <= 2 ? 2 : norm <= 5 ? 5 : 10;
            return step * mag;
        }

        function markerPath(shape, cx, cy, r) {
            if (shape === 'square') {
                const s = r * 1.65;
                return `<rect x="${(cx - s / 2).toFixed(1)}" y="${(cy - s / 2).toFixed(1)}" width="${s.toFixed(1)}" height="${s.toFixed(1)}" rx="1.5"`;
            }
            if (shape === 'diamond') {
                const d = r * 1.35;
                return `<polygon points="${cx.toFixed(1)},${(cy - d).toFixed(1)} ${(cx + d).toFixed(1)},${cy.toFixed(1)} ${cx.toFixed(1)},${(cy + d).toFixed(1)} ${(cx - d).toFixed(1)},${cy.toFixed(1)}"`;
            }
            if (shape === 'triangle') {
                const d = r * 1.35;
                return `<polygon points="${cx.toFixed(1)},${(cy - d).toFixed(1)} ${(cx + d).toFixed(1)},${(cy + d * 0.85).toFixed(1)} ${(cx - d).toFixed(1)},${(cy + d * 0.85).toFixed(1)}"`;
            }
            return `<circle cx="${cx.toFixed(1)}" cy="${cy.toFixed(1)}" r="${r.toFixed(1)}"`;
        }

        function renderLineChartSvg(svgId, seriesList, options) {
            const svg = document.getElementById(svgId);
            if (!svg) return;
            const t = I18N[currentLang] || I18N.en;
            const width = 940;
            const height = 340;
            const padL = 74;
            const padR = 26;
            const padT = 28;
            const padB = 46;
            const chartW = width - padL - padR;
            const chartH = height - padT - padB;
            const slotW = chartW / 12;

            const allNums = [];
            seriesList.forEach(s => {
                (s.values || []).forEach(v => { if (v !== null && v !== undefined) allNums.push(Number(v)); });
            });

            if (allNums.length === 0) {
                svg.setAttribute('viewBox', `0 0 ${width} 140`);
                svg.innerHTML = `<text x="${width / 2}" y="75" text-anchor="middle" class="axis-label">${escapeHtml(t.chart_empty)}</text>`;
                return;
            }

            svg.setAttribute('viewBox', `0 0 ${width} ${height}`);
            const yMax = niceCeiling(Math.max.apply(null, allNums.concat([1])));
            const isHc = document.documentElement.getAttribute('data-theme') === 'high-contrast';
            const parts = [];

            for (let tier = 0; tier <= 4; tier++) {
                const tv = (yMax / 4) * tier;
                const yp = padT + chartH - (chartH * (tier / 4));
                parts.push(`<line x1="${padL}" y1="${yp.toFixed(1)}" x2="${width - padR}" y2="${yp.toFixed(1)}" class="grid-line"/>`);
                parts.push(`<text x="${padL - 10}" y="${(yp + 4).toFixed(1)}" text-anchor="end" class="axis-label">${escapeHtml(fmtTick(tv))}</text>`);
            }

            const xOf = mIdx => padL + mIdx * slotW + slotW / 2;
            const yOf = val => padT + chartH - (Number(val) / yMax) * chartH;

            seriesList.forEach((s, sIdx) => {
                const shape = STORY_DATA.shapes[sIdx % STORY_DATA.shapes.length];
                const baseDash = s.forceDash || STORY_DATA.dashes[sIdx % STORY_DATA.dashes.length];
                const vals = s.values || [];
                const stats = s.statuses || [];

                for (let i = 0; i < 11; i++) {
                    if (vals[i] === null || vals[i] === undefined || vals[i + 1] === null || vals[i + 1] === undefined) continue;
                    const incSeg = stats[i] === 'incomplete' || stats[i + 1] === 'incomplete';
                    const dash = incSeg ? '5 4' : baseDash;
                    const op = incSeg ? '0.78' : '0.95';
                    const dashAttr = dash ? ` stroke-dasharray="${dash}"` : '';
                    parts.push(`<line x1="${xOf(i).toFixed(1)}" y1="${yOf(vals[i]).toFixed(1)}" x2="${xOf(i + 1).toFixed(1)}" y2="${yOf(vals[i + 1]).toFixed(1)}" stroke="${s.color}" stroke-width="2.8" stroke-linecap="round" stroke-opacity="${op}"${dashAttr}/>`);
                }

                for (let i = 0; i < 12; i++) {
                    if (vals[i] === null || vals[i] === undefined) continue;
                    const cx = xOf(i);
                    const cy = yOf(vals[i]);
                    const isInc = stats[i] === 'incomplete';
                    const fill = isInc ? 'var(--bg-surface)' : s.color;
                    const strokeW = isInc ? '2.5' : '1.6';
                    const strokeCol = isInc ? s.color : 'var(--bg-surface)';
                    if (isInc) {
                        parts.push(`<circle cx="${cx.toFixed(1)}" cy="${cy.toFixed(1)}" r="7.5" fill="none" stroke="var(--accent-solar)" stroke-width="1.4" stroke-dasharray="2 2"/>`);
                    }
                    parts.push(`${markerPath(shape, cx, cy, isInc ? 4.8 : 4.6)} fill="${fill}" stroke="${strokeCol}" stroke-width="${strokeW}"/>`);
                }
            });

            for (let mIdx = 0; mIdx < 12; mIdx++) {
                const mCode = String(mIdx + 1).padStart(2, '0');
                const mShort = (t.months && t.months[mCode]) || mCode;
                const cx = xOf(mIdx);
                const tipPayload = escapeHtml(JSON.stringify({
                    chart: options.chartType,
                    mIdx: mIdx,
                    mCode: mCode
                }));
                parts.push(`<g class="chart-col" tabindex="0" data-month-idx="${mIdx}" data-line-tip="${tipPayload}" onmouseenter="showLineTooltip(event, this);syncCrosshair(${mIdx})" onfocus="showLineTooltip(event, this);syncCrosshair(${mIdx})" onmouseleave="hideTooltip();clearCrosshair()" onblur="hideTooltip();clearCrosshair()">`);
                parts.push(`<rect x="${(cx - slotW / 2).toFixed(1)}" y="${padT}" width="${slotW.toFixed(1)}" height="${chartH}" class="hover-bg"/>`);
                parts.push(`<line x1="${cx.toFixed(1)}" y1="${padT}" x2="${cx.toFixed(1)}" y2="${padT + chartH}" class="crosshair-line"/>`);
                parts.push(`<text x="${cx.toFixed(1)}" y="${height - padB + 22}" text-anchor="middle" class="x-label" data-month="${mCode}">${escapeHtml(mShort)}</text>`);
                parts.push(`</g>`);
            }
            svg.innerHTML = parts.join('');
        }

        function getActiveConsumptionSeries() {
            const cons = STORY_DATA.consumption;
            const palette = STORY_DATA.year_palette;
            if (consMode === 'compare') {
                const yr = consCompareYear || String(cons.years[cons.years.length - 1] || '');
                return consCompareCups.map(cid => {
                    const meta = (STORY_DATA.cups || []).find(c => c.cups === cid) || { use: cid, color: '#0284c7' };
                    const yrObj = (cons.by_cups[cid] && cons.by_cups[cid][yr]) || { values: [], statuses: [], days: [], annual_total_kwh: 0 };
                    return {
                        key: cid,
                        label: meta.use || cid,
                        color: meta.color,
                        values: yrObj.values,
                        statuses: yrObj.statuses,
                        days: yrObj.days,
                        annual_total_kwh: yrObj.annual_total_kwh,
                        isYearCompare: false
                    };
                });
            }
            const yrs = consSelectedYears.length ? consSelectedYears : [String(cons.years[cons.years.length - 1] || '')];
            return yrs.map((yr, idx) => {
                const yrObj = consMode === 'single'
                    ? ((cons.by_cups[consSelectedCups] && cons.by_cups[consSelectedCups][yr]) || { values: [], statuses: [], days: [], annual_total_kwh: 0 })
                    : (cons.community[yr] || { values: [], statuses: [], days: [], annual_total_kwh: 0 });
                return {
                    key: yr,
                    label: yr,
                    color: palette[idx % palette.length],
                    values: yrObj.values,
                    statuses: yrObj.statuses,
                    days: yrObj.days,
                    annual_total_kwh: yrObj.annual_total_kwh,
                    isYearCompare: true
                };
            });
        }

        function getActiveGenerationSeries() {
            const gen = STORY_DATA.generation;
            const palette = STORY_DATA.year_palette;
            const yrs = genSelectedYears.length ? genSelectedYears : [String(gen.years[gen.years.length - 1] || '')];
            const out = yrs.map((yr, idx) => {
                const yrObj = gen.by_year[yr] || { values: [], statuses: [], days: [], annual_total_kwh: 0 };
                return {
                    key: yr,
                    label: yr,
                    color: palette[idx % palette.length],
                    values: yrObj.values,
                    statuses: yrObj.statuses,
                    days: yrObj.days,
                    annual_total_kwh: yrObj.annual_total_kwh,
                    isYearCompare: true
                };
            });
            if (genOverlayDemand && Array.isArray(gen.solar_hours_demand_by_month)) {
                const t = I18N[currentLang] || I18N.en;
                out.push({
                    key: 'solar_dem',
                    label: t.gen_legend_demand,
                    color: '#0369a1',
                    forceDash: '4 4',
                    values: gen.solar_hours_demand_by_month,
                    statuses: gen.solar_hours_demand_by_month.map(v => v === null ? 'no_data' : 'complete'),
                    days: [],
                    annual_total_kwh: gen.solar_hours_demand_by_month.reduce((acc, v) => acc + (v || 0), 0),
                    isYearCompare: false,
                    isReference: true
                });
            }
            return out;
        }

        function renderSeriesStats(containerId, seriesList, isGen) {
            const box = document.getElementById(containerId);
            if (!box) return;
            const t = I18N[currentLang] || I18N.en;
            const primaryList = seriesList.filter(s => !s.isReference);
            const focus = primaryList[primaryList.length - 1];
            if (!focus) { box.innerHTML = ''; return; }

            let totalSum = 0;
            let bestIdx = -1;
            let bestVal = -Infinity;
            let lowIdx = -1;
            let lowVal = Infinity;
            (focus.values || []).forEach((v, idx) => {
                if (v === null || v === undefined) return;
                const num = Number(v);
                totalSum += num;
                if (num > bestVal) { bestVal = num; bestIdx = idx; }
                if (num < lowVal) { lowVal = num; lowIdx = idx; }
            });

            const mName = idx => idx < 0 ? '—' : ((t.months && t.months[String(idx + 1).padStart(2, '0')]) || '');
            const lblTot = isGen ? t.gen_stat_total : t.stat_selected_total;
            const lblPeak = isGen ? t.gen_stat_peak : t.stat_peak_month;
            const lblLow = isGen ? t.gen_stat_low : t.stat_low_month;
            const lblYoy = isGen ? t.gen_stat_yoy : t.stat_yoy_delta;

            let yoyVal = '—';
            if (primaryList.length >= 2 && primaryList[0].isYearCompare) {
                const s0 = primaryList[0];
                const s1 = primaryList[primaryList.length - 1];
                let sum0 = 0;
                let sum1 = 0;
                for (let i = 0; i < 12; i++) {
                    if (s0.statuses[i] === 'complete' && s1.statuses[i] === 'complete' && s0.values[i] !== null && s1.values[i] !== null) {
                        sum0 += Number(s0.values[i]);
                        sum1 += Number(s1.values[i]);
                    }
                }
                if (sum0 > 0) {
                    const diff = sum1 - sum0;
                    const pct = (diff / sum0) * 100;
                    yoyVal = `${diff >= 0 ? '+' : ''}${pct.toFixed(1)}% (${s0.key}→${s1.key})`;
                }
            }

            box.innerHTML = `
                <div class="stat-chip"><div class="stat-chip-label">${escapeHtml(lblTot)} (${escapeHtml(focus.label)})</div><div class="stat-chip-val">${escapeHtml(fmtKwh(totalSum))}</div></div>
                <div class="stat-chip"><div class="stat-chip-label">${escapeHtml(lblPeak)}</div><div class="stat-chip-val">${escapeHtml(mName(bestIdx))} · ${bestIdx >= 0 ? escapeHtml(fmtKwh(bestVal)) : '—'}</div></div>
                <div class="stat-chip"><div class="stat-chip-label">${escapeHtml(lblLow)}</div><div class="stat-chip-val">${escapeHtml(mName(lowIdx))} · ${lowIdx >= 0 ? escapeHtml(fmtKwh(lowVal)) : '—'}</div></div>
                <div class="stat-chip"><div class="stat-chip-label">${escapeHtml(lblYoy)}</div><div class="stat-chip-val">${escapeHtml(yoyVal)}</div></div>
            `;
        }

        function renderLegendSwatchSvg(series, sIdx) {
            const shape = STORY_DATA.shapes[sIdx % STORY_DATA.shapes.length];
            const dash = series.forceDash || STORY_DATA.dashes[sIdx % STORY_DATA.dashes.length];
            const dashAttr = dash ? ` stroke-dasharray="${dash}"` : '';
            const marker = markerPath(shape, 12, 6, 3.2) + ` fill="${series.color}"/>`;
            return `<svg class="legend-svg-swatch" width="24" height="12" viewBox="0 0 24 12" aria-hidden="true"><line x1="1" y1="6" x2="23" y2="6" stroke="${series.color}" stroke-width="2.6"${dashAttr}/>${marker}</svg>`;
        }

        function renderAccessibleDataTable(containerId, seriesList, valueFormatter) {
            const wrap = document.getElementById(containerId);
            if (!wrap) return;
            if (!seriesList || seriesList.length === 0) {
                wrap.innerHTML = '';
                return;
            }
            const t = I18N[currentLang] || I18N.en;
            const headCols = seriesList.map(s => `<th scope="col" class="num">${escapeHtml(s.label)}</th>`).join('');
            const rows = [];
            for (let mIdx = 0; mIdx < 12; mIdx++) {
                const mCode = String(mIdx + 1).padStart(2, '0');
                const mFull = (t.months_full && t.months_full[mCode]) || mCode;
                const cells = seriesList.map(s => {
                    const v = s.values ? s.values[mIdx] : null;
                    const st = s.statuses ? s.statuses[mIdx] : 'no_data';
                    if (v === null || v === undefined) return `<td class="num muted">—</td>`;
                    const suffix = st === 'incomplete' ? ` <span class="muted">${escapeHtml(t.tip_inc_badge || '[Inc]')}</span>` : '';
                    return `<td class="num">${escapeHtml(valueFormatter(Number(v)))}${suffix}</td>`;
                }).join('');
                rows.push(`<tr><th scope="row">${escapeHtml(mFull)}</th>${cells}</tr>`);
            }
            wrap.innerHTML = `<table><thead><tr><th scope="col">${escapeHtml(t.tbl_col_month || 'Month')}</th>${headCols}</tr></thead><tbody>${rows.join('')}</tbody></table>`;
        }

        function renderChartLegend(containerId, seriesList) {
            const box = document.getElementById(containerId);
            if (!box) return;
            const t = I18N[currentLang] || I18N.en;
            const items = seriesList.map((s, sIdx) =>
                `<span class="legend-item">${renderLegendSwatchSvg(s, sIdx)}${escapeHtml(s.label)}</span>`
            );
            items.push(`<span class="legend-item">● ${escapeHtml(t.legend_complete)}</span>`);
            items.push(`<span class="legend-item">◌ ${escapeHtml(t.legend_incomplete)}</span>`);
            box.innerHTML = items.join('');
        }

        function renderConsumptionSubcontrols() {
            const bar = document.getElementById('cons-subcontrols');
            if (!bar) return;
            const t = I18N[currentLang] || I18N.en;
            const years = (STORY_DATA.consumption.years || []).map(String);
            const cupsList = STORY_DATA.cups || [];

            if (consMode === 'community') {
                const yrBtns = years.map(y =>
                    `<button type="button" class="pill-btn ${consSelectedYears.includes(y) ? 'active' : ''}" data-yr="${escapeHtml(y)}" onclick="toggleConsYear(this.getAttribute('data-yr'))">${escapeHtml(y)}</button>`
                ).join('');
                bar.innerHTML = `<strong>${escapeHtml(t.lbl_years)}:</strong> ${yrBtns}`;
            } else if (consMode === 'single') {
                const opts = cupsList.map(c =>
                    `<option value="${escapeHtml(c.cups)}" ${c.cups === consSelectedCups ? 'selected' : ''}>${escapeHtml(c.use || c.cups)} (${escapeHtml(c.cups)})</option>`
                ).join('');
                const yrBtns = years.map(y =>
                    `<button type="button" class="pill-btn ${consSelectedYears.includes(y) ? 'active' : ''}" data-yr="${escapeHtml(y)}" onclick="toggleConsYear(this.getAttribute('data-yr'))">${escapeHtml(y)}</button>`
                ).join('');
                bar.innerHTML = `<label for="cons-cups-select"><strong>${escapeHtml(t.lbl_service)}:</strong></label><select id="cons-cups-select" class="select-input" onchange="changeConsCups(this.value)">${opts}</select><strong>${escapeHtml(t.lbl_years)}:</strong> ${yrBtns}`;
            } else {
                const yrBtns = years.map(y =>
                    `<button type="button" class="pill-btn ${consCompareYear === y ? 'active' : ''}" data-yr="${escapeHtml(y)}" onclick="setCompareYear(this.getAttribute('data-yr'))">${escapeHtml(y)}</button>`
                ).join('');
                const cBtns = cupsList.map(c =>
                    `<button type="button" class="pill-btn ${consCompareCups.includes(c.cups) ? 'active' : ''}" data-cups="${escapeHtml(c.cups)}" onclick="toggleCompareCups(this.getAttribute('data-cups'))"><span class="color-dot" style="background:${c.color};"></span>${escapeHtml(c.use || c.cups)}</button>`
                ).join('');
                const quick = `<button type="button" class="btn-tool" onclick="selectTop4Cups()">${escapeHtml(t.btn_top4)}</button><button type="button" class="btn-tool" onclick="selectAllCompareCups()">${escapeHtml(t.btn_all_cups)}</button>`;
                bar.innerHTML = `<div style="display:flex;flex-wrap:wrap;gap:0.45rem;align-items:center;width:100%;"><strong>${escapeHtml(t.lbl_year)}:</strong> ${yrBtns} ${quick}</div><div style="display:flex;flex-wrap:wrap;gap:0.4rem;align-items:center;width:100%;"><strong>${escapeHtml(t.lbl_services)}:</strong> ${cBtns}</div>`;
            }
        }

        function renderConsumptionSection() {
            renderConsumptionSubcontrols();
            const series = getActiveConsumptionSeries();
            renderLineChartSvg('consumption-chart-svg', series, { chartType: 'cons' });
            renderChartLegend('cons-chart-legend', series);
            renderSeriesStats('cons-chart-stats', series, false);
            renderAccessibleDataTable('cons-data-table-wrap', series, v => fmtKwh(v));
        }

        function renderGenerationControls() {
            const bar = document.getElementById('gen-subcontrols');
            if (!bar) return;
            const t = I18N[currentLang] || I18N.en;
            const years = (STORY_DATA.generation.years || []).map(String);
            const yrBtns = years.map(y =>
                `<button type="button" class="pill-btn ${genSelectedYears.includes(y) ? 'active' : ''}" data-yr="${escapeHtml(y)}" onclick="toggleGenYear(this.getAttribute('data-yr'))">${escapeHtml(y)}</button>`
            ).join('');
            bar.innerHTML = `<strong>${escapeHtml(t.lbl_years)}:</strong> ${yrBtns}<label class="checkbox-pill"><input type="checkbox" ${genOverlayDemand ? 'checked' : ''} onchange="toggleGenDemand(this.checked)"> ${escapeHtml(t.toggle_daylight_demand)}</label>`;
        }

        function updateGenDynamicInsight(seriesList) {
            const box = document.getElementById('gen-dynamic-insight');
            if (!box) return;
            const t = I18N[currentLang] || I18N.en;
            const primary = seriesList.filter(s => !s.isReference);
            const focus = primary[primary.length - 1];
            if (!focus) { box.style.display = 'none'; return; }

            let totalSum = 0;
            let bestIdx = -1;
            let bestVal = -1;
            let lowIdx = -1;
            let lowVal = Infinity;
            (focus.values || []).forEach((v, idx) => {
                if (v === null || v === undefined) return;
                const num = Number(v);
                totalSum += num;
                if (num > bestVal) { bestVal = num; bestIdx = idx; }
                if (num > 0 && num < lowVal) { lowVal = num; lowIdx = idx; }
            });
            if (bestIdx < 0) { box.style.display = 'none'; return; }
            box.style.display = 'flex';
            const mName = idx => (t.months_full && t.months_full[String(idx + 1).padStart(2, '0')]) || '';
            let html = '';
            if (lowIdx >= 0 && bestIdx !== lowIdx && lowVal > 0 && (bestVal / lowVal) >= 1.1) {
                html = t.gen_insight_ratio_tpl
                    .replace('{year}', escapeHtml(focus.label))
                    .replace('{total}', escapeHtml(fmtKwh(totalSum)))
                    .replace('{peak_m}', escapeHtml(mName(bestIdx)))
                    .replace('{peak_val}', escapeHtml(fmtKwh(bestVal)))
                    .replace('{ratio}', escapeHtml(fmtNum(bestVal / lowVal, 1)))
                    .replace('{low_m}', escapeHtml(mName(lowIdx)))
                    .replace('{low_val}', escapeHtml(fmtKwh(lowVal)));
            } else {
                html = t.gen_insight_single_tpl
                    .replace('{year}', escapeHtml(focus.label))
                    .replace('{total}', escapeHtml(fmtKwh(totalSum)))
                    .replace('{peak_m}', escapeHtml(mName(bestIdx)))
                    .replace('{peak_val}', escapeHtml(fmtKwh(bestVal)));
            }
            if (primary.length >= 2) {
                const s0 = primary[0];
                const s1 = primary[primary.length - 1];
                let sum0 = 0;
                let sum1 = 0;
                for (let i = 0; i < 12; i++) {
                    if (s0.statuses[i] === 'complete' && s1.statuses[i] === 'complete' && s0.values[i] !== null && s1.values[i] !== null) {
                        sum0 += Number(s0.values[i]);
                        sum1 += Number(s1.values[i]);
                    }
                }
                if (sum0 > 0) {
                    const pct = ((sum1 - sum0) / sum0) * 100;
                    const pctStr = `${pct >= 0 ? '+' : ''}${pct.toFixed(1)}%`;
                    html += t.gen_insight_yoy_tpl
                        .replace('{y0}', escapeHtml(s0.key))
                        .replace('{y1}', escapeHtml(s1.key))
                        .replace('{pct}', escapeHtml(pctStr));
                }
            }
            box.innerHTML = `<p>${html}</p>`;
        }

        function renderGenImpactStrip(seriesList) {
            const box = document.getElementById('gen-impact-strip');
            if (!box) return;
            const t = I18N[currentLang] || I18N.en;
            const primary = seriesList.filter(s => !s.isReference);
            const focus = primary[primary.length - 1];
            if (!focus) { box.innerHTML = ''; return; }
            const totalSum = (focus.values || []).reduce((acc, v) => acc + (v !== null && v !== undefined ? Number(v) : 0), 0);
            if (totalSum <= 0) { box.innerHTML = ''; return; }

            const homesYr = totalSum / 3300.0;
            const homesStr = homesYr >= 0.3
                ? `${fmtNum(homesYr, 1)} ${t.gen_imp_homes_unit}`
                : `${fmtNum(homesYr * 12.0, 1)} ${t.gen_imp_home_months_unit}`;
            const co2Str = fmtCo2(totalSum * 0.20);
            const evKmStr = `${Math.round(totalSum * 6).toLocaleString(currentLang === 'es' ? 'es-ES' : 'en-US')} km`;

            box.innerHTML = `
                <div class="impact-grid">
                    <div class="impact-chip">
                        <div class="stat-chip-label">🏠 ${escapeHtml(t.gen_imp_homes_lbl)} (${escapeHtml(focus.label)})</div>
                        <div class="impact-val">${escapeHtml(homesStr)}</div>
                    </div>
                    <div class="impact-chip">
                        <div class="stat-chip-label">🌱 ${escapeHtml(t.gen_imp_co2_lbl)} (${escapeHtml(focus.label)})</div>
                        <div class="impact-val">${escapeHtml(co2Str)}</div>
                    </div>
                    <div class="impact-chip">
                        <div class="stat-chip-label">🚗 ${escapeHtml(t.gen_imp_ev_lbl)} (${escapeHtml(focus.label)})</div>
                        <div class="impact-val">${escapeHtml(evKmStr)}</div>
                    </div>
                </div>
                <p class="impact-note">${escapeHtml(t.gen_imp_note)}</p>
            `;
        }

        function renderGenerationSection() {
            renderGenerationControls();
            const series = getActiveGenerationSeries();
            renderLineChartSvg('generation-chart-svg', series, { chartType: 'gen' });
            renderChartLegend('gen-chart-legend', series);
            renderSeriesStats('gen-chart-stats', series, true);
            updateGenDynamicInsight(series);
            renderGenImpactStrip(series);
            renderAccessibleDataTable('gen-data-table-wrap', series, v => fmtKwh(v));
        }

        function jumpToCupsConsumption(cupsId) {
            if (!cupsId) return;
            consSelectedCups = cupsId;
            setConsMode('single');
            const sec = document.getElementById('ch-consumption');
            if (sec && sec.scrollIntoView) sec.scrollIntoView({ behavior: 'smooth', block: 'start' });
            const card = document.querySelector('#ch-consumption .chart-card-box');
            if (card) {
                card.classList.remove('chart-flash');
                if (card.offsetWidth >= 0) card.classList.add('chart-flash');
            }
        }

        function setConsMode(mode) {
            consMode = mode;
            ['community', 'single', 'compare'].forEach(m => {
                const btn = document.getElementById('btn-cons-' + m);
                if (btn) {
                    btn.classList.toggle('active', m === mode);
                    btn.setAttribute('aria-selected', m === mode ? 'true' : 'false');
                }
            });
            renderConsumptionSection();
        }

        function toggleConsYear(yr) {
            if (consSelectedYears.includes(yr)) {
                if (consSelectedYears.length > 1) consSelectedYears = consSelectedYears.filter(y => y !== yr);
            } else {
                consSelectedYears = consSelectedYears.concat([yr]).sort();
            }
            renderConsumptionSection();
        }

        function changeConsCups(cid) {
            consSelectedCups = cid;
            renderConsumptionSection();
        }

        function setCompareYear(yr) {
            consCompareYear = yr;
            renderConsumptionSection();
        }

        function toggleCompareCups(cid) {
            if (consCompareCups.includes(cid)) {
                if (consCompareCups.length > 1) consCompareCups = consCompareCups.filter(c => c !== cid);
            } else {
                consCompareCups = consCompareCups.concat([cid]);
            }
            renderConsumptionSection();
        }

        function selectTop4Cups() {
            consCompareCups = (STORY_DATA.cups || []).slice(0, 4).map(c => c.cups);
            renderConsumptionSection();
        }

        function selectAllCompareCups() {
            consCompareCups = (STORY_DATA.cups || []).map(c => c.cups);
            renderConsumptionSection();
        }

        function toggleGenYear(yr) {
            if (genSelectedYears.includes(yr)) {
                if (genSelectedYears.length > 1) genSelectedYears = genSelectedYears.filter(y => y !== yr);
            } else {
                genSelectedYears = genSelectedYears.concat([yr]).sort();
            }
            renderGenerationSection();
        }

        function toggleGenDemand(checked) {
            genOverlayDemand = !!checked;
            renderGenerationSection();
        }

        function getActiveWeatherSeries() {
            const w = STORY_DATA.weather;
            if (!w || !w.has_data || !w.years || !w.years.length) return [];
            const palette = STORY_DATA.year_palette;
            const yrs = weatherSelectedYears.length ? weatherSelectedYears : [String(w.years[w.years.length - 1] || '')];
            return yrs.map((yr, idx) => {
                const wObj = w.by_year[yr] || {
                    temp_avg: [], temp_min: [], temp_max: [], clear_sky_pct: [], cloud_cover_pct: [],
                    statuses: [], days: [], annual_avg_temp: null, annual_avg_clear_pct: null,
                    sunny_days: 0, partly_cloudy_days: 0, cloudy_days: 0, rainy_days: 0,
                    observed_days: 0, abs_min_temp: null, abs_max_temp: null,
                    cold_days: 0, frost_days: 0, hot_days: 0,
                    monthly_sunny_days: [], monthly_partly_days: [], monthly_cloudy_days: [], monthly_rainy_days: [],
                    has_weather_codes: false
                };
                return {
                    key: yr,
                    label: yr,
                    color: palette[idx % palette.length],
                    values: weatherMetric === 'temp' ? (wObj.temp_avg || []) : (wObj.clear_sky_pct || []),
                    temp_min: wObj.temp_min || [],
                    temp_max: wObj.temp_max || [],
                    temp_avg: wObj.temp_avg || [],
                    clear_sky_pct: wObj.clear_sky_pct || [],
                    cloud_cover_pct: wObj.cloud_cover_pct || [],
                    monthly_sunny_days: wObj.monthly_sunny_days || [],
                    monthly_partly_days: wObj.monthly_partly_days || [],
                    monthly_cloudy_days: wObj.monthly_cloudy_days || [],
                    monthly_rainy_days: wObj.monthly_rainy_days || [],
                    statuses: wObj.statuses || [],
                    days: wObj.days || [],
                    meta: wObj
                };
            });
        }

        function renderWeatherControls() {
            const bar = document.getElementById('weather-subcontrols');
            if (!bar) return;
            const w = STORY_DATA.weather;
            const t = I18N[currentLang] || I18N.en;
            if (!w || !w.has_data || !w.years || !w.years.length) {
                bar.style.display = 'none';
                return;
            }
            bar.style.display = 'flex';
            const years = w.years.map(String);
            const yrBtns = years.map(y =>
                `<button type="button" class="pill-btn ${weatherSelectedYears.includes(y) ? 'active' : ''}" data-yr="${escapeHtml(y)}" onclick="toggleWeatherYear(this.getAttribute('data-yr'))">${escapeHtml(y)}</button>`
            ).join('');
            bar.innerHTML = `<strong>${escapeHtml(t.lbl_years)}:</strong> ${yrBtns}`;
        }

        function renderWeatherDaysSvg(seriesList) {
            const svg = document.getElementById('weather-chart-svg');
            if (!svg) return;
            const t = I18N[currentLang] || I18N.en;
            const width = 940;
            const height = 340;
            const padL = 74;
            const padR = 26;
            const padT = 28;
            const padB = 46;
            const chartW = width - padL - padR;
            const chartH = height - padT - padB;
            const slotW = chartW / 12;
            const barW = Math.min(34, slotW * 0.52);

            const focus = seriesList[seriesList.length - 1];
            const hasAny = focus && (focus.statuses || []).some(st => st !== 'no_data');
            if (!focus || !hasAny) {
                svg.setAttribute('viewBox', `0 0 ${width} 140`);
                svg.innerHTML = `<text x="${width / 2}" y="75" text-anchor="middle" class="axis-label">${escapeHtml(t.weather_no_data)}</text>`;
                return;
            }

            svg.setAttribute('viewBox', `0 0 ${width} ${height}`);
            const yMax = 32;
            const parts = [];
            [0, 8, 16, 24, 32].forEach(tv => {
                const yp = padT + chartH - (chartH * (tv / yMax));
                parts.push(`<line x1="${padL}" y1="${yp.toFixed(1)}" x2="${width - padR}" y2="${yp.toFixed(1)}" class="grid-line"/>`);
                parts.push(`<text x="${padL - 10}" y="${(yp + 4).toFixed(1)}" text-anchor="end" class="axis-label">${tv} d</text>`);
            });

            const segColors = ['#f59e0b', '#38bdf8', '#94a3b8', '#2563eb'];
            const mSun = focus.monthly_sunny_days || [];
            const mPart = focus.monthly_partly_days || [];
            const mCld = focus.monthly_cloudy_days || [];
            const mRain = focus.monthly_rainy_days || [];
            const stats = focus.statuses || [];

            for (let mIdx = 0; mIdx < 12; mIdx++) {
                const mCode = String(mIdx + 1).padStart(2, '0');
                const mShort = (t.months && t.months[mCode]) || mCode;
                const cx = padL + mIdx * slotW + slotW / 2;
                const bx = cx - barW / 2;
                const st = stats[mIdx] || 'no_data';
                const tipPayload = escapeHtml(JSON.stringify({ mIdx: mIdx, mCode: mCode }));

                parts.push(`<g class="chart-col" tabindex="0" data-month-idx="${mIdx}" data-weather-tip="${tipPayload}" onmouseenter="showWeatherTooltip(event, this);syncCrosshair(${mIdx})" onfocus="showWeatherTooltip(event, this);syncCrosshair(${mIdx})" onmouseleave="hideTooltip();clearCrosshair()" onblur="hideTooltip();clearCrosshair()">`);
                parts.push(`<rect x="${(cx - slotW / 2).toFixed(1)}" y="${padT}" width="${slotW.toFixed(1)}" height="${chartH}" class="hover-bg"/>`);
                parts.push(`<line x1="${cx.toFixed(1)}" y1="${padT}" x2="${cx.toFixed(1)}" y2="${padT + chartH}" class="crosshair-line"/>`);

                if (st !== 'no_data') {
                    const vals = [
                        Math.max(0, Number(mSun[mIdx] || 0)),
                        Math.max(0, Number(mPart[mIdx] || 0)),
                        Math.max(0, Number(mCld[mIdx] || 0)),
                        Math.max(0, Number(mRain[mIdx] || 0))
                    ];
                    let accH = 0;
                    vals.forEach((cnt, sIdx) => {
                        if (cnt <= 0) return;
                        const sh = (cnt / yMax) * chartH;
                        const sy = padT + chartH - accH - sh;
                        accH += sh;
                        parts.push(`<rect x="${bx.toFixed(1)}" y="${sy.toFixed(1)}" width="${barW.toFixed(1)}" height="${Math.max(1.5, sh).toFixed(1)}" rx="2" fill="${segColors[sIdx]}" fill-opacity="${st === 'incomplete' ? '0.68' : '0.94'}"/>`);
                    });
                    if (st === 'incomplete' && accH > 0) {
                        const ty = padT + chartH - accH;
                        parts.push(`<rect x="${bx.toFixed(1)}" y="${ty.toFixed(1)}" width="${barW.toFixed(1)}" height="${accH.toFixed(1)}" rx="2" fill="none" stroke="var(--accent-solar)" stroke-width="1.6" stroke-dasharray="3 2"/>`);
                        parts.push(`<text x="${cx.toFixed(1)}" y="${Math.max(padT + 10, ty - 5).toFixed(1)}" text-anchor="middle" style="font-size:9px;font-weight:800;fill:var(--accent-solar);">${escapeHtml(t.tip_inc_badge)}</text>`);
                    }
                }
                parts.push(`<text x="${cx.toFixed(1)}" y="${height - padB + 22}" text-anchor="middle" class="x-label" data-month="${mCode}">${escapeHtml(mShort)}</text>`);
                parts.push(`</g>`);
            }
            svg.innerHTML = parts.join('');
        }

        function renderWeatherLineSvg(seriesList) {
            if (weatherMetric === 'days') {
                renderWeatherDaysSvg(seriesList);
                return;
            }
            const svg = document.getElementById('weather-chart-svg');
            if (!svg) return;
            const t = I18N[currentLang] || I18N.en;
            const width = 940;
            const height = 340;
            const padL = 74;
            const padR = 26;
            const padT = 28;
            const padB = 46;
            const chartW = width - padL - padR;
            const chartH = height - padT - padB;
            const slotW = chartW / 12;

            const allNums = [];
            seriesList.forEach(s => {
                (s.values || []).forEach(v => { if (v !== null && v !== undefined) allNums.push(Number(v)); });
                if (weatherMetric === 'temp' && seriesList.length === 1) {
                    (s.temp_min || []).forEach(v => { if (v !== null && v !== undefined) allNums.push(Number(v)); });
                    (s.temp_max || []).forEach(v => { if (v !== null && v !== undefined) allNums.push(Number(v)); });
                }
            });

            if (seriesList.length === 0 || allNums.length === 0) {
                svg.setAttribute('viewBox', `0 0 ${width} 140`);
                svg.innerHTML = `<text x="${width / 2}" y="75" text-anchor="middle" class="axis-label">${escapeHtml(t.weather_no_data)}</text>`;
                return;
            }

            svg.setAttribute('viewBox', `0 0 ${width} ${height}`);
            let yMin = 0;
            let yMax = 100;
            if (weatherMetric === 'temp') {
                const rawMin = Math.min.apply(null, allNums);
                const rawMax = Math.max.apply(null, allNums);
                yMin = Math.floor((rawMin - 2) / 5) * 5;
                yMax = Math.ceil((rawMax + 2) / 5) * 5;
                if (yMax <= yMin) yMax = yMin + 10;
            }

            const isHc = document.documentElement.getAttribute('data-theme') === 'high-contrast';
            const parts = [];
            for (let tier = 0; tier <= 4; tier++) {
                const tv = yMin + ((yMax - yMin) / 4) * tier;
                const yp = padT + chartH - (chartH * (tier / 4));
                const lbl = weatherMetric === 'temp' ? `${tv.toFixed(0)} °C` : `${tv.toFixed(0)}%`;
                parts.push(`<line x1="${padL}" y1="${yp.toFixed(1)}" x2="${width - padR}" y2="${yp.toFixed(1)}" class="grid-line"/>`);
                parts.push(`<text x="${padL - 10}" y="${(yp + 4).toFixed(1)}" text-anchor="end" class="axis-label">${escapeHtml(lbl)}</text>`);
            }

            const xOf = mIdx => padL + mIdx * slotW + slotW / 2;
            const yOf = val => padT + chartH - ((Number(val) - yMin) / (yMax - yMin)) * chartH;

            if (weatherMetric === 'temp' && yMin < 10 && 10 < yMax) {
                const y10 = yOf(10);
                parts.push(`<line x1="${padL}" y1="${y10.toFixed(1)}" x2="${width - padR}" y2="${y10.toFixed(1)}" stroke="#0284c7" stroke-width="1.2" stroke-dasharray="4 4" stroke-opacity="0.55"/>`);
                parts.push(`<text x="${width - padR - 4}" y="${(y10 - 5).toFixed(1)}" text-anchor="end" class="axis-label" style="fill:var(--accent-demand);font-size:10px;">${escapeHtml(t.weather_cold_ref)}</text>`);
            }

            if (weatherMetric === 'temp' && seriesList.length === 1) {
                const s0 = seriesList[0];
                const tMin = s0.temp_min || [];
                const tMax = s0.temp_max || [];
                for (let i = 0; i < 11; i++) {
                    if (tMin[i] === null || tMin[i] === undefined || tMax[i] === null || tMax[i] === undefined) continue;
                    if (tMin[i + 1] === null || tMin[i + 1] === undefined || tMax[i + 1] === null || tMax[i + 1] === undefined) continue;
                    const pts = `${xOf(i).toFixed(1)},${yOf(tMax[i]).toFixed(1)} ${xOf(i + 1).toFixed(1)},${yOf(tMax[i + 1]).toFixed(1)} ${xOf(i + 1).toFixed(1)},${yOf(tMin[i + 1]).toFixed(1)} ${xOf(i).toFixed(1)},${yOf(tMin[i]).toFixed(1)}`;
                    parts.push(`<polygon points="${pts}" fill="${s0.color}" fill-opacity="0.14"/>`);
                }
            }

            seriesList.forEach((s, sIdx) => {
                const shape = STORY_DATA.shapes[sIdx % STORY_DATA.shapes.length];
                const baseDash = STORY_DATA.dashes[sIdx % STORY_DATA.dashes.length];
                const vals = s.values || [];
                const stats = s.statuses || [];

                for (let i = 0; i < 11; i++) {
                    if (vals[i] === null || vals[i] === undefined || vals[i + 1] === null || vals[i + 1] === undefined) continue;
                    const incSeg = stats[i] === 'incomplete' || stats[i + 1] === 'incomplete';
                    const dash = incSeg ? '5 4' : baseDash;
                    const op = incSeg ? '0.78' : '0.95';
                    const dashAttr = dash ? ` stroke-dasharray="${dash}"` : '';
                    parts.push(`<line x1="${xOf(i).toFixed(1)}" y1="${yOf(vals[i]).toFixed(1)}" x2="${xOf(i + 1).toFixed(1)}" y2="${yOf(vals[i + 1]).toFixed(1)}" stroke="${s.color}" stroke-width="2.8" stroke-linecap="round" stroke-opacity="${op}"${dashAttr}/>`);
                }

                for (let i = 0; i < 12; i++) {
                    if (vals[i] === null || vals[i] === undefined) continue;
                    const cx = xOf(i);
                    const cy = yOf(vals[i]);
                    const isInc = stats[i] === 'incomplete';
                    const fill = isInc ? 'var(--bg-surface)' : s.color;
                    const strokeW = isInc ? '2.5' : '1.6';
                    const strokeCol = isInc ? s.color : 'var(--bg-surface)';
                    if (isInc) {
                        parts.push(`<circle cx="${cx.toFixed(1)}" cy="${cy.toFixed(1)}" r="7.5" fill="none" stroke="var(--accent-solar)" stroke-width="1.4" stroke-dasharray="2 2"/>`);
                    }
                    parts.push(`${markerPath(shape, cx, cy, isInc ? 4.8 : 4.6)} fill="${fill}" stroke="${strokeCol}" stroke-width="${strokeW}"/>`);
                }
            });

            for (let mIdx = 0; mIdx < 12; mIdx++) {
                const mCode = String(mIdx + 1).padStart(2, '0');
                const mShort = (t.months && t.months[mCode]) || mCode;
                const cx = xOf(mIdx);
                const tipPayload = escapeHtml(JSON.stringify({ mIdx: mIdx, mCode: mCode }));
                parts.push(`<g class="chart-col" tabindex="0" data-month-idx="${mIdx}" data-weather-tip="${tipPayload}" onmouseenter="showWeatherTooltip(event, this);syncCrosshair(${mIdx})" onfocus="showWeatherTooltip(event, this);syncCrosshair(${mIdx})" onmouseleave="hideTooltip();clearCrosshair()" onblur="hideTooltip();clearCrosshair()">`);
                parts.push(`<rect x="${(cx - slotW / 2).toFixed(1)}" y="${padT}" width="${slotW.toFixed(1)}" height="${chartH}" class="hover-bg"/>`);
                parts.push(`<line x1="${cx.toFixed(1)}" y1="${padT}" x2="${cx.toFixed(1)}" y2="${padT + chartH}" class="crosshair-line"/>`);
                parts.push(`<text x="${cx.toFixed(1)}" y="${height - padB + 22}" text-anchor="middle" class="x-label" data-month="${mCode}">${escapeHtml(mShort)}</text>`);
                parts.push(`</g>`);
            }
            svg.innerHTML = parts.join('');
        }

        function renderWeatherLegend(seriesList) {
            const box = document.getElementById('weather-chart-legend');
            if (!box) return;
            if (seriesList.length === 0) { box.innerHTML = ''; return; }
            const t = I18N[currentLang] || I18N.en;
            if (weatherMetric === 'days') {
                const focus = seriesList[seriesList.length - 1];
                box.innerHTML = [
                    `<span class="legend-item"><strong>${escapeHtml(focus.label)}</strong></span>`,
                    `<span class="legend-item"><span class="legend-bar-swatch" style="background:#f59e0b;"></span>${escapeHtml(t.weather_sunny_days)}</span>`,
                    `<span class="legend-item"><span class="legend-bar-swatch" style="background:#38bdf8;"></span>${escapeHtml(t.weather_partly_days)}</span>`,
                    `<span class="legend-item"><span class="legend-bar-swatch" style="background:#94a3b8;"></span>${escapeHtml(t.weather_cloudy_days)}</span>`,
                    `<span class="legend-item"><span class="legend-bar-swatch" style="background:#2563eb;"></span>${escapeHtml(t.weather_rainy_days)}</span>`,
                    `<span class="legend-item">◌ ${escapeHtml(t.legend_incomplete)}</span>`
                ].join('');
                return;
            }
            const items = seriesList.map((s, sIdx) =>
                `<span class="legend-item">${renderLegendSwatchSvg(s, sIdx)}${escapeHtml(s.label)}</span>`
            );
            if (weatherMetric === 'temp' && seriesList.length === 1) {
                items.push(`<span class="legend-item"><span class="legend-bar-swatch" style="background:${seriesList[0].color};opacity:0.25;"></span>${escapeHtml(t.weather_band_note)}</span>`);
            }
            items.push(`<span class="legend-item">● ${escapeHtml(t.legend_complete)}</span>`);
            items.push(`<span class="legend-item">◌ ${escapeHtml(t.legend_incomplete)}</span>`);
            box.innerHTML = items.join('');
        }

        function renderWeatherSkyBreakdown(seriesList) {
            const box = document.getElementById('weather-sky-breakdown');
            if (!box) return;
            const focus = seriesList[seriesList.length - 1];
            const meta = focus && focus.meta;
            if (!focus || !meta || !meta.observed_days) {
                box.style.display = 'none';
                box.innerHTML = '';
                return;
            }
            const t = I18N[currentLang] || I18N.en;
            const totDays = Number(meta.observed_days) || 0;
            if (totDays <= 0) {
                box.style.display = 'none';
                box.innerHTML = '';
                return;
            }
            box.style.display = 'block';
            const segments = [
                { label: t.weather_sunny_days, cnt: Number(meta.sunny_days || 0), color: '#f59e0b' },
                { label: t.weather_partly_days, cnt: Number(meta.partly_cloudy_days || 0), color: '#38bdf8' },
                { label: t.weather_cloudy_days, cnt: Number(meta.cloudy_days || 0), color: '#94a3b8' },
                { label: t.weather_rainy_days, cnt: Number(meta.rainy_days || 0), color: '#2563eb' }
            ];
            const barHtml = segments.map(seg => {
                const wPct = (seg.cnt / totDays) * 100;
                return seg.cnt > 0
                    ? `<div class="sky-bar-seg" style="width:${wPct.toFixed(1)}%;background:${seg.color};" title="${escapeHtml(seg.label)}: ${seg.cnt} (${wPct.toFixed(0)}%)"></div>`
                    : '';
            }).join('');
            const countsHtml = segments.map(seg => {
                const wPct = ((seg.cnt / totDays) * 100).toFixed(0);
                return `<span><span class="color-dot" style="background:${seg.color};"></span>${escapeHtml(seg.label)}: <strong>${seg.cnt}</strong> (${wPct}%)</span>`;
            }).join('');

            box.innerHTML = `
                <div class="sky-breakdown-head">
                    <span>☀️ ${escapeHtml(t.weather_sky_title)} ${escapeHtml(focus.label)}</span>
                    <span class="muted">${totDays} ${escapeHtml(t.weather_days_unit)}</span>
                </div>
                <div class="sky-stacked-bar">${barHtml}</div>
                <div class="sky-counts-row">${countsHtml}</div>
            `;
        }

        function renderWeatherStats(seriesList) {
            const box = document.getElementById('weather-chart-stats');
            if (!box) return;
            const focus = seriesList[seriesList.length - 1];
            if (!focus) { box.innerHTML = ''; return; }
            const t = I18N[currentLang] || I18N.en;
            const meta = focus.meta || {};
            const mName = idx => idx < 0 ? '—' : ((t.months && t.months[String(idx + 1).padStart(2, '0')]) || '');

            let coldIdx = -1;
            let coldVal = Infinity;
            let warmIdx = -1;
            let warmVal = -Infinity;
            (meta.temp_avg || []).forEach((v, idx) => {
                if (v === null || v === undefined) return;
                const num = Number(v);
                if (num < coldVal) { coldVal = num; coldIdx = idx; }
                if (num > warmVal) { warmVal = num; warmIdx = idx; }
            });

            const avgTempStr = meta.annual_avg_temp !== null && meta.annual_avg_temp !== undefined
                ? `${Number(meta.annual_avg_temp).toFixed(1)} °C` : '—';
            let tempSub = '';
            if (seriesList.length >= 2) {
                const t0 = seriesList[0].meta && seriesList[0].meta.annual_avg_temp;
                const t1 = meta.annual_avg_temp;
                if (t0 !== null && t0 !== undefined && t1 !== null && t1 !== undefined) {
                    const dt = Number(t1) - Number(t0);
                    tempSub = `${dt >= 0 ? '+' : ''}${dt.toFixed(1)} °C (${seriesList[0].label}→${focus.label})`;
                }
            }

            const rangeStr = (coldIdx >= 0 && warmIdx >= 0)
                ? `${mName(coldIdx)} ${coldVal.toFixed(1)}°C / ${mName(warmIdx)} ${warmVal.toFixed(1)}°C`
                : '—';
            const extSub = (meta.abs_min_temp !== null && meta.abs_min_temp !== undefined && meta.abs_max_temp !== null && meta.abs_max_temp !== undefined)
                ? `${t.weather_min_ext} ${Number(meta.abs_min_temp).toFixed(1)}°C · ${t.weather_max_ext} ${Number(meta.abs_max_temp).toFixed(1)}°C`
                : '';

            const clearStr = meta.annual_avg_clear_pct !== null && meta.annual_avg_clear_pct !== undefined
                ? `${Number(meta.annual_avg_clear_pct).toFixed(1)}%` : '—';
            let clearSub = '';
            if (seriesList.length >= 2) {
                const c0 = seriesList[0].meta && seriesList[0].meta.annual_avg_clear_pct;
                const c1 = meta.annual_avg_clear_pct;
                if (c0 !== null && c0 !== undefined && c1 !== null && c1 !== undefined) {
                    const dc = Number(c1) - Number(c0);
                    clearSub = `${dc >= 0 ? '+' : ''}${dc.toFixed(1)} pp (${seriesList[0].label}→${focus.label})`;
                }
            }

            const cDays = Number(meta.cold_days || 0);
            const hDays = Number(meta.hot_days || 0);
            const fDays = Number(meta.frost_days || 0);
            const extDaysVal = `${cDays} ${t.weather_cold_days_lbl} · ${hDays} ${t.weather_hot_days_lbl}`;
            const frostSub = fDays > 0 ? `${fDays} ${t.weather_frost_days_lbl}` : t.weather_no_extremes;

            box.innerHTML = `
                <div class="stat-chip"><div class="stat-chip-label">${escapeHtml(t.weather_stat_temp)} (${escapeHtml(focus.label)})</div><div class="stat-chip-val">${escapeHtml(avgTempStr)}</div>${tempSub ? `<div class="stat-chip-sub">${escapeHtml(tempSub)}</div>` : ''}</div>
                <div class="stat-chip"><div class="stat-chip-label">${escapeHtml(t.weather_stat_range)}</div><div class="stat-chip-val">${escapeHtml(rangeStr)}</div>${extSub ? `<div class="stat-chip-sub">${escapeHtml(extSub)}</div>` : ''}</div>
                <div class="stat-chip"><div class="stat-chip-label">${escapeHtml(t.weather_stat_clear)} (${escapeHtml(focus.label)})</div><div class="stat-chip-val">${escapeHtml(clearStr)}</div>${clearSub ? `<div class="stat-chip-sub">${escapeHtml(clearSub)}</div>` : ''}</div>
                <div class="stat-chip"><div class="stat-chip-label">${escapeHtml(t.weather_stat_extremes)} (${escapeHtml(focus.label)})</div><div class="stat-chip-val">${escapeHtml(extDaysVal)}</div><div class="stat-chip-sub">${escapeHtml(frostSub)}</div></div>
            `;
        }

        function updateWeatherDynamicInsight(seriesList) {
            const box = document.getElementById('weather-dynamic-insight');
            if (!box) return;
            const w = STORY_DATA.weather;
            const focus = seriesList[seriesList.length - 1];
            if (!w || !w.has_data || !focus) {
                box.style.display = 'none';
                box.innerHTML = '';
                return;
            }
            box.style.display = 'flex';
            const t = I18N[currentLang] || I18N.en;
            const meta = focus.meta || {};
            const tempStr = meta.annual_avg_temp !== null && meta.annual_avg_temp !== undefined
                ? `${Number(meta.annual_avg_temp).toFixed(1)} °C` : '—';
            const clearStr = meta.annual_avg_clear_pct !== null && meta.annual_avg_clear_pct !== undefined
                ? `${Number(meta.annual_avg_clear_pct).toFixed(1)}%` : '—';

            if (seriesList.length >= 2) {
                const m0 = seriesList[0].meta || {};
                const t0 = m0.annual_avg_temp;
                const t1 = meta.annual_avg_temp;
                const c0 = m0.annual_avg_clear_pct;
                const c1 = meta.annual_avg_clear_pct;
                if (t0 !== null && t0 !== undefined && t1 !== null && t1 !== undefined && c0 !== null && c0 !== undefined && c1 !== null && c1 !== undefined) {
                    const dt = Number(t1) - Number(t0);
                    const dc = Number(c1) - Number(c0);
                    const html = t.weather_insight_yoy_tpl
                        .replace('{y0}', escapeHtml(seriesList[0].label))
                        .replace('{y1}', escapeHtml(focus.label))
                        .replace('{y1}', escapeHtml(focus.label))
                        .replace('{dt}', `${dt >= 0 ? '+' : ''}${dt.toFixed(1)}`)
                        .replace('{dc}', `${dc >= 0 ? '+' : ''}${dc.toFixed(1)}`)
                        .replace('{temp}', escapeHtml(tempStr))
                        .replace('{clear}', escapeHtml(clearStr));
                    box.innerHTML = `<p>${html}</p>`;
                    return;
                }
            }
            const html = t.weather_insight_single_tpl
                .replace('{year}', escapeHtml(focus.label))
                .replace('{temp}', escapeHtml(tempStr))
                .replace('{clear}', escapeHtml(clearStr))
                .replace('{sunny}', String(meta.sunny_days || 0))
                .replace('{rainy}', String(meta.rainy_days || 0));
            box.innerHTML = `<p>${html}</p>`;
        }

        function renderWeatherInsights(seriesList) {
            const box = document.getElementById('weather-energy-insights');
            if (!box) return;
            const w = STORY_DATA.weather;
            const focus = seriesList[seriesList.length - 1];
            if (!w || !w.has_data || !focus) {
                box.style.display = 'none';
                box.innerHTML = '';
                return;
            }
            box.style.display = 'grid';
            const t = I18N[currentLang] || I18N.en;
            const meta = focus.meta || {};
            const ins = w.insights || {};
            const mFull = code => (code && t.months_full && t.months_full[code]) || code || '—';

            let card1Body = '';
            const frostPart = (meta.frost_days || 0) > 0 ? ` (${meta.frost_days} ${t.weather_frost_days_lbl})` : '';
            if (ins.cold_vs_mild_ratio !== null && ins.cold_vs_mild_ratio !== undefined && ins.cold_month_avg_kwh !== null && ins.mild_month_avg_kwh !== null) {
                card1Body = t.weather_card1_ratio_tpl
                    .replace('{cold_kwh}', escapeHtml(fmtKwh(ins.cold_month_avg_kwh)))
                    .replace('{mild_kwh}', escapeHtml(fmtKwh(ins.mild_month_avg_kwh)))
                    .replace('{ratio}', escapeHtml(fmtNum(ins.cold_vs_mild_ratio, 1)))
                    .replace('{year}', escapeHtml(focus.label))
                    .replace('{cold_days}', String(meta.cold_days || 0))
                    .replace('{frost_part}', escapeHtml(frostPart));
            } else {
                const minT = meta.abs_min_temp !== null && meta.abs_min_temp !== undefined ? `${Number(meta.abs_min_temp).toFixed(1)} °C` : '—';
                const maxT = meta.abs_max_temp !== null && meta.abs_max_temp !== undefined ? `${Number(meta.abs_max_temp).toFixed(1)} °C` : '—';
                card1Body = t.weather_card1_fallback_tpl
                    .replace('{year}', escapeHtml(focus.label))
                    .replace('{cold_days}', String(meta.cold_days || 0))
                    .replace('{hot_days}', String(meta.hot_days || 0))
                    .replace('{min_t}', escapeHtml(minT))
                    .replace('{max_t}', escapeHtml(maxT));
            }

            const card2Parts = [];
            if (ins.sunniest_month_code && ins.cloudiest_month_code && ins.sunniest_month_clear_pct !== null && ins.cloudiest_month_clear_pct !== null) {
                card2Parts.push(
                    `<p>${t.weather_card2_body_tpl
                        .replace('{sun_m}', escapeHtml(mFull(ins.sunniest_month_code)))
                        .replace('{sun_c}', `${Number(ins.sunniest_month_clear_pct).toFixed(0)}%`)
                        .replace('{cld_m}', escapeHtml(mFull(ins.cloudiest_month_code)))
                        .replace('{cld_c}', `${Number(ins.cloudiest_month_clear_pct).toFixed(0)}%`)}</p>`
                );
            }
            if (ins.peak_solar_month_code && ins.peak_solar_month_clear_pct !== null && ins.peak_solar_month_temp !== null) {
                card2Parts.push(
                    `<p>${t.weather_card2_peak_tpl
                        .replace('{peak_m}', escapeHtml(mFull(ins.peak_solar_month_code)))
                        .replace('{peak_c}', `${Number(ins.peak_solar_month_clear_pct).toFixed(0)}%`)
                        .replace('{peak_t}', `${Number(ins.peak_solar_month_temp).toFixed(1)} °C`)}</p>`
                );
            }
            card2Parts.push(`<p>${escapeHtml(t.weather_card2_heat_note)}</p>`);

            box.innerHTML = `
                <article class="insight-card">
                    <h3>${escapeHtml(t.weather_card1_title)}</h3>
                    <p>${card1Body}</p>
                </article>
                <article class="insight-card insight-solar">
                    <h3>${escapeHtml(t.weather_card2_title)}</h3>
                    ${card2Parts.join('')}
                </article>
            `;
        }

        function renderWeatherSection() {
            renderWeatherControls();
            const series = getActiveWeatherSeries();
            renderWeatherLineSvg(series);
            renderWeatherLegend(series);
            renderWeatherSkyBreakdown(series);
            renderWeatherStats(series);
            updateWeatherDynamicInsight(series);
            renderWeatherInsights(series);
            const weatherFmt = weatherMetric === 'temp'
                ? v => `${v.toFixed(1)} °C`
                : v => `${v.toFixed(0)}%`;
            renderAccessibleDataTable('weather-data-table-wrap', series, weatherFmt);
        }

        function setWeatherMetric(metric) {
            weatherMetric = (metric === 'clear' || metric === 'days') ? metric : 'temp';
            ['temp', 'clear', 'days'].forEach(m => {
                const btn = document.getElementById('btn-weather-' + m);
                if (btn) {
                    btn.classList.toggle('active', m === weatherMetric);
                    btn.setAttribute('aria-selected', m === weatherMetric ? 'true' : 'false');
                }
            });
            renderWeatherSection();
        }

        function toggleWeatherYear(yr) {
            if (weatherSelectedYears.includes(yr)) {
                if (weatherSelectedYears.length > 1) weatherSelectedYears = weatherSelectedYears.filter(y => y !== yr);
            } else {
                weatherSelectedYears = weatherSelectedYears.concat([yr]).sort();
            }
            renderWeatherSection();
        }

        function showWeatherTooltip(evt, el) {
            const raw = el.getAttribute('data-weather-tip');
            if (!raw) return;
            const info = JSON.parse(raw);
            const t = I18N[currentLang] || I18N.en;
            const mIdx = info.mIdx;
            const mFull = (t.months_full && t.months_full[info.mCode]) || info.mCode;
            const seriesList = getActiveWeatherSeries();

            if (weatherMetric === 'days') {
                const focus = seriesList[seriesList.length - 1];
                const tip = document.getElementById('tooltip');
                if (!focus) return;
                const st = focus.statuses ? focus.statuses[mIdx] : 'no_data';
                if (st === 'no_data') {
                    tip.innerHTML = `<div style="font-weight:700;">🌤️ ${escapeHtml(mFull)} (${escapeHtml(focus.label)})</div><div class="muted">${escapeHtml(t.tip_no_data)}</div>`;
                    placeTooltip(evt, tip);
                    return;
                }
                const sCnt = Number((focus.monthly_sunny_days && focus.monthly_sunny_days[mIdx]) || 0);
                const pCnt = Number((focus.monthly_partly_days && focus.monthly_partly_days[mIdx]) || 0);
                const cCnt = Number((focus.monthly_cloudy_days && focus.monthly_cloudy_days[mIdx]) || 0);
                const rCnt = Number((focus.monthly_rainy_days && focus.monthly_rainy_days[mIdx]) || 0);
                const dPair = focus.days && focus.days[mIdx] ? focus.days[mIdx] : null;
                const incTag = st === 'incomplete'
                    ? ` <span style="color:#fbbf24;font-weight:700;">${escapeHtml(t.tip_inc_badge)}${dPair ? ` (${dPair[0]}/${dPair[1]} ${escapeHtml(t.tip_days)})` : ''}</span>`
                    : '';
                tip.innerHTML = `
                    <div style="font-weight:700;border-bottom:1px solid rgba(255,255,255,0.16);padding-bottom:4px;margin-bottom:5px;">📅 ${escapeHtml(mFull)} · ${escapeHtml(focus.label)}${incTag}</div>
                    <div>☀️ ${escapeHtml(t.weather_sunny_days)}: <strong>${sCnt}</strong></div>
                    <div>⛅ ${escapeHtml(t.weather_partly_days)}: <strong>${pCnt}</strong></div>
                    <div>☁️ ${escapeHtml(t.weather_cloudy_days)}: <strong>${cCnt}</strong></div>
                    <div>🌧️ ${escapeHtml(t.weather_rainy_days)}: <strong>${rCnt}</strong></div>
                `;
                placeTooltip(evt, tip);
                return;
            }

            const rowsHtml = seriesList.map(s => {
                const val = s.values ? s.values[mIdx] : null;
                const st = s.statuses ? s.statuses[mIdx] : 'no_data';
                const dPair = s.days && s.days[mIdx] ? s.days[mIdx] : null;
                const tMin = s.temp_min ? s.temp_min[mIdx] : null;
                const tMax = s.temp_max ? s.temp_max[mIdx] : null;
                const tAvg = s.temp_avg ? s.temp_avg[mIdx] : null;
                const clr = s.clear_sky_pct ? s.clear_sky_pct[mIdx] : null;
                const cld = s.cloud_cover_pct ? s.cloud_cover_pct[mIdx] : null;
                let rightStr = `<span class="muted">${escapeHtml(t.tip_no_data)}</span>`;
                if (val !== null && val !== undefined) {
                    const incTag = st === 'incomplete'
                        ? ` <span style="color:#fbbf24;font-weight:700;">${escapeHtml(t.tip_inc_badge)}${dPair ? ` (${dPair[0]}/${dPair[1]} ${escapeHtml(t.tip_days)})` : ''}</span>`
                        : '';
                    if (weatherMetric === 'temp') {
                        const rangeSub = (tMin !== null && tMax !== null) ? ` <span style="font-size:0.74rem;color:#cbd5e1;">(${tMin.toFixed(1)}–${tMax.toFixed(1)}°C)</span>` : '';
                        const skySub = clr !== null ? ` · ☀️ ${clr.toFixed(0)}%` : '';
                        rightStr = `<strong>${Number(val).toFixed(1)} °C</strong>${rangeSub}${skySub}${incTag}`;
                    } else {
                        const cldSub = cld !== null ? ` <span style="font-size:0.74rem;color:#cbd5e1;">(☁️ ${cld.toFixed(0)}%)</span>` : '';
                        const tempSub = tAvg !== null ? ` · 🌡️ ${tAvg.toFixed(1)}°C` : '';
                        rightStr = `<strong>${Number(val).toFixed(1)}%</strong>${cldSub}${tempSub}${incTag}`;
                    }
                }
                return `<div style="display:flex;justify-content:space-between;gap:10px;margin-top:3px;"><span><span class="color-dot" style="background:${s.color};"></span>${escapeHtml(s.label)}</span><span>${rightStr}</span></div>`;
            }).join('');

            let yoyHtml = '';
            if (seriesList.length >= 2) {
                const v0 = seriesList[0].values[mIdx];
                const v1 = seriesList[seriesList.length - 1].values[mIdx];
                if (v0 !== null && v0 !== undefined && v1 !== null && v1 !== undefined) {
                    const diff = Number(v1) - Number(v0);
                    const sign = diff >= 0 ? '+' : '';
                    const unit = weatherMetric === 'temp' ? ' °C' : ' pp';
                    yoyHtml = `<div style="margin-top:6px;padding-top:5px;border-top:1px solid rgba(255,255,255,0.16);font-size:0.78rem;">${escapeHtml(t.tip_yoy)} (${escapeHtml(seriesList[0].label)}→${escapeHtml(seriesList[seriesList.length - 1].label)}): <strong>${sign}${diff.toFixed(1)}${unit}</strong></div>`;
                }
            }

            const tip = document.getElementById('tooltip');
            tip.innerHTML = `<div style="font-weight:700;border-bottom:1px solid rgba(255,255,255,0.16);padding-bottom:4px;margin-bottom:5px;">🌤️ ${escapeHtml(mFull)}</div>${rowsHtml}${yoyHtml}`;
            placeTooltip(evt, tip);
        }

        function placeTooltip(evt, tip) {
            const rect = evt.target && evt.target.getBoundingClientRect ? evt.target.getBoundingClientRect() : null;
            const baseX = evt.clientX || (rect ? rect.left + rect.width / 2 : 120);
            const baseY = evt.clientY || (rect ? rect.top + 20 : 120);
            tip.style.display = 'block';
            const tw = tip.offsetWidth || 220;
            const th = tip.offsetHeight || 140;
            const left = Math.min(window.innerWidth - tw - 12, Math.max(8, baseX + 14));
            const top = Math.min(window.innerHeight - th - 12, Math.max(8, baseY + 14));
            tip.style.left = left + 'px';
            tip.style.top = top + 'px';
        }

        function showLineTooltip(evt, el) {
            const raw = el.getAttribute('data-line-tip');
            if (!raw) return;
            const info = JSON.parse(raw);
            const t = I18N[currentLang] || I18N.en;
            const mIdx = info.mIdx;
            const mFull = (t.months_full && t.months_full[info.mCode]) || info.mCode;
            const seriesList = info.chart === 'gen' ? getActiveGenerationSeries() : getActiveConsumptionSeries();
            const rowsHtml = seriesList.map(s => {
                const val = s.values ? s.values[mIdx] : null;
                const st = s.statuses ? s.statuses[mIdx] : 'no_data';
                const dPair = s.days && s.days[mIdx] ? s.days[mIdx] : null;
                let rightStr = `<span class="muted">${escapeHtml(t.tip_no_data)}</span>`;
                if (val !== null && val !== undefined) {
                    const incTag = st === 'incomplete'
                        ? ` <span style="color:#fbbf24;font-weight:700;">${escapeHtml(t.tip_inc_badge)}${dPair ? ` (${dPair[0]}/${dPair[1]} ${escapeHtml(t.tip_days)})` : ''}</span>`
                        : '';
                    rightStr = `<strong>${escapeHtml(fmtKwh(val))}</strong>${incTag}`;
                }
                return `<div style="display:flex;justify-content:space-between;gap:10px;margin-top:3px;"><span><span class="color-dot" style="background:${s.color};"></span>${escapeHtml(s.label)}</span><span>${rightStr}</span></div>`;
            }).join('');

            let yoyHtml = '';
            const yrSeries = seriesList.filter(s => s.isYearCompare);
            if (yrSeries.length >= 2) {
                const v0 = yrSeries[0].values[mIdx];
                const v1 = yrSeries[yrSeries.length - 1].values[mIdx];
                if (v0 !== null && v0 !== undefined && v1 !== null && v1 !== undefined && v0 > 0) {
                    const diff = v1 - v0;
                    const pct = (diff / v0) * 100;
                    const sign = diff >= 0 ? '+' : '';
                    yoyHtml = `<div style="margin-top:6px;padding-top:5px;border-top:1px solid rgba(255,255,255,0.16);font-size:0.78rem;">${escapeHtml(t.tip_yoy)} (${escapeHtml(yrSeries[0].label)}→${escapeHtml(yrSeries[yrSeries.length - 1].label)}): <strong>${sign}${pct.toFixed(1)}%</strong> (${sign}${escapeHtml(fmtKwh(diff))})</div>`;
                }
            }

            const tip = document.getElementById('tooltip');
            tip.innerHTML = `<div style="font-weight:700;border-bottom:1px solid rgba(255,255,255,0.16);padding-bottom:4px;margin-bottom:5px;">📅 ${escapeHtml(mFull)}</div>${rowsHtml}${yoyHtml}`;
            placeTooltip(evt, tip);
        }

        function showTooltip(evt, el) {
            const raw = el.getAttribute('data-tooltip');
            if (!raw) return;
            const data = JSON.parse(raw);
            const tip = document.getElementById('tooltip');
            const t = I18N[currentLang] || I18N.en;
            const mName = (t.months_full && t.months_full[data.month_num]) || data.month;
            tip.innerHTML = `
                <div style="font-weight:700;border-bottom:1px solid rgba(255,255,255,0.16);padding-bottom:4px;margin-bottom:6px;">📅 ${escapeHtml(mName)}</div>
                <div>🌞 ${escapeHtml(t.tip_gen)}: <strong>${escapeHtml(data.gen)}</strong></div>
                <div>⚡ ${escapeHtml(t.tip_dem)}: <strong>${escapeHtml(data.dem)}</strong></div>
                ${data.solar_dem ? `<div>☀️ ${escapeHtml(t.tip_solar_dem)}: <strong>${escapeHtml(data.solar_dem)}</strong></div>` : ''}
                <div>🏆 ${escapeHtml(t.tip_sc)}: <strong style="color:#4ade80;">${escapeHtml(data.sc)}</strong></div>
                <div>🛡️ ${escapeHtml(t.tip_surplus)}: <strong>${escapeHtml(data.surplus)}</strong></div>
                <div style="margin-top:4px;font-size:0.75rem;color:#cbd5e1;">${escapeHtml(t.tip_coverage)}: <strong>${escapeHtml(data.cov)}</strong> • ${escapeHtml(t.tip_efficiency)}: <strong>${escapeHtml(data.eff)}</strong></div>
            `;
            placeTooltip(evt, tip);
        }

        function syncCrosshair(mIdx) {
            clearCrosshair();
            if (mIdx === null || mIdx === undefined) return;
            document.querySelectorAll(`.chart-col[data-month-idx="${Number(mIdx)}"]`).forEach(el => {
                el.classList.add('is-synced-hover');
            });
        }

        function clearCrosshair() {
            document.querySelectorAll('.chart-col.is-synced-hover').forEach(el => {
                el.classList.remove('is-synced-hover');
            });
        }

        function hideTooltip() {
            const tip = document.getElementById('tooltip');
            if (tip) tip.style.display = 'none';
        }

        function initKeyboardA11y() {
            document.addEventListener('keydown', evt => {
                if (evt.key === 'Escape') {
                    hideTooltip();
                    clearCrosshair();
                    return;
                }
                const target = evt.target;
                if (!target) return;
                if (evt.key === 'ArrowRight' || evt.key === 'ArrowLeft' || evt.key === 'Home' || evt.key === 'End') {
                    const tablist = target.closest && target.closest('[role="tablist"]');
                    if (tablist) {
                        const tabs = Array.from(tablist.querySelectorAll('[role="tab"]'));
                        const idx = tabs.indexOf(target);
                        if (idx >= 0 && tabs.length > 0) {
                            evt.preventDefault();
                            let nextIdx = idx;
                            if (evt.key === 'ArrowRight') nextIdx = (idx + 1) % tabs.length;
                            else if (evt.key === 'ArrowLeft') nextIdx = (idx - 1 + tabs.length) % tabs.length;
                            else if (evt.key === 'Home') nextIdx = 0;
                            else if (evt.key === 'End') nextIdx = tabs.length - 1;
                            tabs[nextIdx].focus();
                            tabs[nextIdx].click();
                            return;
                        }
                    }
                    const col = target.closest && target.closest('.chart-col');
                    const svg = col && col.closest ? col.closest('svg.chart-svg') : null;
                    if (col && svg) {
                        const cols = Array.from(svg.querySelectorAll('.chart-col[tabindex]'));
                        const idx = cols.indexOf(col);
                        if (idx >= 0 && cols.length > 0) {
                            evt.preventDefault();
                            let nextIdx = idx;
                            if (evt.key === 'ArrowRight') nextIdx = Math.min(cols.length - 1, idx + 1);
                            else if (evt.key === 'ArrowLeft') nextIdx = Math.max(0, idx - 1);
                            else if (evt.key === 'Home') nextIdx = 0;
                            else if (evt.key === 'End') nextIdx = cols.length - 1;
                            cols[nextIdx].focus();
                        }
                    }
                }
            });
        }

        function updateDynamicNarrative() {
            const t = I18N[currentLang] || I18N.en;
            const consIns = document.getElementById('cons-dynamic-insight');
            if (consIns && STORY_DATA.cups && STORY_DATA.cups.length) {
                const top = STORY_DATA.cups[0];
                const cons = STORY_DATA.consumption;
                const refYr = String(cons.reference_year || cons.years[cons.years.length - 1] || '');
                const yrObj = cons.community[refYr];
                let peakStr = '—';
                if (yrObj && yrObj.values) {
                    let bIdx = -1;
                    let bVal = -1;
                    yrObj.values.forEach((v, i) => { if (v !== null && v > bVal) { bVal = v; bIdx = i; } });
                    if (bIdx >= 0) {
                        const mFull = (t.months_full && t.months_full[String(bIdx + 1).padStart(2, '0')]) || '';
                        peakStr = `${mFull} ${refYr} (${fmtKwh(bVal)})`;
                    }
                }
                consIns.innerHTML = `💡 ${escapeHtml(t.cons_insight_prefix)} <strong>${escapeHtml(top.use || top.cups)}</strong> (${top.consumption_share_pct.toFixed(1)}%) · ${escapeHtml(t.cons_insight_peak)} <strong>${escapeHtml(peakStr)}</strong>`;
            }

            const fzStep1 = document.getElementById('fake-zero-step1-desc');
            if (fzStep1 && t.fake_zero_step1_tpl) {
                fzStep1.innerHTML = t.fake_zero_step1_tpl.replace('{primary}', escapeHtml(PRIMARY_DISPLAY));
            }

            const spotNote = document.getElementById('spotlight-dynamic-note');
            if (spotNote && SPOTLIGHT_META && SPOTLIGHT_META.has_both) {
                spotNote.innerHTML = t.spotlight_mover_tpl
                    .replace('{use}', escapeHtml(SPOTLIGHT_META.use))
                    .replace('{w}', SPOTLIGHT_META.winter_pct)
                    .replace('{s}', SPOTLIGHT_META.summer_pct);
            }

            const prevImp = document.getElementById('prev-uplift-impact');
            if (prevImp) {
                const gainKwh = Number(PREVISION_CTX && PREVISION_CTX.gain_total_kwh || 0);
                if (gainKwh > 0 && t.prev_uplift_impact_tpl) {
                    const co2Str = fmtCo2(gainKwh * 0.20);
                    const homeMonthsStr = fmtNum((gainKwh / 3300.0) * 12.0, 1);
                    prevImp.style.display = 'block';
                    prevImp.innerHTML = t.prev_uplift_impact_tpl
                        .replace('{co2}', escapeHtml(co2Str))
                        .replace('{home_months}', escapeHtml(homeMonthsStr));
                } else {
                    prevImp.style.display = 'none';
                }
            }

            const exec1 = document.getElementById('exec-card1-body');
            if (exec1 && PREVISION_CTX && t.exec_card1_tpl) {
                exec1.innerHTML = t.exec_card1_tpl
                    .replace('{sc_kwh}', escapeHtml(fmtKwh(Number(PREVISION_CTX.hourly_sc_kwh || 0))))
                    .replace('{sc_rate}', fmtNum(Number(PREVISION_CTX.hourly_sc_rate || 0), 1))
                    .replace('{base_kwh}', escapeHtml(fmtKwh(Number(PREVISION_CTX.single_sc_kwh || 0))))
                    .replace('{gain_kwh}', escapeHtml(fmtKwh(Number(PREVISION_CTX.gain_total_kwh || 0))))
                    .replace('{gain_pct}', fmtNum(Number(PREVISION_CTX.gain_total_pct || 0), 1));
            }
            const exec2 = document.getElementById('exec-card2-body');
            if (exec2 && STORY_DATA.cups && STORY_DATA.cups.length) {
                const lead = STORY_DATA.cups[0];
                const leadUse = escapeHtml(lead.use || lead.cups);
                const leadPct = fmtNum(Number(lead.consumption_share_pct || 0), 1);
                if (SPOTLIGHT_META && SPOTLIGHT_META.has_both && t.exec_card2_spot_tpl) {
                    exec2.innerHTML = t.exec_card2_spot_tpl
                        .replace('{lead_use}', leadUse)
                        .replace('{lead_pct}', leadPct)
                        .replace('{mover_use}', escapeHtml(SPOTLIGHT_META.use || leadUse))
                        .replace('{w}', escapeHtml(SPOTLIGHT_META.winter_pct || '0.0'))
                        .replace('{s}', escapeHtml(SPOTLIGHT_META.summer_pct || '0.0'));
                } else if (t.exec_card2_top_tpl) {
                    exec2.innerHTML = t.exec_card2_top_tpl
                        .replace('{lead_use}', leadUse)
                        .replace('{lead_pct}', leadPct)
                        .replace('{top_kwh}', escapeHtml(fmtKwh(Number(lead.annual_consumption_kwh || 0))));
                }
            }
            const exec3 = document.getElementById('exec-card3-body');
            if (exec3 && STORY_DATA.cups) {
                const cCount = String(STORY_DATA.cups.length);
                const recKwh = Number((STORY_DATA.consumption && STORY_DATA.consumption.recovered_kwh) || 0);
                if (recKwh > 0 && t.exec_card3_rec_tpl) {
                    exec3.innerHTML = t.exec_card3_rec_tpl
                        .replace('{cups_count}', cCount)
                        .replace('{rec_kwh}', escapeHtml(fmtKwh(recKwh)));
                } else if (t.exec_card3_tpl) {
                    exec3.innerHTML = t.exec_card3_tpl.replace('{cups_count}', cCount);
                }
            }
            const trustComp = document.getElementById('trust-completeness-val');
            if (trustComp) {
                const incN = Number(trustComp.getAttribute('data-inc-count') || 0);
                trustComp.textContent = incN > 0 ? t.trust_inc_tpl.replace('{inc}', String(incN)) : t.trust_all_complete;
            }
            const trustWeather = document.getElementById('trust-weather-val');
            if (trustWeather) {
                const hasW = trustWeather.getAttribute('data-has-weather') === 'true';
                trustWeather.textContent = hasW ? t.trust_weather_ok : t.trust_weather_none;
            }
            const trustInt = document.getElementById('trust-integrity-val');
            if (trustInt) {
                const anomN = Number(trustInt.getAttribute('data-anom-hours') || 0);
                trustInt.textContent = anomN > 0 ? t.trust_flagged_tpl.replace('{count}', String(anomN)) : t.trust_clean_status;
            }
        }

        function setLang(lang) {
            if (!I18N[lang]) return;
            currentLang = lang;
            document.documentElement.lang = lang;

            const btnEs = document.getElementById('btn-lang-es');
            const btnEn = document.getElementById('btn-lang-en');
            if (btnEs) { btnEs.className = lang === 'es' ? 'btn-seg active' : 'btn-seg'; btnEs.setAttribute('aria-pressed', lang === 'es' ? 'true' : 'false'); }
            if (btnEn) { btnEn.className = lang === 'en' ? 'btn-seg active' : 'btn-seg'; btnEn.setAttribute('aria-pressed', lang === 'en' ? 'true' : 'false'); }

            document.title = I18N[lang].doc_title;

            document.querySelectorAll('[data-i18n]').forEach(el => {
                const key = el.getAttribute('data-i18n');
                if (I18N[lang][key] !== undefined) {
                    if (el.namespaceURI === 'http://www.w3.org/2000/svg') el.textContent = I18N[lang][key];
                    else el.innerHTML = I18N[lang][key];
                }
            });
            document.querySelectorAll('[data-i18n-title]').forEach(el => {
                const key = el.getAttribute('data-i18n-title');
                if (I18N[lang][key] !== undefined) el.title = I18N[lang][key];
            });
            document.querySelectorAll('[data-i18n-aria]').forEach(el => {
                const key = el.getAttribute('data-i18n-aria');
                if (I18N[lang][key] !== undefined) el.setAttribute('aria-label', I18N[lang][key]);
            });
            document.querySelectorAll('[data-i18n-href]').forEach(el => {
                const key = el.getAttribute('data-i18n-href');
                if (I18N[lang][key] !== undefined) el.setAttribute('href', I18N[lang][key]);
            });
            document.querySelectorAll('[data-month]').forEach(el => {
                const m = el.getAttribute('data-month');
                if (I18N[lang].months && I18N[lang].months[m]) el.textContent = I18N[lang].months[m];
            });
            document.querySelectorAll('[data-month-full]').forEach(el => {
                const m = el.getAttribute('data-month-full');
                if (I18N[lang].months_full && I18N[lang].months_full[m]) el.textContent = I18N[lang].months_full[m];
            });

            const hourlyModeBadge = document.getElementById('badge-hourly-mode');
            if (hourlyModeBadge) {
                const isSim = hourlyModeBadge.getAttribute('data-simulated') === 'true';
                hourlyModeBadge.textContent = isSim ? I18N[lang].mode_simulated : I18N[lang].mode_modeled;
            }

            updateDynamicNarrative();
            const anomBody = document.getElementById('gen-telemetry-anomaly-body');
            if (anomBody && STORY_DATA.generation && typeof STORY_DATA.generation.telemetry_anomaly_hours === 'number') {
                anomBody.textContent = I18N[lang].gen_telemetry_anomaly_body_tpl.replace(
                    '{count}',
                    String(STORY_DATA.generation.telemetry_anomaly_hours)
                );
            }
            renderConsumptionSection();
            renderWeatherSection();
            renderGenerationSection();
        }

        function setTheme(theme) {
            document.documentElement.setAttribute('data-theme', theme);
            Object.keys(THEME_BTNS).forEach(tKey => {
                const btn = document.getElementById(THEME_BTNS[tKey]);
                if (btn) {
                    btn.classList.toggle('active', tKey === theme);
                    btn.setAttribute('aria-pressed', tKey === theme ? 'true' : 'false');
                }
            });
            try { localStorage.setItem('esd_story_theme', theme); } catch (_) {}
            renderConsumptionSection();
            renderWeatherSection();
            renderGenerationSection();
        }

        function toggleTheme() {
            const cur = document.documentElement.getAttribute('data-theme') || 'light';
            setTheme(cur === 'light' ? 'dark' : cur === 'dark' ? 'high-contrast' : 'light');
        }

        function adjustFont(action) {
            if (action === 'reset') fontIdx = 1;
            else fontIdx = Math.max(0, Math.min(FONT_SCALES.length - 1, fontIdx + Number(action)));
            const scale = FONT_SCALES[fontIdx];
            document.documentElement.setAttribute('data-font-scale', scale);
            const dec = document.getElementById('btn-font-dec');
            const inc = document.getElementById('btn-font-inc');
            if (dec) dec.disabled = fontIdx === 0;
            if (inc) inc.disabled = fontIdx === FONT_SCALES.length - 1;
            try { localStorage.setItem('esd_story_font', scale); } catch (_) {}
        }

        function initScrollChrome() {
            const bar = document.getElementById('reading-progress');
            window.addEventListener('scroll', () => {
                if (!bar) return;
                const maxScroll = Math.max(1, document.documentElement.scrollHeight - window.innerHeight);
                const pct = Math.min(100, Math.max(0, (window.scrollY / maxScroll) * 100));
                bar.style.width = pct.toFixed(1) + '%';
            }, { passive: true });

            if ('IntersectionObserver' in window) {
                const observer = new IntersectionObserver(entries => {
                    entries.forEach(entry => {
                        if (!entry.isIntersecting) return;
                        const id = entry.target.getAttribute('id');
                        document.querySelectorAll('.nav-pill').forEach(link => {
                            if (link.getAttribute('href') === '#' + id) link.setAttribute('aria-current', 'location');
                            else link.removeAttribute('aria-current');
                        });
                    });
                }, { rootMargin: '-25% 0px -60% 0px' });
                document.querySelectorAll('section[id]').forEach(sec => observer.observe(sec));
            }
        }

        (function bootstrapStory() {
            const consYears = (STORY_DATA.consumption && STORY_DATA.consumption.years || []).map(String);
            consSelectedYears = consYears.length <= 3 ? consYears.slice() : consYears.slice(-2);
            consSelectedCups = (STORY_DATA.cups && STORY_DATA.cups[0] && STORY_DATA.cups[0].cups) || '';
            consCompareYear = consYears[consYears.length - 1] || '';
            consCompareCups = (STORY_DATA.cups || []).slice(0, 4).map(c => c.cups);

            const genYears = (STORY_DATA.generation && STORY_DATA.generation.years || []).map(String);
            genSelectedYears = genYears.length <= 3 ? genYears.slice() : genYears.slice(-2);

            const wYears = (STORY_DATA.weather && STORY_DATA.weather.years || []).map(String);
            weatherSelectedYears = wYears.length <= 3 ? wYears.slice() : wYears.slice(-2);

            try {
                const savedTheme = localStorage.getItem('esd_story_theme');
                if (savedTheme && THEME_BTNS[savedTheme]) {
                    document.documentElement.setAttribute('data-theme', savedTheme);
                    Object.keys(THEME_BTNS).forEach(tKey => {
                        const btn = document.getElementById(THEME_BTNS[tKey]);
                        if (btn) {
                            btn.classList.toggle('active', tKey === savedTheme);
                            btn.setAttribute('aria-pressed', tKey === savedTheme ? 'true' : 'false');
                        }
                    });
                }
                const savedFont = localStorage.getItem('esd_story_font');
                if (savedFont && FONT_SCALES.includes(savedFont)) {
                    fontIdx = FONT_SCALES.indexOf(savedFont);
                    adjustFont(0);
                }
            } catch (_) {}

            updateDynamicNarrative();
            const anomBody = document.getElementById('gen-telemetry-anomaly-body');
            if (anomBody && STORY_DATA.generation && typeof STORY_DATA.generation.telemetry_anomaly_hours === 'number') {
                anomBody.textContent = I18N[currentLang].gen_telemetry_anomaly_body_tpl.replace(
                    '{count}',
                    String(STORY_DATA.generation.telemetry_anomaly_hours)
                );
            }
            renderConsumptionSection();
            renderWeatherSection();
            renderGenerationSection();
            initScrollChrome();
            initKeyboardA11y();
        })();
"""


def render_story_script(
    active_lang: str,
    primary_display_raw: str,
    i18n_catalog: object,
    story_payload: object,
    h_prev: object,
    spotlight_meta: object,
) -> str:
    """Interpolate serialized report context and translations into STORY_SCRIPT_BODY."""
    return (
        STORY_SCRIPT_BODY.replace("__INIT_LANG__", json.dumps(active_lang))
        .replace("__PRIMARY_JSON__", safe_json_for_script(primary_display_raw))
        .replace("__I18N_JSON__", safe_json_for_script(i18n_catalog))
        .replace("__STORY_JSON__", safe_json_for_script(story_payload))
        .replace("__PREV_JSON__", safe_json_for_script(h_prev))
        .replace("__SPOT_JSON__", safe_json_for_script(spotlight_meta))
    )
