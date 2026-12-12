"""Unit tests for the DataDoctor diagnostic engine and CLI doctor command."""

from __future__ import annotations

from pathlib import Path

import openpyxl
import pandas as pd
import pytest
from typer.testing import CliRunner

from src.cli import app
from src.ingestion.doctor import DataDoctor

runner = CliRunner()


def test_doctor_missing_directories(tmp_path: Path) -> None:
    non_existent = tmp_path / "does_not_exist"
    doc = DataDoctor(consumption_dir=non_existent, generation_dir=non_existent)
    report = doc.diagnose()
    assert report.overall_status == "error"
    assert not report.can_calculate


def test_doctor_detects_unexpected_gaps(tmp_path: Path) -> None:
    c_dir = tmp_path / "consumption"
    g_dir = tmp_path / "generation"
    c_dir.mkdir()
    g_dir.mkdir()

    # Create 48-hour consumption CSV with 5 hours missing
    # Hours 01:00 to 24:00 on Day 1, but Day 2 skips hours 10:00 to 14:00
    dates = pd.date_range("2026-05-01 00:00:00", "2026-05-02 23:00:00", freq="h")
    rows = []
    for dt in dates:
        if dt.day == 2 and 10 <= dt.hour <= 14:
            continue  # Skip 5 hours
        datadis_hour = f"{dt.hour + 1:02d}:00"
        date_str = dt.strftime("%Y/%m/%d")
        rows.append(f"ES0021000000000001AA;{date_str};{datadis_hour};0,250;IBERDROLA;R")

    (c_dir / "ES0021000000000001AA.csv").write_text(
        "CUPS;Fecha;Hora;Consumo_kWh;Metodo;Tipo\n" + "\n".join(rows),
        encoding="utf-8",
    )

    # Huawei Excel covering the same 48 hours without gaps
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(["Informe de plantas", "", ""])
    ws.append(["Período estadístico", "Rendimiento FV (kWh)", "Rendimiento del inversor (kWh)"])
    for dt in dates:
        ws.append([dt.strftime("%Y-%m-%d %H:%M:%S"), 2.5, 2.5])
    wb.save(g_dir / "generation.xlsx")

    doc = DataDoctor(consumption_dir=c_dir, generation_dir=g_dir)
    report = doc.diagnose()

    assert report.overall_status == "warning"
    assert len(report.consumption_results) == 1
    c_res = report.consumption_results[0]
    assert c_res.missing_hours == 5
    assert len(c_res.gaps) == 1
    assert c_res.gaps[0].missing_hours == 5


def test_doctor_detects_inactive_meter(tmp_path: Path) -> None:
    c_dir = tmp_path / "consumption"
    g_dir = tmp_path / "generation"
    c_dir.mkdir()
    g_dir.mkdir()

    dates = pd.date_range("2026-05-01 00:00:00", "2026-05-01 23:00:00", freq="h")
    rows = []
    for dt in dates:
        datadis_hour = f"{dt.hour + 1:02d}:00"
        date_str = dt.strftime("%Y/%m/%d")
        rows.append(f"ES0021000000000002BB;{date_str};{datadis_hour};0,000;IBERDROLA;R")

    (c_dir / "inactive.csv").write_text(
        "CUPS;Fecha;Hora;Consumo_kWh;Metodo;Tipo\n" + "\n".join(rows),
        encoding="utf-8",
    )

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(["Informe de plantas", "", ""])
    ws.append(["Período estadístico", "Rendimiento FV (kWh)", "Rendimiento del inversor (kWh)"])
    for dt in dates:
        ws.append([dt.strftime("%Y-%m-%d %H:%M:%S"), 1.0, 1.0])
    wb.save(g_dir / "gen.xlsx")

    doc = DataDoctor(consumption_dir=c_dir, generation_dir=g_dir)
    report = doc.diagnose()

    assert report.overall_status == "warning"
    c_res = report.consumption_results[0]
    assert c_res.zero_ratio_pct == 100.0
    assert any("Inactive meter" in note for note in c_res.notes)


def test_cli_doctor_command() -> None:
    res = runner.invoke(app, ["doctor", "--lang", "en"])
    assert res.exit_code == 0
    assert "ESD DATA DOCTOR DIAGNOSTIC REPORT" in res.output
    assert "Participating CUPS" in res.output
    assert "Consumption Data Health" in res.output
    assert "Data Sources (Generation & Weather)" in res.output
    assert "Huawei PV Generation" in res.output
    assert "Open-Meteo Weather" in res.output
    # Verify color tags are parsed and not output as literal markup tags
    assert "[green]" not in res.output
    assert "[/green]" not in res.output
    assert "[yellow]" not in res.output
    assert "[/yellow]" not in res.output


def test_cli_doctor_verbose() -> None:
    res = runner.invoke(app, ["doctor", "--verbose", "--lang", "en"])
    assert res.exit_code == 0
    assert "ESD DATA DOCTOR DIAGNOSTIC REPORT" in res.output


def test_doctor_cups_use_enrichment(tmp_path: Path) -> None:
    """Ensure DataDoctor loads CUPS configuration and attaches uses to SeriesCheckResult."""
    c_dir = tmp_path / "consumption"
    g_dir = tmp_path / "generation"
    c_dir.mkdir()
    g_dir.mkdir()

    dates = pd.date_range("2026-05-01 00:00:00", "2026-05-01 23:00:00", freq="h")
    rows = []
    for dt in dates:
        datadis_hour = f"{dt.hour + 1:02d}:00"
        date_str = dt.strftime("%Y/%m/%d")
        rows.append(f"ES0021000000000001AA;{date_str};{datadis_hour};1,250;IBERDROLA;R")

    (c_dir / "cups1.csv").write_text(
        "CUPS;Fecha;Hora;Consumo_kWh;Metodo;Tipo\n" + "\n".join(rows),
        encoding="utf-8",
    )

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(["Informe de plantas", "", ""])
    ws.append(["Período estadístico", "Rendimiento FV (kWh)", "Rendimiento del inversor (kWh)"])
    for dt in dates:
        ws.append([dt.strftime("%Y-%m-%d %H:%M:%S"), 2.0, 2.0])
    wb.save(g_dir / "gen.xlsx")

    # Create synthetic cups.json
    cups_file = tmp_path / "cups.json"
    cups_file.write_text(
        '[{"cups": "ES0021000000000001AA", "use": "Central Heat Pump", "primary": true}]',
        encoding="utf-8",
    )

    doc = DataDoctor(
        consumption_dir=c_dir,
        generation_dir=g_dir,
        cups_config_path=cups_file,
    )
    report = doc.diagnose()

    assert len(report.consumption_results) == 1
    c_res = report.consumption_results[0]
    assert c_res.identifier == "ES0021000000000001AA"
    assert c_res.use == "Central Heat Pump"
    assert c_res.is_primary is True


def test_doctor_weather_checks(tmp_path: Path) -> None:
    """Ensure DataDoctor audits weather CSV files and checks time-series continuity."""
    c_dir = tmp_path / "consumption"
    g_dir = tmp_path / "generation"
    w_dir = tmp_path / "weather"
    c_dir.mkdir()
    g_dir.mkdir()
    w_dir.mkdir()

    dates = pd.date_range("2026-05-01 00:00:00", "2026-05-02 23:00:00", freq="h")
    c_rows = []
    for dt in dates:
        datadis_hour = f"{dt.hour + 1:02d}:00"
        date_str = dt.strftime("%Y/%m/%d")
        c_rows.append(f"ES0021000000000001AA;{date_str};{datadis_hour};0,500;IBERDROLA;R")
    (c_dir / "cups.csv").write_text(
        "CUPS;Fecha;Hora;Consumo_kWh;Metodo;Tipo\n" + "\n".join(c_rows),
        encoding="utf-8",
    )

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(["Informe de plantas", "", ""])
    ws.append(["Período estadístico", "Rendimiento FV (kWh)", "Rendimiento del inversor (kWh)"])
    for dt in dates:
        ws.append([dt.strftime("%Y-%m-%d %H:%M:%S"), 3.0, 3.0])
    wb.save(g_dir / "gen.xlsx")

    # Clean weather CSV covering same 48 hours
    w_rows = ["timestamp,temperature,cloud_cover,weather_code"]
    for dt in dates:
        w_rows.append(f"{dt.strftime('%Y-%m-%d %H:%M:%S')},18.5,10,1")
    (w_dir / "2026_weather.csv").write_text("\n".join(w_rows), encoding="utf-8")

    doc = DataDoctor(
        consumption_dir=c_dir,
        generation_dir=g_dir,
        weather_dir=w_dir,
    )
    report = doc.diagnose()

    assert report.weather_result is not None
    assert report.weather_result.status == "ok"
    assert report.weather_result.total_records == 48
    assert report.weather_result.missing_hours == 0
    assert report.overall_status == "ok"


def test_doctor_weather_incomplete_coverage(tmp_path: Path) -> None:
    """Ensure DataDoctor flags warning when weather data does not cover optimization window."""
    c_dir = tmp_path / "consumption"
    g_dir = tmp_path / "generation"
    w_dir = tmp_path / "weather"
    c_dir.mkdir()
    g_dir.mkdir()
    w_dir.mkdir()

    dates = pd.date_range("2026-05-01 00:00:00", "2026-05-02 23:00:00", freq="h")
    c_rows = []
    for dt in dates:
        datadis_hour = f"{dt.hour + 1:02d}:00"
        date_str = dt.strftime("%Y/%m/%d")
        c_rows.append(f"ES0021000000000001AA;{date_str};{datadis_hour};0,500;IBERDROLA;R")
    (c_dir / "cups.csv").write_text(
        "CUPS;Fecha;Hora;Consumo_kWh;Metodo;Tipo\n" + "\n".join(c_rows),
        encoding="utf-8",
    )

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(["Informe de plantas", "", ""])
    ws.append(["Período estadístico", "Rendimiento FV (kWh)", "Rendimiento del inversor (kWh)"])
    for dt in dates:
        ws.append([dt.strftime("%Y-%m-%d %H:%M:%S"), 3.0, 3.0])
    wb.save(g_dir / "gen.xlsx")

    # Incomplete weather CSV: only covers Day 1 (first 24h)
    w_rows = ["timestamp,temperature,cloud_cover,weather_code"]
    for dt in dates[:24]:
        w_rows.append(f"{dt.strftime('%Y-%m-%d %H:%M:%S')},18.5,10,1")
    (w_dir / "2026_weather.csv").write_text("\n".join(w_rows), encoding="utf-8")

    doc = DataDoctor(
        consumption_dir=c_dir,
        generation_dir=g_dir,
        weather_dir=w_dir,
    )
    report = doc.diagnose()

    assert report.weather_result is not None
    assert report.weather_result.status == "warning"
    assert any("does not fully cover" in n for n in report.weather_result.notes)
    assert report.overall_status == "warning"
    assert report.can_calculate is True


def test_cli_doctor_config_first_paths(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Ensure doctor resolves custom cups_file and weather_dir from config and rejects legacy flags."""
    from src.config import AppConfig

    cups_file = tmp_path / "custom_cups.json"
    cups_file.write_text("[]", encoding="utf-8")
    w_dir = tmp_path / "custom_weather"
    w_dir.mkdir()

    monkeypatch.setattr(
        "src.cli.load_config",
        lambda: AppConfig(
            cups_config_path=str(cups_file),
            weather_dir=str(w_dir),
            language="en",
        ),
    )

    res = runner.invoke(app, ["doctor", "--lang", "en"])
    assert res.exit_code == 0
    assert "ESD DATA DOCTOR DIAGNOSTIC REPORT" in res.output

    assert runner.invoke(app, ["doctor", "--cups-file", str(cups_file)]).exit_code != 0
    assert runner.invoke(app, ["doctor", "--weather-dir", str(w_dir)]).exit_code != 0


def test_doctor_detects_prolonged_inverter_telemetry_outage(tmp_path: Path) -> None:
    """Verify DataDoctor flags a warning when generation has >=48 consecutive zero-generation hours."""
    c_dir = tmp_path / "consumption"
    g_dir = tmp_path / "generation"
    c_dir.mkdir()
    g_dir.mkdir()

    dates = pd.date_range("2026-09-01 00:00:00", "2026-09-04 23:00:00", freq="h")
    c_rows = []
    for dt in dates:
        datadis_hour = f"{dt.hour + 1:02d}:00"
        c_rows.append(
            f"ES0021000000000001AA;{dt.strftime('%Y/%m/%d')};{datadis_hour};1,000;IBERDROLA;R"
        )
    (c_dir / "cups.csv").write_text(
        "CUPS;Fecha;Hora;Consumo_kWh;Metodo;Tipo\n" + "\n".join(c_rows),
        encoding="utf-8",
    )

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(["Informe de plantas", "", ""])
    ws.append(["Período estadístico", "Rendimiento FV (kWh)", "Rendimiento del inversor (kWh)"])
    for dt in dates:
        # Day 1 has solar at 12:00, Days 2-4 (72 hours) are completely offline (None)
        gen_val = 25.0 if (dt.day == 1 and dt.hour == 12) else None
        ws.append([dt.strftime("%Y-%m-%d %H:%M:%S"), gen_val, gen_val])
    wb.save(g_dir / "gen.xlsx")

    doc = DataDoctor(consumption_dir=c_dir, generation_dir=g_dir, weather_dir=None)
    report = doc.diagnose()
    assert report.generation_result is not None
    assert report.generation_result.status == "warning"
    assert any("inverter telemetry outage" in n for n in report.generation_result.notes)


def test_doctor_filters_unconfigured_cups_and_logs_summary_message(tmp_path: Path) -> None:
    """Filter consumption diagnostics to active CUPS in cups.json and record excluded CUPS."""
    c_dir = tmp_path / "consumption"
    g_dir = tmp_path / "generation"
    c_dir.mkdir()
    g_dir.mkdir()

    active_cups = "ES0021000000000001AA"
    extra_cups = "ES0021000000000099ZZ"
    dates = pd.date_range("2026-05-01 00:00:00", "2026-05-01 23:00:00", freq="h")

    for cups_id in (active_cups, extra_cups):
        rows = [
            f"{cups_id};{dt.strftime('%Y/%m/%d')};{dt.hour + 1:02d}:00;1,000;IBERDROLA;R"
            for dt in dates
        ]
        (c_dir / f"{cups_id}.csv").write_text(
            "CUPS;Fecha;Hora;Consumo_kWh;Metodo;Tipo\n" + "\n".join(rows),
            encoding="utf-8",
        )

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(["Informe de plantas", "", ""])
    ws.append(["Período estadístico", "Rendimiento FV (kWh)", "Rendimiento del inversor (kWh)"])
    for dt in dates:
        ws.append([dt.strftime("%Y-%m-%d %H:%M:%S"), 2.0, 2.0])
    wb.save(g_dir / "gen.xlsx")

    cups_file = tmp_path / "cups.json"
    cups_file.write_text(
        f'[{{"cups": "{active_cups}", "use": "Aerotermia", "primary": true}}]',
        encoding="utf-8",
    )

    doc = DataDoctor(
        consumption_dir=c_dir,
        generation_dir=g_dir,
        weather_dir=None,
        cups_config_path=cups_file,
    )
    report = doc.diagnose()

    assert [c.identifier for c in report.consumption_results] == [active_cups]
    assert report.overlap.participating_cups == [active_cups]
    assert report.can_calculate is True
    assert any(extra_cups in msg for msg in report.summary_messages)


def test_doctor_reports_duplicates_pre_dedup_and_clean_autumn_dst(tmp_path: Path) -> None:
    """Count pre-deduplication duplicates cleanly while keeping single-file autumn DST duplicate_records == 0."""
    c_dir = tmp_path / "consumption"
    g_dir = tmp_path / "generation"
    c_dir.mkdir()
    g_dir.mkdir()

    cups = "ES0021000000000001AA"
    # File 1 covers autumn DST Sunday 2026-10-25 (25 hours in CSV -> consolidated to 24 canonical hours)
    dst_rows = [f"{cups};2026/10/25;{h:02d}:00;0,500;IBERDROLA;R" for h in range(1, 26)]
    (c_dir / "a_oct25.csv").write_text(
        "CUPS;Fecha;Hora;Consumo_kWh;Metodo;Tipo\n" + "\n".join(dst_rows),
        encoding="utf-8",
    )

    # First check clean autumn DST (no overlapping file): duplicate_records == 0
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(["Informe de plantas", "", ""])
    ws.append(["Período estadístico", "Rendimiento FV (kWh)"])
    for h in range(24):
        if h == 2:
            ws.append(["2026-10-25 02:00:00 DST", 0.0])
            ws.append(["2026-10-25 02:00:00", 0.0])
        else:
            ws.append([f"2026-10-25 {h:02d}:00:00", 1.5 if 9 <= h <= 17 else 0.0])
    wb.save(g_dir / "gen_a.xlsx")

    doc_clean = DataDoctor(consumption_dir=c_dir, generation_dir=g_dir, weather_dir=None)
    report_clean = doc_clean.diagnose()
    assert report_clean.consumption_results[0].duplicate_records == 0
    assert report_clean.generation_result is not None
    assert report_clean.generation_result.duplicate_records == 0
    assert report_clean.can_calculate is True

    # Now add overlapping partial export for 2026-10-25 -> real duplicate timestamps across files!
    overlap_rows = [f"{cups};2026/10/25;{h:02d}:00;0,500;IBERDROLA;R" for h in range(1, 6)]
    (c_dir / "b_oct25_overlap.csv").write_text(
        "CUPS;Fecha;Hora;Consumo_kWh;Metodo;Tipo\n" + "\n".join(overlap_rows),
        encoding="utf-8",
    )
    wb.save(g_dir / "gen_b.xlsx")

    doc_dup = DataDoctor(consumption_dir=c_dir, generation_dir=g_dir, weather_dir=None)
    report_dup = doc_dup.diagnose()
    assert report_dup.consumption_results[0].duplicate_records == 5
    assert report_dup.consumption_results[0].status == "warning"
    assert report_dup.generation_result is not None
    assert report_dup.generation_result.duplicate_records == 24
    assert report_dup.generation_result.status == "warning"
    assert report_dup.overlap.common_hours == 24
    assert report_dup.can_calculate is True


def test_doctor_empty_directories_handled_without_exception(tmp_path: Path) -> None:
    """Empty consumption and generation directories should return a graceful error report without raising."""
    c_dir = tmp_path / "consumption"
    g_dir = tmp_path / "generation"
    c_dir.mkdir()
    g_dir.mkdir()

    doc = DataDoctor(consumption_dir=c_dir, generation_dir=g_dir, weather_dir=None)
    report = doc.diagnose()

    assert report.consumption_results == []
    assert report.generation_result is None
    assert report.overall_status == "error"
    assert report.can_calculate is False
    assert len(report.summary_messages) >= 2


def test_doctor_consumption_only_audit_without_generation(tmp_path: Path) -> None:
    """Allow consumption diagnostics when generation_dir is missing or empty, setting can_calculate=False."""
    c_dir = tmp_path / "consumption"
    c_dir.mkdir()
    missing_g_dir = tmp_path / "missing_generation"

    cups = "ES0021000000000001AA"
    dates = pd.date_range("2026-05-01 00:00:00", "2026-05-02 23:00:00", freq="h")
    rows = []
    for dt in dates:
        if dt.day == 2 and dt.hour in (10, 11):
            continue  # 2-hour gap
        rows.append(f"{cups};{dt.strftime('%Y/%m/%d')};{dt.hour + 1:02d}:00;0,750;IBERDROLA;R")
    (c_dir / f"{cups}.csv").write_text(
        "CUPS;Fecha;Hora;Consumo_kWh;Metodo;Tipo\n" + "\n".join(rows),
        encoding="utf-8",
    )

    doc_missing = DataDoctor(consumption_dir=c_dir, generation_dir=missing_g_dir, weather_dir=None)
    report_missing = doc_missing.diagnose()

    assert len(report_missing.consumption_results) == 1
    assert report_missing.consumption_results[0].missing_hours == 2
    assert report_missing.generation_result is None
    assert report_missing.overlap.status == "warning"
    assert report_missing.can_calculate is False
    assert report_missing.overall_status == "warning"

    # Also test when generation_dir exists but is empty
    empty_g_dir = tmp_path / "empty_generation"
    empty_g_dir.mkdir()
    doc_empty = DataDoctor(consumption_dir=c_dir, generation_dir=empty_g_dir, weather_dir=None)
    report_empty = doc_empty.diagnose()
    assert len(report_empty.consumption_results) == 1
    assert report_empty.generation_result is None
    assert report_empty.can_calculate is False
    assert report_empty.overall_status == "warning"


def test_doctor_flags_physically_impossible_telemetry_non_destructively(tmp_path: Path) -> None:
    """Flag gen < exported hours in DataDoctor without altering raw generation telemetry."""
    c_dir = tmp_path / "consumption"
    g_dir = tmp_path / "generation"
    c_dir.mkdir()
    g_dir.mkdir()

    cups = "ES0021000000000001AA"
    (c_dir / f"{cups}.csv").write_text(
        "\n".join(
            [
                "CUPS;Fecha;Hora;Consumo_kWh;Metodo;Tipo",
                f"{cups};2026/09/01;15:00;1,000;IBERDROLA;R",
                f"{cups};2026/09/01;16:00;1,000;IBERDROLA;R",
            ]
        ),
        encoding="utf-8",
    )

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(["Informe de plantas", "", "", "", "", ""])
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
    ws.append(["2026-09-01 14:00:00", 27.84, 0.0, 0.0, 49.74, 0.0])
    ws.append(["2026-09-01 15:00:00", 56.33, 17.64, 17.64, 38.69, 0.0])
    wb.save(g_dir / "gen.xlsx")

    report = DataDoctor(consumption_dir=c_dir, generation_dir=g_dir, weather_dir=None).diagnose()
    assert report.generation_result is not None
    assert report.generation_result.status == "warning"
    assert report.generation_result.telemetry_anomalies == 1
    assert any("physically impossible telemetry" in n for n in report.generation_result.notes)
