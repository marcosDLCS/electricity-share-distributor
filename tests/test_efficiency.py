"""Tests for the photovoltaic solar efficiency formula and hourly integration."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from src.ingestion.schema import AlignedDataset, IngestionSummary
from src.optimization.efficiency import calculate_solar_efficiency
from src.optimization.engine import DistributionOptimizer


def test_calculate_solar_efficiency_clear_sky_noon() -> None:
    """Test solar efficiency under optimal clear-sky conditions at summer solar noon."""
    score = calculate_solar_efficiency(month=6, hour=14, temperature=20.0, cloud_cover=0)
    assert isinstance(score, int)
    assert 95 <= score <= 100


def test_calculate_solar_efficiency_cloud_attenuation() -> None:
    """Test that increasing cloud cover progressively reduces solar efficiency."""
    score_clear = calculate_solar_efficiency(month=6, hour=13, temperature=20.0, cloud_cover=0)
    score_mid = calculate_solar_efficiency(month=6, hour=13, temperature=20.0, cloud_cover=50)
    score_overcast = calculate_solar_efficiency(month=6, hour=13, temperature=20.0, cloud_cover=100)

    assert isinstance(score_clear, int)
    assert isinstance(score_mid, int)
    assert isinstance(score_overcast, int)
    assert score_clear > score_mid > score_overcast
    # Overcast should still retain diffuse light (~20-30%)
    assert score_overcast >= 15


def test_calculate_solar_efficiency_temperature_derating() -> None:
    """Test that high ambient temperatures reduce efficiency while cool temperatures boost it."""
    score_cool = calculate_solar_efficiency(month=5, hour=13, temperature=10.0, cloud_cover=10)
    score_ref = calculate_solar_efficiency(month=5, hour=13, temperature=20.0, cloud_cover=10)
    score_hot = calculate_solar_efficiency(month=5, hour=13, temperature=38.0, cloud_cover=10)

    assert isinstance(score_cool, int)
    assert isinstance(score_ref, int)
    assert isinstance(score_hot, int)
    assert score_cool > score_ref > score_hot


def test_calculate_solar_efficiency_seasonal_variation() -> None:
    """Test seasonal solar elevation impact: June peak vs December minimum."""
    score_june = calculate_solar_efficiency(month=6, hour=13, temperature=20.0, cloud_cover=0)
    score_dec = calculate_solar_efficiency(month=12, hour=13, temperature=20.0, cloud_cover=0)

    assert isinstance(score_june, int)
    assert isinstance(score_dec, int)
    assert score_june > score_dec
    assert score_dec >= 60


def test_calculate_solar_efficiency_diurnal_angle() -> None:
    """Test diurnal angle: noon peak vs morning/dusk grazing angles."""
    score_noon = calculate_solar_efficiency(month=6, hour=14, temperature=20.0, cloud_cover=0)
    score_morning = calculate_solar_efficiency(month=6, hour=7, temperature=20.0, cloud_cover=0)
    score_evening = calculate_solar_efficiency(month=6, hour=20, temperature=20.0, cloud_cover=0)

    assert isinstance(score_noon, int)
    assert isinstance(score_morning, int)
    assert isinstance(score_evening, int)
    assert score_noon > score_morning
    assert score_noon > score_evening


def test_calculate_solar_efficiency_clamping_and_robustness() -> None:
    """Test boundary conditions, missing weather returning None, and bounds clamping (1 to 100)."""
    # Missing / None values return None instead of fabricating clear-sky defaults
    assert calculate_solar_efficiency(month=6, hour=13, temperature=None, cloud_cover=None) is None
    assert calculate_solar_efficiency(month=6, hour=13, temperature=20.0, cloud_cover=None) is None
    assert calculate_solar_efficiency(month=6, hour=13, temperature=None, cloud_cover=0) is None

    # NaN values return None
    assert (
        calculate_solar_efficiency(
            month=6, hour=13, temperature=float("nan"), cloud_cover=float("nan")
        )
        is None
    )

    # Extreme theoretical limits clamp between 1 and 100
    score_extreme_hot = calculate_solar_efficiency(
        month=12, hour=23, temperature=80.0, cloud_cover=100
    )
    assert isinstance(score_extreme_hot, int)
    assert score_extreme_hot >= 1

    score_extreme_boost = calculate_solar_efficiency(
        month=6, hour=14, temperature=-50.0, cloud_cover=0
    )
    assert isinstance(score_extreme_boost, int)
    assert score_extreme_boost <= 100


def test_hourly_optimization_solar_efficiency_only_on_generation(tmp_path: Path) -> None:
    """Verify that hourly calculation populates integer solar_efficiency and 0 for zero-generation hours."""
    cups = ["ES0021000000000001AA"]
    timestamps = [
        "2026-05-01 02:00:00",  # Night hour, generation = 0.0
        "2026-05-01 12:00:00",  # Sunny hour, generation = 10.0
        "2026-05-01 23:00:00",  # Night hour, generation = 0.0
    ]
    df = pd.DataFrame(
        {
            cups[0]: [1.5, 2.0, 1.2],
            "generation_kwh": [0.0, 10.0, 0.0],
            "temperature": [12.0, 24.5, 14.0],
            "cloud_cover": [0, 15, 0],
        },
        index=timestamps,
    )
    summary = IngestionSummary(
        cups_count=1,
        cups_list=cups,
        consumption_files_loaded=1,
        generation_files_loaded=1,
        start_time=timestamps[0],
        end_time=timestamps[-1],
        total_hours=3,
    )
    dataset = AlignedDataset(data=df, cups_list=cups, metadata=summary)

    opt = DistributionOptimizer.compute_hourly_optimization(dataset)
    ts_df = opt.time_series_df

    assert "solar_efficiency" in ts_df.columns
    # Night hour 02:00 has generation = 0, so solar_efficiency must be integer 0
    row_02 = ts_df[ts_df["timestamp"] == timestamps[0]].iloc[0]
    assert row_02["solar_efficiency"] == 0

    # Midday hour 12:00 has generation = 10.0, so solar_efficiency must be populated integer >= 50
    row_12 = ts_df[ts_df["timestamp"] == timestamps[1]].iloc[0]
    assert int(row_12["solar_efficiency"]) == row_12["solar_efficiency"]
    assert 50 <= row_12["solar_efficiency"] <= 100

    # Night hour 23:00 has generation = 0, so solar_efficiency must be integer 0
    row_23 = ts_df[ts_df["timestamp"] == timestamps[2]].iloc[0]
    assert row_23["solar_efficiency"] == 0


def test_calculate_solar_efficiency_vectorized_matches_scalar() -> None:
    """Verify vectorized array calculate_solar_efficiency matches scalar results element-for-element."""
    import numpy as np

    months = np.array([1, 3, 6, 8, 10, 12, 6, 12])
    hours = np.array([2, 8, 13, 14, 17, 23, 12, 19])
    temps = np.array([5.0, 14.2, float("nan"), 36.5, 22.0, -5.0, 45.0, float("nan")])
    clouds = np.array([100.0, 45.0, 0.0, float("nan"), 75.0, 20.0, 0.0, 100.0])

    vec_out = calculate_solar_efficiency(months, hours, temperature=temps, cloud_cover=clouds)
    assert isinstance(vec_out, np.ndarray)
    assert np.issubdtype(vec_out.dtype, np.floating)

    for idx, (m, h, t, c) in enumerate(zip(months, hours, temps, clouds, strict=True)):
        expected = calculate_solar_efficiency(
            month=int(m),
            hour=int(h),
            temperature=None if np.isnan(t) else float(t),
            cloud_cover=None if np.isnan(c) else float(c),
        )
        if expected is None:
            assert np.isnan(vec_out[idx])
        else:
            assert int(vec_out[idx]) == expected

    # Missing weather arrays emit all-NaN
    vec_none = calculate_solar_efficiency(months, hours, temperature=None, cloud_cover=None)
    assert np.all(np.isnan(vec_none))


def test_hourly_optimization_missing_weather_emits_blank_solar_efficiency(tmp_path: Path) -> None:
    """Emit NA/blank solar_efficiency for sunlit hours without weather data while keeping 0 at night."""
    from src.presentation.export import ReportExporter

    cups = ["ES0021000000000001AA"]
    timestamps = [
        "2026-05-01 02:00:00",
        "2026-05-01 12:00:00",
    ]
    df = pd.DataFrame(
        {
            cups[0]: [1.5, 2.0],
            "generation_kwh": [0.0, 10.0],
        },
        index=timestamps,
    )
    summary = IngestionSummary(
        cups_count=1,
        cups_list=cups,
        consumption_files_loaded=1,
        generation_files_loaded=1,
        start_time=timestamps[0],
        end_time=timestamps[-1],
        total_hours=2,
    )
    dataset = AlignedDataset(data=df, cups_list=cups, metadata=summary)
    opt = DistributionOptimizer.compute_hourly_optimization(dataset)
    ts_df = opt.time_series_df

    assert ts_df.loc[ts_df["timestamp"] == timestamps[0], "solar_efficiency"].iloc[0] == 0
    assert pd.isna(ts_df.loc[ts_df["timestamp"] == timestamps[1], "solar_efficiency"].iloc[0])

    from src.optimization.models import CommunityMonthlyMetrics, OptimizationResult

    dummy_tot = CommunityMonthlyMetrics(
        month="Total",
        strategy="optimal",
        total_consumption_kwh=3.5,
        total_generation_kwh=10.0,
        total_self_consumed_kwh=2.0,
        total_surplus_kwh=8.0,
        total_grid_demand_kwh=1.5,
        self_consumption_rate=20.0,
        solar_coverage_rate=57.1,
        beta_sum=1.0,
    )
    opt_res = OptimizationResult(
        strategy="optimal",
        monthly_results=[],
        total_summary=dummy_tot,
        baselines={},
        cups_list=cups,
        hourly_result=opt,
    )
    csv_path = ReportExporter(output_dir=tmp_path).export_hourly_shares_csv(opt_res)
    lines = csv_path.read_text(encoding="utf-8").strip().splitlines()
    assert lines[1].endswith(";0")
    assert lines[2].endswith(";")
