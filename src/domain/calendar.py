"""Shared calendar completeness classification utilities (90% coverage rule)."""

from __future__ import annotations

import calendar
from typing import Final

import pandas as pd

COMPLETENESS_THRESHOLD: Final[float] = 0.90


def classify_month_status(
    year: int,
    month: int,
    unique_days: int,
    min_day: int,
    max_day: int,
    unique_hours: int,
) -> tuple[str, tuple[int, int]]:
    """Classify a year-month as 'no_data', 'complete', or 'incomplete' using the 90% rule."""
    days_in_month = calendar.monthrange(year, month)[1]
    if unique_days <= 0 or unique_hours <= 0:
        return "no_data", (0, days_in_month)

    expected_hours = days_in_month * 24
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
) -> tuple[str, tuple[int, int]]:
    """Classify a year-month-fortnight as 'no_data', 'complete', or 'incomplete' using the 90% rule."""
    days_in_month = calendar.monthrange(year, month)[1]
    if fortnight == 1:
        expected_start, expected_end, days_in_fn = 1, 15, 15
    else:
        expected_start, expected_end, days_in_fn = 16, days_in_month, days_in_month - 15

    if unique_days <= 0 or unique_hours <= 0:
        return "no_data", (0, days_in_fn)

    expected_hours = days_in_fn * 24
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
