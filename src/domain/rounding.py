"""Shared Hare-Niemeyer largest-remainder rounding utilities."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Literal

import numpy as np


def hare_niemeyer_round(
    values: np.ndarray,
    precision: int = 0,
    lower_bounds: np.ndarray | None = None,
    upper_bounds: np.ndarray | None = None,
    min_floor: float = 0.0,
    zero_strategy: Literal["uniform", "zeros"] = "uniform",
) -> np.ndarray:
    """Round 1D (N,) or 2D (T, N) weights via vectorized Hare-Niemeyer largest remainder.

    Guarantees per active row that:
      1. sum(round(weights * 100, precision)) == 100.0 exactly
      2. sum(weights) == 1.0000 exactly
      3. All weights respect optional [lower_bounds, upper_bounds] constraints.
    """
    arr = np.asarray(values, dtype=float)
    was_1d = arr.ndim == 1
    mat = np.atleast_2d(arr)
    t_rows, n = mat.shape
    if t_rows == 0 or n == 0:
        return arr

    # Scale factor for target precision:
    # precision=0 -> scale=100, precision=1 -> scale=1000, precision=2 -> scale=10000
    scale = 100 * (10**precision)

    row_sums = np.sum(mat, axis=1, keepdims=True)
    pos_sum = row_sums > 0
    if zero_strategy == "zeros":
        norm_mat = np.where(pos_sum, mat / np.where(pos_sum, row_sums, 1.0), 0.0)
    else:
        norm_mat = np.where(pos_sum, mat / np.where(pos_sum, row_sums, 1.0), 1.0 / n)

    exact_alloc = norm_mat * scale
    floors = np.floor(exact_alloc).astype(int)
    remainders = exact_alloc - floors

    min_floor_units = max(1, round(min_floor * scale)) if min_floor > 0.0 else 0
    if lower_bounds is not None:
        lb_arr = np.asarray(lower_bounds, dtype=float)
        lower_units = np.maximum(min_floor_units, np.floor(np.round(lb_arr * scale, 6)).astype(int))
    else:
        lower_units = np.full(n, min_floor_units, dtype=int)

    if upper_bounds is not None:
        ub_arr = np.asarray(upper_bounds, dtype=float)
        upper_units = np.ceil(np.round(ub_arr * scale, 6)).astype(int)
    else:
        upper_units = np.full(n, scale, dtype=int)

    zero_rows = (~pos_sum[:, 0]) if zero_strategy == "zeros" else np.zeros(t_rows, dtype=bool)
    active_rows = ~zero_rows

    if np.any(active_rows):
        floors[active_rows] = np.clip(floors[active_rows], lower_units, upper_units)

    deficits = np.where(active_rows, scale - np.sum(floors, axis=1), 0)

    # Allocate positive deficits to largest remainders not at upper_units
    while True:
        pos_rows = np.where(deficits > 0)[0]
        if len(pos_rows) == 0:
            break
        sub_floors = floors[pos_rows]
        eligible = sub_floors < upper_units
        elig_counts = np.sum(eligible, axis=1)
        no_elig = elig_counts == 0
        if np.any(no_elig):
            eligible = np.where(no_elig[:, np.newaxis], True, eligible)
            elig_counts = np.where(no_elig, n, elig_counts)

        sub_exact = exact_alloc[pos_rows]
        sub_rem = remainders[pos_rows]

        c1 = np.argsort(-sub_exact, axis=1, kind="mergesort")
        c2 = np.take_along_axis(
            c1,
            np.argsort(-np.take_along_axis(sub_rem, c1, axis=1), axis=1, kind="mergesort"),
            axis=1,
        )
        order = np.take_along_axis(
            c2,
            np.argsort(~np.take_along_axis(eligible, c2, axis=1), axis=1, kind="mergesort"),
            axis=1,
        )
        k_p = np.minimum(deficits[pos_rows], elig_counts)
        p_idx, pos_idx = np.where(np.arange(n)[np.newaxis, :] < k_p[:, np.newaxis])
        np.add.at(floors, (pos_rows[p_idx], order[p_idx, pos_idx]), 1)
        deficits[pos_rows] -= k_p

    # Deduct negative deficits from smallest remainders above lower_units
    while True:
        neg_rows = np.where(deficits < 0)[0]
        if len(neg_rows) == 0:
            break
        sub_floors = floors[neg_rows]
        eligible = sub_floors > lower_units
        elig_counts = np.sum(eligible, axis=1)
        has_elig = elig_counts > 0
        if not np.any(has_elig):
            break
        if not np.all(has_elig):
            neg_rows = neg_rows[has_elig]
            sub_floors = sub_floors[has_elig]
            eligible = eligible[has_elig]
            elig_counts = elig_counts[has_elig]

        sub_exact = exact_alloc[neg_rows]
        sub_rem = remainders[neg_rows]

        c1 = np.argsort(sub_exact, axis=1, kind="mergesort")
        c2 = np.take_along_axis(
            c1,
            np.argsort(np.take_along_axis(sub_rem, c1, axis=1), axis=1, kind="mergesort"),
            axis=1,
        )
        order = np.take_along_axis(
            c2,
            np.argsort(~np.take_along_axis(eligible, c2, axis=1), axis=1, kind="mergesort"),
            axis=1,
        )
        k_n = np.minimum(-deficits[neg_rows], elig_counts)
        p_idx, pos_idx = np.where(np.arange(n)[np.newaxis, :] < k_n[:, np.newaxis])
        np.add.at(floors, (neg_rows[p_idx], order[p_idx, pos_idx]), -1)
        deficits[neg_rows] += k_n

    rounded_weights = floors / scale
    return rounded_weights[0] if was_1d else rounded_weights


def hare_niemeyer_percentages(values: Sequence[float], decimals: int = 1) -> list[float]:
    """Round non-negative numbers into percentages summing strictly to 100.0 (or 0.0 if total == 0)."""
    if not values:
        return []
    arr = np.array([max(0.0, float(v)) for v in values], dtype=float)
    rounded = hare_niemeyer_round(
        arr,
        precision=decimals,
        min_floor=0.0,
        zero_strategy="zeros",
    )
    return [round(float(x) * 100.0, decimals) for x in rounded]
