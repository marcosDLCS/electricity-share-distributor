# 📋 Project Improvement Backlog

This document tracks prioritized, actionable improvement tasks for **Electricity Share Distributor (`esd`)**, formatted for autonomous AI agents to execute cleanly.

> [!IMPORTANT]
> **Strategic Goal & Engineering Invariants:** Elevate `esd` around seven strictly ordered pillars: **(1) Data Accuracy** (never invent, modify, or alter raw base data—raw readings are essential to inform neighbors truthfully and detect real trends or equipment malfunctions), **(2) Simplicity** (less code, concise docs, perfect maintainability), **(3) Performance** (fast sub-second to low-second end-to-end execution), **(4) Didactical Documentation** (clear, visual, neighbor-friendly bilingual guides), **(5) Awesome / Differential Design** (assembly-ready editorial HTML and signature 80-column Rich CLI craft), **(6) Accessibility** (WCAG 2.1 AA HTML and `NO_COLOR`/plain terminal UX), and **(7) New Disruptive Features** (strictly deferred until higher-priority pillars are resolved). Throughout this cycle, all core invariants remain non-negotiable: RD 244/2019 & Orden TED/1247/2021 compliance, 100.00% Hare-Niemeyer allocation, 25h autumn DST energy conservation, lean zero-bloat dependencies, Python 3.14+ strict typing, bilingual EN/ES parity, 80-column Rich UI, and zero-leakage GDPR privacy.

## 📐 Backlog Rules & Conventions

1. **Agent-Ready Descriptions:** Every task must have a concise, self-contained specification detailing the **Goal**, **Target Components**, and **Acceptance Criteria** so an independent agent can execute it immediately.
2. **Seven Prioritized Pillars (in strict priority order):**
   1. **`Data Accuracy`** — Raw base-data immutability, zero silent fabrication/imputation, and clear separation between metered facts and derived calculations.
   2. **`Simplicity`** — Smaller modules, less code, strict Python 3.14+ typing, concise non-redundant docs, and effortless maintainability.
   3. **`Performance`** — DataFrame-backed curation, vectorized exports, minimal I/O, and automated timing regression budgets.
   4. **`Didactical Documentation`** — Plain-language bilingual guides (`docs/GUIDE_EN.md`, `docs/GUIDE_ES.md`), worked examples, and a synthetic demo walkthrough.
   5. **`Design`** — Differential editorial polish across the interactive HTML story and 80-column Rich terminal UX.
   6. **`Accessibility`** — WCAG 2.1 AA HTML compliance and `NO_COLOR`/plain ASCII terminal support without color- or emoji-only cues.
   7. **`Disruptive Features`** — High-value neighbor diagnostics and financial overlays, strictly lowest priority.
3. **Capacity Limit:** Maximum **2 tasks per pillar** at any time (fewer or zero is acceptable; never exceed 2).
4. **Priority Tiers:** `P1` High (`Data Accuracy`, `Simplicity`), `P2` Medium (`Performance`, `Didactical Documentation`, `Design`, `Accessibility`), `P3` Low (`Disruptive Features`).
5. **Strict Priority Precedence Rule:** `Data Accuracy` and `Simplicity` precede everything else. New items under `Disruptive Features` remain strictly deferred until all higher-priority pillars are resolved.
6. **Zero Completed History:** When a task is completed, it must be **removed** from both the overview table and its pillar section in `BACKLOG.md`.

---

## 📊 Prioritized Task Overview

| ID | Priority | Pillar | Task | Primary Scope |
| :--- | :--- | :--- | :--- | :--- |
| `DA-1` | `P1` | Data Accuracy | Eliminate Silent Raw-Data Imputation, Zero-Filling & Telemetry Overwriting | `src/ingestion/`, `src/curation/`, `tests/` |
| `DA-2` | `P1` | Data Accuracy | Separate Raw Fiscal Readings from Derived/Reconciled Values & Stop Fabricating Missing SEI Weather | `src/curation/`, `src/optimization/efficiency.py`, `src/presentation/export.py` |
| `SI-1` | `P1` | Simplicity | Modularize `story_report.py` Monolith & Unify Duplicated Domain Helpers | `src/presentation/`, `src/optimization/engine.py`, `src/curation/` |
| `SI-2` | `P1` | Simplicity | Prune Legacy Curation Fallbacks, Eliminate Bare `Any` Types & Slim `README.md` | `src/curation/`, `src/presentation/`, `README.md` |
| `PE-1` | `P2` | Performance | Make Curation Datasets DataFrame-Backed to Eliminate Python Row-Object Churn | `src/curation/models.py`, `src/curation/curator.py`, `tests/test_curation.py` |
| `PE-2` | `P2` | Performance | Vectorize Remaining Export Row Loops & Add Automated Performance Budgets | `src/presentation/export.py`, `src/services/calculation_service.py`, `tests/` |
| `DO-1` | `P2` | Didactical Documentation | Upgrade Bilingual Guides (`GUIDE_EN.md` & `GUIDE_ES.md`) with Worked Neighbor Walkthroughs | `docs/GUIDE_EN.md`, `docs/GUIDE_ES.md` |
| `DO-2` | `P2` | Didactical Documentation | Ship a GDPR-Safe Synthetic Demo Community & 5-Minute Guided Tour | `examples/`, `src/cli.py`, `README.md`, `docs/` |
| `DE-1` | `P2` | Design | Elevate the Interactive HTML Report into an Assembly-Ready Editorial Narrative | `src/presentation/story_report.py`, `src/presentation/story_data.py`, `tests/test_html_report.py` |
| `DE-2` | `P2` | Design | Craft Signature 80-Column Terminal UX with Human-Readable Facility Labels | `src/presentation/views/`, `src/presentation/console.py`, `tests/test_presentation.py` |
| `AC-1` | `P2` | Accessibility | Achieve Full WCAG 2.1 AA Compliance Across the Interactive HTML Report | `src/presentation/story_report.py`, `tests/test_html_report.py` |
| `AC-2` | `P2` | Accessibility | Add Accessible Terminal Mode (`NO_COLOR`, Plain ASCII & Non-Color Semantic Cues) | `src/presentation/`, `src/cli.py`, `tests/test_presentation.py` |
| `DF-1` | `P3` | Disruptive Features | Automated Anomaly, Drift & Equipment Malfunction Detector | `src/ingestion/doctor.py`, `src/presentation/`, `tests/` |
| `DF-2` | `P3` | Disruptive Features | Opt-In Spanish Tariff (2.0TD / 3.0TD) Economic Savings Simulator | `src/config.py`, `src/optimization/`, `src/presentation/`, `docs/` |

---

## 🎯 1. Data Accuracy (`P1`)

### `DA-1` — Eliminate Silent Raw-Data Imputation, Zero-Filling & Telemetry Overwriting
- **Goal:** Guarantee strict raw-data immutability across ingestion and alignment so missing readings and equipment glitches are never silently fabricated as `0.0` kWh or overwritten.
- **Target Components:** `src/ingestion/generation.py` (`parse_file` partial-outage masking `gen_values < exp_values` -> `0.0`/`NaN` and column-wise `"max"` deduplication in `load_all`), `src/ingestion/consumption.py` (`clean_numeric_series(..., fill_na=0.0)`), `src/ingestion/aligner.py` (`fillna(0.0)` on pivoted CUPS), `src/curation/curator.py` (`dataframe_to_aligned_dataset` `fillna(0.0)`), `src/ingestion/doctor.py`, and `tests/`.
- **Acceptance Criteria:**
  1. Missing or unparseable readings remain `NaN`/blank in canonical `generation.csv` and `consumption.csv` instead of being silently converted to `0.0`.
  2. Raw inverter telemetry (`Rendimiento FV`, `Consumo`, `Autoconsumo`, `Exportada`) is preserved verbatim; physically impossible hours (`gen < exported`) are flagged non-destructively (e.g., quality/anomaly flag surfaced in `esd doctor` and the HTML report) rather than zeroed out.
  3. Overlapping generation files deduplicate by selecting an authoritative row rather than mixing column-wise `max` values across files.
  4. Unit tests verify raw source totals equal curated raw totals with zero fabricated zeros.

### `DA-2` — Separate Raw Fiscal Readings from Derived/Reconciled Values & Stop Fabricating Missing SEI Weather
- **Goal:** Keep raw metered data and derived calculations strictly separated so neighbors can always inspect original utility readings alongside reconciled or modeled outputs.
- **Target Components:** `src/curation/curator.py` (`curate`, `format_energy_value`), `src/curation/models.py` (`ESD_COLUMNS`, `CuratedCupsReading`), `src/optimization/efficiency.py` (`calculate_solar_efficiency`), `src/presentation/export.py`, `docs/GUIDE_EN.md`, `docs/GUIDE_ES.md`, and `tests/`.
- **Acceptance Criteria:**
  1. Primary-CUPS behind-the-meter reconciliation never overwrites raw DATADIS consumption silently—expose explicit raw vs. reconciled fields (e.g., `raw_consumption`, `reconciled`) or keep raw fiscal values intact in `esd.csv`.
  2. Full numerical precision is preserved throughout curation and optimization; display rounding is deferred strictly to presentation/export layers.
  3. When weather data is missing, `solar_efficiency` emits blank/`None` rather than silently substituting clear-sky `0%` cloud cover and `20 °C`.
  4. Invariant tests verify raw-to-curated fidelity and missing-weather handling, with synchronized updates to `docs/GUIDE_EN.md` and `docs/GUIDE_ES.md`.

---

## 🧹 2. Simplicity (`P1`)

### `SI-1` — Modularize `story_report.py` Monolith & Unify Duplicated Domain Helpers
- **Goal:** Break down oversized monolithic presentation modules and remove duplicated domain logic to make the codebase smaller, cleaner, and effortless to maintain.
- **Target Components:** `src/presentation/story_report.py`, `src/presentation/story_data.py` (duplicate `_hare_niemeyer_percentages`), `src/optimization/engine.py` (`_round_betas`, `is_complete_month`), `src/curation/curator.py`, and `src/presentation/export.py`.
- **Acceptance Criteria:**
  1. Split `story_report.py` into focused submodules under `src/presentation/story/` (`i18n.py`, `styles.py`, `charts.py`, `scripts.py`, `renderer.py`) with `story_report.py` preserved as a thin facade for existing imports.
  2. Consolidate Hare-Niemeyer rounding and calendar-completeness checks into single shared utilities used across optimization, export, and presentation.
  3. Collapse redundant dataset CSV/Excel export wrappers in `curator.py` and `export.py` with net line-count reduction and 100% test parity.

### `SI-2` — Prune Legacy Curation Fallbacks, Eliminate Bare `Any` Types & Slim `README.md`
- **Goal:** Remove legacy code paths, enforce strict Python 3.14+ typing everywhere, and eliminate documentation duplication between `README.md` and the bilingual guides.
- **Target Components:** `src/curation/curator.py` (manifest-less legacy CSV sniffing fallback), `src/curation/models.py`, `src/presentation/export.py`, `src/presentation/story_report.py`, `pyproject.toml`, and `README.md`.
- **Acceptance Criteria:**
  1. Remove the manifest-less legacy cache fallback in `DataCurator.ensure_curated` (relying cleanly on versioned `.esd_manifest.json`).
  2. Replace all remaining bare `Any` annotations in `src/` with concrete union or protocol types.
  3. Trim `README.md` by ~35% into a crisp quick-start and command overview that links to `docs/GUIDE_EN.md` and `docs/GUIDE_ES.md` for deep conceptual content.
  4. `ruff check .` and `pytest` pass cleanly with zero regressions.

---

## ⚡ 3. Performance (`P2`)

### `PE-1` — Make Curation Datasets DataFrame-Backed to Eliminate Python Row-Object Churn
- **Goal:** Eliminate unnecessary round-trip conversion between Pandas DataFrames and hundreds of thousands of per-row Python dataclass instances during curation.
- **Target Components:** `src/curation/models.py` (`GenerationDataset`, `ConsumptionDataset`, `CuratedDataset`), `src/curation/curator.py` (`aggregate_generation`, `aggregate_consumption`, `curate`, `ensure_curated`), and `tests/test_curation.py`.
- **Acceptance Criteria:**
  1. Store canonical tabular data directly inside `GenerationDataset`, `ConsumptionDataset`, and `CuratedDataset`, lazily materializing `.records` only when accessed by callers or tests.
  2. Keep primary reconciliation and weather joins fully vectorized in NumPy/Pandas.
  3. Reduce `esd calculate --refresh` wall time and peak memory on a 2-year 8-CUPS dataset by ≥60% while maintaining 100% backward compatibility.

### `PE-2` — Vectorize Remaining Export Row Loops & Add Automated Performance Budgets
- **Goal:** Remove remaining Python `iterrows()`/`itertuples()` bottlenecks and guard CLI responsiveness against regressions.
- **Target Components:** `src/presentation/export.py` (`export_monthly_generation_csv`, `export_fortnight_generation_csv`, `_export_styled_dataframe_excel`), `src/services/calculation_service.py`, and `tests/`.
- **Acceptance Criteria:**
  1. Replace `grouped.iterrows()` in monthly and fortnight generation exporters with vectorized Pandas operations.
  2. Eliminate redundant CSV re-reads and repeated full-series string slicing in `CalculationService`.
  3. Add an automated timing regression test on a synthetic 2-year 8-CUPS workspace enforcing warm `esd calculate` < 1.5s and `esd doctor` < 0.5s.

---

## 📚 4. Didactical Documentation (`P2`)

### `DO-1` — Upgrade Bilingual Guides (`GUIDE_EN.md` & `GUIDE_ES.md`) with Worked Neighbor Walkthroughs
- **Goal:** Turn the technical guides into genuinely didactical, plain-language handbooks that any HOA president, neighbor, or property manager can follow without a math background.
- **Target Components:** `docs/GUIDE_EN.md` and `docs/GUIDE_ES.md`.
- **Acceptance Criteria:**
  1. Add a concrete 1-hour worked numerical walkthrough tracing rooftop PV -> primary meter fake zero -> collective $\beta_i$ allocation -> electricity bill effect.
  2. Add a visual "How to Spot Malfunctions & Anomalies in Your Community Data" troubleshooting table covering meter freezes, inverter dropouts, missing months, and DST shifts.
  3. Add a step-by-step Spanish DSO filing checklist (RD 244/2019 & Orden TED/1247/2021), maintaining strict EN/ES parity and concise prose.

### `DO-2` — Ship a GDPR-Safe Synthetic Demo Community & 5-Minute Guided Tour
- **Goal:** Let new users, property administrators, and contributors experience `esd doctor` and `esd calculate` immediately with realistic synthetic data and learn how to interpret every output.
- **Target Components:** `examples/sample_community/` (or `esd init --demo`), `src/cli.py`, `README.md`, `docs/GUIDE_EN.md`, `docs/GUIDE_ES.md`, and `tests/`.
- **Acceptance Criteria:**
  1. Provide a compact, 100% synthetic sample community using exclusively `ES0021000000000001AA`..`04DD` (e.g., Aerotermia, Piscina, Garaje, Alumbrado) with realistic PV generation and one intentional data anomaly.
  2. Verify the sample dataset passes `python3 -m src.security` with zero GDPR/path/coordinate findings.
  3. Pair the sample with an annotated 5-minute walkthrough explaining each terminal table and HTML report chapter.

---

## 🎨 5. Design (`P2`)

### `DE-1` — Elevate the Interactive HTML Report into an Assembly-Ready Editorial Narrative
- **Goal:** Differentiate the standalone HTML report with executive clarity, visual polish, and print-ready finish worthy of an HOA general assembly (*junta de vecinos*).
- **Target Components:** `src/presentation/story_report.py` (or `src/presentation/story/`), `src/presentation/story_data.py`, and `tests/test_html_report.py`.
- **Acceptance Criteria:**
  1. Add a scannable top-of-page **3-Point Executive Takeaway Banner** and a compact **Data Provenance & Meter Health Trust Strip** (observed coverage + flagged anomalies without altering raw data).
  2. Add synchronized hover crosshairs across monthly SVG charts and refined editorial typography/color tokens across Light, Dark, and High-Contrast themes.
  3. Ensure crisp A4 `@media print` pagination (`break-inside: avoid`, clean print headers) verified in both EN and ES.

### `DE-2` — Craft Signature 80-Column Terminal UX with Human-Readable Facility Labels
- **Goal:** Make every terminal view immediately legible to non-technical readers without decoding raw CUPS strings, while strictly respecting the 80-column budget.
- **Target Components:** `src/presentation/views/matrix.py`, `src/presentation/views/summary.py`, `src/presentation/views/doctor.py`, `src/presentation/console.py`, and `tests/test_presentation.py`.
- **Acceptance Criteria:**
  1. Display concise human-readable facility `use` names (falling back to masked CUPS only when unnamed) in the 80-column shares matrix with a compact CUPS reference caption.
  2. Harmonize vertical rhythm, micro-legends, and badges across `doctor` and `calculate`.
  3. Verify zero wrapping or truncation regressions at exact 80-column terminal width in both EN and ES.

---

## ♿ 6. Accessibility (`P2`)

### `AC-1` — Achieve Full WCAG 2.1 AA Compliance Across the Interactive HTML Report
- **Goal:** Ensure every neighbor—including low-vision, colorblind, keyboard-only, and screen-reader users—can consume every chart, table, and insight effortlessly.
- **Target Components:** `src/presentation/story_report.py` (or `src/presentation/story/`), and `tests/test_html_report.py`.
- **Acceptance Criteria:**
  1. Enforce ≥4.5:1 text and ≥3:1 non-text contrast across Light, Dark, and High-Contrast themes, and adopt colorblind-safe chart palettes plus distinct dash/marker patterns so no visual relies on color alone.
  2. Provide collapsible `<details>` accessible data tables beneath every SVG chart.
  3. Add full keyboard support (`Tab`, arrow keys, `Escape` to dismiss tooltips) and complete `@media (prefers-reduced-motion: reduce)` transition/animation suppression, backed by automated HTML accessibility tests.

### `AC-2` — Add Accessible Terminal Mode (`NO_COLOR`, Plain ASCII & Non-Color Semantic Cues)
- **Goal:** Guarantee CLI outputs remain 100% understandable without ANSI colors, Unicode emojis, or box-drawing characters (screen readers, logs, piping, colorblind terminals).
- **Target Components:** `src/presentation/console.py`, `src/presentation/views/summary.py`, `src/presentation/views/matrix.py`, `src/presentation/views/doctor.py`, `src/cli.py`, and `tests/test_presentation.py`.
- **Acceptance Criteria:**
  1. Respect `NO_COLOR` / `TERM=dumb` cleanly and support a `--plain` flag (or `ESD_PLAIN=1`) rendering ASCII-safe borders and text status tags (`[OK]`, `[WARN]`, `[ERR]`).
  2. Include explicit directional indicators (`+`/`-` or `▲`/`▼`) so no trend or status depends on color or emoji alone.
  3. Verify with automated no-color and plain-mode snapshot tests.

---

## 🚀 7. Disruptive Features (`P3` — *Deferred Until Higher-Priority Pillars Are Resolved*)

### `DF-1` — Automated Anomaly, Drift & Equipment Malfunction Detector
- **Goal:** Empower neighbors and property managers to catch costly electrical failures early using strictly unaltered raw time-series data.
- **Target Components:** `src/ingestion/doctor.py`, `src/presentation/story_data.py`, `src/presentation/views/doctor.py`, and `tests/`.
- **Acceptance Criteria:**
  1. Detect and report non-destructive alerts with exact dates and kWh impact for abnormal baseload spikes (e.g., stuck aerothermal resistor or 24/7 garage fan), silent meter flatlines/freezes, and weather-adjusted PV underperformance (soiling, shading, or tripped inverter string vs. Open-Meteo cloud cover).
  2. Never alter, overwrite, or suppress underlying raw readings.

### `DF-2` — Opt-In Spanish Tariff (2.0TD / 3.0TD) Economic Savings Simulator
- **Goal:** Translate physical kWh self-consumption gains (Current vs. Monthly vs. Fortnight vs. Hourly) into transparent estimated annual community bill savings (€/year) for HOA decision-making.
- **Target Components:** `src/config.py`, `src/optimization/`, `src/presentation/story_data.py`, `src/presentation/story_report.py`, `docs/GUIDE_EN.md`, `docs/GUIDE_ES.md`, and `tests/`.
- **Acceptance Criteria:**
  1. Accept optional user-configured energy and surplus compensation tariffs (P1/P2/P3 or flat €/kWh) in `.esd_config.json`.
  2. Compute transparent €/year savings estimates across all 4 sharing modalities strictly as an opt-in overlay clearly labeled as an estimate, without ever modifying metered kWh datasets.
