# 📘 Practical Guide to Electricity Share Distributor (`esd`)

> **Who this guide is for:** Homeowners associations (*comunidades de propietarios*), property managers (*administradores de fincas*), energy consultants, and building engineers who want to understand collective energy analytics and solar distribution across shared community facilities, without wading through dense mathematical formulas or legal jargon.

---

> [!IMPORTANT]
> ### 🛡️ Maintenance & Synchronization Harness
> **To developers and autonomous AI agents:** This document is the primary conceptual and operational guide for `electricity-share-distributor`. Whenever modifying ingestion schemas ([`src/ingestion/`](../src/ingestion)), curation logic ([`src/curation/`](../src/curation)), optimization models ([`src/optimization/`](../src/optimization)), CLI commands ([`src/cli.py`](../src/cli.py)), terminal views ([`src/presentation/views/`](../src/presentation/views)), or file exporters ([`src/presentation/export.py`](../src/presentation/export.py)), you **MUST** update this guide (`GUIDE_EN.md`) and its Spanish counterpart (`GUIDE_ES.md`) in tandem.

---

## 1. 🎯 What is the Real Purpose of `esd`?

`electricity-share-distributor` (`esd`) is a **unified CLI platform** for **residential community energy analytics and optimal collective photovoltaic distribution** across **shared common facilities within a single homeowners association (*comunidad de vecinos / propietarios*)** in Spain. It validates DATADIS consumption and inverter logs (`esd doctor`) and runs unified community analytics, multi-year trends, and collective solar optimization (`esd calculate`) under Real Decreto 244/2019 & Orden TED/1247/2021.

### 🚫 What `esd` is NOT
- **`esd` is NOT meant to distribute solar energy or utility bills among private residential dwellings or individual apartments.**
- It does not compute private household billing splits between individual neighbors.

### 🏢 What `esd` IS
When a residential association monitors shared utility contracts or installs a collective rooftop PV array, `esd` evaluates load behavior across **shared common services** and distributes solar electricity across them:
1. **Central Aerothermal / Heating & Hot Water (*Aerotermia / Calefacción Central / ACS*):** Usually the heaviest thermal consumer in modern residential buildings.
2. **Swimming Pool & Community Hall (*Piscina y Sala Comunitaria*):** Filtration pumps, water treatment, summer lighting, and social room demand.
3. **Underground Garages (*Garaje*):** Continuous forced ventilation fans, carbon monoxide sensors, and 24/7 corridor lighting.
4. **Building Common Areas, Elevators & Staircases (*Ascensores, escaleras, alumbrado general*):** Hallway LED circuits, intercoms, and elevator traction motors.

---

## 2. ⚖️ Why Does a Single Community Need Distribution Coefficients?

Even though every shared facility belongs to the same *comunidad de propietarios*, Spanish electrical regulations treat each common service as an **independent supply point with its own utility contract and electricity meter (CUPS)**. Under **Real Decreto 244/2019** and **Orden TED/1247/2021**:
- The homeowners association files a formal distribution agreement with the electrical distributor (DSO / *distribuidora*) specifying what percentage ($\beta_i$) of hourly solar PV generation goes to each community meter.
- Coefficients across all participating community CUPS must sum to **strictly 100%** ($\sum \beta_i = 1.0$).
- Standard monthly agreements keep coefficients fixed across each calendar month; under **Orden TED/1247/2021**, communities may alternatively submit 24-hour diurnal profiles.

### Why Naive Splitting Causes Huge Financial Loss
Dividing generated solar electricity equally (e.g., $12.5\%$ to each of 8 community meters) or simply proportionally to annual invoices causes significant seasonal and diurnal financial waste:
- **Seasonal Mismatch (Pool vs. Heating):** In January, pool filtration sits idle while central aerothermal heat pumps run non-stop to heat the building. Giving the pool an equal winter share exports valuable midday PV electricity to the street grid for pennies while central heating buys expensive peak utility power.
- **Daily Mismatch (Lighting vs. Heat Pump):** Common area LEDs and intercoms draw minimal constant power, whereas central heat pumps run heavy compressor cycles during sunny midday hours. Analyzing hourly load profiles enables `esd` to assign solar generation where it lowers the community's overall bill most effectively.

---

## 3. 🔍 The Curation Process: Solving the "Fake Zero" Riddle

Before optimization can run, real-world community solar installations face a physical metering obstacle: **utility meters record "fake zeros" during sunny hours** because panels and the inverter sit wired directly behind the primary facility's utility meter (typically central aerothermal heating):

```mermaid
graph LR
    Solar[☀️ Community Solar Panels & Inverter] -->|Direct Solar Electricity| PrimaryLoad[🏢 Primary Facility: Central Aerothermal / Heating]
    StreetGrid[⚡ Street Power Grid] -->|Only Net Imported Energy| UtilityMeter[📟 Utility Meter: DATADIS]
    UtilityMeter --> PrimaryLoad
```

1. **Inside the Building:** During sunny daylight hours, the aerothermal plant runs directly on clean electricity produced on the rooftop.
2. **At the Utility Meter (DATADIS):** Utility meters measure only net electricity imported from the street distribution grid. Whenever rooftop generation meets local demand, DATADIS records **0.0 kWh**.
3. **The Optimization Trap:** Optimizing blindly on raw utility exports makes the building's primary equipment appear completely inactive during daylight hours, causing the algorithm to strip shares away from heating toward small circuits (like stair lighting) unable to consume them.

### How Curation Reconciles Reality (3-Stage Medallion Pipeline in [`src/curation/`](../src/curation))
`esd calculate` automatically runs curation whenever `.curated/esd.csv` is missing or out of sync with `cups.json` (`esd calculate --curate-only` writes styled Excel workbooks alongside CSVs):
1. **Stage 1 — Aggregate Generation (`generation.csv` & optional `.xlsx`):** Consolidates all solar inverter Excel reports in `.input/generation/` into a canonical `GenerationDataset` (`timestamp;year;month;day;hour;day_of_week;is_weekend;generation;consumption;self_consumption;exported_energy;imported_energy`).
2. **Stage 2 — Aggregate Consumption (`consumption.csv` & optional `.xlsx`):** Consolidates DATADIS CSV exports in `.input/consumption/` strictly for CUPS registered in [`.input/cups/cups.json`](../.input/cups/cups.json), enriching each row with its `use` label and excluding unconfigured meters in `ConsumptionDataset` (`timestamp;year;month;day;hour;day_of_week;is_weekend;cups_id;use;consumption`).
3. **Stage 3 — Build Master ESD Dataset (`esd.csv` & optional `.xlsx`):** Aligns common hours between generation and consumption for participating CUPS in `CuratedDataset`, resolves primary fake zeros, computes collective balances, and attaches local hourly weather context.

### The Curated Result (`.curated/esd.csv` and `.curated/esd.xlsx`)
#### 1. Standardized Master CSV (`esd.csv`)
Formatted using `;` delimiters and `,` decimals without thousands separators across four logical column groups (preserving full unrounded raw floating-point precision in canonical datasets and CSV/Excel exports, with display rounding deferred to terminal and HTML presentation):
1. **Temporal coordinates:** `timestamp`, `year`, `month`, `day`, `hour`, `day_of_week`, `is_weekend`
2. **Individual consumer:** `cups_id`, `use`, `raw_consumption`, `consumption`, `reconciled`
3. **Community & solar balance:** `community_demand`, `generation`, `self_consumption`, `exported_energy`, `imported_energy`
4. **Weather context:** `temperature`, `cloud_cover`, `weather_code`, `is_day`

```csv
timestamp;year;month;day;hour;day_of_week;is_weekend;cups_id;use;raw_consumption;consumption;reconciled;community_demand;generation;self_consumption;exported_energy;imported_energy;temperature;cloud_cover;weather_code;is_day
2026-05-01 12:00:00;2026;5;1;12;Friday;False;ES0021000000000001AA;Aerotermia;0,0;8,5;True;9,7;12,5;6,0;6,0;2,5;21,4;12;1;True
2026-05-01 12:00:00;2026;5;1;12;Friday;False;ES0021000000000002BB;Garaje;1,2;1,2;False;9,7;12,5;0,0;0,0;0,0;21,4;12;1;True
```

#### 2. Styled Streaming Excel Workbooks (`--curate-only` ➔ `esd.xlsx`, `generation.xlsx`, `consumption.xlsx`)
- **Semantic Group Header Colors:** Harmonized header fills distinguish Time (Steel Slate Blue), CUPS (Deep Petrol Teal), Demand (Warm Terracotta), Solar Generation/Balance (Solar Emerald), and Weather (Royal Amethyst).
- **Hour-Grouped Zebra Pattern:** Rows sharing the same hour alternate cleanly between pure white and soft grey (`#F4F6F9`) to visually group community meters per timestamp.
- **Boolean Badges, Freeze Panes & AutoFilter:** `is_weekend` and `is_day` render `✅`/`❌`, top headers stay frozen, and native Excel filters are enabled.

On the primary supply point, `esd` adopts $\max(C_{\text{DATADIS}}, C_{\text{inverter}})$ — non-destructively capturing full physical behind-the-meter demand without ever erasing positive fiscal DATADIS readings during inverter outages. The primary supply also records physically conserved plant flows ($SC_{\text{primary}, h} = \min(G_h, C_{\text{final}, h})$, `exported_energy`, and `imported_energy`), while secondary supplies carry zero individual plant flows before collective allocation. Records sort chronologically and alphabetically by facility `use`, and missing Open-Meteo years (`temperature` °C, `cloud_cover` 0–100%, WMO `weather_code`, `is_day` 0/1) are automatically downloaded from `cups.json` coordinates.

### 3.1 Worked Neighbor Walkthrough: Tracing 1 Peak Solar Hour

To see why reconciliation and optimal $\beta_i$ shares matter in euros, trace one sunny midday hour (**May 15, 12:00–13:00**) in a 4-CUPS community whose rooftop array generates **$G_h = 20.0\text{ kWh}$**:

1. **Physical Demand vs. DATADIS "Fake Zero":**
   - `ES0021000000000001AA` (**Aerotermia**, primary behind-the-meter circuit) draws **11.0 kWh** directly from the inverter, so the street meter imports **0.0 kWh** (a "fake zero" in DATADIS). `esd` reconciles $\max(0.0, 11.0) = \mathbf{11.0\text{ kWh}}$.
   - Secondary facilities draw independently from the grid: **Piscina** (`02BB`) = **5.0 kWh**, **Garaje** (`03CC`) = **3.0 kWh**, **Alumbrado** (`04DD`) = **1.0 kWh** (total community load = **20.0 kWh**).
2. **Naive Equal Split (`25%` each) vs. Optimal `esd` Split (`55% / 25% / 15% / 5%`):**

| Facility (`CUPS`) | True Load | Naive `25%` (`5.0 kWh`) SC / Grid / Surplus | Optimal `esd` ($\beta_i$) SC / Grid / Surplus |
| :--- | :---: | :---: | :---: |
| **Aerotermia** (`…00000001AA`) | `11.0 kWh` | `5.0` / `6.0` / `0.0 kWh` | **55%** (`11.0`): `11.0` / `0.0` / `0.0 kWh` |
| **Piscina** (`…00000002BB`) | `5.0 kWh` | `5.0` / `0.0` / `0.0 kWh` | **25%** (`5.0`): `5.0` / `0.0` / `0.0 kWh` |
| **Garaje** (`…00000003CC`) | `3.0 kWh` | `3.0` / `0.0` / `2.0 kWh` | **15%** (`3.0`): `3.0` / `0.0` / `0.0 kWh` |
| **Alumbrado** (`…00000004DD`) | `1.0 kWh` | `1.0` / `0.0` / `4.0 kWh` | **5%** (`1.0`): `1.0` / `0.0` / `0.0 kWh` |
| **Community Total** | **`20.0 kWh`** | **`14.0` SC / `6.0` Grid / `6.0` Surplus** | **`20.0` SC / `0.0` Grid / `0.0` Surplus** |

3. **Electricity Bill Impact (Illustrative Spain Tariff: €0.18/kWh import vs. €0.05/kWh surplus credit):**
   - **Under Naive 25% Splitting:** The community pays `6.0 × €0.18 = €1.08` for Aerotermia grid import and receives `6.0 × €0.05 = €0.30` for spilled Garage/Lighting surplus $\rightarrow$ **€0.78 net hourly cost**.
   - **Under Optimal `esd` Coefficients:** Zero grid import and zero wasted spill $\rightarrow$ **€0.00 net cost**, saving **€0.78 in one hour** (`6.0 kWh` shifted from `€0.05` surplus back to `€0.18` self-consumption).

---

## 4. 🧠 Core Heuristics Explained (Without Complex Math)

### 1. Behind-the-Meter Fake Zero Detection & Telemetry Outage Resilience
On the primary CUPS, the inverter smart meter tracks actual equipment demand while behind-the-meter self-consumption drives utility grid imports toward zero. Four safeguards prevent telemetry glitches from distorting results:
- **Non-Destructive Telemetry Preservation & Flagging:** Raw inverter logs (`Rendimiento FV`, `Consumo`, `Autoconsumo`, `Exportada`) and missing/blank readings are preserved verbatim without silent zero-filling or overwriting; physically impossible hours ($G_{\text{FV}} < E_{\text{exported}}$) are flagged non-destructively in `esd doctor` and the HTML report, and overlapping generation files select a single authoritative row instead of mixing column-wise maxima.
- **Zero-Dropout Guard:** Primary reconciliation ($\max(C_{\text{DATADIS}}, C_{\text{inverter}})$) never overwrites positive fiscal DATADIS readings with inverter zeros caused by communication drops.
- **Fortnight Outage Fallback (`MIN_FORTNIGHT_SOLAR_DAYS = 5`):** Any fortnight (`01-1`..`12-2`) with fewer than 5 solar days falls back automatically to full-month optimal $\beta_i$ coefficients rather than overfitting a single partial day.
- **Pre-Flight Outage Audit (`esd doctor`):** Issues a diagnostic warning whenever solar generation has $\ge 48$ consecutive hours of zero production.

### 2. Forward-Looking Calendar Schedule (January to December)
Because communities sign DSO agreements for an **upcoming operating year** rather than historical billing periods, `esd` organizes results into a uniform 12-month January–December calendar matrix.

### 3. Complete Month Quality Threshold (The 90% Rule)
Commissioning a plant mid-month (e.g., June 20th) leaves too few days to extrapolate permanent shares:
- Each historical month must span continuously past day 27 and cover **at least 90% of expected calendar hours**.
- Incomplete months are cleanly skipped (`—`) rather than biasing coefficients with partial samples.

### 4. Multi-Year Seasonal Pooling & Per-Month $1/k_m$ Calendar Scaling
Weather varies year to year — a cloudy May in 2025 followed by a sunny May in 2026 shouldn't skew community planning. Across multi-year histories, `esd` pools all complete observations per calendar month and scales aggregated solar generation, demand, self-consumption, and surplus by exact per-month multiplicity **$1/k_m$** (where $k_m$ counts complete observed years in calendar month $m$, or matching fortnight/hour buckets). Uneven partial-year records (e.g., two Septembers and one January) never bias the normalized year.

### 5. Exact 100% Rounding (The Hare-Niemeyer Method)
Electrical DSOs reject filings unless percentages add up strictly to **100%**:
- Conventional decimal rounding often sums to 99% or 101% due to accumulated rounding drift.
- **Hare-Niemeyer Largest Remainder rounding** assigns truncated floor quotas first and distributes remaining units to the largest fractional remainders until shares sum **strictly to 100%** at `0`, `1`, or `2` decimal places.

### 6. Cloud-Resilient Hourly Profiles & Night Allocation
Brief cloud lulls can inflate raw ratios on intermittent circuits like elevator motors. During `esd calculate`, the 24-hour diurnal engine consolidates all days into observed (`share_pct`) and smoothed filing (`estimated_share_pct`) profiles under **Orden TED/1247/2021**. In zero-generation night intervals, each participating CUPS receives an active **1% floor** (or `min_share`) with the remaining percentage allocated to the primary CUPS (e.g., 99%/1%), preserving continuous active participation at 100%.

### 7. Photovoltaic Solar Efficiency Index (SEI)
In `*_esd_hourly_shares.csv`, each row includes an integer `solar_efficiency` score (`0` when $G_h = 0$; `1`–`100` when $G_h > 0$ and Open-Meteo weather is available; blank/`None` when weather data is missing rather than substituting synthetic clear-sky defaults):
$$\text{SEI} = \begin{cases} \text{clip}\left(\text{round}\left(100.0 \times f_{\text{cloud}} \times f_{\text{temp}} \times f_{\text{season}} \times f_{\text{hour}}\right), \; 1, \; 100\right) & \text{if } G_h > 0 \\ 0 & \text{if } G_h = 0 \end{cases}$$
- **Cloud Optical Attenuation ($f_{\text{cloud}}$):** Non-linear beam extinction preserving ~25% diffuse irradiance under overcast skies: $f_{\text{cloud}} = 1.0 - 0.75 \times \left(\frac{CC}{100.0}\right)^{1.2}$.
- **Cell Temperature Derating ($f_{\text{temp}}$):** Silicon thermal coefficient ($-0.4\% / ^\circ\text{C}$ vs. $20^\circ\text{C}$), boosting cool bright mornings (to $+8\%$) while derating hot afternoons: $f_{\text{temp}} = \text{clip}\left(1.0 - 0.004 \times (T_{\text{amb}} - 20.0), \; 0.80, \; 1.08\right)$.
- **Seasonal Solar Elevation ($f_{\text{season}}$):** Latitude declination & air mass across Spain (36°N–43°N, June ~1.00, Dec ~0.70): $f_{\text{season}} = 0.85 + 0.15 \times \cos\left(\frac{2\pi \times (m - 6.5)}{12.0}\right)$.
- **Diurnal Zenith Angle ($f_{\text{hour}}$):** Fixed rooftop cosine incidence peaking near solar noon (13:00–14:00): $f_{\text{hour}} = \begin{cases} 0.70 + 0.30 \times \sin\left(\pi \times \frac{h - 6.0}{15.0}\right) & \text{if } 6 \le h \le 21 \\ 0.65 & \text{otherwise} \end{cases}$.

### 8. Community Bylaw Bounds (*Estatutos*)
HOA agreements frequently impose statutory bounds directly in `.input/cups/cups.json`:
- **Minimum Share Floor (`"min_share"`):** Guarantees minor common circuits (garage fans, elevators, lighting) a minimum quota (e.g., `0.05` = 5%).
- **Maximum Share Cap (`"max_share"`):** Caps dominant facilities (e.g., central heat pump at `0.70` = 70%).
- **Uniform Constraint Enforcement:** Optimization solvers check feasibility ($\sum L_i \le 1.0$) and enforce $L_i \le \beta_i \le U_i$ alongside Hare-Niemeyer rounding across monthly, fortnight, and hourly schedules.

### 9. European DST Transitions & Autumn Energy Conservation
Continental Spain observes European Daylight Saving Time (23h on the last Sunday of March and 25h on the last Sunday of October):
- **Autumn Repeated Hour (`02:00` CEST/CET):** When clocks step back, DATADIS exports and inverter Excel logs both contain two separate `02:00` entries on that switchback date.
- **Zero-Loss Within-File Consolidation:** Before merging overlapping files, `consolidate_autumn_dst` sums the two intra-day `02:00` intervals inside each source file so 100% of 25-hour autumn energy is preserved without double counting overlapping exports.

### 4.10 How to Spot Malfunctions & Anomalies in Your Community Data

Because `esd` never alters raw meter or inverter files, real community anomalies surface transparently during `esd doctor` and inside the interactive HTML report:

| Symptom in `esd doctor` / Report | Likely Physical Root Cause | Impact on `esd` & Recommended Action |
| :--- | :--- | :--- |
| **Identical non-zero kWh repeated $\ge 24\text{h}$** in Ch. 2 | Frozen utility meter or estimated/stuck DATADIS CSV export | Re-download fiscal period from DATADIS or contact DSO to validate meter telemetry. |
| **Warning: `>=48h zero generation`** in `doctor` + SEI dip in Ch. 3 | Tripped solar inverter, DC breaker off, or FusionSolar datalogger outage | Zero-Dropout Guard keeps DATADIS load intact; inspect inverter AC/DC breakers and Wi-Fi dongle. |
| **Warning: `generation < exported energy`** in `doctor` | Reversed inverter CT clamp or mismatched FusionSolar Excel export | Check current-transformer orientation at the main breaker or re-export plant report. |
| **`*` / `[Inc]` badge** on a month (`—` in shares matrix) | Partial month ($\le 90\%$ hours or missing start/end days) | Excluded automatically from YoY `%` deltas and coefficients; export full calendar month once closed. |
| **23h March / 25h October day** in logs | Normal European DST spring forward / autumn fall-back | `consolidate_autumn_dst` sums both `02:00` intervals cleanly; no manual CSV editing needed. |
| **Sustained overnight baseload jump** in Ch. 2 & Ch. 4 heatmap | Pool timer stuck ON, leaking aerothermal valve, or garage lights bypassed | Inspect circuit timers/valves during the flagged dates shown in Chapter 2 & Chapter 4. |

---

## 5. 📊 Community Energy Balance & 4-Way Progression

To give property owners and HOA boards complete transparency, `esd` reports a six-KPI energy balance and four-tier progression across console views, interactive HTML dashboards, and CSV exports.

### The Six Core Energy Balance KPIs
1. **Total Solar Generation ($G_{\text{total}}$):** Aggregate kilowatt-hours generated by the PV installation over the evaluation period.
2. **Total Community Demand ($C_{\text{total}}$):** Full 24/7 electricity demanded by all participating common community facilities.
3. **Solar-Hours Generation ($G_{\text{solar}}$):** Generation during active daylight intervals ($G_h > 0$), confirming zero nocturnal distortion.
4. **Solar-Hours Demand ($C_{\text{solar}}$):** Aggregate community demand during solar hours ($G_h > 0$), defining the physical instantaneous self-consumption limit without battery storage.
5. **Solar Surplus Spilled ($Surplus$):** Excess PV generation exceeding simultaneous community demand ($\max(0, G_h - C_h)$), exported to the street grid.
6. **Total Self-Consumed Energy ($SC$):** Clean solar kilowatt-hours captured directly by community equipment on-site ($\min(C_h, G_h)$), displacing utility purchases.

### The 4-Way Self-Consumption Modality Progression
Evaluated consistently via per-month $1/k_m$ calendar normalization:
1. **Current Self-Consumption (Baseline / No Share):** Direct behind-the-meter self-consumption recorded on the primary supply meter alone ($SC_{\text{primary}, h}$).
2. **Monthly Share (Real Decreto 244/2019):** Fixed monthly coefficients $\beta_{i,m}$ adapting shares across seasonal heating and swimming pool cycles.
3. **Fortnight Share (24 Half-Months):** Bi-monthly $\beta_i$ schedules for days `1–15` and `16–end` per month (`MIN_FORTNIGHT_SOLAR_DAYS = 5` fallback).
4. **Dynamic Hourly Share (Orden TED/1247/2021):** 24-hour diurnal $\beta_{i,h}$ profiles maximizing instantaneous generation-consumption overlap.

---

## 6. 🚀 Practical Workflow & Commands

### Collective PV Optimization & Community Analytics (`esd init` ➔ `esd doctor` ➔ `esd calculate`)
```mermaid
graph TD
    A[Raw Input Data in .input/] --> B[esd doctor: Pre-flight Health Audit]
    B --> C[Auto-Curation / --curate-only: Reconcile Fake Zeros]
    C --> D[esd calculate: Clear .output/ + Optimize + 8 Exports]
    D --> E[Deliverables in .output/ ready for Utility DSO]
```

### Step 1: Initialize Workspace & Config (`esd init` / `esd config`)
Creates `.input/`, `.curated/`, and `.output/`, configures UI language (`en`/`es`), decimal precision (`0`/`1`/`2`), Open-Meteo coordinates (`--latitude`/`--longitude`), and folder or `cups.json` paths (`--cups-file`) once in `.esd_config.json` (shared automatically across `doctor`, `calculate`, and `clean`). Pass `--demo` to test immediately with our synthetic Madrid community (see the [5-Minute Demo Tour](../examples/sample_community/TOUR.md)):
```bash
esd init [--lang en|es] [--precision 0|1|2] [--demo]
esd init --demo
esd config [--lang es] [--precision 2] [--latitude 40.4168 --longitude -3.7038] [--cups-file .input/cups/cups.json]
```

### Step 2: Check Data Health (`esd doctor`)
Audits DATADIS CSVs, solar inverter `.xlsx` exports, and Open-Meteo archives for gaps, duplicates, inactive meters, prolonged inverter outages (`>=48h`), and timestamp overlap. Runs gracefully in **consumption-only mode** if `.input/generation/` is empty (`can_calculate=False`, exits `1`):
```bash
esd doctor [--verbose]
```

### Step 3: Automatic Curation, Weather Fetching & PV Optimization (`esd calculate`)
`esd calculate` runs using your persistent configuration in `.esd_config.json`, evaluates strictly the participating CUPS configured in `.input/cups/cups.json`, auto-curates `.curated/esd.csv` when missing or stale, computes monthly, fortnight (24 half-month periods), and dynamic 24-hour diurnal distribution coefficients via vectorized water-filling (cross-verified against SciPy's HiGHS LP solver), clears `.output/` before every full run so only the latest deliverables remain, renders 5 concise 80-column terminal sections (merged overview panel, 2-year monthly consumption YoY table, 2-year monthly generation YoY table with `-` for missing or non-comparable months and `*` for incomplete months, suggested monthly shares matrix, and one-per-line generated file list), and writes **8 `.output/` deliverables**:

> [!TIP]
> **Automatic Curation & Weather Downloads:** You do not need to run separate preparation commands. Whenever `.curated/esd.csv` is missing or out of sync with `cups.json`, `esd calculate` automatically executes the 3-stage curation pipeline first and fetches any missing Open-Meteo historical weather archives (deduplicating repeated community coordinates across CUPS and storing `{YYYY}_{lat}_{lon}_weather.csv`). Pass `--refresh` to force fresh Open-Meteo downloads and full re-curation, or `--curate-only` to generate `.curated/*.csv` and sibling styled Excel workbooks without running optimization or clearing `.output/`.

Example `.input/cups/cups.json` configuration (synthetic identifiers only, with optional `min_share`/`max_share` bylaws and coordinates):
```json
[
  {"cups": "ES0021000000000001AA", "use": "Aerotermia", "primary": true, "latitude": 40.4168, "longitude": -3.7038},
  {"cups": "ES0021000000000002BB", "use": "Garaje", "min_share": 0.05, "max_share": 0.40}
]
```

```bash
esd calculate                 # Auto-curate + clear .output/ + optimize + export 8 deliverables
esd calculate --refresh       # Re-fetch Open-Meteo weather & force full re-curation
esd calculate --curate-only   # Build CSV & styled Excel datasets in .curated/ only
esd calculate --plain         # Pure ASCII 80-col output (also NO_COLOR=1 / ESD_PLAIN=1)
```

### Step 4: Clean Up Generated Files (`esd clean`)
Recursively removes artifacts from `.output/`, `.curated/`, and `.input/weather/` (preserving `.gitkeep`):
```bash
esd clean [--force]
```

---

## 7. 📊 Deliverables & Official Documents (`.output/`)

| File Name | Format | Source Command & Practical Purpose |
| :--- | :--- | :--- |
| `*_esd_interactive_report.html` | HTML (Standalone) | `calculate`: WCAG 2.1 AA assembly-ready 7-chapter EN/ES community narrative (`esd.csv` + pre-solar CSVs) with clean editorial header, interactive 4-column active CUPS table, Consumption & Weather (WMO `weather_code` + cross-insights) solid-line SVG charts with hollow incomplete-month dots, Chapter 4 monthly solar bar chart with day-count incomplete labels, synced crosshairs & collapsible accessible `<details>` data tables, Y-split diagram, dedicated Chapter 5 environmental/emissions benchmarks with standalone year selector, Winter vs. Summer spotlight, 4-step story, 12-term glossary, keyboard navigation (`Arrow`/`Esc`), A4 print layout & Light/Dark/High-Contrast themes. |
| `*_esd_monthly_shares.csv` | CSV (`;`) | `calculate`: Monthly allocation breakdown per CUPS: consumption, generation, share percentage ($\beta_i$ %), self-consumed kWh, solar surplus & remaining grid demand ordered by month and `use`. |
| `*_esd_monthly_shares_lite.csv` | CSV (`;`) | `calculate`: Compact monthly $\beta_i$ % matrix with CUPS (`cups`, `use`) on the Y axis and months (`01`..`12`) on the X axis. |
| `*_esd_monthly_generation.csv` | CSV (`;`) | `calculate`: Monthly solar PV generation summary across all available generation data (`year`, `month`, `period`, `generation_kwh`, `daily_avg_kwh`, `days_observed`, `days_in_month`, `hours_observed`, `complete_month`). |
| `*_esd_fortnight_generation.csv` | CSV (`;`) | `calculate`: Fortnight (`1`: days 1–15, `2`: days 16–end) solar PV generation summary across all available generation data (`year`, `month`, `fortnight`, `period`, `generation_kwh`, `daily_avg_kwh`, `days_observed`, `days_in_fortnight`, `hours_observed`, `complete_fortnight`). |
| `*_esd_fortnight_shares.csv` | CSV (`;`) | `calculate`: Fortnight (`1`: days 1–15, `2`: days 16–end) allocation breakdown per CUPS with monthly half-period balances. |
| `*_esd_fortnight_shares_lite.csv` | CSV (`;`) | `calculate`: Compact fortnight $\beta_i$ % matrix with CUPS (`cups`, `use`) on the Y axis and fortnights (`01-1`..`12-2`) on the X axis. |
| `*_esd_hourly_shares.csv` | CSV (`;`) | `calculate`: Full hourly series recording consumption, generation, shares (1% active floor) and integer Solar Efficiency Index (`0`–`100`). |

### 7.1 Step-by-Step Spanish DSO Filing Checklist (RD 244/2019 & Orden TED/1247/2021)

Once `.output/` deliverables are generated, follow these six steps to make your community shares legally active:

1. **Audit Data Health First (`esd doctor`):** Confirm zero blocking errors and review any outage or `[Inc]` flags before relying on annual totals.
2. **Choose Regulatory Modality:** Select **monthly fixed/calendar coefficients** (RD 244/2019, `*_esd_monthly_shares_lite.csv`) or **hourly dynamic 24h profiles** (Orden TED/1247/2021, `*_esd_hourly_shares.csv`) depending on what your electricity retailer (*comercializadora*) supports.
3. **Verify Strict 100.00% Sums & Bylaws:** Confirm every filed month/hour sums to exactly `1.0000` (100%) and complies with HOA `min_share`/`max_share` limits in `cups.json`.
4. **Approve the Distribution Agreement (*Acuerdo de Reparto*):** Present `*_esd_interactive_report.html` to the Homeowners Assembly (*Junta de Propietarios*) and record agreement across participating CUPS.
5. **File with DSO / Retailer & Respect the 4-Month Rule:** Submit the signed agreement listing each CUPS and $\beta_i$ to your distributor (*distribuidora*: i-DE, e-distribución, UFD, etc.) via your representative retailer; under RD 244/2019, coefficients can only be updated once every **4 months**.
6. **Verify the First Billed Cycle:** Cross-check the first post-activation invoices for every CUPS to confirm *energía autoconsumida* matches the filed $\beta_i$, and re-run `esd calculate` periodically as seasonal equipment changes.

---

## 8. 🗺️ Code Map & Traceability Reference

| Architecture Layer | Module | Key Classes / Functions | Responsibility |
| :--- | :--- | :--- | :--- |
| **CLI & Commands** | [`src/cli.py`](../src/cli.py) | `init_command`, `doctor_command`, `calculate_command`, `config_command`, `clean_command` | Lazy-loaded 5-command Typer dispatch, `-V`/`-h`, and workflow control. |
| **Application Services** | [`src/services/`](../src/services) | `CalculationService`, `CurationService`, `DoctorService`, `WeatherService` | Business workflow orchestrators decoupling curation & PV optimization from CLI. |
| **Domain Core** | [`src/domain/`](../src/domain) | `SupplyPoint`, `BylawConstraints`, `hare_niemeyer_round`, `classify_month_status`, `EsdError` | Domain models, bylaw bounds, shared rounding/calendar helpers (`rounding.py`, `calendar.py`) & typed exceptions. |
| **Config & Localization** | [`src/config.py`](../src/config.py), [`src/i18n.py`](../src/i18n.py) | `AppConfig`, `load_config`, `t()`, `TRANSLATIONS` | `.esd_config.json` persistence, directory resolution & strict EN/ES namespaces. |
| **Ingestion: Consumption** | [`src/ingestion/consumption.py`](../src/ingestion/consumption.py) | `DatadisConsumptionLoader`, `DatadisValidator` | Pre-validation, recursive `<year>/` discovery, DST conservation & CSV reading. |
| **Ingestion: Generation** | [`src/ingestion/generation.py`](../src/ingestion/generation.py) | `HuaweiGenerationLoader` | Streaming XML + read-only `.xlsx` parsing (PV yield, plant load, DST conservation). |
| **Ingestion: Weather & Audit** | [`src/ingestion/weather.py`](../src/ingestion/weather.py), [`doctor.py`](../src/ingestion/doctor.py) | `OpenMeteoWeatherDownloader`, `WeatherLoader`, `DataDoctor` | Open-Meteo archive downloads, weather CSV parsing & health/gap diagnostics. |
| **Curation & Alignment** | [`src/curation/`](../src/curation), [`aligner.py`](../src/ingestion/aligner.py) | `DataCurator`, `TimeSeriesAligner`, `GenerationDataset`, `ConsumptionDataset`, `CuratedDataset` | DataFrame-backed 3-stage aggregation, primary reconciliation, weather join & `.curated/` export. |
| **Optimization** | [`src/optimization/`](../src/optimization) | `DistributionOptimizer`, `CoefficientsMatrix`, `HourlyProfileMatrix` | Vectorized water-filling solver (HiGHS verified), $1/k_m$, 4-way & Hare-Niemeyer. |
| **Presentation & Export** | [`src/presentation/`](../src/presentation) | `views/`, `story/`, `story_data.py`, `story_report.py`, `html_report.py`, `ReportExporter` | PEP 562 lazy 80-col Rich views, modular storytelling HTML (`story/`) & streaming `.xlsx`/CSV export. |
| **Security & Versioning** | [`src/security.py`](../src/security.py), [`src/version.py`](../src/version.py) | `check_privacy`, `scan_xlsx_file`, `scan_git_history`, `bump` | GDPR CUPS/coords/path/secret scanner and per-commit CalVer manager. |
