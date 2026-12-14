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
        let weatherDaysYear = '';
        let impactSelectedYear = '';
        let sharesHighlightCups = '';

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

        function hasIncompleteStatus(seriesList) {
            return (seriesList || []).some(s => (s.statuses || []).includes('incomplete'));
        }

        function renderIncompleteDotLegendSwatch() {
            return `<svg class="legend-svg-swatch" width="16" height="14" viewBox="0 0 16 14" aria-hidden="true"><circle cx="8" cy="7" r="4.3" fill="var(--bg-surface)" stroke="var(--text-muted)" stroke-width="2.3"/></svg>`;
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
            const parts = [];

            const primarySeries = seriesList.filter(s => !s.isReference);
            const singleAreaColor = primarySeries.length === 1 && seriesList.length === 1 ? primarySeries[0].color : null;
            const gradId = `area-${svgId}`;
            if (singleAreaColor) {
                parts.push(`<defs><linearGradient id="${gradId}" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="${singleAreaColor}" stop-opacity="0.18"/><stop offset="100%" stop-color="${singleAreaColor}" stop-opacity="0.01"/></linearGradient></defs>`);
            }

            for (let tier = 0; tier <= 4; tier++) {
                const tv = (yMax / 4) * tier;
                const yp = padT + chartH - (chartH * (tier / 4));
                parts.push(`<line x1="${padL}" y1="${yp.toFixed(1)}" x2="${width - padR}" y2="${yp.toFixed(1)}" class="grid-line"/>`);
                parts.push(`<text x="${padL - 10}" y="${(yp + 4).toFixed(1)}" text-anchor="end" class="axis-label">${escapeHtml(fmtTick(tv))}</text>`);
            }

            const xOf = mIdx => padL + mIdx * slotW + slotW / 2;
            const yOf = val => padT + chartH - (Number(val) / yMax) * chartH;
            const yBase = padT + chartH;

            if (singleAreaColor) {
                const vals0 = primarySeries[0].values || [];
                let segStart = -1;
                for (let i = 0; i <= 12; i++) {
                    const hasVal = i < 12 && vals0[i] !== null && vals0[i] !== undefined;
                    if (hasVal && segStart < 0) {
                        segStart = i;
                    } else if (!hasVal && segStart >= 0) {
                        const segEnd = i - 1;
                        if (segEnd > segStart) {
                            const pts = [];
                            for (let k = segStart; k <= segEnd; k++) {
                                pts.push(`${xOf(k).toFixed(1)},${yOf(vals0[k]).toFixed(1)}`);
                            }
                            pts.push(`${xOf(segEnd).toFixed(1)},${yBase.toFixed(1)}`);
                            pts.push(`${xOf(segStart).toFixed(1)},${yBase.toFixed(1)}`);
                            parts.push(`<polygon points="${pts.join(' ')}" fill="url(#${gradId})"/>`);
                        }
                        segStart = -1;
                    }
                }
            }

            seriesList.forEach((s, sIdx) => {
                const shape = STORY_DATA.shapes[sIdx % STORY_DATA.shapes.length];
                const dash = s.forceDash || '';
                const vals = s.values || [];
                const stats = s.statuses || [];

                for (let i = 0; i < 11; i++) {
                    if (vals[i] === null || vals[i] === undefined || vals[i + 1] === null || vals[i + 1] === undefined) continue;
                    const dashAttr = dash ? ` stroke-dasharray="${dash}"` : '';
                    parts.push(`<line x1="${xOf(i).toFixed(1)}" y1="${yOf(vals[i]).toFixed(1)}" x2="${xOf(i + 1).toFixed(1)}" y2="${yOf(vals[i + 1]).toFixed(1)}" stroke="${s.color}" stroke-width="2.8" stroke-linecap="round" stroke-opacity="0.95"${dashAttr}/>`);
                }

                for (let i = 0; i < 12; i++) {
                    if (vals[i] === null || vals[i] === undefined) continue;
                    const cx = xOf(i);
                    const cy = yOf(vals[i]);
                    const isInc = stats[i] === 'incomplete';
                    const fill = isInc ? 'var(--bg-surface)' : s.color;
                    const strokeW = isInc ? '2.6' : '1.8';
                    const strokeCol = isInc ? s.color : 'var(--bg-surface)';
                    const ptCls = isInc ? 'chart-pt chart-pt-inc' : 'chart-pt';
                    parts.push(`${markerPath(shape, cx, cy, isInc ? 5.0 : 4.6)} class="${ptCls}" data-month-idx="${i}" fill="${fill}" stroke="${strokeCol}" stroke-width="${strokeW}"/>`);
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
            const palette = STORY_DATA.solar_year_palette || STORY_DATA.year_palette;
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
                    forceDash: '6 4',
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

        function renderSeriesStats(containerId, seriesList, isGen, isCompare) {
            const box = document.getElementById(containerId);
            if (!box) return;
            const t = I18N[currentLang] || I18N.en;
            const primaryList = seriesList.filter(s => !s.isReference);
            const focus = primaryList[primaryList.length - 1];
            if (!focus) { box.innerHTML = ''; return; }

            const mName = idx => idx < 0 ? '—' : ((t.months && t.months[String(idx + 1).padStart(2, '0')]) || '');

            if (isCompare) {
                let combinedTotal = 0;
                let topSeries = primaryList[0];
                let topSum = -1;
                const monthSums = new Array(12).fill(0);
                const monthHasData = new Array(12).fill(false);

                primaryList.forEach(s => {
                    let sSum = 0;
                    (s.values || []).forEach((v, idx) => {
                        if (v === null || v === undefined) return;
                        const num = Number(v);
                        sSum += num;
                        monthSums[idx] += num;
                        monthHasData[idx] = true;
                    });
                    combinedTotal += sSum;
                    if (sSum > topSum) {
                        topSum = sSum;
                        topSeries = s;
                    }
                });

                let peakIdx = -1;
                let peakVal = -Infinity;
                for (let i = 0; i < 12; i++) {
                    if (monthHasData[i] && monthSums[i] > peakVal) {
                        peakVal = monthSums[i];
                        peakIdx = i;
                    }
                }
                const topShare = combinedTotal > 0 ? (topSum / combinedTotal) * 100 : 0;
                const totalCupsCount = (STORY_DATA.cups || []).length || primaryList.length;

                box.innerHTML = `
                    <div class="stat-chip"><div class="stat-chip-label">${escapeHtml(t.stat_compare_total)} (${escapeHtml(consCompareYear)})</div><div class="stat-chip-val">${escapeHtml(fmtKwh(combinedTotal))}</div></div>
                    <div class="stat-chip"><div class="stat-chip-label">${escapeHtml(t.stat_compare_top)}</div><div class="stat-chip-val">${escapeHtml(topSeries.label)} · ${topShare.toFixed(1)}%</div></div>
                    <div class="stat-chip"><div class="stat-chip-label">${escapeHtml(t.stat_peak_month)}</div><div class="stat-chip-val">${escapeHtml(mName(peakIdx))} · ${peakIdx >= 0 ? escapeHtml(fmtKwh(peakVal)) : '—'}</div></div>
                    <div class="stat-chip"><div class="stat-chip-label">${escapeHtml(t.stat_compare_count)}</div><div class="stat-chip-val">${primaryList.length} / ${totalCupsCount}</div></div>
                `;
                return;
            }

            let totalSum = 0;
            let bestIdx = -1;
            let bestVal = -Infinity;
            let lowCompIdx = -1;
            let lowCompVal = Infinity;
            let lowAnyIdx = -1;
            let lowAnyVal = Infinity;
            let completeSum = 0;
            let completeCount = 0;
            let observedCount = 0;
            const fStatuses = focus.statuses || [];

            (focus.values || []).forEach((v, idx) => {
                if (v === null || v === undefined) return;
                const num = Number(v);
                totalSum += num;
                observedCount += 1;
                if (num > bestVal) { bestVal = num; bestIdx = idx; }
                if (num < lowAnyVal) { lowAnyVal = num; lowAnyIdx = idx; }
                if (fStatuses[idx] === 'complete') {
                    completeSum += num;
                    completeCount += 1;
                    if (num < lowCompVal) { lowCompVal = num; lowCompIdx = idx; }
                }
            });

            const lowIdx = lowCompIdx >= 0 ? lowCompIdx : lowAnyIdx;
            const lowVal = lowCompIdx >= 0 ? lowCompVal : lowAnyVal;
            const lowIncSuffix = (lowCompIdx < 0 && lowAnyIdx >= 0 && fStatuses[lowAnyIdx] === 'incomplete') ? ` ${t.tip_inc_badge}` : '';

            const lblTot = isGen ? t.gen_stat_total : t.stat_selected_total;
            const lblPeak = isGen ? t.gen_stat_peak : t.stat_peak_month;
            const lblLow = isGen ? t.gen_stat_low : t.stat_low_month;
            const lblYoy = isGen ? t.gen_stat_yoy : t.stat_yoy_delta;

            let fourthLbl = t.stat_monthly_avg;
            let fourthVal = completeCount > 0
                ? fmtKwh(completeSum / completeCount)
                : (observedCount > 0 ? fmtKwh(totalSum / observedCount) : '—');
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
                    fourthLbl = lblYoy;
                    fourthVal = `${diff >= 0 ? '+' : ''}${pct.toFixed(1)}% (${s0.key}→${s1.key})`;
                }
            }

            box.innerHTML = `
                <div class="stat-chip"><div class="stat-chip-label">${escapeHtml(lblTot)} (${escapeHtml(focus.label)})</div><div class="stat-chip-val">${escapeHtml(fmtKwh(totalSum))}</div></div>
                <div class="stat-chip"><div class="stat-chip-label">${escapeHtml(lblPeak)}</div><div class="stat-chip-val">${escapeHtml(mName(bestIdx))} · ${bestIdx >= 0 ? escapeHtml(fmtKwh(bestVal)) : '—'}</div></div>
                <div class="stat-chip"><div class="stat-chip-label">${escapeHtml(lblLow)}</div><div class="stat-chip-val">${escapeHtml(mName(lowIdx))} · ${lowIdx >= 0 ? escapeHtml(fmtKwh(lowVal) + lowIncSuffix) : '—'}</div></div>
                <div class="stat-chip"><div class="stat-chip-label">${escapeHtml(fourthLbl)}</div><div class="stat-chip-val">${escapeHtml(fourthVal)}</div></div>
            `;
        }

        function renderLegendSwatchSvg(series, sIdx) {
            const shape = STORY_DATA.shapes[sIdx % STORY_DATA.shapes.length];
            const dash = series.forceDash || '';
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
            if (hasIncompleteStatus(seriesList)) {
                items.push(`<span class="legend-item">${renderIncompleteDotLegendSwatch()}${escapeHtml(t.legend_incomplete)}</span>`);
            }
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
            renderSeriesStats('cons-chart-stats', series, false, consMode === 'compare');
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

        function setImpactYear(yr) {
            impactSelectedYear = yr;
            renderImpactSection();
        }

        function renderImpactSection() {
            const gen = STORY_DATA.generation || {};
            const years = (gen.years || []).map(String);
            const bar = document.getElementById('impact-subcontrols');
            const grid = document.getElementById('impact-cards-grid');
            if (!grid) return;

            const t = I18N[currentLang] || I18N.en;
            if (!years.length) {
                if (bar) bar.style.display = 'none';
                return;
            }
            if (!impactSelectedYear || !years.includes(impactSelectedYear)) {
                impactSelectedYear = (gen.reference_year && years.includes(String(gen.reference_year)))
                    ? String(gen.reference_year)
                    : years[years.length - 1];
            }
            const yrObj = (gen.by_year && gen.by_year[impactSelectedYear]) || { values: [], complete_months_count: 0 };
            const compCount = Number(yrObj.complete_months_count || 0);

            if (bar) {
                if (years.length > 1 || compCount < 12) {
                    bar.style.display = 'flex';
                    const yrBtns = years.map(y =>
                        `<button type="button" class="pill-btn ${impactSelectedYear === y ? 'active' : ''}" data-yr="${escapeHtml(y)}" onclick="setImpactYear(this.getAttribute('data-yr'))">${escapeHtml(y)}</button>`
                    ).join('');
                    const partialBadge = compCount < 12
                        ? `<span class="impact-partial-badge">${escapeHtml((t.impact_partial_tpl || '').replace('{n}', String(compCount)))}</span>`
                        : '';
                    bar.innerHTML = `<strong>${escapeHtml(t.impact_year_lbl)}:</strong> ${yrBtns}${partialBadge}`;
                } else {
                    bar.style.display = 'none';
                }
            }

            const totalSum = (yrObj.values || []).reduce((acc, v) => acc + (v !== null && v !== undefined ? Number(v) : 0), 0);
            if (totalSum <= 0) { grid.innerHTML = ''; return; }

            const kwhStr = fmtKwh(totalSum);
            const yrLbl = impactSelectedYear;
            const homesYr = totalSum / 3300.0;
            const homesVal = homesYr >= 0.3
                ? `${fmtNum(homesYr, 1)} ${t.gen_imp_homes_unit}`
                : `${fmtNum(homesYr * 12.0, 1)} ${t.gen_imp_home_months_unit}`;
            const co2Kg = totalSum * 0.20;
            const co2KgStr = Math.round(co2Kg).toLocaleString(currentLang === 'es' ? 'es-ES' : 'en-US');
            const co2Val = fmtCo2(co2Kg);
            const treesVal = `${Math.round(co2Kg / 21.0).toLocaleString(currentLang === 'es' ? 'es-ES' : 'en-US')} ${t.imp_trees_unit}`;
            const evKm = Math.round(totalSum * 6.0);
            const evTrips = fmtNum(evKm / 620.0, 1);
            const evVal = `${evKm.toLocaleString(currentLang === 'es' ? 'es-ES' : 'en-US')} km`;
            const petrolVal = `${Math.round(co2Kg / 2.31).toLocaleString(currentLang === 'es' ? 'es-ES' : 'en-US')} ${t.imp_petrol_unit}`;
            const flightsVal = `${fmtNum(co2Kg / 115.0, 1)} ${t.imp_flights_unit}`;

            const cards = [
                { cls: 'impact-card', icon: '🏠', lbl: t.imp_homes_lbl, val: homesVal, desc: t.imp_homes_desc, method: (t.imp_homes_src || '').replace('{kwh}', kwhStr) },
                { cls: 'impact-card', icon: '🌱', lbl: t.imp_co2_lbl, val: co2Val, desc: t.imp_co2_desc, method: (t.imp_co2_src || '').replace('{kwh}', kwhStr) },
                { cls: 'impact-card', icon: '🌳', lbl: t.imp_trees_lbl, val: treesVal, desc: t.imp_trees_desc, method: (t.imp_trees_src || '').replace('{co2}', co2KgStr) },
                { cls: 'impact-card impact-demand', icon: '🚗', lbl: t.imp_ev_lbl, val: evVal, desc: (t.imp_ev_desc || '').replace('{trips}', evTrips), method: (t.imp_ev_src || '').replace('{kwh}', kwhStr) },
                { cls: 'impact-card impact-solar', icon: '⛽', lbl: t.imp_petrol_lbl, val: petrolVal, desc: t.imp_petrol_desc, method: (t.imp_petrol_src || '').replace('{co2}', co2KgStr) },
                { cls: 'impact-card impact-solar', icon: '✈️', lbl: t.imp_flights_lbl, val: flightsVal, desc: t.imp_flights_desc, method: (t.imp_flights_src || '').replace('{co2}', co2KgStr) }
            ];

            grid.innerHTML = cards.map(c => `
                <article class="${c.cls}">
                    <div class="impact-card-head"><span>${c.icon} ${escapeHtml(c.lbl)}</span><span class="impact-year-pill">${escapeHtml(yrLbl)}</span></div>
                    <div class="impact-card-val">${escapeHtml(c.val)}</div>
                    <p class="impact-card-desc">${escapeHtml(c.desc)}</p>
                    <div class="impact-card-method">${escapeHtml(c.method)}</div>
                </article>
            `).join('');
        }

        function renderGenerationSection() {
            renderGenerationControls();
            const series = getActiveGenerationSeries();
            renderLineChartSvg('generation-chart-svg', series, { chartType: 'gen' });
            renderChartLegend('gen-chart-legend', series);
            renderSeriesStats('gen-chart-stats', series, true, false);
            updateGenDynamicInsight(series);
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

        function getActiveWeatherDaysSeries() {
            const w = STORY_DATA.weather;
            if (!w || !w.has_data || !w.years || !w.years.length) return null;
            const yrs = w.years.map(String);
            const yr = (weatherDaysYear && yrs.includes(weatherDaysYear)) ? weatherDaysYear : yrs[yrs.length - 1];
            const palette = STORY_DATA.year_palette;
            const idx = Math.max(0, yrs.indexOf(yr));
            const wObj = w.by_year[yr] || {};
            return {
                key: yr,
                label: yr,
                color: palette[idx % palette.length],
                values: wObj.clear_sky_pct || [],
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
        }

        function setWeatherDaysYear(yr) {
            weatherDaysYear = yr;
            renderWeatherSection();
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
            if (weatherMetric === 'days') {
                const activeYr = (weatherDaysYear && years.includes(weatherDaysYear)) ? weatherDaysYear : years[years.length - 1];
                const yrBtns = years.map(y =>
                    `<button type="button" class="pill-btn ${activeYr === y ? 'active' : ''}" data-yr="${escapeHtml(y)}" onclick="setWeatherDaysYear(this.getAttribute('data-yr'))">${escapeHtml(y)}</button>`
                ).join('');
                bar.innerHTML = `<strong>${escapeHtml(t.lbl_year)}:</strong> ${yrBtns}`;
                return;
            }
            const yrBtns = years.map(y =>
                `<button type="button" class="pill-btn ${weatherSelectedYears.includes(y) ? 'active' : ''}" data-yr="${escapeHtml(y)}" onclick="toggleWeatherYear(this.getAttribute('data-yr'))">${escapeHtml(y)}</button>`
            ).join('');
            bar.innerHTML = `<strong>${escapeHtml(t.lbl_years)}:</strong> ${yrBtns}`;
        }

        function renderWeatherDaysSvg(focusObj) {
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

            const focus = focusObj;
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
                        parts.push(`<text x="${cx.toFixed(1)}" y="${Math.max(padT + 10, ty - 5).toFixed(1)}" text-anchor="middle" style="font-size:12px;font-weight:800;fill:var(--accent-solar);">*</text>`);
                    }
                }
                parts.push(`<text x="${cx.toFixed(1)}" y="${height - padB + 22}" text-anchor="middle" class="x-label" data-month="${mCode}">${escapeHtml(mShort)}</text>`);
                parts.push(`</g>`);
            }
            svg.innerHTML = parts.join('');
        }

        function renderWeatherLineSvg(seriesList) {
            if (weatherMetric === 'days') {
                renderWeatherDaysSvg(getActiveWeatherDaysSeries());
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

            const parts = [];
            if (weatherMetric === 'clear' && seriesList.length === 1) {
                const c0 = seriesList[0].color;
                parts.push(`<defs><linearGradient id="area-weather-clear" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="${c0}" stop-opacity="0.18"/><stop offset="100%" stop-color="${c0}" stop-opacity="0.01"/></linearGradient></defs>`);
            }

            for (let tier = 0; tier <= 4; tier++) {
                const tv = yMin + ((yMax - yMin) / 4) * tier;
                const yp = padT + chartH - (chartH * (tier / 4));
                const lbl = weatherMetric === 'temp' ? `${tv.toFixed(0)} °C` : `${tv.toFixed(0)}%`;
                parts.push(`<line x1="${padL}" y1="${yp.toFixed(1)}" x2="${width - padR}" y2="${yp.toFixed(1)}" class="grid-line"/>`);
                parts.push(`<text x="${padL - 10}" y="${(yp + 4).toFixed(1)}" text-anchor="end" class="axis-label">${escapeHtml(lbl)}</text>`);
            }

            const xOf = mIdx => padL + mIdx * slotW + slotW / 2;
            const yOf = val => padT + chartH - ((Number(val) - yMin) / (yMax - yMin)) * chartH;
            const yBase = padT + chartH;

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

            if (weatherMetric === 'clear' && seriesList.length === 1) {
                const vals0 = seriesList[0].values || [];
                let segStart = -1;
                for (let i = 0; i <= 12; i++) {
                    const hasVal = i < 12 && vals0[i] !== null && vals0[i] !== undefined;
                    if (hasVal && segStart < 0) {
                        segStart = i;
                    } else if (!hasVal && segStart >= 0) {
                        const segEnd = i - 1;
                        if (segEnd > segStart) {
                            const pts = [];
                            for (let k = segStart; k <= segEnd; k++) {
                                pts.push(`${xOf(k).toFixed(1)},${yOf(vals0[k]).toFixed(1)}`);
                            }
                            pts.push(`${xOf(segEnd).toFixed(1)},${yBase.toFixed(1)}`);
                            pts.push(`${xOf(segStart).toFixed(1)},${yBase.toFixed(1)}`);
                            parts.push(`<polygon points="${pts.join(' ')}" fill="url(#area-weather-clear)"/>`);
                        }
                        segStart = -1;
                    }
                }
            }

            seriesList.forEach((s, sIdx) => {
                const shape = STORY_DATA.shapes[sIdx % STORY_DATA.shapes.length];
                const vals = s.values || [];
                const stats = s.statuses || [];

                for (let i = 0; i < 11; i++) {
                    if (vals[i] === null || vals[i] === undefined || vals[i + 1] === null || vals[i + 1] === undefined) continue;
                    parts.push(`<line x1="${xOf(i).toFixed(1)}" y1="${yOf(vals[i]).toFixed(1)}" x2="${xOf(i + 1).toFixed(1)}" y2="${yOf(vals[i + 1]).toFixed(1)}" stroke="${s.color}" stroke-width="2.8" stroke-linecap="round" stroke-opacity="0.95"/>`);
                }

                for (let i = 0; i < 12; i++) {
                    if (vals[i] === null || vals[i] === undefined) continue;
                    const cx = xOf(i);
                    const cy = yOf(vals[i]);
                    const isInc = stats[i] === 'incomplete';
                    const fill = isInc ? 'var(--bg-surface)' : s.color;
                    const strokeW = isInc ? '2.6' : '1.8';
                    const strokeCol = isInc ? s.color : 'var(--bg-surface)';
                    const ptCls = isInc ? 'chart-pt chart-pt-inc' : 'chart-pt';
                    parts.push(`${markerPath(shape, cx, cy, isInc ? 5.0 : 4.6)} class="${ptCls}" data-month-idx="${i}" fill="${fill}" stroke="${strokeCol}" stroke-width="${strokeW}"/>`);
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
            const t = I18N[currentLang] || I18N.en;
            if (weatherMetric === 'days') {
                const focus = getActiveWeatherDaysSeries();
                if (!focus) { box.innerHTML = ''; return; }
                const items = [
                    `<span class="legend-item"><strong>${escapeHtml(focus.label)}</strong></span>`,
                    `<span class="legend-item"><span class="legend-bar-swatch" style="background:#f59e0b;"></span>${escapeHtml(t.weather_sunny_days)}</span>`,
                    `<span class="legend-item"><span class="legend-bar-swatch" style="background:#38bdf8;"></span>${escapeHtml(t.weather_partly_days)}</span>`,
                    `<span class="legend-item"><span class="legend-bar-swatch" style="background:#94a3b8;"></span>${escapeHtml(t.weather_cloudy_days)}</span>`,
                    `<span class="legend-item"><span class="legend-bar-swatch" style="background:#2563eb;"></span>${escapeHtml(t.weather_rainy_days)}</span>`
                ];
                if (hasIncompleteStatus([focus])) {
                    items.push(`<span class="legend-item"><span class="legend-bar-swatch" style="border:1.5px dashed var(--accent-solar);background:transparent;"></span>* ${escapeHtml(t.legend_incomplete)}</span>`);
                }
                box.innerHTML = items.join('');
                return;
            }
            if (seriesList.length === 0) { box.innerHTML = ''; return; }
            const items = seriesList.map((s, sIdx) =>
                `<span class="legend-item">${renderLegendSwatchSvg(s, sIdx)}${escapeHtml(s.label)}</span>`
            );
            if (weatherMetric === 'temp' && seriesList.length === 1) {
                items.push(`<span class="legend-item"><span class="legend-bar-swatch" style="background:${seriesList[0].color};opacity:0.25;"></span>${escapeHtml(t.weather_band_note)}</span>`);
            }
            if (hasIncompleteStatus(seriesList)) {
                items.push(`<span class="legend-item">${renderIncompleteDotLegendSwatch()}${escapeHtml(t.legend_incomplete)}</span>`);
            }
            box.innerHTML = items.join('');
        }

        function renderWeatherDaysDataTable(containerId, focusObj) {
            const wrap = document.getElementById(containerId);
            if (!wrap) return;
            if (!focusObj) { wrap.innerHTML = ''; return; }
            const t = I18N[currentLang] || I18N.en;
            const mSun = focusObj.monthly_sunny_days || [];
            const mPart = focusObj.monthly_partly_days || [];
            const mCld = focusObj.monthly_cloudy_days || [];
            const mRain = focusObj.monthly_rainy_days || [];
            const stats = focusObj.statuses || [];
            const rows = [];
            for (let mIdx = 0; mIdx < 12; mIdx++) {
                const mCode = String(mIdx + 1).padStart(2, '0');
                const mFull = (t.months_full && t.months_full[mCode]) || mCode;
                const st = stats[mIdx] || 'no_data';
                if (st === 'no_data') {
                    rows.push(`<tr><th scope="row">${escapeHtml(mFull)}</th><td class="num muted">—</td><td class="num muted">—</td><td class="num muted">—</td><td class="num muted">—</td><td class="num muted">—</td></tr>`);
                } else {
                    const sCnt = Number(mSun[mIdx] || 0);
                    const pCnt = Number(mPart[mIdx] || 0);
                    const cCnt = Number(mCld[mIdx] || 0);
                    const rCnt = Number(mRain[mIdx] || 0);
                    const tot = sCnt + pCnt + cCnt + rCnt;
                    const incSuffix = st === 'incomplete' ? ` <span class="muted">${escapeHtml(t.tip_inc_badge || '[Inc]')}</span>` : '';
                    rows.push(`<tr><th scope="row">${escapeHtml(mFull)}${incSuffix}</th><td class="num">${sCnt}</td><td class="num">${pCnt}</td><td class="num">${cCnt}</td><td class="num">${rCnt}</td><td class="num font-bold">${tot}</td></tr>`);
                }
            }
            wrap.innerHTML = `<table><thead><tr><th scope="col">${escapeHtml(t.tbl_col_month)}</th><th scope="col" class="num">${escapeHtml(t.weather_sunny_days)}</th><th scope="col" class="num">${escapeHtml(t.weather_partly_days)}</th><th scope="col" class="num">${escapeHtml(t.weather_cloudy_days)}</th><th scope="col" class="num">${escapeHtml(t.weather_rainy_days)}</th><th scope="col" class="num">${escapeHtml(t.tbl_col_total)}</th></tr></thead><tbody>${rows.join('')}</tbody></table>`;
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
            const daysFocus = weatherMetric === 'days' ? getActiveWeatherDaysSeries() : null;
            const summarySeries = daysFocus ? [daysFocus] : series;
            renderWeatherLineSvg(series);
            renderWeatherLegend(series);
            renderWeatherSkyBreakdown(summarySeries);
            renderWeatherStats(summarySeries);
            updateWeatherDynamicInsight(summarySeries);
            renderWeatherInsights(summarySeries);
            if (weatherMetric === 'days') {
                renderWeatherDaysDataTable('weather-data-table-wrap', daysFocus);
            } else {
                const weatherFmt = weatherMetric === 'temp'
                    ? v => `${v.toFixed(1)} °C`
                    : v => `${v.toFixed(0)}%`;
                renderAccessibleDataTable('weather-data-table-wrap', series, weatherFmt);
            }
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
                const focus = getActiveWeatherDaysSeries();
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

        function toggleSharesHighlight(cupsId) {
            sharesHighlightCups = sharesHighlightCups === cupsId ? '' : cupsId;
            renderMonthlySharesSection();
        }

        function showSharesTooltip(evt, el) {
            const raw = el.getAttribute('data-shares-tip');
            if (!raw) return;
            const info = JSON.parse(raw);
            const t = I18N[currentLang] || I18N.en;
            const mFull = (t.months_full && t.months_full[info.mCode]) || info.mCode;
            const sim = STORY_DATA.simulator || {};
            const prec = typeof sim.precision === 'number' ? sim.precision : 1;
            const entries = (sim.monthly_shares && sim.monthly_shares[info.mCode]) || [];
            const tip = document.getElementById('tooltip');
            if (!entries.length) {
                tip.innerHTML = `<div style="font-weight:700;">🧩 ${escapeHtml(mFull)}</div><div class="muted">${escapeHtml(t.tip_no_data)}</div>`;
                placeTooltip(evt, tip);
                return;
            }
            const rowsHtml = entries.map(e => {
                const isHl = !sharesHighlightCups || sharesHighlightCups === e.cups;
                const opStyle = isHl ? '' : 'opacity:0.5;';
                return `<div style="display:flex;justify-content:space-between;gap:12px;margin-top:3px;${opStyle}"><span><span class="color-dot" style="background:${e.color};"></span>${escapeHtml(e.use || e.cups)}</span><strong>${Number(e.pct).toFixed(prec)}%</strong></div>`;
            }).join('');
            tip.innerHTML = `<div style="font-weight:700;border-bottom:1px solid rgba(255,255,255,0.16);padding-bottom:4px;margin-bottom:5px;">🧩 ${escapeHtml(mFull)} · ${escapeHtml(t.shares_tip_title)}</div>${rowsHtml}`;
            placeTooltip(evt, tip);
        }

        function renderMonthlySharesSection() {
            const svg = document.getElementById('monthly-shares-chart-svg');
            const legendBox = document.getElementById('shares-chart-legend');
            const tblWrap = document.getElementById('shares-data-table-wrap');
            if (!svg) return;
            const sim = STORY_DATA.simulator || {};
            const mShares = sim.monthly_shares || {};
            const activeMonths = sim.active_months || [];
            const cupsOrder = STORY_DATA.cups || [];
            const prec = typeof sim.precision === 'number' ? sim.precision : 1;
            const t = I18N[currentLang] || I18N.en;

            const width = 940;
            const height = 310;
            const padL = 56;
            const padR = 24;
            const padT = 22;
            const padB = 42;
            const chartW = width - padL - padR;
            const chartH = height - padT - padB;
            const slotW = chartW / 12;
            const barW = Math.min(40, slotW * 0.56);

            if (!activeMonths.length || !cupsOrder.length) {
                svg.setAttribute('viewBox', `0 0 ${width} 130`);
                svg.innerHTML = `<text x="${width / 2}" y="70" text-anchor="middle" class="axis-label">${escapeHtml(t.chart_empty)}</text>`;
                if (legendBox) legendBox.innerHTML = '';
                if (tblWrap) tblWrap.innerHTML = '';
                return;
            }

            svg.setAttribute('viewBox', `0 0 ${width} ${height}`);
            const parts = [];
            [0, 25, 50, 75, 100].forEach(tv => {
                const yp = padT + chartH - (chartH * (tv / 100));
                parts.push(`<line x1="${padL}" y1="${yp.toFixed(1)}" x2="${width - padR}" y2="${yp.toFixed(1)}" class="grid-line"/>`);
                parts.push(`<text x="${padL - 10}" y="${(yp + 4).toFixed(1)}" text-anchor="end" class="axis-label">${tv}%</text>`);
            });

            for (let mIdx = 0; mIdx < 12; mIdx++) {
                const mCode = String(mIdx + 1).padStart(2, '0');
                const mShort = (t.months && t.months[mCode]) || mCode;
                const cx = padL + mIdx * slotW + slotW / 2;
                const bx = cx - barW / 2;
                const entries = mShares[mCode] || [];
                const pctByCups = {};
                entries.forEach(e => { pctByCups[e.cups] = Number(e.pct || 0); });
                const tipPayload = escapeHtml(JSON.stringify({ mIdx: mIdx, mCode: mCode }));

                parts.push(`<g class="chart-col" tabindex="0" data-month-idx="${mIdx}" data-shares-tip="${tipPayload}" onmouseenter="showSharesTooltip(event, this);syncCrosshair(${mIdx})" onfocus="showSharesTooltip(event, this);syncCrosshair(${mIdx})" onmouseleave="hideTooltip();clearCrosshair()" onblur="hideTooltip();clearCrosshair()">`);
                parts.push(`<rect x="${(cx - slotW / 2).toFixed(1)}" y="${padT}" width="${slotW.toFixed(1)}" height="${chartH}" class="hover-bg"/>`);
                parts.push(`<line x1="${cx.toFixed(1)}" y1="${padT}" x2="${cx.toFixed(1)}" y2="${padT + chartH}" class="crosshair-line"/>`);

                let accH = 0;
                cupsOrder.forEach(cMeta => {
                    const pct = pctByCups[cMeta.cups] || 0;
                    if (pct <= 0) return;
                    const sh = (pct / 100) * chartH;
                    const sy = padT + chartH - accH - sh;
                    accH += sh;
                    const isHl = !sharesHighlightCups || sharesHighlightCups === cMeta.cups;
                    const fillOp = isHl ? '0.94' : '0.22';
                    parts.push(`<rect class="share-seg" x="${bx.toFixed(1)}" y="${sy.toFixed(1)}" width="${barW.toFixed(1)}" height="${Math.max(1.5, sh).toFixed(1)}" rx="2" fill="${cMeta.color}" fill-opacity="${fillOp}" stroke="var(--bg-surface)" stroke-width="0.8"/>`);
                    if (pct >= 12 && isHl) {
                        const lblStr = `${Math.round(pct)}%`;
                        parts.push(`<text class="share-seg-lbl" x="${cx.toFixed(1)}" y="${(sy + sh / 2 + 3.5).toFixed(1)}" text-anchor="middle">${lblStr}</text>`);
                    }
                });

                parts.push(`<text x="${cx.toFixed(1)}" y="${height - padB + 22}" text-anchor="middle" class="x-label" data-month="${mCode}">${escapeHtml(mShort)}</text>`);
                parts.push(`</g>`);
            }
            svg.innerHTML = parts.join('');

            if (legendBox) {
                legendBox.innerHTML = cupsOrder.map(c => {
                    const isAct = sharesHighlightCups === c.cups;
                    const isDim = sharesHighlightCups && !isAct;
                    const cls = `legend-btn${isAct ? ' is-active' : ''}${isDim ? ' is-dimmed' : ''}`;
                    return `<button type="button" class="${cls}" aria-pressed="${isAct ? 'true' : 'false'}" data-cups="${escapeHtml(c.cups)}" onclick="toggleSharesHighlight(this.getAttribute('data-cups'))"><span class="color-dot" style="background:${c.color};margin-right:0;"></span>${escapeHtml(c.use || c.cups)}</button>`;
                }).join('');
            }

            if (tblWrap) {
                const headCols = cupsOrder.map(c => `<th scope="col" class="num">${escapeHtml(c.use || c.cups)}</th>`).join('');
                const rows = [];
                for (let mIdx = 0; mIdx < 12; mIdx++) {
                    const mCode = String(mIdx + 1).padStart(2, '0');
                    const mFull = (t.months_full && t.months_full[mCode]) || mCode;
                    const entries = mShares[mCode] || [];
                    if (!entries.length) continue;
                    const pctByCups = {};
                    entries.forEach(e => { pctByCups[e.cups] = Number(e.pct || 0); });
                    const cells = cupsOrder.map(c => {
                        const v = pctByCups[c.cups];
                        return v !== undefined ? `<td class="num">${Number(v).toFixed(prec)}%</td>` : `<td class="num muted">—</td>`;
                    }).join('');
                    rows.push(`<tr><th scope="row">${escapeHtml(mFull)}</th>${cells}</tr>`);
                }
                tblWrap.innerHTML = `<table><thead><tr><th scope="col">${escapeHtml(t.tbl_col_month)}</th>${headCols}</tr></thead><tbody>${rows.join('')}</tbody></table>`;
            }
        }

        function syncCrosshair(mIdx) {
            clearCrosshair();
            if (mIdx === null || mIdx === undefined) return;
            const idxNum = Number(mIdx);
            document.querySelectorAll(`.chart-col[data-month-idx="${idxNum}"]`).forEach(el => {
                el.classList.add('is-synced-hover');
            });
            document.querySelectorAll(`.chart-pt[data-month-idx="${idxNum}"]`).forEach(el => {
                el.classList.add('is-synced-hover');
            });
        }

        function clearCrosshair() {
            document.querySelectorAll('.chart-col.is-synced-hover, .chart-pt.is-synced-hover').forEach(el => {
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
                consIns.innerHTML = `<span aria-hidden="true">💡</span><p>${escapeHtml(t.cons_insight_prefix)} <strong>${escapeHtml(top.use || top.cups)}</strong> (${top.consumption_share_pct.toFixed(1)}%) · ${escapeHtml(t.cons_insight_peak)} <strong>${escapeHtml(peakStr)}</strong></p>`;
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
            renderImpactSection();
            renderMonthlySharesSection();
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
            renderImpactSection();
            renderMonthlySharesSection();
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
            const genRefYear = STORY_DATA.generation && STORY_DATA.generation.reference_year;
            impactSelectedYear = (genRefYear && genYears.includes(String(genRefYear)))
                ? String(genRefYear)
                : (genYears[genYears.length - 1] || '');

            const wYears = (STORY_DATA.weather && STORY_DATA.weather.years || []).map(String);
            weatherSelectedYears = wYears.length <= 3 ? wYears.slice() : wYears.slice(-2);
            weatherDaysYear = wYears[wYears.length - 1] || '';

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
            renderImpactSection();
            renderMonthlySharesSection();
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
