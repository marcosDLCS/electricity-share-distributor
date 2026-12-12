# 🧭 5-Minute Guided Tour: Sample Madrid Community

Try `electricity-share-distributor` (`esd`) end-to-end offline using a 100% synthetic, GDPR-safe residential homeowners association (*comunidad de propietarios*) in Madrid (`40.4168, -3.7038`).

---

## 🏢 Meet the Synthetic Community (2,472 Hours)

This compact dataset covers four calendar slices across two years — **January 2025**, **January 2026**, **July 2026**, and **partial August 2026 (days 1–10)** — giving you multi-year Year-over-Year comparisons, sharp winter-vs-summer seasonal shifts, an incomplete month, and one intentional inverter failure:

| Facility (`use`) | Synthetic CUPS | Config Role & Bylaws | Physical Behavior |
| :--- | :--- | :--- | :--- |
| **Aerotermia** | `ES0021000000000001AA` | `primary: true`, Madrid coords | Heavy winter heating; mild summer DHW; wired behind inverter ("fake zeros") |
| **Piscina** | `ES0021000000000002BB` | Standard | Idle in winter (`0.22 kWh/h`); heavy daytime filtration in summer (`~6.8 kWh/h`) |
| **Garaje** | `ES0021000000000003CC` | `min_share: 0.05` (5% bylaw floor) | Steady 24/7 ventilation & lighting (`~1.9 kWh/h`, rush-hour bumps) |
| **Alumbrado** | `ES0021000000000004DD` | Standard | Dusk-to-dawn corridor lighting (`1.45 kWh/h` night, `0.16 kWh/h` day) |

- **Planted Anomaly:** From **July 10 through July 12, 2026**, rooftop solar production drops to **0.0 kWh** for **72 daytime/full-day hours** (**81 consecutive zero-PV hours** including adjacent nights) under clear Madrid summer skies while DATADIS keeps recording real Aerotermia demand.

---

## Step 1 — Seed the Demo Workspace (`10 sec`)

```bash
esd init --demo
```

- Populates `.input/` with the 4 DATADIS CSVs, `demo_plant_2025_2026.xlsx`, cached Open-Meteo `2025`/`2026` weather CSVs (so no internet access is required), and `cups.json`.
- Saves Madrid coordinates `(40.4168, -3.7038)` in `.esd_config.json`.
- **Safety guard:** Refuses to run if `.input/consumption/` or `.input/generation/` already contains real non-demo files.

---

## Step 2 — Run Pre-Flight Health Audit (`15 sec`)

```bash
esd doctor
```

What to look for in the diagnostic output:
1. **Summary Banner:** Shows `4 supply points`, `2,472 h` common overlap (`2025-01-01 ➔ 2026-08-10`), and **`Ready to Calculate: Yes`**.
2. **Primary Meter Zero Ratio (`21.4%`):** Notice `ES0021000000000001AA (Aerotermia) ★` has 21.4% zero readings because behind-the-meter solar covers its load at midday — these "fake zeros" will be reconciled automatically in Step 3.
3. **Expected Sample Gaps:** Four `⚠ WARN` gap intervals appear between January 2025, January 2026, and July 2026 because intervening months are omitted to keep this demo fast and compact.
4. **Spotting the Planted Outage (`💡 Actionable Diagnostic Insights`):** Look at the bullet on `Huawei PV Generation`:
   > `1 inverter telemetry outage(s) detected (>=48h zero generation, 81h total).`
   That catches the July 10–12 inverter dropout before any financial decisions are made.

---

## Step 3 — Run Unified Analytics & Solar Optimization (`30 sec`)

```bash
esd calculate
```

Here is how to read all **5 sections** printed in the 80-column terminal:

1. **⚡ Collective Self-Consumption Community Summary:**
   - **PV Generation:** `8,966.21 kWh` | **Community Demand:** `17,461.04 kWh` (`9,231.35 kWh` during solar hours).
   - **Total Self-Consumed:** `6,518.48 kWh` (**72.7%** of PV used on-site, raising solar coverage to **37.3%** vs. **2,985.59 kWh** physical self-consumption before collective sharing).
   - Inspect `.curated/esd.csv` to verify both safeguards in action:
     - On `2026-07-05 12:00` (sunny normal day): raw DATADIS is `0,0`, reconciled up to `1,994 kWh` (`reconciled=True`).
     - On `2026-07-10 12:00` (during the dropout): `generation=0,0`, and the **Zero-Dropout Guard** preserves positive DATADIS demand (`1,932 kWh`, `reconciled=False`).

2. **⚡ Monthly Community Consumption (2-Year YoY Table):**
   - Compares **January 2025 (`9,769.2 kWh`)** vs. **January 2026 (`9,218.0 kWh`)**, reporting **`-5.6%`** due to a slightly milder 2026 winter.
   - Missing months render cleanly as `-`, and **August 2026 (`1,943.3 kWh*`)** carries the **`*` incomplete-month badge** (excluded from `%` comparisons).

3. **🌞 Monthly PV Generation (2-Year YoY Table):**
   - Shows `1,662.3 kWh` in Jan (`0.0%` YoY), `5,391.4 kWh` in Jul, and **`1,912.5 kWh*`** in partial Aug (`complete_month=False` inside `*_esd_monthly_generation.csv`).

4. **📅 Suggested Electricity Distribution Share Matrix ($\beta_i$ %):**
   - **Winter (`Jan`):** `…00000001AA` (**Aerotermia**) captures **93%**, **Garaje** holds its **`5%` bylaw floor** (`min_share: 0.05`), while **Piscina** and **Alumbrado** stay at **1%** each.
   - **Summer (`Jul` / `Aug`):** **Piscina** surges to **47%** for daytime filtration, **Aerotermia** drops to **27%**, **Garaje** takes **24%**, and **Alumbrado** takes **2%**.
   - Months without historical observations show **`—`**, and every active column sums strictly to **100%** via Hare-Niemeyer rounding.

5. **✔ Generated Files (`.output/`):**
   - Lists the **8 timestamped deliverables** (7 CSVs covering monthly, fortnight, and 24h schedules plus the standalone HTML narrative report).

---

## Step 4 — Explore the 6 Chapters of the HTML Report (`3 min`)

Open `.output/*_esd_interactive_report.html` in any browser and review its 6 chapters:

1. **Chapter 1 — Executive Summary & Seasonal Movers:** Highlights the winter-vs-summer leader swap (`Aerotermia` peaking in Jan vs. `Piscina` surging in Jul) and provides the 4-column active CUPS directory.
2. **Chapter 2 — Community Consumption & Facility Breakdown:** Visualizes each facility's share of total demand and separates steady `Garaje` baseload from seasonal thermal/pool loads.
3. **Chapter 3 — Solar PV Generation, Weather & SEI:** Combines monthly/daily solar yield, clear-vs-cloudy WMO day types (`Open-Meteo`), and the Solar Efficiency Index — look at **July 10–12**, where zero PV yield coincides with clear `cloud_cover: 6%` weather, making the inverter dropout immediately obvious.
4. **Chapter 4 — 24-Hour Diurnal Load & PV Alignment:** Displays hourly profiles from dawn to dusk under **Orden TED/1247/2021**, showing why `Alumbrado` (night-peaking) needs minimal midday PV while daytime `Aerotermia` and `Piscina` align with solar peak hours.
5. **Chapter 5 — Optimal $\beta_i$ Allocation & Self-Consumption Gain:** Walks through the 4-way progression from physical primary baseline (`2,985.59 kWh`) to monthly (`6,518.48 kWh`), fortnight (`6,518.40 kWh`), and dynamic hourly (`6,789.27 kWh`) collective self-consumption.
6. **Chapter 6 — Methodology & 12-Term Neighbor Glossary:** Plain-language definitions of CUPS, $\beta_i$, Hare-Niemeyer rounding, RD 244/2019, and Orden TED/1247/2021 ready for HOA General Assemblies (*Juntas de Propietarios*).

---

> 💡 **Ready for your real community?** Run `esd clean --force`, replace `.input/` with your building's DATADIS CSVs, Huawei Excel report, and `cups.json`, and see [GUIDE_EN.md](../../docs/GUIDE_EN.md) or [GUIDE_ES.md](../../docs/GUIDE_ES.md) for the DSO filing checklist.
