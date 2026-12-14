"""Unit tests for pure domain models, value objects, and domain exceptions."""

from __future__ import annotations

import pytest

from src.domain.exceptions import (
    AlignmentError,
    CurationError,
    EsdError,
    IngestionError,
    OptimizationError,
)
from src.domain.models import (
    SupplyPoint,
    parse_share_fraction,
)


def test_domain_exceptions_hierarchy() -> None:
    """Verify all domain exceptions inherit cleanly from EsdError."""
    assert issubclass(IngestionError, EsdError)
    assert issubclass(AlignmentError, EsdError)
    assert issubclass(CurationError, EsdError)
    assert issubclass(OptimizationError, EsdError)


def test_supply_point_valid() -> None:
    """Verify valid SupplyPoint construction and properties."""
    sp = SupplyPoint(
        cups="ES0021000000000001AA",
        use="Aerotermia",
        primary=True,
        latitude=40.4168,
        longitude=-3.7038,
    )
    assert sp.cups == "ES0021000000000001AA"
    assert sp.use == "Aerotermia"
    assert sp.primary is True
    assert sp.masked_cups == "…000001AA"
    assert sp.display_label(compact=True) == "…000001AA"
    assert "Aerotermia" in sp.display_label(compact=False)


def test_supply_point_invalid_cups() -> None:
    """Verify that invalid CUPS formats trigger EsdError."""
    with pytest.raises(EsdError, match="Invalid CUPS format"):
        SupplyPoint(cups="INVALID_CUPS_123")

    with pytest.raises(EsdError, match="cannot be empty"):
        SupplyPoint(cups="")


def test_supply_point_share_bounds_validation() -> None:
    """Verify min_share and max_share range and consistency validation."""
    # Valid bounds
    sp = SupplyPoint(
        cups="ES0021000000000001AA",
        min_share=0.05,
        max_share=0.75,
    )
    assert sp.min_share == 0.05
    assert sp.max_share == 0.75

    # Out of [0, 1] range
    with pytest.raises(EsdError, match=r"min_share must be between 0\.0 and 1\.0"):
        SupplyPoint(cups="ES0021000000000001AA", min_share=-0.1)

    with pytest.raises(EsdError, match=r"max_share must be between 0\.0 and 1\.0"):
        SupplyPoint(cups="ES0021000000000001AA", max_share=1.2)

    # Inconsistent bounds (min > max)
    with pytest.raises(EsdError, match="cannot exceed max_share"):
        SupplyPoint(cups="ES0021000000000001AA", min_share=0.8, max_share=0.2)


def test_supply_point_coordinate_validation() -> None:
    """Verify latitude and longitude validation in SupplyPoint."""
    with pytest.raises(EsdError, match=r"Latitude must be between -90\.0 and 90\.0"):
        SupplyPoint(cups="ES0021000000000001AA", latitude=95.0)

    with pytest.raises(EsdError, match=r"Longitude must be between -180\.0 and 180\.0"):
        SupplyPoint(cups="ES0021000000000001AA", longitude=-200.0)


def test_parse_share_fraction() -> None:
    """Verify parse_share_fraction normalizes fractions, percentages, strings, and rejects invalid inputs."""
    # None
    assert parse_share_fraction(None) is None

    # Valid fractions <= 1.0
    assert parse_share_fraction(0.25) == 0.25
    assert parse_share_fraction(0.0) == 0.0
    assert parse_share_fraction(1.0) == 1.0
    assert parse_share_fraction(0) == 0.0
    assert parse_share_fraction(1) == 1.0

    # Percentages > 1.0 normalized to fractions
    assert parse_share_fraction(25.0) == 0.25
    assert parse_share_fraction(25) == 0.25
    assert parse_share_fraction(100.0) == 1.0
    assert parse_share_fraction(100) == 1.0

    # String percentage formats
    assert parse_share_fraction("25%") == 0.25
    assert parse_share_fraction("25.0%") == 0.25
    assert parse_share_fraction("100%") == 1.0
    assert parse_share_fraction("1%") == 0.01
    assert parse_share_fraction("0.5%") == 0.005
    assert parse_share_fraction("0.25") == 0.25
    assert parse_share_fraction("25") == 0.25

    # Out-of-range inputs
    with pytest.raises(ValueError, match=r"between 0\.0 and 1\.0"):
        parse_share_fraction(-0.1)

    with pytest.raises(ValueError, match=r"between 0\.0 and 1\.0"):
        parse_share_fraction(150.0)

    with pytest.raises(ValueError, match=r"between 0\.0 and 1\.0"):
        parse_share_fraction("-5%")

    with pytest.raises(ValueError, match=r"between 0\.0 and 1\.0"):
        parse_share_fraction("150%")

    with pytest.raises(ValueError, match="cannot convert to float"):
        parse_share_fraction("invalid")

    with pytest.raises(ValueError, match="cannot be empty"):
        parse_share_fraction("   ")

    # Invalid types
    with pytest.raises(TypeError, match="cannot be a boolean"):
        parse_share_fraction(True)

    with pytest.raises(TypeError, match="Invalid share value type"):
        parse_share_fraction([0.25])  # type: ignore[arg-type]


def test_domain_hare_niemeyer_rounding_and_percentages() -> None:
    """Verify shared Hare-Niemeyer rounding and percentage utilities."""
    import numpy as np

    from src.domain import hare_niemeyer_percentages, hare_niemeyer_round

    w = hare_niemeyer_round(np.array([1.0, 1.0, 1.0]), precision=0)
    assert np.isclose(np.sum(w), 1.0)
    assert sorted((w * 100).round().tolist()) == [33.0, 33.0, 34.0]

    mat = hare_niemeyer_round(np.array([[0.0, 0.0], [2.0, 1.0]]), precision=1, min_floor=0.01)
    assert np.allclose(np.sum(mat, axis=1), 1.0)
    assert np.all(mat >= 0.01)

    assert hare_niemeyer_percentages([0.0, 0.0, 0.0], decimals=1) == [0.0, 0.0, 0.0]
    pcts = hare_niemeyer_percentages([1.0, 1.0, 1.0], decimals=1)
    assert sum(pcts) == pytest.approx(100.0)
    assert pcts == [33.4, 33.3, 33.3]


def test_domain_calendar_completeness_helpers() -> None:
    """Verify shared month and fortnight completeness classification helpers."""
    import pandas as pd

    from src.domain import (
        classify_fortnight_status,
        classify_month_status,
        is_complete_fortnight_index,
        is_complete_month_index,
    )

    assert classify_month_status(2026, 5, 0, 0, 0, 0) == ("no_data", (0, 31))
    assert classify_month_status(2026, 5, 31, 1, 31, 744) == ("complete", (31, 31))
    assert classify_month_status(2026, 5, 10, 1, 10, 240) == ("incomplete", (10, 31))

    assert classify_fortnight_status(2026, 5, 1, 15, 1, 15, 360) == ("complete", (15, 15))
    assert classify_fortnight_status(2026, 5, 2, 16, 16, 31, 384) == ("complete", (16, 16))
    assert classify_fortnight_status(2026, 5, 2, 10, 16, 25, 240) == ("incomplete", (10, 16))

    idx_may = pd.date_range("2026-05-01 00:00:00", "2026-05-31 23:00:00", freq="h")
    assert is_complete_month_index(idx_may, 2026, 5) is True
    assert is_complete_fortnight_index(idx_may[idx_may.day <= 15], 2026, 5, 1) is True
    assert is_complete_fortnight_index(idx_may[idx_may.day >= 20], 2026, 5, 2) is False


def test_domain_solar_daylight_completeness_threshold() -> None:
    """Solar generation uses daylight hours/day threshold while rejecting real outage/sparse months."""
    import numpy as np

    from src.domain import (
        SOLAR_EXPECTED_HOURS_PER_DAY,
        classify_fortnight_status,
        classify_month_status,
    )
    from src.domain.calendar import classify_months_vectorized

    assert SOLAR_EXPECTED_HOURS_PER_DAY == 8.0
    # Full Jan (31/31 days, 376 daylight h) and Aug (30/31 days, 464 daylight h) -> complete
    assert classify_month_status(
        2026, 1, 31, 1, 31, 376, expected_hours_per_day=SOLAR_EXPECTED_HOURS_PER_DAY
    ) == ("complete", (31, 31))
    assert classify_month_status(
        2026, 8, 30, 1, 31, 464, expected_hours_per_day=SOLAR_EXPECTED_HOURS_PER_DAY
    ) == ("complete", (30, 31))

    # Real outage Sep (11/30 days, 150h), Dec startup (10/31 days, 115h), and 1h/day sparse Jan (31h) -> incomplete
    assert classify_month_status(
        2026, 9, 11, 1, 30, 150, expected_hours_per_day=SOLAR_EXPECTED_HOURS_PER_DAY
    ) == ("incomplete", (11, 30))
    assert classify_month_status(
        2025, 12, 10, 22, 31, 115, expected_hours_per_day=SOLAR_EXPECTED_HOURS_PER_DAY
    ) == ("incomplete", (10, 31))
    assert classify_month_status(
        2026, 1, 31, 1, 31, 31, expected_hours_per_day=SOLAR_EXPECTED_HOURS_PER_DAY
    ) == ("incomplete", (31, 31))

    # Fortnight daylight check: 15/15 days with 180 daylight h -> complete
    assert classify_fortnight_status(
        2026, 1, 1, 15, 1, 15, 180, expected_hours_per_day=SOLAR_EXPECTED_HOURS_PER_DAY
    ) == ("complete", (15, 15))

    complete_mask, days_in_m = classify_months_vectorized(
        np.array([2026, 2026]),
        np.array([1, 9]),
        np.array([31, 11]),
        np.array([1, 1]),
        np.array([31, 30]),
        np.array([376, 150]),
        expected_hours_per_day=SOLAR_EXPECTED_HOURS_PER_DAY,
    )
    assert list(complete_mask) == [True, False]
    assert list(days_in_m) == [31, 30]
