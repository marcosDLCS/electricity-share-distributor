# 📋 Project Improvement Backlog

This document tracks prioritized, actionable improvement tasks for **Electricity Share Distributor (`esd`)**, formatted for autonomous AI agents to execute cleanly.

> [!IMPORTANT]
> **Strategic Goal & Engineering Invariants:** Elevate `esd` around seven strictly ordered strategic pillars used to create and prioritize tasks: **(1) Data Accuracy** (never invent, modify, or alter raw base data—raw readings are key to inform neighbors truthfully and detect trends or equipment malfunctions), **(2) Simplicity** (less code, concise docs, perfect maintainability), **(3) Performance** (fast, low-memory end-to-end execution), **(4) Didactical Documentation** (clear, plain-language, visual bilingual guides), **(5) Awesome / Differential Design** (assembly-ready HTML narrative and signature 80-column Rich CLI craft), **(6) Accessibility** (WCAG 2.1 AA HTML report and `NO_COLOR`/plain terminal UX), and **(7) New Disruptive Features** (strictly lowest priority, deferred until higher-priority strategic pillars are addressed). Throughout this cycle, all core invariants remain non-negotiable: mathematical and regulatory fidelity (100.00% Hare-Niemeyer fair-share allocation, `[Inc]` apples-to-apples calendar completeness, RD 244/2019 & Orden TED/1247/2021, 25h autumn DST energy conservation), lean zero-bloat dependencies (native SVG/HTML charts), strict Python 3.14+ typing, bilingual EN/ES parity, 80-column Rich UI, and zero-leakage GDPR privacy.

## 📐 Backlog Rules & Conventions

1. **Agent-Ready Descriptions:** Every task must have a brief, concise, and self-contained specification detailing the goal, target components, and acceptance criteria so an independent agent can pick it up immediately.
2. **Categories:** Tasks are organized into seven single-word categories:
   - **`Features`** — Functional capabilities and user-facing enhancements.
   - **`Architecture`** — Structural improvements, mathematical/domain accuracy, data ingestion reliability, performance, and test coverage.
   - **`Cohesion`** — Codebase unification, pattern alignment, and shared abstractions.
   - **`Security`** — Privacy enforcement, vulnerability hardening, and keeping dependencies fully updated.
   - **`Documentation`** — Guides (`README.md`, `docs/GUIDE_EN.md`, `docs/GUIDE_ES.md`), CLI help strings, and developer docs.
   - **`Simplicity`** — Dead code removal, complexity reduction, and waste elimination.
   - **`Design`** — UX/UI ergonomics, visual polish across console outputs, reports, and documentation, adhering to best practices with modern, fresh, and cohesive aesthetics.
3. **Capacity Limit:** Maximum **2 tasks per category** at any time (fewer or zero is acceptable; never exceed 2).
4. **Prioritization:** Tasks are explicitly prioritized (`P1` High, `P2` Medium, `P3` Low) both in the summary table and within their category.
5. **Core Priority Rule:** Data accuracy, simplicity, performance, didactical documentation, design, and accessibility take strict precedence over new features. New items under `Features` remain deferred until all active `P1` and higher-priority strategic tasks are resolved.
6. **Zero Completed History:** When a task is completed, it must be **removed** from both the summary table and its category section in `BACKLOG.md`.

---

## 📊 Prioritized Task Overview

| ID | Priority | Category | Strategic Pillar | Task |
| :--- | :--- | :--- | :--- | :--- |
| `ARCH-1` | `P1` | `Architecture` | Data Accuracy | Eliminate Silent Raw-Data Imputation, Zero-Filling & Telemetry Overwriting |
| `COH-1` | `P1` | `Cohesion` | Data Accuracy & Simplicity | Unify Raw-vs-Derived Provenance & Consolidate Duplicated Domain Helpers |
| `SIM-1` | `P1` | `Simplicity` | Simplicity | Prune Legacy Curation Fallbacks & Eliminate Bare `Any` Types |
| `SIM-2` | `P1` | `Simplicity` | Data Accuracy & Simplicity | Defer Display Rounding Strictly to Presentation & Remove Premature Truncation |
| `ARCH-2` | `P2` | `Architecture` | Performance | Make Curation Datasets DataFrame-Backed & Vectorize Remaining Export Loops |
| `COH-2` | `P2` | `Cohesion` | Simplicity | Modularize the 3,450-Line `story_report.py` Monolith into Focused Submodules |
| `DOC-1` | `P2` | `Documentation` | Didactical Documentation | Upgrade Bilingual Guides (`GUIDE_EN.md` & `GUIDE_ES.md`) with Worked Neighbor Walkthroughs |
| `DOC-2` | `P2` | `Documentation` | Didactical Documentation & Simplicity | Slim `README.md` & Ship a GDPR-Safe Synthetic Demo Community Tour |
| `DES-1` | `P2` | `Design` | Design & Accessibility | Elevate HTML Report into an Assembly-Ready Narrative with Full WCAG 2.1 AA Compliance |
| `DES-2` | `P2` | `Design` | Design & Accessibility | Craft Signature 80-Column Terminal UX with Human-Readable Labels & `NO_COLOR`/`--plain` Accessibility |
| `FEAT-1` | `P3` | `Features` | New Disruptive Features (Deferred) | Automated Anomaly, Drift & Equipment Malfunction Detector |
| `FEAT-2` | `P3` | `Features` | New Disruptive Features (Deferred) | Opt-In Spanish Tariff (2.0TD / 3.0TD) Economic Savings Simulator |

---

## 🚀 Features

### `FEAT-1` (`P3`) — Automated Anomaly, Drift & Equipment Malfunction Detector
- **Goal:** Empower neighbors and property managers to catch costly electrical failures early using strictly unaltered raw time-series data *(deferred until higher-priority strategic tasks are resolved)*.
- **Target Components:** `src/ingestion/doctor.py`, `src/presentation/story_data.py`, `src/presentation/views/doctor.py`, and `tests/`.
- **Acceptance Criteria:**
  1. Detect and report non-destructive alerts with exact dates and kWh impact for abnormal baseload spikes (e.g., stuck aerothermal resistor or 24/7 garage fan), silent meter flatlines/freezes, and weather-adjusted PV underperformance (soiling, shading, or tripped inverter string vs. Open-Meteo cloud cover).
  2. Never alter, overwrite, or suppress underlying raw readings.

### `FEAT-2` (`P3`) — Opt-In Spanish Tariff (2.0TD / 3.0TD) Economic Savings Simulator
- **Goal:** Translate physical kWh self-consumption gains (Current vs. Monthly vs. Fortnight vs. Hourly) into transparent estimated annual community bill savings (€/year) for HOA decision-making *(deferred until higher-priority strategic tasks are resolved)*.
- **Target Components:** `src/config.py`, `src/optimization/`, `src/presentation/story_data.py`, `src/presentation/story_report.py`, `docs/GUIDE_EN.md`, `docs/GUIDE_ES.md`, and `tests/`.
- **Acceptance Criteria:**
  1. Accept optional user-configured energy and surplus compensation tariffs (P1/P2/P3 or flat €/kWh) in `.esd_config.json`.
  2. Compute transparent €/year savings estimates across all 4 sharing modalities strictly as an opt-in overlay clearly labeled as an estimate, without ever modifying metered kWh datasets.

---

## 🏗️ Architecture

### `ARCH-1` (`P1`) — Eliminate Silent Raw-Data Imputation, Zero-Filling & Telemetry Overwriting
- **Goal:** Guarantee strict raw-data immutability across ingestion and alignment so missing readings and equipment glitches are never silently fabricated as `0.0` kWh or overwritten.
- **Target Components:** `src/ingestion/generation.py` (`parse_file` partial-outage masking `gen_values < exp_values` -> `0.0`/`NaN` and column-wise `"max"` deduplication in `load_all`), `src/ingestion/consumption.py` (`clean_numeric_series(..., fill_na=0.0)`), `src/ingestion/aligner.py` (`fillna(0.0)` on pivoted CUPS), `src/curation/curator.py` (`dataframe_to_aligned_dataset` `fillna(0.0)`), `src/ingestion/doctor.py`, and `tests/`.
- **Acceptance Criteria:**
  1. Missing or unparseable readings remain `NaN`/blank in canonical `generation.csv` and `consumption.csv` instead of being silently converted to `0.0`.
  2. Raw inverter telemetry (`Rendimiento FV`, `Consumo`, `Autoconsumo`, `Exportada`) is preserved verbatim; physically impossible hours (`gen < exported`) are flagged non-destructively in `esd doctor` and the HTML report rather than zeroed out.
  3. Overlapping generation files deduplicate by selecting an authoritative row rather than mixing column-wise `max` values across files.
  4. Unit tests verify raw source totals equal curated raw totals with zero fabricated zeros.

### `ARCH-2` (`P2`) — Make Curation Datasets DataFrame-Backed & Vectorize Remaining Export Loops
- **Goal:** Eliminate unnecessary DataFrame-to-dataclass row-object churn during curation and remove remaining Python row loops in reporting and calculation orchestration.
- **Target Components:** `src/curation/models.py` (`GenerationDataset`, `ConsumptionDataset`, `CuratedDataset`), `src/curation/curator.py` (`aggregate_generation`, `aggregate_consumption`, `curate`, `ensure_curated`), `src/presentation/export.py` (`grouped.iterrows()` in monthly/fortnight generation CSV exports), `src/services/calculation_service.py`, and `tests/`.
- **Acceptance Criteria:**
  1. Store canonical tabular data directly inside `GenerationDataset`, `ConsumptionDataset`, and `CuratedDataset` (lazily materializing `.records` only when accessed) and keep reconciliation + weather joins fully vectorized.
  2. Replace `grouped.iterrows()` in `export_monthly_generation_csv` and `export_fortnight_generation_csv` with vectorized Pandas operations and remove redundant CSV re-reads in `CalculationService`.
  3. Add an automated timing regression test on a synthetic 2-year 8-CUPS workspace enforcing warm `esd calculate` < 1.5s, `esd doctor` < 0.5s, and ≥60% speedup on `esd calculate --refresh`.

---

## 🔗 Cohesion

### `COH-1` (`P1`) — Unify Raw-vs-Derived Provenance & Consolidate Duplicated Domain Helpers
- **Goal:** Keep raw metered facts strictly separated from reconciled/modeled calculations across the pipeline and eliminate duplicated rounding, calendar, and weather-fallback logic.
- **Target Components:** `src/curation/curator.py` (`curate`), `src/curation/models.py` (`ESD_COLUMNS`, `CuratedCupsReading`), `src/optimization/efficiency.py` (`calculate_solar_efficiency`), `src/optimization/engine.py` (`_round_betas`, `is_complete_month`), `src/presentation/story_data.py` (`_hare_niemeyer_percentages`), `src/presentation/export.py`, `docs/GUIDE_EN.md`, `docs/GUIDE_ES.md`, and `tests/`.
- **Acceptance Criteria:**
  1. Primary-CUPS behind-the-meter reconciliation never overwrites raw DATADIS consumption silently—expose explicit raw vs. reconciled fields (e.g., `raw_consumption`, `reconciled`) in `esd.csv`.
  2. Emit blank/`None` for `solar_efficiency` when weather data is missing rather than silently substituting clear-sky `0%` cloud cover and `20 °C`.
  3. Consolidate Hare-Niemeyer rounding and calendar-completeness checks into single shared utilities used across optimization, export, and presentation, with synchronized updates to `docs/GUIDE_EN.md` and `docs/GUIDE_ES.md`.

### `COH-2` (`P2`) — Modularize the 3,450-Line `story_report.py` Monolith into Focused Submodules
- **Goal:** Break down oversized presentation modules and redundant export wrappers into clean, single-responsibility units for effortless maintenance.
- **Target Components:** `src/presentation/story_report.py`, `src/curation/curator.py`, and `src/presentation/export.py`.
- **Acceptance Criteria:**
  1. Split `story_report.py` into focused submodules under `src/presentation/story/` (`i18n.py`, `styles.py`, `charts.py`, `scripts.py`, `renderer.py`) with `story_report.py` preserved as a thin facade for existing public imports.
  2. Collapse redundant dataset CSV/Excel export wrappers between `curator.py` and `export.py` with net line-count reduction and 100% test parity.

---

## 🛡️ Security

_No pending tasks._

---

## 📚 Documentation

### `DOC-1` (`P2`) — Upgrade Bilingual Guides (`GUIDE_EN.md` & `GUIDE_ES.md`) with Worked Neighbor Walkthroughs
- **Goal:** Turn the technical guides into genuinely didactical, plain-language handbooks that any HOA president, neighbor, or property manager can follow without a math background.
- **Target Components:** `docs/GUIDE_EN.md` and `docs/GUIDE_ES.md`.
- **Acceptance Criteria:**
  1. Add a concrete 1-hour worked numerical walkthrough tracing rooftop PV -> primary meter fake zero -> collective $\beta_i$ allocation -> electricity bill effect.
  2. Add a visual "How to Spot Malfunctions & Anomalies in Your Community Data" troubleshooting table covering meter freezes, inverter dropouts, missing months, and DST shifts.
  3. Add a step-by-step Spanish DSO filing checklist (RD 244/2019 & Orden TED/1247/2021), maintaining strict EN/ES parity and concise prose.

### `DOC-2` (`P2`) — Slim `README.md` & Ship a GDPR-Safe Synthetic Demo Community Tour
- **Goal:** Eliminate documentation duplication in `README.md` and let new users experience `esd doctor` and `esd calculate` immediately with realistic synthetic data.
- **Target Components:** `README.md`, `examples/sample_community/` (or `esd init --demo`), `src/cli.py`, `docs/GUIDE_EN.md`, `docs/GUIDE_ES.md`, and `tests/`.
- **Acceptance Criteria:**
  1. Trim `README.md` by ~35% into a crisp quick-start and command overview that links to `docs/GUIDE_EN.md` and `docs/GUIDE_ES.md` for deep conceptual content.
  2. Ship a compact, 100% synthetic sample community using exclusively `ES0021000000000001AA`..`04DD` (e.g., Aerotermia, Piscina, Garaje, Alumbrado) with realistic PV generation and one intentional anomaly, verified clean by `python3 -m src.security`.
  3. Pair the demo dataset with an annotated 5-minute guided tour explaining every terminal table and HTML report chapter.

---

## 🧹 Simplicity

### `SIM-1` (`P1`) — Prune Legacy Curation Fallbacks & Eliminate Bare `Any` Types
- **Goal:** Remove obsolete cache code paths and enforce strict Python 3.14+ typing across every module.
- **Target Components:** `src/curation/curator.py` (manifest-less legacy CSV sniffing fallback in `ensure_curated`), `src/curation/models.py`, `src/presentation/export.py`, `src/presentation/story_report.py`, and `pyproject.toml`.
- **Acceptance Criteria:**
  1. Remove the manifest-less legacy cache fallback in `DataCurator.ensure_curated`, relying cleanly on versioned `.esd_manifest.json`.
  2. Replace all remaining bare `Any` annotations in `src/` with concrete union or protocol types.
  3. `ruff check .` and `pytest` pass cleanly with zero regressions.

### `SIM-2` (`P1`) — Defer Display Rounding Strictly to Presentation & Remove Premature Truncation
- **Goal:** Preserve full raw numerical precision throughout curation and optimization while removing ad-hoc mid-pipeline rounding helpers.
- **Target Components:** `src/curation/curator.py` (`format_energy_value` and summary `round(..., 2)` calls), `src/curation/models.py`, `src/presentation/export.py`, and `tests/test_curation.py`.
- **Acceptance Criteria:**
  1. Store full unrounded float readings in canonical curation models and CSV/Excel exports unless explicit display formatting is requested at presentation time.
  2. Eliminate premature rounding drift between raw source sums, curated totals, and optimization inputs, verified by precision-conservation unit tests.

---

## 🎨 Design

### `DES-1` (`P2`) — Elevate HTML Report into an Assembly-Ready Narrative with Full WCAG 2.1 AA Compliance
- **Goal:** Differentiate the standalone HTML report with executive clarity, print-ready finish for an HOA general assembly (*junta de vecinos*), and full accessibility for every neighbor.
- **Target Components:** `src/presentation/story_report.py` (or `src/presentation/story/`), `src/presentation/story_data.py`, and `tests/test_html_report.py`.
- **Acceptance Criteria:**
  1. Add a scannable top-of-page **3-Point Executive Takeaway Banner**, a **Data Provenance & Meter Health Trust Strip** (coverage + flagged anomalies without altering raw data), synchronized SVG hover crosshairs, and crisp A4 `@media print` pagination (`break-inside: avoid`).
  2. Enforce ≥4.5:1 text and ≥3:1 non-text contrast across Light, Dark, and High-Contrast themes, plus colorblind-safe palettes and distinct dash/marker patterns so no visual relies on color alone.
  3. Provide collapsible `<details>` data tables beneath every SVG chart, full keyboard support (`Tab`, arrow keys, `Escape`), and complete `@media (prefers-reduced-motion: reduce)` suppression, backed by automated HTML accessibility assertions.

### `DES-2` (`P2`) — Craft Signature 80-Column Terminal UX with Human-Readable Labels & `NO_COLOR`/`--plain` Accessibility
- **Goal:** Make every terminal view immediately legible to non-technical readers at 80 columns and 100% accessible without ANSI colors, Unicode emojis, or box-drawing characters.
- **Target Components:** `src/presentation/views/matrix.py`, `src/presentation/views/summary.py`, `src/presentation/views/doctor.py`, `src/presentation/console.py`, `src/cli.py`, and `tests/test_presentation.py`.
- **Acceptance Criteria:**
  1. Display concise human-readable facility `use` names (falling back to masked CUPS only when unnamed) in the 80-column shares matrix with a compact CUPS reference caption, harmonizing vertical rhythm and badges across `doctor` and `calculate`.
  2. Respect `NO_COLOR` / `TERM=dumb` and add a `--plain` flag (or `ESD_PLAIN=1`) rendering ASCII-safe borders, text status tags (`[OK]`, `[WARN]`, `[ERR]`), and explicit directional indicators (`+`/`-` or `▲`/`▼`).
  3. Verify zero wrapping/truncation regressions at exact 80-column width and add automated no-color and plain-mode snapshot tests in both EN and ES.
