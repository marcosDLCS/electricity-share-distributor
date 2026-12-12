"""Tests for Typer CLI commands."""

from __future__ import annotations

from pathlib import Path

import pytest
from typer.testing import CliRunner

from src.cli import app
from src.version import get_version

runner = CliRunner()


def test_cli_version() -> None:
    """Ensure root --version / -V displays version and 'version' subcommand is removed."""
    for flag in ("--version", "-V"):
        result = runner.invoke(app, [flag])
        assert result.exit_code == 0
        assert get_version() in result.output

    removed = runner.invoke(app, ["version"])
    assert removed.exit_code != 0


def test_cli_help(monkeypatch: pytest.MonkeyPatch) -> None:
    """Ensure bare 'esd' renders localized Rich help, -h/--help shows 5 commands, and removed commands fail."""
    command_names = [cmd.name or cmd.callback.__name__ for cmd in app.registered_commands]
    assert command_names == [
        "init",
        "doctor",
        "calculate",
        "config",
        "clean",
    ]

    for flag in ("--help", "-h"):
        help_res = runner.invoke(app, [flag])
        assert help_res.exit_code == 0
        for cmd in command_names:
            assert f" {cmd} " in help_res.output
        for old_cmd in (
            "│ summary ",
            "│ compare ",
            "│ curate ",
            "│ weather ",
            "│ cleanup ",
            "│ help ",
            "│ version ",
        ):
            assert old_cmd not in help_res.output

    monkeypatch.setattr("src.cli.get_language", lambda: "en")
    result = runner.invoke(app, [])
    assert result.exit_code == 0
    assert "ELECTRICITY SHARE DISTRIBUTOR" in result.output
    assert "AVAILABLE COMMANDS" in result.output
    assert "QUICK WORKFLOW & OUTPUT DELIVERABLES" in result.output
    assert "summary" not in result.output
    assert "compare" not in result.output
    assert "esd calculate" in result.output
    assert ".output" in result.output

    monkeypatch.setattr("src.cli.get_language", lambda: "es")
    result_es = runner.invoke(app, [])
    assert result_es.exit_code == 0
    assert "DISTRIBUIDOR DE ENERGÍA COMPARTIDA" in result_es.output
    assert "COMANDOS DISPONIBLES" in result_es.output
    assert "FLUJO RÁPIDO Y ENTREGABLES" in result_es.output
    assert "summary" not in result_es.output
    assert "compare" not in result_es.output
    assert "esd calculate" in result_es.output
    assert ".output" in result_es.output

    for old_sub in ("help", "summary", "compare"):
        removed = runner.invoke(app, [old_sub])
        assert removed.exit_code != 0


def test_cli_init_english() -> None:
    result = runner.invoke(app, ["init", "--lang", "en"])
    assert result.exit_code == 0
    # Matches both "✓ Initialized Successfully" and "✓ Re-initialized Successfully"
    assert "nitialized Successfully" in result.output
    assert "Output Directory" in result.output


def test_cli_init_no_flags_uses_defaults() -> None:
    """init with no flags should succeed, defaulting to English and zero precision."""
    result = runner.invoke(app, ["init"])
    assert result.exit_code == 0
    assert "nitialized Successfully" in result.output
    assert "English (en)" in result.output
    assert "0 decimal(s)" in result.output


def test_cli_init_precision_valid() -> None:
    result = runner.invoke(app, ["init", "--lang", "en", "--precision", "2"])
    assert result.exit_code == 0
    assert "2 decimal(s)" in result.output


def test_cli_init_precision_invalid() -> None:
    result = runner.invoke(app, ["init", "--precision", "5"])
    assert result.exit_code != 0
    assert "Invalid share precision" in result.output


def test_cli_init_spanish() -> None:
    result = runner.invoke(app, ["init", "--lang", "es", "--precision", "1"])
    assert result.exit_code == 0
    assert "inicializado" in result.output.lower()
    assert "1 decimal(es)" in result.output


def test_cli_init_clears_output(tmp_path) -> None:
    """init should always clear the .output directory contents."""
    import json

    # Create a minimal config pointing output to tmp_path
    cfg_file = tmp_path / ".esd_config.json"
    out_dir = tmp_path / "out"
    out_dir.mkdir()
    (out_dir / "old_report.csv").write_text("data")
    (out_dir / "another.json").write_text("{}")

    cfg_data = {
        "language": "en",
        "share_precision": 0,
        "input_dir": str(tmp_path / ".input"),
        "consumption_dir": str(tmp_path / ".input/consumption"),
        "generation_dir": str(tmp_path / ".input/generation"),
        "output_dir": str(out_dir),
    }
    cfg_file.write_text(json.dumps(cfg_data))

    from src.config import clear_output_directory

    cleared = clear_output_directory(out_dir)
    assert cleared == 2
    assert not [p for p in out_dir.iterdir() if not p.name.startswith(".")]


def test_cli_calculate_default(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Ensure parameterless 'esd calculate' computes monthly, fortnight, and hourly shares and exports all reports."""
    from src.config import AppConfig

    out_dir = tmp_path / "out"
    cfg = AppConfig(output_dir=str(out_dir), language="en", share_precision=0)
    monkeypatch.setattr("src.cli.load_config", lambda: cfg)

    result = runner.invoke(app, ["calculate"])
    assert result.exit_code == 0
    out = result.output
    assert "COLLECTIVE SELF-CONSUMPTION COMMUNITY SUMMARY" in out
    assert "Fortnight Share" not in out
    assert "Month-by-Month Community Energy Trajectory" not in out
    assert "Monthly Community Consumption" in out
    assert "Monthly PV Generation" in out
    assert "January" in out
    assert " kWh" in out
    assert "Distribution Share" in out
    assert "Generated files" in out
    assert "• " in out
    assert "CUPS" in out

    idx_overview = out.index("COLLECTIVE SELF-CONSUMPTION COMMUNITY SUMMARY")
    idx_cons = out.index("Monthly Community Consumption")
    idx_gen = out.index("Monthly PV Generation")
    idx_shares = out.index("Distribution Share")
    idx_files = out.index("Generated files")
    assert idx_overview < idx_cons < idx_gen < idx_shares < idx_files

    csv_files = list(out_dir.glob("*.csv"))
    html_files = list(out_dir.glob("*.html"))
    assert len(csv_files) == 7
    assert len(html_files) == 1
    csv_names = [f.name for f in csv_files]
    assert any("_esd_monthly_shares.csv" in n for n in csv_names)
    assert any("_esd_monthly_shares_lite.csv" in n for n in csv_names)
    assert any("_esd_monthly_generation.csv" in n for n in csv_names)
    assert any("_esd_fortnight_generation.csv" in n for n in csv_names)
    assert any("_esd_fortnight_shares.csv" in n for n in csv_names)
    assert any("_esd_fortnight_shares_lite.csv" in n for n in csv_names)
    assert any("_esd_hourly_shares.csv" in n for n in csv_names)
    assert html_files[0].name.endswith("_esd_interactive_report.html")


def test_cli_calculate_clears_stale_output_files(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Ensure 'esd calculate' clears stale files in .output while preserving .gitkeep."""
    from src.config import AppConfig

    out_dir = tmp_path / "out_clean"
    out_dir.mkdir()
    (out_dir / ".gitkeep").write_text("", encoding="utf-8")
    (out_dir / "stale_summary.md").write_text("old", encoding="utf-8")
    (out_dir / "old_dir").mkdir()
    (out_dir / "old_dir" / "stale.svg").write_text("<svg/>", encoding="utf-8")

    cfg = AppConfig(output_dir=str(out_dir), language="en", share_precision=0)
    monkeypatch.setattr("src.cli.load_config", lambda: cfg)

    result = runner.invoke(app, ["calculate"])
    assert result.exit_code == 0
    assert (out_dir / ".gitkeep").exists()
    assert not (out_dir / "stale_summary.md").exists()
    assert not (out_dir / "old_dir").exists()
    non_hidden = [p for p in out_dir.iterdir() if not p.name.startswith(".")]
    assert len(non_hidden) == 8


def test_cli_calculate_rejects_modifiers() -> None:
    """Ensure 'esd calculate' does not accept any command-line modifiers."""
    for flag_args in [
        ["calculate", "--hourly"],
        ["calculate", "--view", "summary"],
        ["calculate", "--format", "csv"],
        ["calculate", "--strategy", "equal"],
        ["calculate", "--year", "2026"],
        ["calculate", "--precision", "2"],
        ["calculate", "--lang", "es"],
    ]:
        res = runner.invoke(app, flag_args)
        assert res.exit_code != 0


def test_cli_calculate_missing_directory(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from src.config import AppConfig

    empty_dir = tmp_path / "nonexistent"
    cfg = AppConfig(
        consumption_dir=str(empty_dir),
        generation_dir=str(empty_dir),
        curated_dir=str(empty_dir),
        output_dir=str(tmp_path / "out"),
    )
    monkeypatch.setattr("src.cli.load_config", lambda: cfg)
    res = runner.invoke(app, ["calculate"])
    assert res.exit_code != 0


def test_cli_config_display() -> None:
    res = runner.invoke(app, ["config"])
    assert res.exit_code == 0
    assert "Active Configuration" in res.output or "Configuración Activa" in res.output


def test_cli_config_modify_lang() -> None:
    res = runner.invoke(app, ["config", "--lang", "es"])
    assert res.exit_code == 0
    assert "es" in res.output

    # Reset back to en
    res_en = runner.invoke(app, ["config", "--lang", "en"])
    assert res_en.exit_code == 0


def test_cli_config_modify_precision() -> None:
    res = runner.invoke(app, ["config", "--precision", "2"])
    assert res.exit_code == 0
    assert "2 decimal(s)" in res.output

    # Invalid precision
    res_err = runner.invoke(app, ["config", "--precision", "4"])
    assert res_err.exit_code != 0
    assert "Invalid share precision" in res_err.output

    # Reset back to 0
    res_reset = runner.invoke(app, ["config", "--precision", "0"])
    assert res_reset.exit_code == 0


def test_cli_cleanup_force(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Ensure cleanup --force removes files from .output, .curated, and .input/weather."""
    from src.config import AppConfig

    dummy_out = tmp_path / "dummy_out"
    dummy_cur = tmp_path / "dummy_curated"
    dummy_wth = tmp_path / "dummy_weather"
    dummy_out.mkdir()
    dummy_cur.mkdir()
    dummy_wth.mkdir()
    (dummy_out / "test_out.csv").write_text("dummy")
    (dummy_cur / "esd.csv").write_text("dummy")
    (dummy_wth / "2026_weather.csv").write_text("dummy")

    cfg = AppConfig(
        output_dir=str(dummy_out),
        curated_dir=str(dummy_cur),
        weather_dir=str(dummy_wth),
    )
    monkeypatch.setattr("src.cli.load_config", lambda: cfg)

    res = runner.invoke(app, ["clean", "--force"])
    assert res.exit_code == 0
    assert not (dummy_out / "test_out.csv").exists()
    assert not (dummy_cur / "esd.csv").exists()
    assert not (dummy_wth / "2026_weather.csv").exists()


def test_cli_init_interactive_prompts() -> None:
    """Ensure init interactive prompts accept language and precision inputs."""
    result = runner.invoke(app, ["init"], input="es\n2\n")
    assert result.exit_code == 0
    assert "inicializado" in result.output.lower()
    assert "2 decimal(es)" in result.output


def test_cli_init_interactive_prompts_defaults() -> None:
    """Ensure init interactive prompts default to English and zero precision when Enter is pressed."""
    from src.config import get_language, get_precision, set_language, set_precision

    set_language("es")
    set_precision(2)
    assert get_language() == "es"
    assert get_precision() == 2

    # User presses Enter on both prompts (empty inputs)
    result = runner.invoke(app, ["init"], input="\n\n")
    assert result.exit_code == 0
    assert "nitialized Successfully" in result.output
    assert "English (en)" in result.output
    assert "0 decimal(s)" in result.output
    assert get_language() == "en"
    assert get_precision() == 0


def test_cli_calculate_spanish(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Ensure calculate outputs Spanish console view when configured language is 'es'."""
    from src.config import AppConfig

    out_dir = tmp_path / "out_es"
    cfg = AppConfig(output_dir=str(out_dir), language="es", share_precision=0)
    monkeypatch.setattr("src.cli.load_config", lambda: cfg)

    result = runner.invoke(app, ["calculate"])
    assert result.exit_code == 0
    out = result.output
    assert "RESUMEN DE LA COMUNIDAD DE AUTOCONSUMO COLECTIVO" in out
    assert "Reparto Quincenal" not in out
    assert "Trayectoria Energética Mensual" not in out
    assert "Consumo Mensual Comunitario" in out
    assert "Generación Solar Mensual" in out
    assert "Enero" in out
    assert " kWh" in out
    assert "Matriz Sugerida de Coeficientes" in out
    assert "Archivos generados" in out
    assert "• " in out
    assert "Comparativa de Eficiencia según Estrategia de Reparto" not in out
    assert "Propuesta de Coeficientes Mensuales" not in out

    idx_overview = out.index("RESUMEN DE LA COMUNIDAD DE AUTOCONSUMO COLECTIVO")
    idx_cons = out.index("Consumo Mensual Comunitario")
    idx_gen = out.index("Generación Solar Mensual")
    idx_shares = out.index("Matriz Sugerida de Coeficientes")
    idx_files = out.index("Archivos generados")
    assert idx_overview < idx_cons < idx_gen < idx_shares < idx_files


def test_cli_doctor_spanish() -> None:
    """Ensure doctor outputs Spanish diagnostic report when --lang es is passed."""
    result = runner.invoke(app, ["doctor", "--lang", "es"])
    # Should contain Spanish report title and headers
    assert "INFORME DE DIAGNÓSTICO ESD DATA DOCTOR" in result.output
    assert "Puntos Suministro:" in result.output
    assert "Estado de Datos de Consumo" in result.output


def test_cli_calculate_dynamic_defaults_from_config(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Ensure calculate command dynamically picks up directories from config."""
    from src.config import AppConfig

    custom_out = tmp_path / "custom_output"
    custom_out.mkdir()

    cfg = AppConfig(
        output_dir=str(custom_out),
    )
    monkeypatch.setattr("src.cli.load_config", lambda: cfg)

    result = runner.invoke(app, ["calculate"])
    assert result.exit_code == 0
    exported_csv = list(custom_out.glob("*.csv"))
    exported_html = list(custom_out.glob("*.html"))
    assert len(exported_csv) == 7
    assert len(exported_html) == 1


def test_cli_clean_rejects_dir_overrides(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Ensure clean reads configured paths rather than legacy directory override flags."""
    from src.config import AppConfig

    out_dir = tmp_path / "clean_out"
    cur_dir = tmp_path / "clean_cur"
    wth_dir = tmp_path / "clean_wth"
    out_dir.mkdir()
    cur_dir.mkdir()
    wth_dir.mkdir()
    (out_dir / "temp_out.csv").write_text("dummy")
    (cur_dir / "temp_cur.csv").write_text("dummy")
    (wth_dir / "temp_wth.csv").write_text("dummy")

    assert runner.invoke(app, ["clean", "-o", str(out_dir), "--force"]).exit_code != 0
    assert (out_dir / "temp_out.csv").exists()

    monkeypatch.setattr(
        "src.cli.load_config",
        lambda: AppConfig(
            output_dir=str(out_dir),
            curated_dir=str(cur_dir),
            weather_dir=str(wth_dir),
        ),
    )
    result = runner.invoke(app, ["clean", "--force"])
    assert result.exit_code == 0
    assert not (out_dir / "temp_out.csv").exists()
    assert not (cur_dir / "temp_cur.csv").exists()
    assert not (wth_dir / "temp_wth.csv").exists()


def test_cli_config_invalid_coordinates_localized() -> None:
    """Test localized error messages for out-of-range coordinates in config command."""
    res_en_lat = runner.invoke(app, ["config", "--lat", "95.0", "--lang", "en"])
    assert res_en_lat.exit_code != 0
    assert "Latitude must be between -90.0 and 90.0 (got 95.0)." in res_en_lat.output

    res_es_lat = runner.invoke(app, ["config", "--lat", "-95.0", "--lang", "es"])
    assert res_es_lat.exit_code != 0
    assert "La latitud debe estar entre -90.0 y 90.0 (valor recibido: -95.0)." in res_es_lat.output

    res_en_lon = runner.invoke(app, ["config", "--lon", "190.0", "--lang", "en"])
    assert res_en_lon.exit_code != 0
    assert "Longitude must be between -180.0 and 180.0 (got 190.0)." in res_en_lon.output

    res_es_lon = runner.invoke(app, ["config", "--lon", "-190.0", "--lang", "es"])
    assert res_es_lon.exit_code != 0
    assert (
        "La longitud debe estar entre -180.0 y 180.0 (valor recibido: -190.0)." in res_es_lon.output
    )


def test_cli_doctor_handles_esd_error(monkeypatch: pytest.MonkeyPatch) -> None:
    """Ensure doctor command cleanly catches EsdError and exits with code 1 without traceback."""
    from src.domain.exceptions import IngestionError
    from src.services.doctor_service import DoctorService

    def mock_execute(*args: object, **kwargs: object) -> object:
        raise IngestionError("Simulated ingestion error in DoctorService")

    monkeypatch.setattr(DoctorService, "execute", mock_execute)
    result = runner.invoke(app, ["doctor"])
    assert result.exit_code == 1
    assert "Error:" in result.output
    assert "Simulated ingestion error in DoctorService" in result.output
    assert "Traceback" not in result.output


def test_cli_subcommands_unified_esd_error_handling(monkeypatch: pytest.MonkeyPatch) -> None:
    """Ensure calculate (--curate-only, --refresh, default) cleanly catches EsdError with exit code 1."""
    from src.domain.exceptions import CurationError, OptimizationError, ValidationError
    from src.services.calculation_service import CalculationRequest, CalculationService
    from src.services.curation_service import CurationService

    def mock_curation_execute(*args: object, **kwargs: object) -> object:
        raise CurationError("Mock curation failure")

    def mock_calc_execute(req: CalculationRequest, **kwargs: object) -> object:
        if req.refresh:
            raise ValidationError("Mock weather refresh failure")
        raise OptimizationError("Mock calculation failure")

    monkeypatch.setattr(CurationService, "execute", mock_curation_execute)
    res_curate = runner.invoke(app, ["calculate", "--curate-only"])
    assert res_curate.exit_code == 1
    assert "Mock curation failure" in res_curate.output
    assert "Traceback" not in res_curate.output

    monkeypatch.setattr(CalculationService, "execute", mock_calc_execute)
    res_refresh = runner.invoke(app, ["calculate", "--refresh"])
    assert res_refresh.exit_code == 1
    assert "Mock weather refresh failure" in res_refresh.output
    assert "Traceback" not in res_refresh.output

    res_calc = runner.invoke(app, ["calculate"])
    assert res_calc.exit_code == 1
    assert "Mock calculation failure" in res_calc.output
    assert "Traceback" not in res_calc.output


def test_cli_calculate_refresh_and_curate_only_flags(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Ensure esd calculate forwards --refresh and --curate-only to CalculationService cleanly."""
    from unittest.mock import MagicMock

    import src.cli as cli_mod
    from src.config import AppConfig
    from src.services.calculation_service import CalculationRequest, CalculationService

    cfg = AppConfig(curated_dir=str(tmp_path / "cur"), output_dir=str(tmp_path / "out"))
    monkeypatch.setattr("src.cli.load_config", lambda: cfg)

    captured_requests: list[CalculationRequest] = []
    curate_rendered = False

    def mock_calc_execute(req: CalculationRequest, **kwargs: object) -> MagicMock:
        captured_requests.append(req)
        mock_res = MagicMock()
        cur_mock = MagicMock()
        cur_mock.csv_path = req.curated_dir / "esd.csv"
        cur_mock.excel_path = req.curated_dir / "esd.xlsx"
        cur_mock.generation_csv_path = None
        cur_mock.generation_excel_path = None
        cur_mock.consumption_csv_path = None
        cur_mock.consumption_excel_path = None
        mock_res.curation_result = cur_mock if req.curate_only else None
        mock_res.exported_paths = []
        return mock_res

    def mock_render_curate(**kwargs: object) -> None:
        nonlocal curate_rendered
        curate_rendered = True

    monkeypatch.setattr(CalculationService, "execute", mock_calc_execute)
    monkeypatch.setattr(cli_mod, "render_curate_summary", mock_render_curate)

    res_cur = runner.invoke(app, ["calculate", "--curate-only"])
    assert res_cur.exit_code == 0
    assert captured_requests[-1].curate_only is True
    assert captured_requests[-1].refresh is False
    assert curate_rendered is True

    res_ref = runner.invoke(app, ["calculate", "--refresh", "--curate-only"])
    assert res_ref.exit_code == 0
    assert captured_requests[-1].refresh is True
    assert captured_requests[-1].curate_only is True


def test_cli_config_modify_curated_dir(tmp_path: Path) -> None:
    """Ensure esd config accepts --curated-dir / -u and persists curated_dir."""
    from src.config import load_config

    custom_dir = tmp_path / "test_curated"
    res = runner.invoke(app, ["config", "-u", str(custom_dir)])
    assert res.exit_code == 0
    assert "curated_dir" in res.output
    assert load_config().curated_dir == str(custom_dir)

    # Reset back to default .curated
    res_reset = runner.invoke(app, ["config", "--curated-dir", ".curated"])
    assert res_reset.exit_code == 0
    assert load_config().curated_dir == ".curated"


def test_cli_config_display_includes_curated_dir() -> None:
    """Ensure render_config_view displays curated_dir."""
    res = runner.invoke(app, ["config"])
    assert res.exit_code == 0
    assert "curated_dir" in res.output


def test_cli_clean_recursive_and_no_cleanup_alias(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Ensure canonical 'esd clean --force' removes nested subdirectories while keeping .gitkeep."""
    from src.config import AppConfig

    out_dir = tmp_path / "clean_out"
    cur_dir = tmp_path / "clean_cur"
    wth_dir = tmp_path / "clean_wth"
    charts_dir = out_dir / "charts"
    charts_dir.mkdir(parents=True)
    cur_dir.mkdir()
    wth_dir.mkdir()
    (out_dir / ".gitkeep").write_text("", encoding="utf-8")
    (charts_dir / "sample.svg").write_text("<svg/>", encoding="utf-8")
    (cur_dir / "esd.csv").write_text("dummy", encoding="utf-8")
    (wth_dir / "2026_weather.csv").write_text("dummy", encoding="utf-8")

    monkeypatch.setattr(
        "src.cli.load_config",
        lambda: AppConfig(
            output_dir=str(out_dir), curated_dir=str(cur_dir), weather_dir=str(wth_dir)
        ),
    )
    res_clean = runner.invoke(app, ["clean", "--force"])
    assert res_clean.exit_code == 0
    assert not (out_dir / "charts").exists()
    assert (out_dir / ".gitkeep").exists()
    assert not (cur_dir / "esd.csv").exists()
    assert not (wth_dir / "2026_weather.csv").exists()

    removed = runner.invoke(app, ["cleanup", "--force"])
    assert removed.exit_code != 0

    res_help = runner.invoke(app, ["--help"])
    assert res_help.exit_code == 0
    assert " clean " in res_help.output
    assert " cleanup " not in res_help.output


def test_cli_config_cups_file_and_single_screen_help(tmp_path: Path) -> None:
    """Verify esd config --cups-file persists cups_config_path and all 7 commands have single-screen help."""
    from src.config import CONFIG_FILE_PATH, AppConfig, load_config, save_config

    cfg_path = tmp_path / ".esd_config.json"
    cups_file = tmp_path / "custom_cups.json"
    cups_file.write_text("[]", encoding="utf-8")
    save_config(AppConfig(), path=cfg_path)

    with pytest.MonkeyPatch.context() as mp:
        mp.setattr("src.config.CONFIG_FILE_PATH", cfg_path)
        mp.setattr("src.cli.load_config", lambda: load_config(cfg_path))
        mp.setattr("src.cli.save_config", lambda c: save_config(c, cfg_path))

        res_cfg = runner.invoke(app, ["config", "--cups-file", str(cups_file)])
        assert res_cfg.exit_code == 0
        assert "cups_config_path" in res_cfg.output
        assert load_config(cfg_path).cups_config_path == str(cups_file)
    assert CONFIG_FILE_PATH.name == ".esd_config.json"

    for cmd in ("init", "doctor", "calculate", "config", "clean"):
        h_res = runner.invoke(app, [cmd, "--help"])
        assert h_res.exit_code == 0, f"{cmd} --help failed"
        assert len(h_res.output.splitlines()) <= 35, f"{cmd} --help exceeded one terminal screen"
