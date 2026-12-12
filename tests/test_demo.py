"""Tests for the GDPR-safe synthetic demo community, esd init --demo, and documentation upgrades."""

from __future__ import annotations

import shutil
from pathlib import Path

import pandas as pd
import pytest
from typer.testing import CliRunner

from src.cli import app
from src.config import (
    DEMO_LATITUDE,
    DEMO_LONGITUDE,
    AppConfig,
    get_demo_community_dir,
    load_config,
)
from src.ingestion.weather import OpenMeteoWeatherDownloader
from src.security import scan_directory
from src.services.calculation_service import CalculationRequest, CalculationService
from src.services.doctor_service import DoctorRequest, DoctorService

runner = CliRunner()


def test_demo_dataset_passes_gdpr_security_scan() -> None:
    """Bundled synthetic demo dataset must have zero GDPR or secret leaks."""
    demo_dir = get_demo_community_dir()
    assert demo_dir.is_dir()
    findings = scan_directory(demo_dir)
    assert findings == {}


def test_demo_dataset_doctor_detects_intentional_outage() -> None:
    """DataDoctor must mark the demo usable while flagging the planted July inverter dropout."""
    demo_dir = get_demo_community_dir()
    report = DoctorService.execute(
        DoctorRequest(
            consumption_dir=demo_dir / "consumption",
            generation_dir=demo_dir / "generation",
            weather_dir=demo_dir / "weather",
            cups_config_path=demo_dir / "cups" / "cups.json",
        )
    )
    assert report.can_calculate is True
    assert report.overlap.cups_count == 4
    assert report.overlap.common_hours == 2472
    assert report.generation_result is not None
    assert any(">=48h zero generation" in note for note in report.generation_result.notes)


def test_demo_dataset_calculate_end_to_end_offline(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """CalculationService must run completely offline on the demo dataset and export 8 files."""
    demo_dir = get_demo_community_dir()
    cons_dir = tmp_path / ".input" / "consumption"
    gen_dir = tmp_path / ".input" / "generation"
    weather_dir = tmp_path / ".input" / "weather"
    cur_dir = tmp_path / ".curated"
    out_dir = tmp_path / ".output"
    cups_path = tmp_path / ".input" / "cups" / "cups.json"

    shutil.copytree(demo_dir / "consumption", cons_dir)
    shutil.copytree(demo_dir / "generation", gen_dir)
    shutil.copytree(demo_dir / "weather", weather_dir)
    cups_path.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(demo_dir / "cups" / "cups.json", cups_path)

    def _fail_if_network_called(*args: object, **kwargs: object) -> object:
        raise AssertionError("Offline demo calculation unexpectedly attempted a weather download.")

    monkeypatch.setattr(OpenMeteoWeatherDownloader, "download_year", _fail_if_network_called)

    result = CalculationService.execute(
        CalculationRequest(
            consumption_dir=cons_dir,
            generation_dir=gen_dir,
            weather_dir=weather_dir,
            curated_dir=cur_dir,
            output_dir=out_dir,
            cups_config_path=cups_path,
            precision=0,
        )
    )

    assert len(result.exported_paths) == 8
    assert result.opt_result is not None
    opt = result.opt_result
    matrix = opt.build_matrix()

    aero = "ES0021000000000001AA"
    pool = "ES0021000000000002BB"
    garage = "ES0021000000000003CC"

    jan_aero = matrix.matrix[aero]["01"]
    jan_pool = matrix.matrix[pool]["01"]
    jul_pool = matrix.matrix[pool]["07"]
    assert jan_aero is not None and jan_pool is not None and jul_pool is not None
    assert jan_aero > jan_pool
    assert jul_pool > jan_pool

    for month_key in ("01", "07", "08"):
        garage_beta = matrix.matrix[garage][month_key]
        assert garage_beta is not None
        assert garage_beta >= 0.05

    # Verify behind-the-meter fake-zero recovery and Zero-Dropout Guard in esd.csv
    esd_df = pd.read_csv(result.curated_csv, sep=";", decimal=",")
    sunny_primary = esd_df[
        (esd_df["timestamp"] == "2026-07-05 12:00:00") & (esd_df["cups_id"] == aero)
    ].iloc[0]
    assert float(sunny_primary["raw_consumption"]) == pytest.approx(0.0)
    assert bool(sunny_primary["reconciled"]) is True
    assert float(sunny_primary["consumption"]) > 1.0

    dropout_primary = esd_df[
        (esd_df["timestamp"] == "2026-07-10 12:00:00") & (esd_df["cups_id"] == aero)
    ].iloc[0]
    assert float(dropout_primary["generation"]) == pytest.approx(0.0)
    assert bool(dropout_primary["reconciled"]) is False
    assert float(dropout_primary["consumption"]) > 1.0

    # Verify incomplete August flag in monthly generation export
    monthly_gen_csv = next(
        p for p in result.exported_paths if p.name.endswith("_esd_monthly_generation.csv")
    )
    mgen_df = pd.read_csv(monthly_gen_csv, sep=";", decimal=",")
    complete_by_period = dict(zip(mgen_df["period"], mgen_df["complete_month"], strict=True))
    assert complete_by_period["2025-01"] is True
    assert complete_by_period["2026-01"] is True
    assert complete_by_period["2026-07"] is True
    assert complete_by_period["2026-08"] is False


def test_cli_init_demo_seeds_workspace_and_sets_coords(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """esd init --demo should copy demo data and persist Madrid coordinates."""
    monkeypatch.chdir(tmp_path)
    result = runner.invoke(app, ["init", "--demo"])
    assert result.exit_code == 0
    assert "synthetic files loaded" in result.output
    assert (tmp_path / ".input" / "consumption" / "ES0021000000000001AA.csv").is_file()
    assert (tmp_path / ".input" / "generation" / "demo_plant_2025_2026.xlsx").is_file()
    assert (tmp_path / ".input" / "weather" / "2026_40.4168_-3.7038_weather.csv").is_file()
    assert (tmp_path / ".input" / "cups" / "cups.json").is_file()

    cfg: AppConfig = load_config(tmp_path / ".esd_config.json")
    assert cfg.latitude == pytest.approx(DEMO_LATITUDE)
    assert cfg.longitude == pytest.approx(DEMO_LONGITUDE)
    assert cfg.initialized_at is not None


def test_cli_init_demo_refuses_to_overwrite_existing_user_data(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """esd init --demo must fail safely if real non-synthetic consumption CSVs exist."""
    monkeypatch.chdir(tmp_path)
    real_csv = tmp_path / ".input" / "consumption" / "real_community.csv"
    real_csv.parent.mkdir(parents=True, exist_ok=True)
    real_csv.write_text("CUPS;Fecha;Hora;Consumo_kWh\n", encoding="utf-8")

    result = runner.invoke(app, ["init", "--demo"])
    assert result.exit_code != 0
    assert real_csv.is_file()


def test_docs_readme_slimmed_and_guides_bilingual_parity() -> None:
    """Verify slimmed README, CalVer badge preservation, and EN/ES guide section parity."""
    repo_root = Path(__file__).resolve().parent.parent
    readme_text = (repo_root / "README.md").read_text(encoding="utf-8")
    readme_lines = readme_text.splitlines()
    assert len(readme_lines) < 195
    assert "img.shields.io/badge/version-" in readme_text
    assert "-blue.svg" in readme_text
    assert "docs/GUIDE_EN.md" in readme_text
    assert "docs/GUIDE_ES.md" in readme_text
    assert "examples/sample_community/TOUR.md" in readme_text
    assert (repo_root / "examples" / "sample_community" / "TOUR.md").is_file()

    guide_en = (repo_root / "docs" / "GUIDE_EN.md").read_text(encoding="utf-8")
    guide_es = (repo_root / "docs" / "GUIDE_ES.md").read_text(encoding="utf-8")
    for marker in ("### 3.1 ", "### 4.10 ", "### 7.1 ", "esd init --demo", "TOUR.md"):
        assert marker in guide_en
        assert marker in guide_es

    en_h2 = [line for line in guide_en.splitlines() if line.startswith("## ")]
    es_h2 = [line for line in guide_es.splitlines() if line.startswith("## ")]
    assert len(en_h2) == len(es_h2)
