# ☀️ Electricity Share Distributor (`esd`)

> Unified Python CLI for residential community energy analytics (*comunidades de propietarios*) and optimal photovoltaic self-consumption distribution coefficients ($\beta_i$) in Spain under **Real Decreto 244/2019** & **Orden TED/1247/2021**.

[![Python](https://img.shields.io/badge/Python-3.14+-3776AB?style=flat&logo=python&logoColor=white)](https://www.python.org/)
[![Version](https://img.shields.io/badge/version-2026.12.022-blue.svg)](pyproject.toml)
[![CLI Framework](https://img.shields.io/badge/CLI-Typer-009688?style=flat)](https://typer.tiangolo.com/)
[![Terminal UI](https://img.shields.io/badge/UI-Rich-E9573F?style=flat)](https://rich.readthedocs.io/)
[![Optimization](https://img.shields.io/badge/Solver-Water--Filling%20%2B%20HiGHS-00599C?style=flat)](https://scipy.org/)
[![Code Style: Ruff](https://img.shields.io/badge/Code%20Style-Ruff-000000?style=flat&logo=ruff&logoColor=white)](https://astral.sh/ruff)
[![Pre-commit](https://img.shields.io/badge/Pre--commit-Enabled-brightgreen?style=flat&logo=pre-commit&logoColor=white)](https://pre-commit.com/)
[![License: MIT](https://img.shields.io/badge/License-MIT-green?style=flat)](LICENSE)

`electricity-share-distributor` (`esd`) analyzes shared common-service contracts in Spanish homeowners associations (aerothermal heating, pools, garages, lighting, elevators) and computes legal 100%-sum collective solar coefficients ($\beta_i$). It is **not** meant for splitting bills among private domestic apartments.

📚 **Documentation & Guides:**
- [🇬🇧 Practical & Technical Guide (English)](docs/GUIDE_EN.md) — walkthroughs, math, heuristics & DSO checklist
- [🇪🇸 Guía Práctica y Técnica (Español)](docs/GUIDE_ES.md) — casos prácticos, heurísticas y trámite distribuidora
- [🧭 5-Minute Interactive Demo Tour](examples/sample_community/TOUR.md) — offline synthetic Madrid sample dataset
- [📋 Project Improvement Backlog](BACKLOG.md) | [🤖 Agent Guide](AGENTS.md)

---

## ⚡ Quick Start

### 1. Install
```bash
git clone https://github.com/marcosDLCS/electricity-share-distributor.git
cd electricity-share-distributor
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
```

### 2. Try the 5-Minute Synthetic Demo (Offline, GDPR-Safe)
Experience `esd` immediately with 4 synthetic Madrid supply points (`Aerotermia`, `Piscina`, `Garaje`, `Alumbrado`), cached weather, and an intentional July inverter outage:
```bash
esd init --demo     # Load synthetic Madrid dataset (refuses to overwrite real files)
esd doctor          # Spot gaps & the planted >=48h July inverter dropout
esd calculate       # Optimize shares & inspect 8 deliverables in .output/
```
Follow the step-by-step commentary in the [5-Minute Demo Tour](examples/sample_community/TOUR.md).

### 3. Run on Your Real Community Data
```bash
esd init [--lang en|es] [--precision 0|1|2]
# Place DATADIS CSVs in .input/consumption/, Huawei .xlsx in .input/generation/,
# and define shared facilities in .input/cups/cups.json
esd doctor          # Pre-flight health audit (works consumption-only too)
esd calculate       # Auto-curate + fetch Open-Meteo weather + export 8 files
```

```json
[
  {"cups": "ES0021000000000001AA", "use": "Aerotermia", "primary": true, "latitude": 40.4168, "longitude": -3.7038},
  {"cups": "ES0021000000000002BB", "use": "Garaje", "min_share": 0.05, "max_share": 0.40}
]
```

---

## 🚀 Key Capabilities

- **📥 Multi-Source Ingestion & Fake-Zero Reconciliation:** Validates flat or `<year>/` DATADIS CSVs (`DatadisValidator`), streams Huawei `.xlsx` generation reports, downloads Open-Meteo weather archives, and recovers behind-the-meter primary consumption ($\max(C_{\text{DATADIS}}, C_{\text{inverter}})$) while conserving 25h autumn DST intervals.
- **🧮 Exact Regulatory Optimization:** Solves RD 244/2019 monthly and fortnight (24 half-month) models plus Orden TED/1247/2021 24h diurnal profiles via vectorized water-filling (cross-verified against SciPy HiGHS), `min_share`/`max_share` bylaws, Hare-Niemeyer 100% rounding, and per-month $1/k_m$ calendar scaling.
- **📊 80-Column Accessible Rich UI & 8 Deliverables:** Clears `.output/` cleanly on each full run, renders an overview panel, 2-year monthly YoY tables (`*` incomplete, `-` missing), human-readable `Facility` matrix with CUPS reference caption, full `--plain` / `NO_COLOR` / `TERM=dumb` ASCII support, and exports **7 CSVs + a WCAG 2.1 AA assembly-ready 7-chapter HTML report**.

See [GUIDE_EN.md](docs/GUIDE_EN.md) or [GUIDE_ES.md](docs/GUIDE_ES.md) for mathematical derivations, the 3-stage Medallion `.curated/` schema, anomaly troubleshooting, and the DSO filing checklist.

---

## 📖 Command Overview

Bare `esd` displays the Rich workflow overview, `-V`/`--version` shows active CalVer metadata, and `-h`/`--help` prints usage. Persistent paths, coordinates, language, and precision live in `.esd_config.json`.

| Command | Key Options | Purpose |
| :--- | :--- | :--- |
| `esd init` | `-l/--lang`, `-p/--precision`, `--demo`, `--plain` | Initialize `.input/`, `.curated/`, `.output/`, `.esd_config.json`, or load synthetic demo data |
| `esd doctor` | `-v/--verbose`, `-l/--lang`, `--plain` | Audit DATADIS CSVs, inverter `.xlsx`, weather coverage, outages (`>=48h`), and overlap |
| `esd calculate` | `-r/--refresh`, `--curate-only`, `--plain` | Auto-curate, fetch weather, optimize shares, and export 8 deliverables (or styled `.xlsx` only) |
| `esd config` | `-l`, `-p`, `--latitude/--longitude`, `-c/-g/-w/-u/-o/-C` | Inspect or update persistent language, precision, coordinates, and folder/`cups.json` paths |
| `esd clean` | `-f/--force`, `-l/--lang` | Remove generated artifacts from `.output/`, `.curated/`, and `.input/weather/` |

### Output Deliverables (`.output/`)
- `*_esd_interactive_report.html` — Assembly-ready WCAG 2.1 AA 7-chapter EN/ES narrative featuring a dedicated emissions & environmental benchmarks section, synced crosshairs, collapsible chart data tables, keyboard nav, A4 print layout & Light/Dark/High-Contrast themes.
- `*_esd_monthly_shares.csv` & `*_esd_monthly_shares_lite.csv` — RD 244/2019 monthly balances and compact $\beta_i$ % matrix (`01`..`12`).
- `*_esd_fortnight_shares.csv`, `*_esd_fortnight_shares_lite.csv`, `*_esd_monthly_generation.csv` & `*_esd_fortnight_generation.csv` — Half-month (`01-1`..`12-2`) allocations and PV generation completeness summaries.
- `*_esd_hourly_shares.csv` — Orden TED/1247/2021 hourly shares (1% night floor) and Solar Efficiency Index (`0`–`100`).

---

## 🖥️ Terminal Output Preview

```text
╭────────────── ⚡ COLLECTIVE SELF-CONSUMPTION COMMUNITY SUMMARY ──────────────╮
│  🌞 Total PV Generation   ⚡ Total Community       🏆 Total Self-Consumed    │
│  8,966.21 kWh             Demand: 17,461.04 kWh    6,518.48 kWh (72.7% SC)   │
╰──────────────────────────────────────────────────────────────────────────────╯
          📅 Suggested Electricity Distribution Share Matrix (β_i %)
╭────────────┬────┬────┬────┬────┬────┬────┬────┬────┬────┬────┬────┬────┬────╮
│Facility    │ Jan│ Feb│ Mar│ Apr│ May│ Jun│ Jul│ Aug│ Sep│ Oct│ Nov│ Dec│ Avg│
│Aerotermia  │ 93%│   —│   —│   —│   —│   —│ 27%│ 27%│   —│   —│   —│   —│ 39%│
│Piscina     │  1%│   —│   —│   —│   —│   —│ 47%│ 47%│   —│   —│   —│   —│ 38%│
│Garaje      │  5%│   —│   —│   —│   —│   —│ 24%│ 24%│   —│   —│   —│   —│ 20%│
│Alumbrado   │  1%│   —│   —│   —│   —│   —│  2%│  2%│   —│   —│   —│   —│  2%│
│TOTAL       │100%│   —│   —│   —│   —│   —│100%│100%│   —│   —│   —│   —│100%│
╰────────────┴────┴────┴────┴────┴────┴────┴────┴────┴────┴────┴────┴────┴────╯
 CUPS Ref: Aerotermia (…00000001AA) • Piscina (…00000002BB) • Garaje (…00000003CC) • …
```

---

## 🧪 Testing & Quality

```bash
.venv/bin/pytest -q
.venv/bin/ruff check . && .venv/bin/ruff format --check .
pre-commit run --all-files
```

---

## 🔒 Security & GDPR Privacy

Real CUPS and hourly consumption curves are protected personal data under EU **GDPR (2016/679)** and Spanish **LOPDGDD (3/2018)**. Real data folders (`.input/`, `.curated/`, `.output/`) stay Git-ignored, documentation uses exclusively synthetic `ES00210000000000XXYY` identifiers, and CI/pre-commit enforce automated audits:

```bash
python3 -m src.security                # Audit workspace files and full git history
python3 -m src.security --staged       # Audit staged changes before commit
python3 -m src.security --scan <path>  # Audit a specific file or directory
```

---

## 🤝 Contributing & License

Contributions are welcome — see [CONTRIBUTING.md](CONTRIBUTING.md) and [BACKLOG.md](BACKLOG.md). Licensed under the **MIT License** ([LICENSE](LICENSE)).
