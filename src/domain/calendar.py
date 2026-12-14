"""Shared calendar completeness classification utilities (90% coverage rule)."""

from __future__ import annotations

import calendar
from typing import Final

import numpy as np
import pandas as pd

COMPLETENESS_THRESHOLD: Final[float] = 0.90
SOLAR_EXPECTED_HOURS_PER_DAY: Final[float] = 8.0

_DAYS_IN_MONTH_NON_LEAP: Final[np.ndarray] = np.array(
    [0, 31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31],
    dtype=int,
)


def _days_in_month_array(years: np.ndarray, months: np.ndarray) -> np.ndarray:
    """Compute vectorized calendar days per (year, month) pair."""
    days = _DAYS_IN_MONTH_NON_LEAP[months].copy()
    is_leap = (years % 4 == 0) & ((years % 100 != 0) | (years % 400 == 0))
    days[(months == 2) & is_leap] = 29
    return days


def classify_months_vectorized(
    years: np.ndarray,
    months: np.ndarray,
    unique_days: np.ndarray,
    min_days: np.ndarray,
    max_days: np.ndarray,
    unique_hours: np.ndarray,
    expected_hours_per_day: float = 24.0,
) -> tuple[np.ndarray, np.ndarray]:
    """Vectorized 90% month completeness classification matching classify_month_status."""
    days_in_m = _days_in_month_array(years, months)
    expected_hours = days_in_m * expected_hours_per_day
    complete = (
        (unique_days > 0)
        & (unique_hours > 0)
        & (min_days <= 2)
        & (max_days >= days_in_m - 1)
        & (unique_days >= (days_in_m * COMPLETENESS_THRESHOLD).astype(int))
        & (unique_hours >= (expected_hours * COMPLETENESS_THRESHOLD).astype(int))
    )
    return complete, days_in_m


def classify_fortnights_vectorized(
    years: np.ndarray,
    months: np.ndarray,
    fortnights: np.ndarray,
    unique_days: np.ndarray,
    min_days: np.ndarray,
    max_days: np.ndarray,
    unique_hours: np.ndarray,
    expected_hours_per_day: float = 24.0,
) -> tuple[np.ndarray, np.ndarray]:
    """Vectorized 90% fortnight completeness classification matching classify_fortnight_status."""
    days_in_m = _days_in_month_array(years, months)
    is_fn1 = fortnights == 1
    expected_start = np.where(is_fn1, 1, 16)
    expected_end = np.where(is_fn1, 15, days_in_m)
    days_in_fn = np.where(is_fn1, 15, days_in_m - 15)
    expected_hours = days_in_fn * expected_hours_per_day
    complete = (
        (unique_days > 0)
        & (unique_hours > 0)
        & (min_days <= expected_start + 1)
        & (max_days >= expected_end - 1)
        & (unique_days >= (days_in_fn * COMPLETENESS_THRESHOLD).astype(int))
        & (unique_hours >= (expected_hours * COMPLETENESS_THRESHOLD).astype(int))
    )
    return complete, days_in_fn


def classify_month_status(
    year: int,
    month: int,
    unique_days: int,
    min_day: int,
    max_day: int,
    unique_hours: int,
    expected_hours_per_day: float = 24.0,
) -> tuple[str, tuple[int, int]]:
    """Classify a year-month as 'no_data', 'complete', or 'incomplete' using the 90% rule."""
    days_in_month = calendar.monthrange(year, month)[1]
    if unique_days <= 0 or unique_hours <= 0:
        return "no_data", (0, days_in_month)

    expected_hours = days_in_month * expected_hours_per_day
    is_complete = (
        min_day <= 2
        and max_day >= days_in_month - 1
        and unique_days >= int(days_in_month * COMPLETENESS_THRESHOLD)
        and unique_hours >= int(expected_hours * COMPLETENESS_THRESHOLD)
    )
    return ("complete" if is_complete else "incomplete"), (unique_days, days_in_month)


def classify_fortnight_status(
    year: int,
    month: int,
    fortnight: int,
    unique_days: int,
    min_day: int,
    max_day: int,
    unique_hours: int,
    expected_hours_per_day: float = 24.0,
) -> tuple[str, tuple[int, int]]:
    """Classify a year-month-fortnight as 'no_data', 'complete', or 'incomplete' using the 90% rule."""
    days_in_month = calendar.monthrange(year, month)[1]
    if fortnight == 1:
        expected_start, expected_end, days_in_fn = 1, 15, 15
    else:
        expected_start, expected_end, days_in_fn = 16, days_in_month, days_in_month - 15

    if unique_days <= 0 or unique_hours <= 0:
        return "no_data", (0, days_in_fn)

    expected_hours = days_in_fn * expected_hours_per_day
    is_complete = (
        min_day <= expected_start + 1
        and max_day >= expected_end - 1
        and unique_days >= int(days_in_fn * COMPLETENESS_THRESHOLD)
        and unique_hours >= int(expected_hours * COMPLETENESS_THRESHOLD)
    )
    return ("complete" if is_complete else "incomplete"), (unique_days, days_in_fn)


def is_complete_month_index(timestamps: pd.Index | pd.Series, year: int, month: int) -> bool:
    """Determine whether an hourly timestamp index/series for a year-month is complete."""
    if len(timestamps) == 0:
        return False
    ts_days = pd.to_datetime(timestamps).day
    unique_days = ts_days.unique()
    status, _ = classify_month_status(
        year=year,
        month=month,
        unique_days=len(unique_days),
        min_day=int(unique_days.min()),
        max_day=int(unique_days.max()),
        unique_hours=len(timestamps),
    )
    return status == "complete"


def is_complete_fortnight_index(
    timestamps: pd.Index | pd.Series,
    year: int,
    month: int,
    fortnight: int,
) -> bool:
    """Determine whether an hourly timestamp index/series for a year-month-fortnight is complete."""
    if len(timestamps) == 0 or fortnight not in (1, 2):
        return False
    ts_days = pd.to_datetime(timestamps).day
    unique_days = ts_days.unique()
    status, _ = classify_fortnight_status(
        year=year,
        month=month,
        fortnight=fortnight,
        unique_days=len(unique_days),
        min_day=int(unique_days.min()),
        max_day=int(unique_days.max()),
        unique_hours=len(timestamps),
    )
    return status == "complete"
