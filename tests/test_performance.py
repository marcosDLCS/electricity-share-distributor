"""Automated performance regression and lazy-materialization tests for esd."""

from __future__ import annotations

import gc
import json
import time
from pathlib import Path

import openpyxl
import pandas as pd
import pytest

from src.curation.curator import DataCurator
from src.optimization.models import OptimizationStrategy
from src.services.calculation_service import CalculationRequest, CalculationService
from src.services.doctor_service import DoctorRequest, DoctorService


def _build_synthetic_workspace(
    root: Path,
    start: str = "2025-01-01 00:00:00",
    end: str = "2026-12-31 23:00:00",
    num_cups: int = 8,
) -> tuple[Path, Path, Path, Path, Path, Path]:
    """Create a synthetic multi-CUPS workspace using authorized mock CUPS and Madrid coords."""
    cons_dir = root / "consumption"
    gen_dir = root / "generation"
    cur_dir = root / "curated"
    out_dir = root / "output"
    weather_dir = root / "weather"
    for d in (cons_dir, gen_dir, cur_dir, out_dir, weather_dir):
        d.mkdir(parents=True, exist_ok=True)

    hours = pd.date_range(start, end, freq="h")
    cups_list = [f"ES002100000000000{i}AA" for i in range(1, num_cups + 1)]
    cups_cfg = [
        {
            "cups": cid,
            "use": f"Service {i}",
            "primary": i == 1,
            "lat": 40.4168,
            "long": -3.7038,
        }
        for i, cid in enumerate(cups_list, 1)
    ]
    cups_file = root / "cups.json"
    cups_file.write_text(json.dumps(cups_cfg), encoding="utf-8")

    dd_dates = hours.strftime("%Y/%m/%d")
    dd_hours = (hours.hour + 1).map(lambda h: f"{h:02d}:00")
    for idx, cid in enumerate(cups_list, 1):
        val = f"{0.5 * idx:.3f}".replace(".", ",")
        pd.DataFrame(
            {
                "cups": cid,
                "fecha": dd_dates,
                "hora": dd_hours,
                "consumo_kWh": val,
                "metodoObtencion": "Real",
            }
        ).to_csv(cons_dir / f"{cid}.csv", sep=";", index=False)

    years = sorted({int(y) for y in hours.year})
    for yr in years:
        yr_h = hours[hours.year == yr]
        wb = openpyxl.Workbook(write_only=True)
        ws = wb.create_sheet()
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
        for dt in yr_h:
            g = 6.0 if 9 <= dt.hour <= 17 else 0.0
            ws.append(
                [
                    dt.strftime("%Y-%m-%d %H:%M:%S"),
                    g,
                    2.0,
                    min(g, 2.0),
                    max(0.0, g - 2.0),
                    max(0.0, 2.0 - g),
                ]
            )
        wb.save(gen_dir / f"gen_{yr}.xlsx")

        pd.DataFrame(
            {
                "timestamp": yr_h.strftime("%Y-%m-%d %H:%M:%S"),
                "temperature": 18.5,
                "cloud_cover": 20,
                "weather_code": 1,
                "is_day": ((yr_h.hour >= 8) & (yr_h.hour <= 19)).astype(int),
            }
        ).to_csv(weather_dir / f"{yr}_40.4168_-3.7038_weather.csv", index=False)

    return cons_dir, gen_dir, cur_dir, out_dir, weather_dir, cups_file


def test_two_year_eight_cups_performance_budgets(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Enforce performance budgets on a synthetic 2-year 8-CUPS workspace (pre-ARCH-2 baseline: 3.029s)."""
    cons_dir, gen_dir, cur_dir, out_dir, weather_dir, cups_file = _build_synthetic_workspace(
        tmp_path
    )

    monkeypatch.setattr(
        CalculationService, "_refresh_cached_weather", staticmethod(lambda _r: None)
    )

    # Warm up one-time lazy module imports before measuring pipeline execution
    doc_req = DoctorRequest(
        consumption_dir=cons_dir,
        generation_dir=gen_dir,
        cups_config_path=cups_file,
        weather_dir=weather_dir,
    )
    DoctorService.execute(doc_req)
    warm_req = CalculationRequest(
        consumption_dir=cons_dir,
        generation_dir=gen_dir,
        curated_dir=cur_dir,
        output_dir=out_dir,
        cups_config_path=cups_file,
        weather_dir=weather_dir,
        strategy=OptimizationStrategy.OPTIMAL,
    )
    CalculationService.execute(warm_req)

    gc.collect()
    t0 = time.perf_counter()
    DoctorService.execute(doc_req)
    doctor_elapsed = time.perf_counter() - t0
    assert doctor_elapsed < 0.5, f"DoctorService took {doctor_elapsed:.3f}s (expected < 0.5s)"

    gc.collect()
    t0 = time.perf_counter()
    warm_res = CalculationService.execute(warm_req)
    warm_elapsed = time.perf_counter() - t0
    assert warm_elapsed < 1.5, f"Warm calculate took {warm_elapsed:.3f}s (expected < 1.5s)"
    assert len(warm_res.exported_paths) == 8

    curator = DataCurator(
        consumption_dir=cons_dir,
        generation_dir=gen_dir,
        cups_config_path=cups_file,
        curated_dir=cur_dir,
        weather_dir=weather_dir,
    )
    gc.collect()
    t0 = time.perf_counter()
    curator.ensure_curated(force=True, export_excel=False)
    curate_elapsed = time.perf_counter() - t0
    assert curate_elapsed < 1.5, f"ensure_curated took {curate_elapsed:.3f}s (expected < 1.5s)"

    refresh_req = CalculationRequest(
        consumption_dir=cons_dir,
        generation_dir=gen_dir,
        curated_dir=cur_dir,
        output_dir=out_dir,
        cups_config_path=cups_file,
        weather_dir=weather_dir,
        strategy=OptimizationStrategy.OPTIMAL,
        refresh=True,
    )
    gc.collect()
    t0 = time.perf_counter()
    refresh_res = CalculationService.execute(refresh_req)
    refresh_elapsed = time.perf_counter() - t0
    assert refresh_elapsed < 2.1, f"Refresh calculate took {refresh_elapsed:.3f}s (expected < 2.1s)"
    assert len(refresh_res.exported_paths) == 8


def test_curation_datasets_lazy_records_materialization(tmp_path: Path) -> None:
    """Verify DataFrame-backed curation datasets defer .records creation until accessed."""
    cons_dir, gen_dir, cur_dir, _, weather_dir, cups_file = _build_synthetic_workspace(
        tmp_path,
        start="2026-05-01 00:00:00",
        end="2026-05-02 23:00:00",
        num_cups=2,
    )
    curator = DataCurator(
        consumption_dir=cons_dir,
        generation_dir=gen_dir,
        cups_config_path=cups_file,
        curated_dir=cur_dir,
        weather_dir=weather_dir,
    )
    cups_cfg = curator.load_cups_config()

    gen_ds = curator.aggregate_generation()
    cons_ds = curator.aggregate_consumption(cups_configs=cups_cfg)
    curated_ds = curator.curate(generation_dataset=gen_ds, consumption_dataset=cons_ds)

    assert gen_ds._records is None
    assert cons_ds._records is None
    assert curated_ds._records is None

    # DataFrames are immediately available without materializing dataclass records
    assert len(gen_ds.to_dataframe(copy=False)) == 48
    assert len(cons_ds.to_dataframe(copy=False)) == 96
    assert len(curated_ds.to_dataframe(copy=False)) == 96
    assert gen_ds._records is None
    assert cons_ds._records is None
    assert curated_ds._records is None

    # Accessing .records lazily materializes matching domain records
    assert len(gen_ds.records) == 48
    assert len(cons_ds.records) == 96
    assert len(curated_ds.records) == 48
    assert len(curated_ds.records[0].cups) == 2
    assert curated_ds.records[0].cups[0].primary is True
    assert curated_ds.records[0].cups[1].primary is False
    assert curated_ds.records[0].temperature == pytest.approx(18.5)
    assert curated_ds.records[0].cloud_cover == 20
    assert curated_ds.records[0].weather_code == 1
    assert curated_ds.records[0].is_day is False

    # Assigning .records invalidates backing _df and rebuilds cleanly
    subset_records = curated_ds.records[:2]
    curated_ds.records = subset_records
    assert curated_ds._df is None
    assert len(curated_ds.to_dataframe()) == 4
