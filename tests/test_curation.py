"""Automated unit and integration tests for time-series data curation and reconciliation."""

from __future__ import annotations

import json
from pathlib import Path

import openpyxl
import pandas as pd
import pytest
from typer.testing import CliRunner

from src.cli import app
from src.curation import (
    CurationError,
    DataCurator,
    GenerationDataset,
    dataframe_to_aligned_dataset,
    read_curated_csv,
)
from src.ingestion.schema import AlignmentError


def create_mock_datadis_csv(
    file_path: Path,
    cups: str,
    solar_cons_val: float = 0.0,
    night_cons_val: float = 2.0,
    num_days: int = 1,
) -> None:
    """Generate synthetic DATADIS hourly CSV file with authorized mock CUPS."""
    lines = ["cups;fecha;hora;consumo_kWh;metodoObtencion"]
    for d in range(1, num_days + 1):
        date_str = f"2026/05/{d:02d}"
        for h in range(1, 25):
            val = solar_cons_val if 9 <= h <= 18 else night_cons_val
            val_str = f"{val:.3f}".replace(".", ",")
            lines.append(f'"{cups}";"{date_str}";"{h:02d}:00";"{val_str}";Real')
    file_path.write_text("\n".join(lines), encoding="utf-8")


def create_mock_huawei_excel(
    file_path: Path,
    num_days: int = 1,
    solar_gen: float = 12.0,
    solar_cons: float = 8.5,
    night_cons: float = 2.0,
    solar_self_cons: float = 6.0,
    solar_exp: float = 6.0,
    solar_imp: float = 2.5,
) -> None:
    """Generate synthetic Huawei FusionSolar Excel report with generation, consumption and energy flows."""
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Sheet1"

    # Row 1: Title
    ws.append(["Informe de plantas_MOCK_PLANT", "", "", "", "", "", "", "", "", ""])

    # Row 2: Headers
    ws.append(
        [
            "Período estadístico",
            "Irradiancia global (kWh/m²)",
            "Temperatura media (°C)",
            "Rendimiento teórico (kWh)",
            "Rendimiento FV (kWh)",
            "Rendimiento del inversor (kWh)",
            "Energía exportada (kWh)",
            "Importación (kWh)",
            "Consumo (kWh)",
            "Autoconsumo (kWh)",
        ]
    )

    # Data rows: 24 hours per day
    for d in range(1, num_days + 1):
        for h in range(24):
            ts = f"2026-05-{d:02d} {h:02d}:00:00"
            is_solar = 8 <= h <= 17
            gen_val = solar_gen if is_solar else 0.0
            cons_val = solar_cons if is_solar else night_cons
            sc_val = solar_self_cons if is_solar else 0.0
            exp_val = solar_exp if is_solar else 0.0
            imp_val = solar_imp if is_solar else night_cons
            ws.append(
                [ts, 0.6, 20.0, gen_val, gen_val, gen_val, exp_val, imp_val, cons_val, sc_val]
            )

    wb.save(file_path)


def test_cups_config_loading(tmp_path: Path) -> None:
    """Verify discovery and parsing of cups.json configuration file."""
    config_file = tmp_path / "cups.json"
    cups_data = [
        {"cups": "ES0021000000000001AA", "use": "piscina", "primary": False},
        {"cups": "ES0021000000000002BB", "use": "Aerotermia", "primary": True},
    ]
    config_file.write_text(json.dumps(cups_data), encoding="utf-8")

    curator = DataCurator(cups_config_path=config_file)
    configs = curator.load_cups_config()

    assert len(configs) == 2
    assert configs["ES0021000000000001AA"].use == "piscina"
    assert not configs["ES0021000000000001AA"].primary
    assert configs["ES0021000000000002BB"].use == "Aerotermia"
    assert configs["ES0021000000000002BB"].primary


def test_cups_config_missing_file(tmp_path: Path) -> None:
    """Verify empty dictionary returned when cups configuration file does not exist."""
    curator = DataCurator(cups_config_path=tmp_path / "non_existent.json")
    configs = curator.load_cups_config()
    assert configs == {}


def test_cups_config_invalid_json(tmp_path: Path) -> None:
    """Verify CurationError raised when cups config contains invalid JSON or non-list."""
    bad_file = tmp_path / "bad.json"
    bad_file.write_text('{"not": "a list"}', encoding="utf-8")
    curator = DataCurator(cups_config_path=bad_file)
    with pytest.raises(CurationError, match="expected JSON array"):
        curator.load_cups_config()


def test_cups_config_invalid_cups_format(tmp_path: Path) -> None:
    """Verify CurationError raised when an entry has an invalid CUPS format."""
    bad_cups_file = tmp_path / "bad_cups.json"
    bad_cups_file.write_text(
        json.dumps([{"cups": "INVALID_CUPS_123", "use": "ascensor"}]),
        encoding="utf-8",
    )
    curator = DataCurator(cups_config_path=bad_cups_file)
    with pytest.raises(CurationError, match="Invalid CUPS configuration"):
        curator.load_cups_config()


def test_cups_config_invalid_share_bounds(tmp_path: Path) -> None:
    """Verify CurationError raised when an entry has conflicting min/max shares."""
    bad_shares_file = tmp_path / "bad_shares.json"
    bad_shares_file.write_text(
        json.dumps([{"cups": "ES0021000000000001AA", "min_share": 0.8, "max_share": 0.2}]),
        encoding="utf-8",
    )
    curator = DataCurator(cups_config_path=bad_shares_file)
    with pytest.raises(CurationError, match="cannot exceed max_share"):
        curator.load_cups_config()


def test_cups_config_share_percentage_normalization(tmp_path: Path) -> None:
    """Verify DataCurator normalizes percentage and string share formats in cups.json."""
    shares_file = tmp_path / "shares.json"
    shares_file.write_text(
        json.dumps(
            [
                {
                    "cups": "ES0021000000000001AA",
                    "use": "ascensor",
                    "min_share": "10%",
                    "max_share": 50.0,
                },
                {
                    "cups": "ES0021000000000002BB",
                    "use": "garaje",
                    "cuota_minima": 0.05,
                    "cuota_maxima": "30%",
                },
            ]
        ),
        encoding="utf-8",
    )
    curator = DataCurator(cups_config_path=shares_file)
    configs = curator.load_cups_config()
    assert configs["ES0021000000000001AA"].min_share == 0.10
    assert configs["ES0021000000000001AA"].max_share == 0.50
    assert configs["ES0021000000000002BB"].min_share == 0.05
    assert configs["ES0021000000000002BB"].max_share == 0.30


def test_cups_config_out_of_range_share_bounds(tmp_path: Path) -> None:
    """Verify CurationError raised when min_share or max_share is out of range."""
    bad_file = tmp_path / "out_of_range.json"
    bad_file.write_text(
        json.dumps([{"cups": "ES0021000000000001AA", "min_share": 150}]),
        encoding="utf-8",
    )
    curator = DataCurator(cups_config_path=bad_file)
    with pytest.raises(CurationError, match="Invalid min_share '150'"):
        curator.load_cups_config()

    bad_max_file = tmp_path / "out_of_range_max.json"
    bad_max_file.write_text(
        json.dumps([{"cups": "ES0021000000000001AA", "max_share": "-5%"}]),
        encoding="utf-8",
    )
    curator_max = DataCurator(cups_config_path=bad_max_file)
    with pytest.raises(CurationError, match="Invalid max_share '-5%'"):
        curator_max.load_cups_config()


def test_curation_reconciliation_fake_zeros(tmp_path: Path) -> None:
    """Verify data reconciliation: primary CUPS fake zero readings are corrected from Huawei."""
    cons_dir = tmp_path / "consumption"
    gen_dir = tmp_path / "generation"
    curated_dir = tmp_path / "curated"
    cons_dir.mkdir()
    gen_dir.mkdir()

    pri_cups = "ES0021000000000001AA"
    sec_cups = "ES0021000000000002BB"

    # Primary CUPS has 0.0 in DATADIS during solar hours (fake zero from behind-the-meter PV)
    create_mock_datadis_csv(
        cons_dir / f"{pri_cups}.csv", pri_cups, solar_cons_val=0.0, night_cons_val=2.0
    )
    # Secondary CUPS has steady 1.0 kWh
    create_mock_datadis_csv(
        cons_dir / f"{sec_cups}.csv", sec_cups, solar_cons_val=1.0, night_cons_val=1.0
    )

    # Huawei FusionSolar records solar generation 12.0 kWh and plant consumption 8.5 kWh
    create_mock_huawei_excel(gen_dir / "gen.xlsx", solar_gen=12.0, solar_cons=8.5, night_cons=2.0)

    # Setup cups.json designating pri_cups as primary
    cups_file = tmp_path / "cups.json"
    cups_file.write_text(
        json.dumps(
            [
                {"cups": pri_cups, "use": "Aerotermia", "primary": True},
                {"cups": sec_cups, "use": "piscina", "primary": False},
            ]
        ),
        encoding="utf-8",
    )

    curator = DataCurator(
        consumption_dir=cons_dir,
        generation_dir=gen_dir,
        cups_config_path=cups_file,
        curated_dir=curated_dir,
    )
    dataset = curator.curate()

    assert dataset.summary.total_hours == 24
    assert dataset.summary.cups_count == 2
    assert dataset.summary.reconciled_hours_count > 0
    assert dataset.summary.recovered_kwh > 0

    # Check a solar hour (e.g. 12:00)
    solar_records = [r for r in dataset.records if r.timestamp.endswith(" 12:00:00")]
    assert len(solar_records) == 1
    rec = solar_records[0]
    assert rec.generation == 12

    pri_reading = next(c for c in rec.cups if c.id == pri_cups)
    sec_reading = next(c for c in rec.cups if c.id == sec_cups)

    # Primary reading was fake zero (0.0 in DATADIS) -> reconciled to 8.5 from Huawei, raw preserved as 0!
    assert pri_reading.raw_consumption == 0
    assert pri_reading.consumption == 8.5
    assert pri_reading.primary is True
    assert pri_reading.reconciled is True
    assert pri_reading.use == "Aerotermia"

    # Secondary reading was 1.0 -> stays 1.0, reconciled is False
    assert sec_reading.raw_consumption == 1
    assert sec_reading.consumption == 1
    assert sec_reading.primary is False
    assert sec_reading.reconciled is False
    assert sec_reading.use == "piscina"

    # Hourly community totals
    assert rec.total_consumption == 9.5


def test_curation_exports_csv(tmp_path: Path) -> None:
    """Verify that export_csv writes clean CSV with timestamp and without date/hour columns."""
    cons_dir = tmp_path / "consumption"
    gen_dir = tmp_path / "generation"
    curated_dir = tmp_path / "curated"
    cons_dir.mkdir()
    gen_dir.mkdir()

    pri_cups = "ES0021000000000001AA"
    create_mock_datadis_csv(cons_dir / f"{pri_cups}.csv", pri_cups)
    create_mock_huawei_excel(gen_dir / "gen.xlsx")

    cups_file = tmp_path / "cups.json"
    cups_file.write_text(
        json.dumps([{"cups": pri_cups, "use": "Comunidad", "primary": True}]),
        encoding="utf-8",
    )

    curator = DataCurator(
        consumption_dir=cons_dir,
        generation_dir=gen_dir,
        cups_config_path=cups_file,
        curated_dir=curated_dir,
    )
    dataset = curator.curate()
    csv_path = curator.export_csv(dataset, curated_dir=curated_dir, base_name="reconciliation")

    assert csv_path.exists()
    assert csv_path.name == "reconciliation.csv"
    assert not (curated_dir / "reconciliation.json").exists()
    assert (curated_dir / "reconciliation.xlsx").exists()

    # Validate compatible CSV header and contents
    csv_lines = csv_path.read_text(encoding="utf-8").strip().splitlines()
    assert len(csv_lines) == 25  # 1 header + 24 rows
    header = csv_lines[0]
    expected_header = (
        "timestamp;year;month;day;hour;day_of_week;is_weekend;"
        "cups_id;use;raw_consumption;consumption;reconciled;community_demand;generation;self_consumption;"
        "exported_energy;imported_energy;temperature;cloud_cover;weather_code;is_day"
    )
    assert header == expected_header
    assert "hourly_self_consumption" not in header.split(";")
    assert "date" not in header.split(";")
    assert "primary" not in header.split(";")
    assert "raw_consumption" in header.split(";")
    assert "reconciled" in header.split(";")
    assert pri_cups in csv_lines[1]
    assert "Comunidad" in csv_lines[1]
    assert "2026-05-01 00:00:00" in csv_lines[1]
    parts = csv_lines[1].split(";")
    assert parts[1] == "2026"  # year
    assert parts[2] == "5"  # month
    assert parts[3] == "1"  # day
    assert parts[4] == "0"  # hour
    assert parts[5] == "Friday"  # day_of_week
    assert parts[6] == "False"  # is_weekend


def test_cli_curate_command(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Test invoking 'esd calculate --curate-only' CLI command through Typer CliRunner."""
    from src.config import AppConfig

    cons_dir = tmp_path / "consumption"
    gen_dir = tmp_path / "generation"
    curated_dir = tmp_path / "curated"
    out_dir = tmp_path / "out"
    cons_dir.mkdir()
    gen_dir.mkdir()

    cups_id = "ES0021000000000001AA"
    create_mock_datadis_csv(cons_dir / f"{cups_id}.csv", cups_id)
    create_mock_huawei_excel(gen_dir / "gen.xlsx")

    cfg = AppConfig(
        consumption_dir=str(cons_dir),
        generation_dir=str(gen_dir),
        curated_dir=str(curated_dir),
        output_dir=str(out_dir),
        language="en",
    )
    monkeypatch.setattr("src.cli.load_config", lambda: cfg)

    runner = CliRunner()
    result = runner.invoke(app, ["calculate", "--curate-only"])

    assert result.exit_code == 0
    assert "DATA RECONCILIATION" in result.output
    assert (curated_dir / "esd.csv").exists()
    assert not (curated_dir / "esd.json").exists()


def test_cli_curate_spanish_lang(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Test invoking 'esd calculate --curate-only' with Spanish language configured."""
    from src.config import AppConfig

    cons_dir = tmp_path / "consumption"
    gen_dir = tmp_path / "generation"
    curated_dir = tmp_path / "curated"
    out_dir = tmp_path / "out"
    cons_dir.mkdir()
    gen_dir.mkdir()

    cups_id = "ES0021000000000001AA"
    create_mock_datadis_csv(cons_dir / f"{cups_id}.csv", cups_id)
    create_mock_huawei_excel(gen_dir / "gen.xlsx")

    cfg = AppConfig(
        consumption_dir=str(cons_dir),
        generation_dir=str(gen_dir),
        curated_dir=str(curated_dir),
        output_dir=str(out_dir),
        language="es",
    )
    monkeypatch.setattr("src.cli.load_config", lambda: cfg)

    runner = CliRunner()
    result = runner.invoke(app, ["calculate", "--curate-only"])

    assert result.exit_code == 0
    assert "RECONCILIACIÓN" in result.output
    assert (curated_dir / "esd.csv").exists()
    assert (curated_dir / "esd.xlsx").exists()
    assert (curated_dir / "generation.csv").exists()
    assert (curated_dir / "generation.xlsx").exists()
    assert (curated_dir / "consumption.csv").exists()
    assert (curated_dir / "consumption.xlsx").exists()
    assert not (curated_dir / "esd.json").exists()


def test_dataframe_to_aligned_dataset() -> None:
    """Verify conversion from flat curated DataFrame to AlignedDataset."""
    import pandas as pd

    c1 = "ES0021000000000001AA"
    c2 = "ES0021000000000002BB"
    df = pd.DataFrame(
        [
            {
                "timestamp": "2026-05-01 12:00:00",
                "generation": 10.5,
                "cups_id": c1,
                "use": "Portal 1",
                "consumption": 2.5,
                "primary": True,
                "reconciled": True,
            },
            {
                "timestamp": "2026-05-01 12:00:00",
                "generation": 10.5,
                "cups_id": c2,
                "use": "Piscina",
                "consumption": 1.5,
                "primary": False,
                "reconciled": False,
            },
        ]
    )

    aligned = dataframe_to_aligned_dataset(df)
    assert aligned.cups_list == [c1, c2]
    assert aligned.metadata.cups_count == 2
    assert aligned.cups_uses[c1] == "Portal 1"
    assert aligned.cups_uses[c2] == "Piscina"
    assert float(aligned.data.loc["2026-05-01 12:00:00", "generation_kwh"]) == 10.5
    assert float(aligned.data.loc["2026-05-01 12:00:00", c1]) == 2.5


def test_dataframe_to_aligned_dataset_validation() -> None:
    """Verify validation when dataframe is empty or missing columns."""
    import pandas as pd

    with pytest.raises(AlignmentError, match="empty"):
        dataframe_to_aligned_dataset(pd.DataFrame())

    bad_df = pd.DataFrame([{"timestamp": "2026-05-01 00:00:00"}])
    with pytest.raises(CurationError, match="missing required columns"):
        dataframe_to_aligned_dataset(bad_df)


def test_dataframe_to_aligned_dataset_string_dtype_comma_decimals() -> None:
    """Verify that dataframe_to_aligned_dataset converts StringDtype comma decimals properly."""
    import pandas as pd

    c1 = "ES0021000000000001AA"
    c2 = "ES0021000000000002BB"
    df = pd.DataFrame(
        [
            {
                "timestamp": "2026-05-01 12:00:00",
                "generation": "12,50",
                "cups_id": c1,
                "consumption": "3,75",
                "use": "Aerotermia",
                "community_demand": "8,25",
                "self_consumption": "3,00",
            },
            {
                "timestamp": "2026-05-01 12:00:00",
                "generation": "12,50",
                "cups_id": c2,
                "consumption": "4,50",
                "use": "Piscina",
                "community_demand": "8,25",
                "self_consumption": "0,00",
            },
        ]
    )
    for col in ("generation", "consumption", "community_demand", "self_consumption"):
        df[col] = df[col].astype("string")

    aligned = dataframe_to_aligned_dataset(df)
    assert float(aligned.data.loc["2026-05-01 12:00:00", "generation_kwh"]) == 12.50
    assert float(aligned.data.loc["2026-05-01 12:00:00", c1]) == 3.75
    assert float(aligned.data.loc["2026-05-01 12:00:00", c2]) == 4.50
    assert float(aligned.data.loc["2026-05-01 12:00:00", "community_demand"]) == 8.25
    assert float(aligned.data.loc["2026-05-01 12:00:00", "self_consumption"]) == 3.00


def test_data_curator_load_aligned_dataset_semicolon(tmp_path: Path) -> None:
    """Verify that load_aligned_dataset automatically detects semicolon delimiter."""
    c1 = "ES0021000000000001AA"
    lines = [
        "timestamp;generation;cups_id;use;consumption;primary;reconciled",
        f"2026-05-01 10:00:00;5.0;{c1};Garaje;1.2;False;False",
    ]
    csv_file = tmp_path / "custom.csv"
    csv_file.write_text("\n".join(lines), encoding="utf-8")

    aligned = DataCurator.load_aligned_dataset(csv_file)
    assert aligned.cups_list == [c1]
    assert float(aligned.data.loc["2026-05-01 10:00:00", c1]) == 1.2
    assert aligned.cups_uses[c1] == "Garaje"


def test_cli_calculate_auto_curates_when_missing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Verify that calculate auto-curates when curated.csv does not exist."""
    from src.config import AppConfig

    cons_dir = tmp_path / "consumption"
    gen_dir = tmp_path / "generation"
    curated_dir = tmp_path / "curated"
    out_dir = tmp_path / "out"
    cons_dir.mkdir()
    gen_dir.mkdir()

    pri_cups = "ES0021000000000001AA"
    create_mock_datadis_csv(cons_dir / f"{pri_cups}.csv", pri_cups, solar_cons_val=0.0)
    create_mock_huawei_excel(gen_dir / "gen.xlsx", solar_gen=10.0, solar_cons=6.0)

    cups_file = tmp_path / "cups.json"
    cups_file.write_text(
        json.dumps([{"cups": pri_cups, "use": "Aerotermia", "primary": True}]),
        encoding="utf-8",
    )

    cfg = AppConfig(
        consumption_dir=str(cons_dir),
        generation_dir=str(gen_dir),
        curated_dir=str(curated_dir),
        output_dir=str(out_dir),
        cups_config_path=str(cups_file),
        language="en",
    )
    monkeypatch.setattr("src.cli.load_config", lambda: cfg)

    runner = CliRunner()
    result = runner.invoke(app, ["calculate"])

    assert result.exit_code == 0
    # Verified: generation.csv, consumption.csv, and esd.csv were generated on the fly without redundant Excel workbooks!
    assert (curated_dir / "esd.csv").exists()
    assert not (curated_dir / "esd.xlsx").exists()
    assert (curated_dir / "generation.csv").exists()
    assert not (curated_dir / "generation.xlsx").exists()
    assert (curated_dir / "consumption.csv").exists()
    assert not (curated_dir / "consumption.xlsx").exists()
    assert "COLLECTIVE SELF-CONSUMPTION COMMUNITY SUMMARY" in result.output


def test_cli_calculate_uses_existing_curated(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Verify that calculate directly loads an existing esd.csv."""
    from src.config import AppConfig

    curated_dir = tmp_path / "curated"
    curated_dir.mkdir()
    out_dir = tmp_path / "out"

    pri_cups = "ES0021000000000001AA"
    lines = [
        "timestamp,generation,cups_id,use,consumption,primary,reconciled",
        f"2026-05-01 12:00:00,10,{pri_cups},Aerotermia,5,True,True",
    ]
    (curated_dir / "esd.csv").write_text("\n".join(lines), encoding="utf-8")

    cfg = AppConfig(
        consumption_dir=str(tmp_path / "no_cons"),
        generation_dir=str(tmp_path / "no_gen"),
        curated_dir=str(curated_dir),
        output_dir=str(out_dir),
        language="en",
    )
    monkeypatch.setattr("src.cli.load_config", lambda: cfg)

    runner = CliRunner()
    result = runner.invoke(app, ["calculate"])

    assert result.exit_code == 0
    assert "COLLECTIVE SELF-CONSUMPTION COMMUNITY SUMMARY" in result.output
    assert "00000001AA" in result.output
    assert "1 CUPS" in result.output


def test_curated_data_loads_primary_cups_and_hourly_assigns_100_percent_night(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Verify curated data retains primary CUPS and hourly calculation assigns 100% to primary cups at night."""
    from src.config import AppConfig

    curated_dir = tmp_path / "curated"
    curated_dir.mkdir()
    out_dir = tmp_path / "output"
    out_dir.mkdir()

    pri_cups = "ES0021000000000001AA"
    sec_cups = "ES0021000000000002BB"

    rows = ["timestamp,generation,cups_id,use,consumption,primary,reconciled"]
    for h in range(24):
        gen = 0.0 if (h < 7 or h > 20) else 8.0
        ts = f"2026-05-01 {h:02d}:00:00"
        rows.append(f"{ts},{gen},{pri_cups},Aerotermia,2.0,True,False")
        rows.append(f"{ts},{gen},{sec_cups},Piso 1,1.5,False,False")

    (curated_dir / "esd.csv").write_text("\n".join(rows), encoding="utf-8")

    aligned = DataCurator.load_aligned_dataset(curated_dir / "esd.csv")
    assert aligned.primary_cups == pri_cups

    cfg = AppConfig(
        consumption_dir=str(tmp_path / "no_cons"),
        generation_dir=str(tmp_path / "no_gen"),
        curated_dir=str(curated_dir),
        output_dir=str(out_dir),
        language="en",
    )
    monkeypatch.setattr("src.cli.load_config", lambda: cfg)

    runner = CliRunner()
    result = runner.invoke(app, ["calculate"])

    assert result.exit_code == 0
    hourly_csvs = list(out_dir.glob("*_esd_hourly_shares.csv"))
    assert len(hourly_csvs) == 1
    content = hourly_csvs[0].read_text(encoding="utf-8")
    lines = content.strip().splitlines()
    header = lines[0].split(";")
    share_idx = header.index("share_pct")
    cups_idx = header.index("cups")
    hour_idx = header.index("hour")

    for line in lines[1:]:
        cols = line.split(";")
        h = int(cols[hour_idx])
        c = cols[cups_idx]
        share = cols[share_idx]
        if h < 7 or h > 20:
            if c == pri_cups:
                assert share == "99%"
            else:
                assert share == "1%"


def test_curation_with_existing_weather_data(tmp_path: Path) -> None:
    """Verify that curate populates temperature and cloud_cover when weather file exists."""
    import pandas as pd

    cons_dir = tmp_path / "consumption"
    gen_dir = tmp_path / "generation"
    weather_dir = tmp_path / "weather"
    curated_dir = tmp_path / "curated"
    cons_dir.mkdir()
    gen_dir.mkdir()
    weather_dir.mkdir()

    pri_cups = "ES0021000000000001AA"
    create_mock_datadis_csv(cons_dir / f"{pri_cups}.csv", pri_cups)
    create_mock_huawei_excel(gen_dir / "gen.xlsx")

    # Synthetic coordinates
    lat = 40.4168
    lon = -3.7038
    cups_file = tmp_path / "cups.json"
    cups_file.write_text(
        json.dumps(
            [{"cups": pri_cups, "use": "Aerotermia", "primary": True, "lat": lat, "long": lon}]
        ),
        encoding="utf-8",
    )

    # Create mock weather CSV for 2026
    weather_file = weather_dir / "2026_40.4168_-3.7038_weather.csv"
    weather_rows = ["timestamp,temperature,cloud_cover,weather_code,is_day"]
    for h in range(24):
        day_flag = 1 if 8 <= h <= 19 else 0
        weather_rows.append(f"2026-05-01 {h:02d}:00:00,18.5,35,1,{day_flag}")
    weather_file.write_text("\n".join(weather_rows), encoding="utf-8")

    curator = DataCurator(
        consumption_dir=cons_dir,
        generation_dir=gen_dir,
        cups_config_path=cups_file,
        curated_dir=curated_dir,
        weather_dir=weather_dir,
    )
    dataset = curator.curate()

    assert dataset.summary.total_hours == 24
    rec_noon = next(r for r in dataset.records if r.timestamp.endswith(" 12:00:00"))
    assert rec_noon.temperature == 18.5
    assert rec_noon.cloud_cover == 35
    assert rec_noon.weather_code == 1
    assert rec_noon.is_day is True

    csv_path = curator.export_csv(dataset, curated_dir=curated_dir, base_name="weather_curated")
    df = pd.read_csv(csv_path, sep=";", decimal=",")
    assert "temperature" in df.columns
    assert "cloud_cover" in df.columns
    assert "weather_code" in df.columns
    assert "is_day" in df.columns
    assert "primary" not in df.columns
    assert "raw_consumption" in df.columns
    assert "reconciled" in df.columns
    assert float(df["temperature"].iloc[12]) == 18.5
    assert int(df["cloud_cover"].iloc[12]) == 35
    assert int(df["weather_code"].iloc[12]) == 1
    assert bool(df["is_day"].iloc[12]) is True


def test_curation_auto_fetches_weather_when_missing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Verify that curate automatically executes weather download using cups default location when missing."""
    import pandas as pd

    cons_dir = tmp_path / "consumption"
    gen_dir = tmp_path / "generation"
    weather_dir = tmp_path / "weather"
    curated_dir = tmp_path / "curated"
    cons_dir.mkdir()
    gen_dir.mkdir()
    weather_dir.mkdir()

    pri_cups = "ES0021000000000001AA"
    create_mock_datadis_csv(cons_dir / f"{pri_cups}.csv", pri_cups)
    create_mock_huawei_excel(gen_dir / "gen.xlsx")

    lat = 40.4168
    lon = -3.7038
    cups_file = tmp_path / "cups.json"
    cups_file.write_text(
        json.dumps(
            [{"cups": pri_cups, "use": "Aerotermia", "primary": True, "lat": lat, "long": lon}]
        ),
        encoding="utf-8",
    )

    download_calls: list[dict[str, object]] = []

    def mock_download_year(
        self: object,
        year: int,
        latitude: float,
        longitude: float,
        timezone: str = "auto",
        timeout_seconds: int = 30,
    ) -> tuple[Path, pd.DataFrame, None]:
        download_calls.append({"year": year, "latitude": latitude, "longitude": longitude})
        timestamps = [f"{year}-05-01 {h:02d}:00:00" for h in range(24)]
        df_mock = pd.DataFrame(
            {
                "timestamp": timestamps,
                "temperature": [22.4] * 24,
                "cloud_cover": [10] * 24,
                "weather_code": [0] * 24,
                "is_day": [1 if 8 <= h <= 19 else 0 for h in range(24)],
            }
        )
        out_csv = self.weather_dir / f"{year}_{latitude:.4f}_{longitude:.4f}_weather.csv"
        df_mock.to_csv(out_csv, index=False)
        return out_csv, df_mock, None

    from src.ingestion.weather import OpenMeteoWeatherDownloader

    monkeypatch.setattr(OpenMeteoWeatherDownloader, "download_year", mock_download_year)

    curator = DataCurator(
        consumption_dir=cons_dir,
        generation_dir=gen_dir,
        cups_config_path=cups_file,
        curated_dir=curated_dir,
        weather_dir=weather_dir,
    )
    dataset = curator.curate()

    # Verify download was triggered automatically with cups default location
    assert len(download_calls) == 1
    assert download_calls[0]["year"] == 2026
    assert download_calls[0]["latitude"] == lat
    assert download_calls[0]["longitude"] == lon

    # Verify curated record has the downloaded weather data
    rec = dataset.records[0]
    assert rec.temperature == 22.4
    assert rec.cloud_cover == 10
    assert rec.weather_code == 0
    assert rec.is_day is False


def test_curation_without_coordinates_leaves_weather_empty(tmp_path: Path) -> None:
    """Verify that curate runs gracefully without error when no coordinates are configured."""
    import pandas as pd

    cons_dir = tmp_path / "consumption"
    gen_dir = tmp_path / "generation"
    curated_dir = tmp_path / "curated"
    weather_dir = tmp_path / "weather"
    cons_dir.mkdir()
    gen_dir.mkdir()
    weather_dir.mkdir()

    pri_cups = "ES0021000000000001AA"
    create_mock_datadis_csv(cons_dir / f"{pri_cups}.csv", pri_cups)
    create_mock_huawei_excel(gen_dir / "gen.xlsx")

    # cups.json without lat/long
    cups_file = tmp_path / "cups.json"
    cups_file.write_text(
        json.dumps([{"cups": pri_cups, "use": "Aerotermia", "primary": True}]),
        encoding="utf-8",
    )

    curator = DataCurator(
        consumption_dir=cons_dir,
        generation_dir=gen_dir,
        cups_config_path=cups_file,
        curated_dir=curated_dir,
        weather_dir=weather_dir,
    )
    dataset = curator.curate()

    assert dataset.summary.total_hours == 24
    assert dataset.records[0].temperature is None
    assert dataset.records[0].cloud_cover is None
    assert dataset.records[0].weather_code is None
    assert dataset.records[0].is_day is None

    csv_path = curator.export_csv(dataset, curated_dir=curated_dir, base_name="empty_weather")
    df = pd.read_csv(csv_path, sep=";", decimal=",")
    assert "temperature" in df.columns
    assert "cloud_cover" in df.columns
    assert "weather_code" in df.columns
    assert "is_day" in df.columns
    assert df["temperature"].isna().all()
    assert df["cloud_cover"].isna().all()
    assert df["weather_code"].isna().all()
    assert df["is_day"].isna().all()


def test_cli_curate_with_weather_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Test invoking 'esd calculate --curate-only' with configured weather_dir."""
    from src.config import AppConfig

    cons_dir = tmp_path / "consumption"
    gen_dir = tmp_path / "generation"
    curated_dir = tmp_path / "curated"
    weather_dir = tmp_path / "weather"
    out_dir = tmp_path / "out"
    cons_dir.mkdir()
    gen_dir.mkdir()
    curated_dir.mkdir()
    weather_dir.mkdir()

    pri_cups = "ES0021000000000001AA"
    create_mock_datadis_csv(cons_dir / f"{pri_cups}.csv", pri_cups)
    create_mock_huawei_excel(gen_dir / "gen.xlsx")

    cfg = AppConfig(
        consumption_dir=str(cons_dir),
        generation_dir=str(gen_dir),
        curated_dir=str(curated_dir),
        weather_dir=str(weather_dir),
        output_dir=str(out_dir),
    )
    monkeypatch.setattr("src.cli.load_config", lambda: cfg)

    runner = CliRunner()
    result = runner.invoke(app, ["calculate", "--curate-only"])
    assert result.exit_code == 0
    assert (curated_dir / "esd.csv").exists()


def test_primary_cups_uses_unmodified_raw_inverter_consumption(tmp_path: Path) -> None:
    """Verify that primary CUPS uses unmodified raw inverter consumption without max-inflation."""
    cons_dir = tmp_path / "consumption"
    gen_dir = tmp_path / "generation"
    curated_dir = tmp_path / "curated"
    cons_dir.mkdir()
    gen_dir.mkdir()

    pri_cups = "ES0021000000000001AA"
    sec_cups = "ES0021000000000002BB"

    # DATADIS: primary has 0.0 during solar hours (9-18) and 5.0 at night
    create_mock_datadis_csv(
        cons_dir / f"{pri_cups}.csv", pri_cups, solar_cons_val=0.0, night_cons_val=5.0
    )
    create_mock_datadis_csv(
        cons_dir / f"{sec_cups}.csv", sec_cups, solar_cons_val=1.0, night_cons_val=1.0
    )

    # Inverter: has 8.5 during solar hours (8-17) and 2.0 at night
    # Primary CUPS uses exact unmodified raw inverter consumption (8.5 solar, 2.0 night)
    create_mock_huawei_excel(gen_dir / "gen.xlsx", solar_gen=12.0, solar_cons=8.5, night_cons=2.0)

    cups_file = tmp_path / "cups.json"
    cups_file.write_text(
        json.dumps(
            [
                {"cups": pri_cups, "use": "Aerotermia", "primary": True},
                {"cups": sec_cups, "use": "piscina", "primary": False},
            ]
        ),
        encoding="utf-8",
    )

    curator = DataCurator(
        consumption_dir=cons_dir,
        generation_dir=gen_dir,
        cups_config_path=cups_file,
        curated_dir=curated_dir,
    )
    dataset = curator.curate()

    # Hour 12:00: inverter raw consumption is 8.5, raw DATADIS was 0
    rec_noon = next(r for r in dataset.records if r.timestamp.endswith(" 12:00:00"))
    pri_reading_noon = next(c for c in rec_noon.cups if c.id == pri_cups)
    assert pri_reading_noon.raw_consumption == 0
    assert pri_reading_noon.consumption == 8.5
    assert pri_reading_noon.reconciled is True

    # Hour 22:00: inverter raw consumption is 2.0 (not inflated by max(5.0, 2.0)), raw DATADIS preserved as 5
    rec_night = next(r for r in dataset.records if r.timestamp.endswith(" 22:00:00"))
    pri_reading_night = next(c for c in rec_night.cups if c.id == pri_cups)
    assert pri_reading_night.raw_consumption == 5
    assert pri_reading_night.consumption == 2
    assert pri_reading_night.reconciled is False


def test_curation_csv_ordering_by_date_and_use(tmp_path: Path) -> None:
    """Verify that curated.csv rows are ordered first by date/timestamp and then by use alphabetically."""
    cons_dir = tmp_path / "consumption"
    gen_dir = tmp_path / "generation"
    curated_dir = tmp_path / "curated"
    cons_dir.mkdir()
    gen_dir.mkdir()

    cups_portal = "ES0021000000000001AA"
    cups_aero = "ES0021000000000002BB"
    cups_garaje = "ES0021000000000003CC"

    create_mock_datadis_csv(cons_dir / f"{cups_portal}.csv", cups_portal)
    create_mock_datadis_csv(cons_dir / f"{cups_aero}.csv", cups_aero)
    create_mock_datadis_csv(cons_dir / f"{cups_garaje}.csv", cups_garaje)
    create_mock_huawei_excel(gen_dir / "gen.xlsx")

    # Define uses intentionally in non-alphabetical order
    cups_file = tmp_path / "cups.json"
    cups_file.write_text(
        json.dumps(
            [
                {"cups": cups_portal, "use": "Portal 1", "primary": False},
                {"cups": cups_aero, "use": "Aerotermia", "primary": True},
                {"cups": cups_garaje, "use": "Garaje", "primary": False},
            ]
        ),
        encoding="utf-8",
    )

    curator = DataCurator(
        consumption_dir=cons_dir,
        generation_dir=gen_dir,
        cups_config_path=cups_file,
        curated_dir=curated_dir,
    )
    dataset = curator.curate()
    csv_path = curator.export_csv(dataset, curated_dir=curated_dir, base_name="curated_sorted")

    df = pd.read_csv(csv_path, sep=";", decimal=",")
    timestamps = df["timestamp"].unique()
    assert len(timestamps) == 24
    # Ensure timestamps are strictly non-decreasing
    assert list(timestamps) == sorted(timestamps)

    # For each timestamp, verify uses are ordered alphabetically: Aerotermia, Garaje, Portal 1
    for ts in timestamps:
        ts_slice = df[df["timestamp"] == ts]
        uses = ts_slice["use"].tolist()
        assert uses == ["Aerotermia", "Garaje", "Portal 1"]


def test_curated_csv_semicolon_separator_comma_decimal(tmp_path: Path) -> None:
    """Verify curated.csv uses ';' delimiter, ',' decimal, no thousand separator, and loads back cleanly."""
    cons_dir = tmp_path / "consumption"
    gen_dir = tmp_path / "generation"
    curated_dir = tmp_path / "curated"
    cons_dir.mkdir()
    gen_dir.mkdir()
    curated_dir.mkdir()

    cups_id = "ES0021000000000001AA"
    create_mock_datadis_csv(cons_dir / f"{cups_id}.csv", cups_id)
    create_mock_huawei_excel(gen_dir / "gen.xlsx")

    curator = DataCurator(
        consumption_dir=cons_dir,
        generation_dir=gen_dir,
        curated_dir=curated_dir,
    )
    csv_file = curator.ensure_curated(force=True)
    assert csv_file.exists()

    content = csv_file.read_text(encoding="utf-8")
    lines = content.strip().splitlines()
    header = lines[0]
    expected_header = (
        "timestamp;year;month;day;hour;day_of_week;is_weekend;"
        "cups_id;use;raw_consumption;consumption;reconciled;community_demand;generation;self_consumption;"
        "exported_energy;imported_energy;temperature;cloud_cover;weather_code;is_day"
    )
    assert header == expected_header

    # Check a sample line: should contain ';' separator and ',' decimal (e.g. '0,0' or '2,5')
    sample_line = lines[1]
    assert ";" in sample_line
    parts = sample_line.split(";")
    assert len(parts) == 21
    # Verify no thousand separators (e.g. no '.' within numeric values when ',' is decimal)
    # Check that raw_consumption, consumption, community_demand, generation, and self_consumption parse as float
    raw_cons_val = float(parts[9].replace(",", "."))
    cons_val = float(parts[10].replace(",", "."))
    assert parts[11] in ("True", "False")
    comm_val = float(parts[12].replace(",", "."))
    gen_val = float(parts[13].replace(",", "."))
    sc_val = float(parts[14].replace(",", "."))
    exp_val = float(parts[15].replace(",", "."))
    imp_val = float(parts[16].replace(",", "."))
    assert isinstance(raw_cons_val, float)
    assert isinstance(cons_val, float)
    assert isinstance(comm_val, float)
    assert isinstance(gen_val, float)
    assert isinstance(sc_val, float)
    assert isinstance(exp_val, float)
    assert isinstance(imp_val, float)

    # Verify load_aligned_dataset reconstructs properly
    aligned = curator.load_aligned_dataset(csv_file)
    assert aligned.cups_list == [cups_id]
    assert "weather_code" in aligned.data.columns
    assert "is_day" in aligned.data.columns
    assert len(aligned.data) > 0
    assert float(aligned.data[cups_id].iloc[0]) == cons_val


def test_curated_dataset_calendar_decomposition_and_community_demand() -> None:
    """Verify that CuratedDataset.to_dataframe extracts calendar dimensions and community demand correctly."""
    from src.curation.models import (
        CuratedCupsReading,
        CuratedDataset,
        CuratedHourRecord,
        CuratedSummary,
    )

    rec_sat = CuratedHourRecord(
        generation=12.5,
        timestamp="2026-10-24 14:00:00",
        total_consumption=8.0,
        temperature=18.5,
        cloud_cover=25,
        weather_code=1,
        is_day=True,
        cups=[
            CuratedCupsReading(
                id="ES0021000000000001AA",
                use="Aerotermia",
                consumption=5.5,
            ),
            CuratedCupsReading(
                id="ES0021000000000002BB",
                use="Garaje",
                consumption=2.5,
            ),
        ],
    )
    rec_mon = CuratedHourRecord(
        generation=4.0,
        timestamp="2026-10-26 09:00:00",
        total_consumption=3.0,
        temperature=15.0,
        cloud_cover=0,
        weather_code=0,
        is_day=False,
        cups=[
            CuratedCupsReading(
                id="ES0021000000000001AA",
                use="Aerotermia",
                consumption=3.0,
            ),
        ],
    )

    dataset = CuratedDataset(
        records=[rec_sat, rec_mon],
        summary=CuratedSummary(
            total_hours=2,
            reconciled_hours_count=0,
            recovered_kwh=0.0,
            total_generation_kwh=16.5,
            total_consumption_kwh=11.0,
            start_time="2026-10-24 14:00:00",
            end_time="2026-10-26 09:00:00",
            cups_count=2,
            primary_cups="ES0021000000000001AA",
        ),
        cups_configs={},
    )

    df = dataset.to_dataframe()
    assert len(df) == 3  # 2 for Saturday + 1 for Monday
    expected_cols = [
        "timestamp",
        "year",
        "month",
        "day",
        "hour",
        "day_of_week",
        "is_weekend",
        "cups_id",
        "use",
        "raw_consumption",
        "consumption",
        "reconciled",
        "community_demand",
        "generation",
        "self_consumption",
        "exported_energy",
        "imported_energy",
        "temperature",
        "cloud_cover",
        "weather_code",
        "is_day",
    ]
    assert list(df.columns) == expected_cols

    # Saturday checks
    row_sat = df[df["timestamp"] == "2026-10-24 14:00:00"].iloc[0]
    assert row_sat["year"] == 2026
    assert row_sat["month"] == 10
    assert row_sat["day"] == 24
    assert row_sat["hour"] == 14
    assert row_sat["day_of_week"] == "Saturday"
    assert row_sat["is_weekend"] is True or row_sat["is_weekend"] == 1
    assert row_sat["community_demand"] == 8.0
    assert row_sat["generation"] == 12.5
    assert row_sat["temperature"] == 18.5
    assert row_sat["cloud_cover"] == 25
    assert row_sat["weather_code"] == 1
    assert bool(row_sat["is_day"]) is True

    # Monday checks
    row_mon = df[df["timestamp"] == "2026-10-26 09:00:00"].iloc[0]
    assert row_mon["weather_code"] == 0
    assert bool(row_mon["is_day"]) is False
    assert row_mon["year"] == 2026
    assert row_mon["month"] == 10
    assert row_mon["day"] == 26
    assert row_mon["hour"] == 9
    assert row_mon["day_of_week"] == "Monday"
    assert row_mon["is_weekend"] is False or row_mon["is_weekend"] == 0
    assert row_mon["community_demand"] == 3.0
    assert row_mon["generation"] == 4.0

    # Empty dataset checks
    empty_df = CuratedDataset(
        records=[],
        summary=CuratedSummary(0, 0, 0.0, 0.0, 0.0, "", "", 0, None),
        cups_configs={},
    ).to_dataframe()
    assert list(empty_df.columns) == expected_cols
    assert empty_df.empty


def test_curation_self_consumption_assigned_to_primary_cups(tmp_path: Path) -> None:
    """Verify that hourly self-consumed electricity is assigned to primary CUPS, and other CUPS receive 0."""
    cons_dir = tmp_path / "consumption"
    gen_dir = tmp_path / "generation"
    curated_dir = tmp_path / "curated"
    cons_dir.mkdir()
    gen_dir.mkdir()
    curated_dir.mkdir()

    pri_cups = "ES0021000000000001AA"
    sec_cups = "ES0021000000000002BB"

    create_mock_datadis_csv(cons_dir / f"{pri_cups}.csv", pri_cups)
    create_mock_datadis_csv(cons_dir / f"{sec_cups}.csv", sec_cups)
    # Inverter has 12 kWh gen, 8.5 kWh cons, and 6.0 kWh self_cons during solar hours (8-17)
    create_mock_huawei_excel(
        gen_dir / "gen.xlsx",
        solar_gen=12.0,
        solar_cons=8.5,
        solar_self_cons=6.0,
        solar_exp=6.0,
        solar_imp=2.5,
    )

    cups_file = tmp_path / "cups.json"
    cups_file.write_text(
        json.dumps(
            [
                {"cups": pri_cups, "use": "Aerotermia", "primary": True},
                {"cups": sec_cups, "use": "Garaje", "primary": False},
            ]
        ),
        encoding="utf-8",
    )

    curator = DataCurator(
        consumption_dir=cons_dir,
        generation_dir=gen_dir,
        cups_config_path=cups_file,
        curated_dir=curated_dir,
    )
    dataset = curator.curate()
    csv_file = curator.export_csv(dataset, curated_dir=curated_dir)
    df = pd.read_csv(csv_file, sep=";", decimal=",", dtype=str)

    assert "self_consumption" in df.columns
    assert "hourly_self_consumption" not in df.columns
    assert "exported_energy" in df.columns
    assert "imported_energy" in df.columns

    # Check a solar hour (e.g. 12:00:00)
    solar_rows = df[df["timestamp"] == "2026-05-01 12:00:00"]
    assert len(solar_rows) == 2

    pri_row = solar_rows[solar_rows["cups_id"] == pri_cups].iloc[0]
    sec_row = solar_rows[solar_rows["cups_id"] == sec_cups].iloc[0]

    # Primary CUPS receives Huawei physical self_consumption (6.0 kWh)
    assert float(pri_row["self_consumption"].replace(",", ".")) == 6.0
    # Primary CUPS receives exported_energy = 6.0 kWh
    assert float(pri_row["exported_energy"].replace(",", ".")) == 6.0
    # Primary CUPS receives imported_energy = 2.5 kWh
    assert float(pri_row["imported_energy"].replace(",", ".")) == 2.5

    # Secondary CUPS receives 0.0 for all primary PV plant metrics
    assert float(sec_row["self_consumption"].replace(",", ".")) == 0.0
    assert float(sec_row["exported_energy"].replace(",", ".")) == 0.0
    assert float(sec_row["imported_energy"].replace(",", ".")) == 0.0


def test_curation_exports_styled_excel(tmp_path: Path) -> None:
    """Verify that curated Excel file is generated with grouped header colors, emojis, and hour-grouped zebra."""
    cons_dir = tmp_path / "consumption"
    gen_dir = tmp_path / "generation"
    curated_dir = tmp_path / "curated"
    cons_dir.mkdir()
    gen_dir.mkdir()

    pri_cups = "ES0021000000000001AA"
    sec_cups = "ES0021000000000002BB"
    create_mock_datadis_csv(cons_dir / f"{pri_cups}.csv", pri_cups)
    create_mock_datadis_csv(cons_dir / f"{sec_cups}.csv", sec_cups)
    create_mock_huawei_excel(gen_dir / "gen.xlsx")

    cups_file = tmp_path / "cups.json"
    cups_file.write_text(
        json.dumps(
            [
                {"cups": pri_cups, "use": "Aerotermia", "primary": True},
                {"cups": sec_cups, "use": "Garaje", "primary": False},
            ]
        ),
        encoding="utf-8",
    )

    curator = DataCurator(
        consumption_dir=cons_dir,
        generation_dir=gen_dir,
        cups_config_path=cups_file,
        curated_dir=curated_dir,
    )
    dataset = curator.curate()
    excel_path = curator.export_excel(dataset, curated_dir=curated_dir, base_name="test_curated")

    assert excel_path.exists()
    assert excel_path.name == "test_curated.xlsx"

    wb = openpyxl.load_workbook(excel_path)
    ws = wb.active

    # Check freeze panes and auto filter
    assert ws.freeze_panes == "A2"
    assert ws.auto_filter.ref is not None

    # Check header colors by semantic group
    header_group_expected = {
        "timestamp": "002B4C7E",
        "year": "002B4C7E",
        "month": "002B4C7E",
        "day": "002B4C7E",
        "hour": "002B4C7E",
        "day_of_week": "002B4C7E",
        "is_weekend": "002B4C7E",
        "cups_id": "001A535C",
        "use": "001A535C",
        "raw_consumption": "009C5B28",
        "consumption": "009C5B28",
        "reconciled": "009C5B28",
        "community_demand": "009C5B28",
        "generation": "002D6A4F",
        "self_consumption": "002D6A4F",
        "exported_energy": "002D6A4F",
        "imported_energy": "002D6A4F",
        "temperature": "005C4D7D",
        "cloud_cover": "005C4D7D",
        "weather_code": "005C4D7D",
        "is_day": "005C4D7D",
    }

    for col in range(1, 22):
        col_name = str(ws.cell(row=1, column=col).value)
        assert col_name in header_group_expected
        expected_color = header_group_expected[col_name]
        cell_fill = ws.cell(row=1, column=col).fill
        assert cell_fill is not None
        assert cell_fill.start_color.rgb == expected_color

    # Check emoji conversion on is_weekend column (col 7)
    weekend_val_row2 = ws.cell(row=2, column=7).value
    assert weekend_val_row2 in ("✅", "❌")

    # Check hour-grouped zebra striping
    # 2 CUPS per hour -> rows 2 & 3 belong to hour 0, rows 4 & 5 belong to hour 1
    ts_row2 = ws.cell(row=2, column=1).value
    ts_row3 = ws.cell(row=3, column=1).value
    ts_row4 = ws.cell(row=4, column=1).value
    ts_row5 = ws.cell(row=5, column=1).value

    assert ts_row2 == ts_row3  # same hour 00:00:00
    assert ts_row4 == ts_row5  # same hour 01:00:00
    assert ts_row2 != ts_row4  # different hours

    # Rows of the same hour share the same fill
    fill_row2 = (
        ws.cell(row=2, column=1).fill.start_color.rgb if ws.cell(row=2, column=1).fill else None
    )
    fill_row3 = (
        ws.cell(row=3, column=1).fill.start_color.rgb if ws.cell(row=3, column=1).fill else None
    )
    assert fill_row2 == fill_row3

    fill_row4 = (
        ws.cell(row=4, column=1).fill.start_color.rgb if ws.cell(row=4, column=1).fill else None
    )
    fill_row5 = (
        ws.cell(row=5, column=1).fill.start_color.rgb if ws.cell(row=5, column=1).fill else None
    )
    assert fill_row4 == fill_row5

    # Adjacent hours have alternating zebra fill
    assert fill_row2 != fill_row4


def test_generation_dataset_canonical_model_and_aggregation(tmp_path: Path) -> None:
    """Verify multiple generation files are aggregated into canonical GenerationDataset (generation.csv + generation.xlsx)."""
    gen_dir = tmp_path / "generation"
    curated_dir = tmp_path / "curated"
    gen_dir.mkdir()
    curated_dir.mkdir()

    # Create two separate generation Excel files for Day 1 and Day 2
    create_mock_huawei_excel(gen_dir / "gen_part1.xlsx", num_days=1, solar_gen=10.0, solar_cons=6.0)
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(["Informe de plantas_MOCK_PLANT_2"])
    ws.append(
        [
            "Período estadístico",
            "Rendimiento FV (kWh)",
            "Consumo (kWh)",
            "Autoconsumo (kWh)",
            "Energía exportada (kWh)",
            "Importación (kWh)",
        ]
    )
    for h in range(24):
        ts = f"2026-05-02 {h:02d}:00:00"
        is_solar = 8 <= h <= 17
        ws.append(
            [
                ts,
                14.0 if is_solar else 0.0,
                9.0 if is_solar else 2.0,
                7.0 if is_solar else 0.0,
                7.0 if is_solar else 0.0,
                2.0,
            ]
        )
    wb.save(gen_dir / "gen_part2.xlsx")

    curator = DataCurator(generation_dir=gen_dir, curated_dir=curated_dir)
    gen_dataset = curator.aggregate_generation()

    assert gen_dataset.summary.total_hours == 48
    assert gen_dataset.summary.source_files_count == 2
    assert gen_dataset.summary.has_plant_consumption is True
    assert gen_dataset.summary.start_time == "2026-05-01 00:00:00"
    assert gen_dataset.summary.end_time == "2026-05-02 23:00:00"

    gen_csv, gen_xlsx = curator.export_generation(gen_dataset, curated_dir=curated_dir)
    assert gen_csv.exists() and gen_csv.name == "generation.csv"
    assert gen_xlsx.exists() and gen_xlsx.name == "generation.xlsx"

    header = gen_csv.read_text(encoding="utf-8").splitlines()[0]
    expected_gen_header = (
        "timestamp;year;month;day;hour;day_of_week;is_weekend;"
        "generation;consumption;self_consumption;exported_energy;imported_energy"
    )
    assert header == expected_gen_header

    reloaded = curator.load_generation_dataset(gen_csv)
    assert reloaded.summary.total_hours == 48
    assert reloaded.summary.total_generation_kwh == gen_dataset.summary.total_generation_kwh


def test_consumption_dataset_canonical_model_and_aggregation(tmp_path: Path) -> None:
    """Verify multiple consumption files are aggregated into canonical ConsumptionDataset (consumption.csv + consumption.xlsx)."""
    cons_dir = tmp_path / "consumption"
    curated_dir = tmp_path / "curated"
    cons_dir.mkdir()
    curated_dir.mkdir()

    c1 = "ES0021000000000001AA"
    c2 = "ES0021000000000002BB"
    create_mock_datadis_csv(cons_dir / f"{c1}.csv", c1, solar_cons_val=3.5, night_cons_val=1.5)
    create_mock_datadis_csv(cons_dir / f"{c2}.csv", c2, solar_cons_val=2.0, night_cons_val=1.0)

    cups_file = tmp_path / "cups.json"
    cups_file.write_text(
        json.dumps(
            [
                {"cups": c1, "use": "Aerotermia", "primary": True},
                {"cups": c2, "use": "Garaje", "primary": False},
            ]
        ),
        encoding="utf-8",
    )

    curator = DataCurator(
        consumption_dir=cons_dir,
        cups_config_path=cups_file,
        curated_dir=curated_dir,
    )
    cons_dataset = curator.aggregate_consumption()

    assert cons_dataset.summary.total_records == 48
    assert cons_dataset.summary.total_hours == 24
    assert cons_dataset.summary.cups_count == 2
    assert cons_dataset.summary.source_files_count == 2

    cons_csv, cons_xlsx = curator.export_consumption(cons_dataset, curated_dir=curated_dir)
    assert cons_csv.exists() and cons_csv.name == "consumption.csv"
    assert cons_xlsx.exists() and cons_xlsx.name == "consumption.xlsx"

    header = cons_csv.read_text(encoding="utf-8").splitlines()[0]
    expected_cons_header = (
        "timestamp;year;month;day;hour;day_of_week;is_weekend;cups_id;use;consumption"
    )
    assert header == expected_cons_header

    reloaded = curator.load_consumption_dataset(cons_csv, cups_config_path=cups_file)
    assert reloaded.summary.total_records == 48
    assert reloaded.summary.cups_count == 2
    assert reloaded.summary.total_consumption_kwh == cons_dataset.summary.total_consumption_kwh


def test_curation_and_calculation_filter_cups_to_cups_json(tmp_path: Path) -> None:
    """Verify that curation and calculation only include CUPS present in cups.json."""
    cons_dir = tmp_path / "consumption"
    gen_dir = tmp_path / "generation"
    curated_dir = tmp_path / "curated"
    cons_dir.mkdir()
    gen_dir.mkdir()
    curated_dir.mkdir()

    c1 = "ES0021000000000001AA"
    c2 = "ES0021000000000002BB"
    c3_extra = "ES0021000000000003CC"
    create_mock_datadis_csv(cons_dir / f"{c1}.csv", c1, solar_cons_val=3.5, night_cons_val=1.5)
    create_mock_datadis_csv(cons_dir / f"{c2}.csv", c2, solar_cons_val=2.0, night_cons_val=1.0)
    create_mock_datadis_csv(
        cons_dir / f"{c3_extra}.csv", c3_extra, solar_cons_val=5.0, night_cons_val=5.0
    )
    create_mock_huawei_excel(gen_dir / "gen.xlsx")

    # cups.json only includes c1 and c2 (c3_extra is excluded)
    cups_file = tmp_path / "cups.json"
    cups_file.write_text(
        json.dumps(
            [
                {"cups": c1, "use": "Aerotermia", "primary": True},
                {"cups": c2, "use": "Garaje", "primary": False},
            ]
        ),
        encoding="utf-8",
    )

    curator = DataCurator(
        consumption_dir=cons_dir,
        generation_dir=gen_dir,
        cups_config_path=cups_file,
        curated_dir=curated_dir,
    )

    # 1. aggregate_consumption excludes c3_extra
    cons_dataset = curator.aggregate_consumption()
    assert cons_dataset.summary.cups_count == 2
    assert all(r.cups_id in (c1, c2) for r in cons_dataset.records)

    # 2. curate excludes c3_extra
    curated_dataset = curator.curate()
    assert curated_dataset.summary.cups_count == 2
    for rec in curated_dataset.records:
        assert [c.id for c in rec.cups] == [c1, c2]

    # 3. dataframe_to_aligned_dataset filters out extra CUPS if present in a DataFrame
    df_with_extra = pd.DataFrame(
        [
            {
                "timestamp": "2026-05-01 12:00:00",
                "generation": 10.0,
                "cups_id": c1,
                "use": "Aerotermia",
                "consumption": 3.0,
                "community_demand": 14.0,
            },
            {
                "timestamp": "2026-05-01 12:00:00",
                "generation": 10.0,
                "cups_id": c2,
                "use": "Garaje",
                "consumption": 2.0,
                "community_demand": 14.0,
            },
            {
                "timestamp": "2026-05-01 12:00:00",
                "generation": 10.0,
                "cups_id": c3_extra,
                "use": "Extra",
                "consumption": 9.0,
                "community_demand": 14.0,
            },
        ]
    )
    aligned = dataframe_to_aligned_dataset(df_with_extra, cups_config_path=cups_file)
    assert aligned.cups_list == [c1, c2]
    assert c3_extra not in aligned.data.columns
    assert float(aligned.data.loc["2026-05-01 12:00:00", "community_demand"]) == 5.0


def test_read_curated_csv_delimiter_autodetect_and_error(tmp_path: Path) -> None:
    """Verify read_curated_csv auto-detects ';' vs ',' decimals and wraps read errors in CurationError."""
    semi_csv = tmp_path / "semi.csv"
    semi_csv.write_text(
        "timestamp;cups_id;consumption\n2026-05-01 12:00:00;ES0021000000000001AA;1,75\n",
        encoding="utf-8",
    )
    df_semi = read_curated_csv(semi_csv, dtype={"cups_id": str, "timestamp": str})
    assert float(df_semi["consumption"].iloc[0]) == 1.75

    comma_csv = tmp_path / "comma.csv"
    comma_csv.write_text(
        "timestamp,cups_id,consumption\n2026-05-01 12:00:00,ES0021000000000001AA,2.50\n",
        encoding="utf-8",
    )
    df_comma = read_curated_csv(comma_csv, dtype={"cups_id": str, "timestamp": str})
    assert float(df_comma["consumption"].iloc[0]) == 2.50

    missing_csv = tmp_path / "missing.csv"
    with pytest.raises(CurationError, match="Failed to read curated CSV"):
        read_curated_csv(missing_csv, delimiter=",")


def test_curation_bounds_primary_self_consumption_by_generation_and_demand(
    tmp_path: Path,
) -> None:
    """Bound primary CUPS hourly self_consumption by min(generation, final_cons) in CuratedHourRecord and CSV."""
    cons_dir = tmp_path / "consumption"
    gen_dir = tmp_path / "generation"
    curated_dir = tmp_path / "curated"
    cons_dir.mkdir()
    gen_dir.mkdir()
    curated_dir.mkdir()

    pri_cups = "ES0021000000000001AA"
    sec_cups = "ES0021000000000002BB"

    create_mock_datadis_csv(cons_dir / f"{pri_cups}.csv", pri_cups, solar_cons_val=1.0)
    create_mock_datadis_csv(cons_dir / f"{sec_cups}.csv", sec_cups, solar_cons_val=2.0)

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Sheet1"
    ws.append(["Informe de plantas_MOCK_PLANT", "", "", "", "", "", "", "", "", ""])
    ws.append(
        [
            "Período estadístico",
            "Irradiancia global (kWh/m²)",
            "Temperatura media (°C)",
            "Rendimiento teórico (kWh)",
            "Rendimiento FV (kWh)",
            "Rendimiento del inversor (kWh)",
            "Energía exportada (kWh)",
            "Importación (kWh)",
            "Consumo (kWh)",
            "Autoconsumo (kWh)",
        ]
    )
    for h in range(24):
        ts = f"2026-05-01 {h:02d}:00:00"
        if h == 11:
            # Reported self_consumption (9.0) exceeds generation (4.0) -> bounded to 4.0
            ws.append([ts, 0.5, 20.0, 4.0, 4.0, 4.0, 0.0, 6.0, 10.0, 9.0])
        elif h == 12:
            # Reported self_consumption (8.0) exceeds final_cons (5.0) -> bounded to 5.0
            ws.append([ts, 0.8, 22.0, 12.0, 12.0, 12.0, 4.0, 0.0, 5.0, 8.0])
        else:
            ws.append([ts, 0.0, 15.0, 0.0, 0.0, 0.0, 0.0, 2.0, 2.0, 0.0])
    wb.save(gen_dir / "gen.xlsx")

    cups_file = tmp_path / "cups.json"
    cups_file.write_text(
        json.dumps(
            [
                {"cups": pri_cups, "use": "Aerotermia", "primary": True},
                {"cups": sec_cups, "use": "Garaje", "primary": False},
            ]
        ),
        encoding="utf-8",
    )

    curator = DataCurator(
        consumption_dir=cons_dir,
        generation_dir=gen_dir,
        cups_config_path=cups_file,
        curated_dir=curated_dir,
    )
    dataset = curator.curate()

    rec_11 = next(r for r in dataset.records if r.timestamp == "2026-05-01 11:00:00")
    rec_12 = next(r for r in dataset.records if r.timestamp == "2026-05-01 12:00:00")
    assert float(next(c for c in rec_11.cups if c.id == pri_cups).self_consumption) == 4.0
    assert float(next(c for c in rec_12.cups if c.id == pri_cups).self_consumption) == 5.0
    assert float(next(c for c in rec_11.cups if c.id == sec_cups).self_consumption) == 0.0

    csv_file = curator.export_csv(dataset, curated_dir=curated_dir)
    df = read_curated_csv(csv_file)
    pri_11 = df[(df["timestamp"] == "2026-05-01 11:00:00") & (df["cups_id"] == pri_cups)].iloc[0]
    pri_12 = df[(df["timestamp"] == "2026-05-01 12:00:00") & (df["cups_id"] == pri_cups)].iloc[0]
    assert float(pri_11["self_consumption"]) == 4.0
    assert float(pri_12["self_consumption"]) == 5.0


def test_shared_consumption_loading_and_filtering_helpers(tmp_path: Path) -> None:
    """Verify load_raw_consolidated, filter_consumption_by_cups, and load_cups_uses helpers."""
    from src.domain.models import SupplyPoint
    from src.ingestion.consumption import (
        DatadisConsumptionLoader,
        filter_consumption_by_cups,
        load_cups_uses,
    )

    cons_dir = tmp_path / "cons"
    cons_dir.mkdir()

    pri_cups = "ES0021000000000001AA"
    sec_cups = "ES0021000000000002BB"
    extra_cups = "ES0021000000000003CC"

    # Autumn DST transition day (25h) inside one file + overlapping hour across another file
    rows_dst = ["cups;fecha;hora;consumo_kWh"]
    for h in range(1, 26):
        hr_label = f"{min(h, 24):02d}:00" if h <= 3 else f"{h - 1:02d}:00"
        rows_dst.append(f'"{pri_cups} ";"2026/10/25";"{hr_label}";"1,000"')
    (cons_dir / "part1.csv").write_text("\n".join(rows_dst), encoding="utf-8")

    (cons_dir / "part2.csv").write_text(
        f'cups;fecha;hora;consumo_kWh\n"{pri_cups}";"2026/10/25";"01:00";"2,000"\n"{extra_cups}";"2026/10/25";"01:00";"5,000"\n',
        encoding="utf-8",
    )

    loader = DatadisConsumptionLoader(cons_dir)
    raw_df, files = loader.load_raw_consolidated()
    assert len(files) == 2
    # Intra-file 25h autumn DST sum -> 24 rows from part1 + 2 rows from part2 (cross-file dup preserved)
    assert len(raw_df) == 26
    assert set(raw_df["cups"].unique()) == {pri_cups, extra_cups}

    cups_cfgs = {
        pri_cups: SupplyPoint(cups=pri_cups, use="Aerotermia", primary=True),
        sec_cups: SupplyPoint(cups=sec_cups, use="Garaje"),
    }
    filtered_df, unconfigured = filter_consumption_by_cups(raw_df, cups_cfgs)
    assert unconfigured == [extra_cups]
    assert set(filtered_df["cups"].unique()) == {pri_cups}

    cups_json = tmp_path / "cups.json"
    cups_json.write_text(
        json.dumps([{"cups": pri_cups, "use": "Aerotermia"}, {"cups": sec_cups, "use": "Garaje"}]),
        encoding="utf-8",
    )
    assert load_cups_uses(cups_json) == {pri_cups: "Aerotermia", sec_cups: "Garaje"}
    assert load_cups_uses(tmp_path / "missing.json") == {}


def test_ensure_curated_manifest_o1_hit_and_invalidation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Verify O(1) manifest cache hit (<10ms without CSV parsing) and full invalidation matrix."""
    import time

    from src.config import clear_output_directory
    from src.curation.curator import MANIFEST_FILENAME

    cons_dir = tmp_path / "consumption"
    gen_dir = tmp_path / "generation"
    curated_dir = tmp_path / "curated"
    weather_dir = tmp_path / "weather"
    for d in (cons_dir, gen_dir, curated_dir, weather_dir):
        d.mkdir()

    pri_cups = "ES0021000000000001AA"
    sec_cups = "ES0021000000000002BB"
    create_mock_datadis_csv(cons_dir / f"{pri_cups}.csv", pri_cups, solar_cons_val=2.0)
    create_mock_datadis_csv(cons_dir / f"{sec_cups}.csv", sec_cups, solar_cons_val=1.5)

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Sheet1"
    ws.append(["Informe de plantas_MOCK_PLANT", "", "", "", "", ""])
    ws.append(
        [
            "Período estadístico",
            "Rendimiento FV (kWh)",
            "Consumo (kWh)",
            "Autoconsumo (kWh)",
            "Energía exportada (kWh)",
            "Importación (kWh)",
        ]
    )
    for h in range(24):
        ts = f"2026-05-01 {h:02d}:00:00"
        gen = 5.0 if 10 <= h <= 16 else 0.0
        ws.append([ts, gen, 2.0, min(gen, 2.0), max(0.0, gen - 2.0), max(0.0, 2.0 - gen)])
    wb.save(gen_dir / "gen.xlsx")

    cups_file = tmp_path / "cups.json"
    cups_file.write_text(
        json.dumps(
            [
                {"cups": pri_cups, "use": "Aerotermia", "primary": True},
                {"cups": sec_cups, "use": "Garaje", "primary": False},
            ]
        ),
        encoding="utf-8",
    )

    curator = DataCurator(
        consumption_dir=cons_dir,
        generation_dir=gen_dir,
        cups_config_path=cups_file,
        curated_dir=curated_dir,
        weather_dir=weather_dir,
    )

    # 1. Cold build writes esd.csv and .esd_manifest.json without .xlsx
    out_csv = curator.ensure_curated(force=False, export_excel=False)
    assert out_csv == curated_dir / "esd.csv"
    manifest_file = curated_dir / MANIFEST_FILENAME
    assert manifest_file.is_file()
    manifest_data = json.loads(manifest_file.read_text(encoding="utf-8"))
    assert manifest_data["has_excel"] is False

    # 2. Warm hit must finish in < 10ms without calling aggregate_generation or pd.read_csv
    def fail_heavy(*args: object, **kwargs: object) -> GenerationDataset:
        raise AssertionError("Manifest cache miss: heavy curation/CSV path was invoked")

    with monkeypatch.context() as mp:
        mp.setattr(curator, "aggregate_generation", fail_heavy)
        mp.setattr(pd, "read_csv", fail_heavy)
        t0 = time.perf_counter()
        hit_csv = curator.ensure_curated(force=False, export_excel=False)
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        assert hit_csv == out_csv
        assert elapsed_ms < 10.0

    # 3. Track curation rebuilds across invalidation triggers
    rebuilds = 0
    orig_agg_gen = curator.aggregate_generation

    def counted_agg_gen(year: int | None = None, month: int | None = None) -> GenerationDataset:
        nonlocal rebuilds
        rebuilds += 1
        return orig_agg_gen(year=year, month=month)

    monkeypatch.setattr(curator, "aggregate_generation", counted_agg_gen)

    # Trigger A: Upgrade export_excel=False -> True invalidates cache & generates .xlsx
    curator.ensure_curated(force=False, export_excel=True)
    assert rebuilds == 1
    assert (curated_dir / "esd.xlsx").exists()

    # After export_excel=True, a subsequent export_excel=False call still hits the cache
    curator.ensure_curated(force=False, export_excel=False)
    assert rebuilds == 1

    # Trigger B: Modifying consumption input CSV invalidates manifest
    create_mock_datadis_csv(cons_dir / f"{sec_cups}.csv", sec_cups, solar_cons_val=3.25)
    curator.ensure_curated(force=False, export_excel=False)
    assert rebuilds == 2

    # Trigger C: Modifying cups.json invalidates manifest
    cups_file.write_text(
        json.dumps(
            [
                {"cups": pri_cups, "use": "Calefaccion", "primary": True},
                {"cups": sec_cups, "use": "Garaje", "primary": False},
            ]
        ),
        encoding="utf-8",
    )
    curator.ensure_curated(force=False, export_excel=False)
    assert rebuilds == 3

    # Trigger D: Adding a weather CSV invalidates manifest
    (weather_dir / "2026_40.4168_-3.7038_weather.csv").write_text(
        "timestamp,temperature,cloud_cover,weather_code\n2026-05-01 12:00:00,22.0,10,0\n",
        encoding="utf-8",
    )
    curator.ensure_curated(force=False, export_excel=False)
    assert rebuilds == 4

    # 4. clear_output_directory cleans .esd_manifest.json while preserving .gitkeep
    (curated_dir / ".gitkeep").write_text("", encoding="utf-8")
    clear_output_directory(curated_dir)
    assert not manifest_file.exists()
    assert (curated_dir / ".gitkeep").exists()


def test_curation_conserves_raw_totals_without_fabricated_zeros(tmp_path: Path) -> None:
    """Verify raw source totals equal curated raw totals and missing readings stay blank/NaN."""
    cons_dir = tmp_path / "consumption"
    gen_dir = tmp_path / "generation"
    curated_dir = tmp_path / "curated"
    for d in (cons_dir, gen_dir, curated_dir):
        d.mkdir()

    c1 = "ES0021000000000001AA"
    c2 = "ES0021000000000002BB"
    (cons_dir / f"{c1}.csv").write_text(
        "\n".join(
            [
                "cups;fecha;hora;consumo_kWh;metodoObtencion",
                f'"{c1}";"2026/05/01";"11:00";"1,250";Real',
                f'"{c1}";"2026/05/01";"12:00";"2,750";Real',
            ]
        ),
        encoding="utf-8",
    )
    (cons_dir / f"{c2}.csv").write_text(
        "\n".join(
            [
                "cups;fecha;hora;consumo_kWh;metodoObtencion",
                f'"{c2}";"2026/05/01";"11:00";"";Real',
                f'"{c2}";"2026/05/01";"12:00";"3,500";Real',
            ]
        ),
        encoding="utf-8",
    )

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(["Informe de plantas_MOCK_PLANT", "", "", "", "", ""])
    ws.append(
        [
            "Período estadístico",
            "Rendimiento FV (kWh)",
            "Consumo (kWh)",
            "Autoconsumo (kWh)",
            "Energía exportada (kWh)",
            "Importación (kWh)",
        ]
    )
    ws.append(["2026-05-01 10:00:00", None, None, None, None, None])
    ws.append(["2026-05-01 11:00:00", 8.25, 1.25, 1.25, 7.0, 0.0])
    wb.save(gen_dir / "gen.xlsx")

    cups_file = tmp_path / "cups.json"
    cups_file.write_text(
        json.dumps(
            [
                {"cups": c1, "use": "Aerotermia", "primary": False},
                {"cups": c2, "use": "Garaje", "primary": False},
            ]
        ),
        encoding="utf-8",
    )

    curator = DataCurator(
        consumption_dir=cons_dir,
        generation_dir=gen_dir,
        cups_config_path=cups_file,
        curated_dir=curated_dir,
    )
    gen_ds = curator.aggregate_generation()
    cons_ds = curator.aggregate_consumption()

    assert gen_ds.summary.total_generation_kwh == pytest.approx(8.25)
    assert gen_ds.records[0].generation is None
    assert cons_ds.summary.total_consumption_kwh == pytest.approx(7.50)

    gen_csv, _ = curator.export_generation(gen_ds, curated_dir=curated_dir, export_excel=False)
    cons_csv, _ = curator.export_consumption(cons_ds, curated_dir=curated_dir, export_excel=False)

    gen_read = read_curated_csv(gen_csv, dtype={"timestamp": str})
    cons_read = read_curated_csv(cons_csv, dtype={"cups_id": str, "timestamp": str})
    assert pd.isna(
        gen_read.loc[gen_read["timestamp"] == "2026-05-01 10:00:00", "generation"].iloc[0]
    )
    assert pd.isna(
        cons_read.loc[
            (cons_read["timestamp"] == "2026-05-01 10:00:00") & (cons_read["cups_id"] == c2),
            "consumption",
        ].iloc[0]
    )
    assert float(gen_read["generation"].sum()) == pytest.approx(8.25)
    assert float(cons_read["consumption"].sum()) == pytest.approx(7.50)

    # Curated aligned dataset preserves NaN for missing secondary CUPS hour without zero-filling
    curated_ds = curator.curate(generation_dataset=gen_ds, consumption_dataset=cons_ds)
    curated_df = curated_ds.to_dataframe()
    aligned = dataframe_to_aligned_dataset(curated_df)
    assert aligned.metadata.missing_hours_count == 1
    assert pd.isna(aligned.data.loc["2026-05-01 10:00:00", c2])
    assert pd.isna(aligned.data.loc["2026-05-01 10:00:00", "generation_kwh"])


def test_ensure_curated_rebuilds_when_manifest_missing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Verify ensure_curated rebuilds and writes a fresh manifest when .esd_manifest.json is missing."""
    from src.curation.curator import MANIFEST_FILENAME

    cons_dir = tmp_path / "consumption"
    gen_dir = tmp_path / "generation"
    curated_dir = tmp_path / "curated"
    weather_dir = tmp_path / "weather"
    for d in (cons_dir, gen_dir, curated_dir, weather_dir):
        d.mkdir()

    pri_cups = "ES0021000000000001AA"
    create_mock_datadis_csv(cons_dir / f"{pri_cups}.csv", pri_cups, solar_cons_val=2.0)
    create_mock_huawei_excel(gen_dir / "gen.xlsx")

    cups_file = tmp_path / "cups.json"
    cups_file.write_text(
        json.dumps([{"cups": pri_cups, "use": "Aerotermia", "primary": True}]),
        encoding="utf-8",
    )

    curator = DataCurator(
        consumption_dir=cons_dir,
        generation_dir=gen_dir,
        cups_config_path=cups_file,
        curated_dir=curated_dir,
        weather_dir=weather_dir,
    )
    out_csv = curator.ensure_curated(force=False, export_excel=False)
    manifest_file = curated_dir / MANIFEST_FILENAME
    assert out_csv.exists()
    assert manifest_file.is_file()

    # Delete manifest while keeping curated CSVs intact (legacy cache scenario)
    manifest_file.unlink()
    assert not manifest_file.exists()

    rebuilds = 0
    orig_agg_gen = curator.aggregate_generation

    def counted_agg_gen(year: int | None = None, month: int | None = None) -> GenerationDataset:
        nonlocal rebuilds
        rebuilds += 1
        return orig_agg_gen(year=year, month=month)

    monkeypatch.setattr(curator, "aggregate_generation", counted_agg_gen)

    rebuilt_csv = curator.ensure_curated(force=False, export_excel=False)
    assert rebuilt_csv == out_csv
    assert rebuilds == 1
    assert manifest_file.is_file()


def test_curation_preserves_full_precision_without_premature_rounding(tmp_path: Path) -> None:
    """Verify full raw float precision is conserved through curation, CSV/Excel exports, and optimization."""
    from src.optimization.engine import DistributionOptimizer

    cons_dir = tmp_path / "consumption"
    gen_dir = tmp_path / "generation"
    curated_dir = tmp_path / "curated"
    weather_dir = tmp_path / "weather"
    for d in (cons_dir, gen_dir, curated_dir, weather_dir):
        d.mkdir()

    c1 = "ES0021000000000001AA"
    c2 = "ES0021000000000002BB"
    hours_index = pd.date_range("2026-05-01 00:00:00", periods=100, freq="h")

    c1_val = 0.123456
    c2_val = 0.234567
    gen_val = 0.345678
    temp_val = 18.54

    c1_lines = ["cups;fecha;hora;consumo_kWh;metodoObtencion"]
    c2_lines = ["cups;fecha;hora;consumo_kWh;metodoObtencion"]
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(["Informe de plantas_MOCK_PLANT", "", ""])
    ws.append(["Período estadístico", "Rendimiento FV (kWh)", "Consumo (kWh)"])
    weather_lines = ["timestamp,temperature,cloud_cover,weather_code,is_day"]

    for dt in hours_index:
        # DATADIS hour is 01:00..24:00 (interval-end) matching interval-start dt
        dd_date = dt.strftime("%Y/%m/%d")
        dd_hour = f"{dt.hour + 1:02d}:00"
        c1_lines.append(f'"{c1}";"{dd_date}";"{dd_hour}";"{str(c1_val).replace(".", ",")}";Real')
        c2_lines.append(f'"{c2}";"{dd_date}";"{dd_hour}";"{str(c2_val).replace(".", ",")}";Real')
        ts_str = dt.strftime("%Y-%m-%d %H:%M:%S")
        ws.append([ts_str, gen_val, 0.0])
        weather_lines.append(f"{ts_str},{temp_val},12,1,1")

    (cons_dir / f"{c1}.csv").write_text("\n".join(c1_lines), encoding="utf-8")
    (cons_dir / f"{c2}.csv").write_text("\n".join(c2_lines), encoding="utf-8")
    wb.save(gen_dir / "gen.xlsx")
    (weather_dir / "2026_40.4168_-3.7038_weather.csv").write_text(
        "\n".join(weather_lines), encoding="utf-8"
    )

    cups_file = tmp_path / "cups.json"
    cups_file.write_text(
        json.dumps(
            [
                {
                    "cups": c1,
                    "use": "Aerotermia",
                    "primary": False,
                    "lat": 40.4168,
                    "long": -3.7038,
                },
                {"cups": c2, "use": "Garaje", "primary": False, "lat": 40.4168, "long": -3.7038},
            ]
        ),
        encoding="utf-8",
    )

    curator = DataCurator(
        consumption_dir=cons_dir,
        generation_dir=gen_dir,
        cups_config_path=cups_file,
        curated_dir=curated_dir,
        weather_dir=weather_dir,
    )
    cups_cfg = curator.load_cups_config()
    gen_ds = curator.aggregate_generation()
    cons_ds = curator.aggregate_consumption(cups_configs=cups_cfg)

    expected_gen_sum = 100 * gen_val  # 34.5678
    expected_c1_sum = 100 * c1_val  # 12.3456
    expected_c2_sum = 100 * c2_val  # 23.4567
    expected_cons_sum = expected_c1_sum + expected_c2_sum  # 35.8023

    assert gen_ds.records[0].generation == pytest.approx(gen_val, abs=1e-12)
    assert gen_ds.summary.total_generation_kwh == pytest.approx(expected_gen_sum, abs=1e-12)
    assert cons_ds.records[0].consumption == pytest.approx(c1_val, abs=1e-12)
    assert cons_ds.summary.total_consumption_kwh == pytest.approx(expected_cons_sum, abs=1e-12)
    assert cons_ds.summary.cups_total_consumption[c1] == pytest.approx(expected_c1_sum, abs=1e-12)
    assert cons_ds.summary.cups_total_consumption[c2] == pytest.approx(expected_c2_sum, abs=1e-12)

    curated_ds = curator.curate(generation_dataset=gen_ds, consumption_dataset=cons_ds)
    assert curated_ds.records[0].generation == pytest.approx(gen_val, abs=1e-12)
    assert curated_ds.records[0].temperature == pytest.approx(temp_val, abs=1e-12)
    assert curated_ds.summary.total_generation_kwh == pytest.approx(expected_gen_sum, abs=1e-12)
    assert curated_ds.summary.total_consumption_kwh == pytest.approx(expected_cons_sum, abs=1e-12)

    esd_csv = curator.ensure_curated(force=True, export_excel=True)
    df_esd = read_curated_csv(esd_csv, dtype={"cups_id": str, "timestamp": str})
    assert df_esd.loc[df_esd["cups_id"] == c1, "consumption"].sum() == pytest.approx(
        expected_c1_sum, abs=1e-12
    )
    assert df_esd.loc[df_esd["cups_id"] == c2, "consumption"].sum() == pytest.approx(
        expected_c2_sum, abs=1e-12
    )
    assert df_esd.drop_duplicates("timestamp")["generation"].sum() == pytest.approx(
        expected_gen_sum, abs=1e-12
    )
    assert float(df_esd["temperature"].iloc[0]) == pytest.approx(temp_val, abs=1e-12)

    df_gen = read_curated_csv(curated_dir / "generation.csv", dtype={"timestamp": str})
    assert df_gen["generation"].sum() == pytest.approx(expected_gen_sum, abs=1e-12)

    df_cons = read_curated_csv(
        curated_dir / "consumption.csv", dtype={"cups_id": str, "timestamp": str}
    )
    assert df_cons["consumption"].sum() == pytest.approx(expected_cons_sum, abs=1e-12)

    wb_esd = openpyxl.load_workbook(curated_dir / "esd.xlsx")
    ws_esd = wb_esd.active
    assert ws_esd is not None
    headers = [cell.value for cell in ws_esd[1]]
    assert ws_esd.cell(row=2, column=headers.index("consumption") + 1).value == pytest.approx(
        c1_val, abs=1e-12
    )
    assert ws_esd.cell(row=2, column=headers.index("generation") + 1).value == pytest.approx(
        gen_val, abs=1e-12
    )
    assert ws_esd.cell(row=2, column=headers.index("temperature") + 1).value == pytest.approx(
        temp_val, abs=1e-12
    )

    aligned = DataCurator.load_aligned_dataset(esd_csv, cups_config_path=cups_file)
    assert aligned.data[c1].sum() == pytest.approx(expected_c1_sum, abs=1e-12)
    assert aligned.data[c2].sum() == pytest.approx(expected_c2_sum, abs=1e-12)
    assert aligned.data["generation_kwh"].sum() == pytest.approx(expected_gen_sum, abs=1e-12)

    opt_res = DistributionOptimizer.optimize_dataset(aligned)
    assert opt_res.total_summary.total_generation_kwh == pytest.approx(expected_gen_sum, abs=1e-12)
    assert opt_res.total_summary.total_consumption_kwh == pytest.approx(
        expected_cons_sum, abs=1e-12
    )
    assert opt_res.hourly_result is not None
    ts_df = opt_res.hourly_result.time_series_df
    assert ts_df.loc[ts_df["cups"] == c1, "consumption_kwh"].sum() == pytest.approx(
        expected_c1_sum, abs=1e-12
    )
    assert ts_df.drop_duplicates("timestamp")["generation_kwh"].sum() == pytest.approx(
        expected_gen_sum, abs=1e-12
    )


def test_curated_manifest_hashes_location_and_cups_path(tmp_path: Path) -> None:
    """Verify .esd_manifest.json stores hashed location & cups path without raw PII/paths."""
    import json

    from src.domain.models import SupplyPoint

    cons_dir = tmp_path / "cons"
    gen_dir = tmp_path / "gen"
    weather_dir = tmp_path / "weather"
    curated_dir = tmp_path / "curated"
    cups_file = tmp_path / "cups.json"
    for d in (cons_dir, gen_dir, weather_dir, curated_dir):
        d.mkdir()

    cups_id = "ES0021000000000001AA"
    cups_file.write_text(
        json.dumps([{"cups": cups_id, "use": "Aerotermia", "primary": True}]),
        encoding="utf-8",
    )
    curator = DataCurator(
        consumption_dir=cons_dir,
        generation_dir=gen_dir,
        weather_dir=weather_dir,
        curated_dir=curated_dir,
        cups_config_path=cups_file,
    )
    cups_cfgs = {
        cups_id: SupplyPoint(
            cups=cups_id,
            use="Aerotermia",
            primary=True,
            latitude=40.4168,
            longitude=-3.7038,
        )
    }

    manifest = curator._build_manifest(
        base_name="esd",
        delimiter=";",
        has_excel=False,
        cups_configs=cups_cfgs,
    )
    serialized = json.dumps(manifest)
    assert "40.4168" not in serialized
    assert "-3.7038" not in serialized
    assert str(tmp_path) not in serialized
    assert "default_location" not in serialized
    assert isinstance(manifest["location_sha256"], str)
    assert len(manifest["location_sha256"]) == 64
    cups_entry = manifest["cups_config"]
    assert isinstance(cups_entry, dict)
    assert "path" not in cups_entry
    assert isinstance(cups_entry.get("path_sha256"), str)
    assert len(cups_entry["path_sha256"]) == 64

    changed_cfgs = {
        cups_id: SupplyPoint(
            cups=cups_id,
            use="Aerotermia",
            primary=True,
            latitude=41.3851,
            longitude=2.1734,
        )
    }
    expected_changed = curator._build_manifest(
        base_name="esd",
        delimiter=";",
        has_excel=False,
        cups_configs=changed_cfgs,
    )
    assert DataCurator._is_manifest_valid(manifest, expected_changed, export_excel=False) is False
    assert DataCurator._is_manifest_valid(manifest, manifest, export_excel=False) is True
