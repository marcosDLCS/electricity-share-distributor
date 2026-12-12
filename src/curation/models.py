"""Domain models and data structures for time-series curation, aggregation, and reconciliation."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import TYPE_CHECKING, Final

import numpy as np
import pandas as pd

from src.domain.exceptions import (
    CurationError as CurationError,
)
from src.domain.exceptions import (
    EsdError as EsdError,
)
from src.domain.models import SupplyPoint
from src.ingestion.csv_utils import clean_numeric_series

if TYPE_CHECKING:
    from src.ingestion.schema import AlignedDataset

_DAYS_OF_WEEK: Final[tuple[str, ...]] = (
    "Monday",
    "Tuesday",
    "Wednesday",
    "Thursday",
    "Friday",
    "Saturday",
    "Sunday",
)

GENERATION_COLUMNS: Final[tuple[str, ...]] = (
    "timestamp",
    "year",
    "month",
    "day",
    "hour",
    "day_of_week",
    "is_weekend",
    "generation",
    "consumption",
    "self_consumption",
    "exported_energy",
    "imported_energy",
)

CONSUMPTION_COLUMNS: Final[tuple[str, ...]] = (
    "timestamp",
    "year",
    "month",
    "day",
    "hour",
    "day_of_week",
    "is_weekend",
    "cups_id",
    "use",
    "consumption",
)

ESD_COLUMNS: Final[tuple[str, ...]] = (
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
)


def _add_calendar_columns(df: pd.DataFrame) -> None:
    """Populate year, month, day, hour, day_of_week, and is_weekend from timestamps."""
    codes, uniques = pd.factorize(df["timestamp"], sort=False)
    dt_uniq = pd.to_datetime(uniques, format="%Y-%m-%d %H:%M:%S", errors="coerce")
    if dt_uniq.isna().any():
        dt_uniq = dt_uniq.fillna(pd.to_datetime(uniques, errors="coerce"))

    valid = codes >= 0
    if bool(valid.all()) and not bool(dt_uniq.isna().any()):
        dow_arr = dt_uniq.day_of_week.to_numpy(dtype="int64")[codes]
        dow_names = np.array(_DAYS_OF_WEEK, dtype=object)
        df["year"] = pd.array(dt_uniq.year.to_numpy(dtype="int64")[codes], dtype="Int64")
        df["month"] = pd.array(dt_uniq.month.to_numpy(dtype="int64")[codes], dtype="Int64")
        df["day"] = pd.array(dt_uniq.day.to_numpy(dtype="int64")[codes], dtype="Int64")
        df["hour"] = pd.array(dt_uniq.hour.to_numpy(dtype="int64")[codes], dtype="Int64")
        df["day_of_week"] = dow_names[dow_arr]
        df["is_weekend"] = (dow_arr >= 5).astype(bool)
    else:
        dt_series = pd.to_datetime(df["timestamp"], format="%Y-%m-%d %H:%M:%S", errors="coerce")
        if dt_series.isna().any():
            dt_series = dt_series.fillna(pd.to_datetime(df["timestamp"], errors="coerce"))
        dow_idx = dt_series.dt.day_of_week
        df["year"] = dt_series.dt.year.astype("Int64")
        df["month"] = dt_series.dt.month.astype("Int64")
        df["day"] = dt_series.dt.day.astype("Int64")
        df["hour"] = dt_series.dt.hour.astype("Int64")
        df["day_of_week"] = dow_idx.map(dict(enumerate(_DAYS_OF_WEEK))).fillna("")
        df["is_weekend"] = (dow_idx >= 5).fillna(False).astype(bool)


def _sort_by_timestamp_use_cups(df: pd.DataFrame, sort_cols: list[str]) -> pd.DataFrame:
    """Sort DataFrame by (timestamp, use, cups_id) using fast unique-value lowercasing."""

    def _key(col: pd.Series) -> pd.Series:
        if col.name not in ("use", "cups_id"):
            return col
        uniq = col.unique()
        lower_map = {val: str(val).lower() for val in uniq}
        return col.map(lower_map)

    return df.sort_values(
        by=sort_cols,
        key=_key,
        ascending=[True] * len(sort_cols),
    ).reset_index(drop=True)


def extract_temporal_features(
    timestamp: str,
    fallback_date: str = "",
    fallback_hour: str = "",
) -> tuple[int | None, int | None, int | None, int | None, str, bool]:
    """Decompose an ISO timestamp string into canonical calendar features.

    Returns:
        Tuple of (year, month, day, hour, day_of_week, is_weekend).
    """
    year: int | None = None
    month: int | None = None
    day: int | None = None
    hour: int | None = None
    day_of_week: str = ""
    is_weekend: bool = False

    if timestamp:
        try:
            dt = datetime.fromisoformat(timestamp)
            year = dt.year
            month = dt.month
            day = dt.day
            hour = dt.hour
            day_of_week = _DAYS_OF_WEEK[dt.weekday()]
            is_weekend = dt.weekday() >= 5
        except ValueError, TypeError:
            ts_dt = pd.to_datetime(timestamp, errors="coerce")
            if pd.notna(ts_dt):
                year = int(ts_dt.year)
                month = int(ts_dt.month)
                day = int(ts_dt.day)
                hour = int(ts_dt.hour)
                day_of_week = _DAYS_OF_WEEK[ts_dt.weekday()]
                is_weekend = bool(ts_dt.weekday() >= 5)
    elif fallback_date:
        try:
            dt = datetime.fromisoformat(fallback_date)
            year = dt.year
            month = dt.month
            day = dt.day
            h_val = (
                int(fallback_hour.split(":")[0]) if fallback_hour and ":" in fallback_hour else 0
            )
            hour = h_val
            day_of_week = _DAYS_OF_WEEK[dt.weekday()]
            is_weekend = dt.weekday() >= 5
        except ValueError, TypeError:
            pass

    return year, month, day, hour, day_of_week, is_weekend


_clean_numeric_series = clean_numeric_series


@dataclass
class GenerationRecord:
    """Canonical hourly solar PV generation record decoupled from vendor export formats.

    Attributes:
        timestamp: Canonical interval-start timestamp (YYYY-MM-DD HH:MM:SS).
        generation: Solar PV generated electricity in kWh.
        consumption: Behind-the-meter plant / primary point electricity demand in kWh (None if not metered).
        self_consumption: Physical instantaneous self-consumed solar energy in kWh.
        exported_energy: Surplus solar energy exported to the grid in kWh.
        imported_energy: Grid electricity imported at the inverter metering point in kWh.
    """

    timestamp: str
    generation: float | None
    consumption: float | None = None
    self_consumption: float | None = None
    exported_energy: float | None = None
    imported_energy: float | None = None


@dataclass
class GenerationSummary:
    """Summary statistics for the aggregated solar PV generation dataset."""

    total_hours: int
    source_files_count: int
    total_generation_kwh: float
    total_consumption_kwh: float
    total_self_consumption_kwh: float
    total_exported_kwh: float
    total_imported_kwh: float
    start_time: str
    end_time: str
    has_plant_consumption: bool = False


@dataclass(init=False)
class GenerationDataset:
    """Canonical container for aggregated solar PV generation time-series data."""

    summary: GenerationSummary
    _df: pd.DataFrame | None = field(default=None, repr=False, compare=False)
    _records: list[GenerationRecord] | None = field(default=None, repr=False, compare=False)

    def __init__(
        self,
        records: list[GenerationRecord] | None = None,
        summary: GenerationSummary | None = None,
        *,
        df: pd.DataFrame | None = None,
    ) -> None:
        if summary is None:
            raise TypeError("GenerationDataset requires 'summary'.")
        self.summary = summary
        self._records = records
        self._df = df

    @property
    def records(self) -> list[GenerationRecord]:
        """Lazily materialize canonical GenerationRecord instances from the backing DataFrame."""
        if self._records is None:
            if self._df is None or self._df.empty:
                self._records = []
            else:
                df = self._df
                ts_vals = df["timestamp"].astype(str).tolist()
                gen_vals = pd.to_numeric(df["generation"], errors="coerce").to_numpy(dtype=float)
                cons_vals = (
                    pd.to_numeric(df["consumption"], errors="coerce").to_numpy(dtype=float)
                    if "consumption" in df.columns
                    else np.full(len(df), np.nan)
                )
                sc_vals = (
                    pd.to_numeric(df["self_consumption"], errors="coerce").to_numpy(dtype=float)
                    if "self_consumption" in df.columns
                    else np.full(len(df), np.nan)
                )
                exp_vals = (
                    pd.to_numeric(df["exported_energy"], errors="coerce").to_numpy(dtype=float)
                    if "exported_energy" in df.columns
                    else np.full(len(df), np.nan)
                )
                imp_vals = (
                    pd.to_numeric(df["imported_energy"], errors="coerce").to_numpy(dtype=float)
                    if "imported_energy" in df.columns
                    else np.full(len(df), np.nan)
                )
                self._records = [
                    GenerationRecord(
                        timestamp=ts,
                        generation=None if np.isnan(g) else float(g),
                        consumption=None if np.isnan(c) else float(c),
                        self_consumption=None if np.isnan(sc) else float(sc),
                        exported_energy=None if np.isnan(exp) else float(exp),
                        imported_energy=None if np.isnan(imp) else float(imp),
                    )
                    for ts, g, c, sc, exp, imp in zip(
                        ts_vals,
                        gen_vals,
                        cons_vals,
                        sc_vals,
                        exp_vals,
                        imp_vals,
                        strict=True,
                    )
                ]
        return self._records

    @records.setter
    def records(self, value: list[GenerationRecord]) -> None:
        self._records = value
        self._df = None

    def to_dataframe(self, copy: bool = True) -> pd.DataFrame:
        """Convert canonical generation records into a tidy, calendar-enriched DataFrame."""
        columns = list(GENERATION_COLUMNS)
        if self._df is not None:
            return self._df.copy() if copy else self._df
        records = self._records or []
        if not records:
            empty_df = pd.DataFrame(columns=columns)
            self._df = empty_df
            return empty_df.copy() if copy else empty_df

        df = pd.DataFrame(
            {
                "timestamp": [r.timestamp for r in records],
                "generation": [r.generation for r in records],
                "consumption": [r.consumption for r in records],
                "self_consumption": [r.self_consumption for r in records],
                "exported_energy": [r.exported_energy for r in records],
                "imported_energy": [r.imported_energy for r in records],
            }
        )
        _add_calendar_columns(df)

        df = df[columns].sort_values(by="timestamp", ascending=True).reset_index(drop=True)
        self._df = df
        return df.copy() if copy else df

    @classmethod
    def from_dataframe(
        cls,
        df: pd.DataFrame,
        source_files_count: int = 1,
    ) -> GenerationDataset:
        """Reconstruct a canonical GenerationDataset from an aggregated generation DataFrame."""
        if df.empty:
            return cls(
                records=[],
                summary=GenerationSummary(
                    total_hours=0,
                    source_files_count=source_files_count,
                    total_generation_kwh=0.0,
                    total_consumption_kwh=0.0,
                    total_self_consumption_kwh=0.0,
                    total_exported_kwh=0.0,
                    total_imported_kwh=0.0,
                    start_time="",
                    end_time="",
                    has_plant_consumption=False,
                ),
                df=pd.DataFrame(columns=list(GENERATION_COLUMNS)),
            )

        df_clean = df.copy()
        if "generation_kwh" in df_clean.columns and "generation" not in df_clean.columns:
            df_clean["generation"] = df_clean["generation_kwh"]
        if "consumption_kwh" in df_clean.columns and "consumption" not in df_clean.columns:
            df_clean["consumption"] = df_clean["consumption_kwh"]
        if (
            "self_consumption_kwh" in df_clean.columns
            and "self_consumption" not in df_clean.columns
        ):
            df_clean["self_consumption"] = df_clean["self_consumption_kwh"]
        if "exported_energy_kwh" in df_clean.columns and "exported_energy" not in df_clean.columns:
            df_clean["exported_energy"] = df_clean["exported_energy_kwh"]
        if "imported_energy_kwh" in df_clean.columns and "imported_energy" not in df_clean.columns:
            df_clean["imported_energy"] = df_clean["imported_energy_kwh"]

        required = {"timestamp", "generation"}
        missing = required - set(df_clean.columns)
        if missing:
            raise CurationError(
                f"Generation dataset is missing required canonical columns: {sorted(missing)}"
            )

        df_clean["timestamp"] = df_clean["timestamp"].astype(str).str.strip()
        df_clean = df_clean.sort_values("timestamp").reset_index(drop=True)

        gen_series = _clean_numeric_series(df_clean["generation"]).astype(float)
        cons_raw = (
            _clean_numeric_series(df_clean["consumption"]).astype(float)
            if "consumption" in df_clean.columns
            else pd.Series(np.nan, index=df_clean.index, dtype=float)
        )
        has_cons = bool(cons_raw.notna().any())
        cons_series = cons_raw if has_cons else pd.Series(np.nan, index=df_clean.index, dtype=float)
        sc_series = (
            _clean_numeric_series(df_clean["self_consumption"]).astype(float)
            if "self_consumption" in df_clean.columns
            else pd.Series(np.nan, index=df_clean.index, dtype=float)
        )
        exp_series = (
            _clean_numeric_series(df_clean["exported_energy"]).astype(float)
            if "exported_energy" in df_clean.columns
            else pd.Series(np.nan, index=df_clean.index, dtype=float)
        )
        imp_series = (
            _clean_numeric_series(df_clean["imported_energy"]).astype(float)
            if "imported_energy" in df_clean.columns
            else pd.Series(np.nan, index=df_clean.index, dtype=float)
        )

        canonical_df = pd.DataFrame(
            {
                "timestamp": df_clean["timestamp"],
                "generation": gen_series,
                "consumption": cons_series,
                "self_consumption": sc_series,
                "exported_energy": exp_series,
                "imported_energy": imp_series,
            }
        )
        _add_calendar_columns(canonical_df)
        canonical_df = canonical_df[list(GENERATION_COLUMNS)].reset_index(drop=True)

        total_gen = float(gen_series.sum(skipna=True))
        total_cons = float(cons_series.sum(skipna=True)) if has_cons else 0.0
        total_sc = float(sc_series.sum(skipna=True))
        total_exp = float(exp_series.sum(skipna=True))
        total_imp = float(imp_series.sum(skipna=True))

        ts_col = canonical_df["timestamp"]
        summary = GenerationSummary(
            total_hours=len(canonical_df),
            source_files_count=source_files_count,
            total_generation_kwh=total_gen,
            total_consumption_kwh=total_cons,
            total_self_consumption_kwh=total_sc,
            total_exported_kwh=total_exp,
            total_imported_kwh=total_imp,
            start_time=str(ts_col.iloc[0]) if not canonical_df.empty else "",
            end_time=str(ts_col.iloc[-1]) if not canonical_df.empty else "",
            has_plant_consumption=has_cons,
        )
        return cls(summary=summary, df=canonical_df)


@dataclass
class ConsumptionRecord:
    """Canonical hourly electricity consumption record per CUPS decoupled from DSO formats.

    Attributes:
        timestamp: Canonical interval-start timestamp (YYYY-MM-DD HH:MM:SS).
        cups_id: Universal Supply Point Code (CUPS) identifier.
        use: Functional description of the supply point (e.g. 'Aerotermia', 'Piscina').
        consumption: Hourly electricity consumption in kWh.
    """

    timestamp: str
    cups_id: str
    use: str = ""
    consumption: float | None = None


@dataclass
class ConsumptionSummary:
    """Summary statistics for the aggregated CUPS electricity consumption dataset."""

    total_records: int
    total_hours: int
    cups_count: int
    cups_list: list[str]
    source_files_count: int
    total_consumption_kwh: float
    start_time: str
    end_time: str
    cups_total_consumption: dict[str, float] = field(default_factory=dict)


@dataclass(init=False)
class ConsumptionDataset:
    """Canonical container for aggregated CUPS electricity consumption time-series data."""

    summary: ConsumptionSummary
    _df: pd.DataFrame | None = field(default=None, repr=False, compare=False)
    _records: list[ConsumptionRecord] | None = field(default=None, repr=False, compare=False)

    def __init__(
        self,
        records: list[ConsumptionRecord] | None = None,
        summary: ConsumptionSummary | None = None,
        *,
        df: pd.DataFrame | None = None,
    ) -> None:
        if summary is None:
            raise TypeError("ConsumptionDataset requires 'summary'.")
        self.summary = summary
        self._records = records
        self._df = df

    @property
    def records(self) -> list[ConsumptionRecord]:
        """Lazily materialize canonical ConsumptionRecord instances from the backing DataFrame."""
        if self._records is None:
            if self._df is None or self._df.empty:
                self._records = []
            else:
                df = self._df
                ts_vals = df["timestamp"].astype(str).tolist()
                cups_vals = df["cups_id"].astype(str).tolist()
                use_vals = (
                    df["use"].fillna("").astype(str).tolist()
                    if "use" in df.columns
                    else [""] * len(df)
                )
                cons_vals = pd.to_numeric(df["consumption"], errors="coerce").to_numpy(dtype=float)
                self._records = [
                    ConsumptionRecord(
                        timestamp=ts,
                        cups_id=cid,
                        use=use_val,
                        consumption=None if np.isnan(c_val) else float(c_val),
                    )
                    for ts, cid, use_val, c_val in zip(
                        ts_vals, cups_vals, use_vals, cons_vals, strict=True
                    )
                ]
        return self._records

    @records.setter
    def records(self, value: list[ConsumptionRecord]) -> None:
        self._records = value
        self._df = None

    def to_dataframe(self, copy: bool = True) -> pd.DataFrame:
        """Convert canonical consumption records into a tidy, calendar-enriched DataFrame."""
        columns = list(CONSUMPTION_COLUMNS)
        if self._df is not None:
            return self._df.copy() if copy else self._df
        records = self._records or []
        if not records:
            empty_df = pd.DataFrame(columns=columns)
            self._df = empty_df
            return empty_df.copy() if copy else empty_df

        df = pd.DataFrame(
            {
                "timestamp": [r.timestamp for r in records],
                "cups_id": [r.cups_id for r in records],
                "use": [r.use for r in records],
                "consumption": [r.consumption for r in records],
            }
        )
        _add_calendar_columns(df)

        df = df[columns]
        sort_cols = [col for col in ["timestamp", "use", "cups_id"] if col in df.columns]
        sorted_df = _sort_by_timestamp_use_cups(df, sort_cols)
        self._df = sorted_df
        return sorted_df.copy() if copy else sorted_df

    @classmethod
    def from_dataframe(
        cls,
        df: pd.DataFrame,
        source_files_count: int = 1,
        cups_uses: dict[str, str] | None = None,
    ) -> ConsumptionDataset:
        """Reconstruct a canonical ConsumptionDataset from an aggregated consumption DataFrame."""
        if df.empty:
            return cls(
                records=[],
                summary=ConsumptionSummary(
                    total_records=0,
                    total_hours=0,
                    cups_count=0,
                    cups_list=[],
                    source_files_count=source_files_count,
                    total_consumption_kwh=0.0,
                    start_time="",
                    end_time="",
                    cups_total_consumption={},
                ),
                df=pd.DataFrame(columns=list(CONSUMPTION_COLUMNS)),
            )

        df_clean = df.copy()
        if "cups" in df_clean.columns and "cups_id" not in df_clean.columns:
            df_clean["cups_id"] = df_clean["cups"]
        if "consumption_kwh" in df_clean.columns and "consumption" not in df_clean.columns:
            df_clean["consumption"] = df_clean["consumption_kwh"]

        required = {"timestamp", "cups_id", "consumption"}
        missing = required - set(df_clean.columns)
        if missing:
            raise CurationError(
                f"Consumption dataset is missing required canonical columns: {sorted(missing)}"
            )

        df_clean["timestamp"] = df_clean["timestamp"].astype(str).str.strip()
        df_clean["cups_id"] = df_clean["cups_id"].astype(str).str.strip()
        if "use" not in df_clean.columns:
            df_clean["use"] = df_clean["cups_id"].map(cups_uses).fillna("") if cups_uses else ""
        else:
            df_clean["use"] = df_clean["use"].fillna("").astype(str).str.strip()
            if cups_uses:
                empty_mask = df_clean["use"] == ""
                df_clean.loc[empty_mask, "use"] = (
                    df_clean.loc[empty_mask, "cups_id"].map(cups_uses).fillna("")
                )

        df_clean["consumption"] = _clean_numeric_series(df_clean["consumption"]).astype(float)
        df_clean = _sort_by_timestamp_use_cups(df_clean, ["timestamp", "use", "cups_id"])

        total_cons = float(df_clean["consumption"].sum(skipna=True))
        cups_totals = {
            str(k): float(v)
            for k, v in df_clean.groupby("cups_id", sort=False)["consumption"]
            .sum(min_count=0)
            .items()
        }

        _add_calendar_columns(df_clean)
        canonical_df = df_clean[list(CONSUMPTION_COLUMNS)].reset_index(drop=True)

        cups_list = sorted(cups_totals.keys())
        ts_col = canonical_df["timestamp"]
        unique_hours = int(ts_col.nunique())

        summary = ConsumptionSummary(
            total_records=len(canonical_df),
            total_hours=unique_hours,
            cups_count=len(cups_list),
            cups_list=cups_list,
            source_files_count=source_files_count,
            total_consumption_kwh=total_cons,
            start_time=str(ts_col.iloc[0]) if not canonical_df.empty else "",
            end_time=str(ts_col.iloc[-1]) if not canonical_df.empty else "",
            cups_total_consumption=dict(sorted(cups_totals.items())),
        )
        return cls(summary=summary, df=canonical_df)


@dataclass
class CuratedCupsReading:
    """Reconciled consumption reading for an individual CUPS at a given hour.

    Attributes:
        id: CUPS identifier code.
        use: Functional description (e.g. 'piscina', 'Aerotermia').
        consumption: Reconciled electricity consumption value (in kWh, matching generation units).
        raw_consumption: Verbatim DATADIS consumption prior to primary-CUPS reconciliation (in kWh).
        primary: Whether this CUPS is the primary point directly connected to the solar plant.
        reconciled: Whether this reading was reconciled/corrected from the PV generation meter.
        self_consumption: PV physical instantaneous self-consumed electricity in this hour (in kWh).
        exported_energy: Solar generation exported to the grid in this hour (in kWh).
        imported_energy: Grid electricity imported by this point in this hour (in kWh).
    """

    id: str
    use: str
    consumption: float | None
    raw_consumption: float | None = None
    primary: bool = False
    reconciled: bool = False
    self_consumption: float | None = 0.0
    exported_energy: float | None = 0.0
    imported_energy: float | None = 0.0


@dataclass
class CuratedHourRecord:
    """Reconciled time-series record for a single hour across all community supply points.

    Attributes:
        timestamp: Canonical interval-start timestamp (YYYY-MM-DD HH:MM:SS).
        generation: Solar PV generation (in kWh, matching consumption units).
        cups: List of per-CUPS curated readings.
        total_consumption: Sum of consumption across all participating CUPS for this hour.
        temperature: Ambient temperature in degrees Celsius (°C), if available.
        cloud_cover: Cloud cover percentage (0-100%), if available.
        weather_code: WMO weather interpretation code (0-99), if available.
        is_day: Whether this hour falls during local daylight (`True`/`False`), if available.
    """

    timestamp: str
    generation: float | None
    cups: list[CuratedCupsReading] = field(default_factory=list)
    total_consumption: float | None = 0.0
    temperature: float | None = None
    cloud_cover: int | float | None = None
    weather_code: int | None = None
    is_day: bool | None = None


@dataclass
class CuratedSummary:
    """Summary metrics of the curated ESD time-series reconciliation dataset."""

    total_hours: int
    reconciled_hours_count: int
    recovered_kwh: float
    total_generation_kwh: float
    total_consumption_kwh: float
    start_time: str
    end_time: str
    cups_count: int
    primary_cups: str | None
    cups_reconciled_hours: dict[str, int] = field(default_factory=dict)
    cups_total_consumption: dict[str, float] = field(default_factory=dict)


@dataclass(init=False)
class CuratedDataset:
    """Master ESD dataset container for curated and reconciled time-series data."""

    summary: CuratedSummary
    cups_configs: dict[str, SupplyPoint]
    _df: pd.DataFrame | None = field(default=None, repr=False, compare=False)
    _records: list[CuratedHourRecord] | None = field(default=None, repr=False, compare=False)

    def __init__(
        self,
        records: list[CuratedHourRecord] | None = None,
        summary: CuratedSummary | None = None,
        cups_configs: dict[str, SupplyPoint] | None = None,
        *,
        df: pd.DataFrame | None = None,
    ) -> None:
        if summary is None:
            raise TypeError("CuratedDataset requires 'summary'.")
        self.summary = summary
        self.cups_configs = cups_configs if cups_configs is not None else {}
        self._records = records
        self._df = df

    @property
    def records(self) -> list[CuratedHourRecord]:
        """Lazily materialize canonical CuratedHourRecord instances from the backing DataFrame."""
        if self._records is None:
            if self._df is None or self._df.empty:
                self._records = []
            else:
                df = self._df
                primary_set = {cid for cid, cfg in self.cups_configs.items() if cfg.primary}
                if self.summary.primary_cups:
                    primary_set.add(self.summary.primary_cups)

                def _opt_float(val: object) -> float | None:
                    return None if pd.isna(val) else float(val)  # type: ignore[arg-type]

                def _opt_int(val: object) -> int | None:
                    return None if pd.isna(val) else int(float(val))  # type: ignore[arg-type]

                def _opt_bool(val: object) -> bool | None:
                    return None if pd.isna(val) else bool(val)

                cols = list(df.columns)
                idx_ts = cols.index("timestamp")
                idx_cid = cols.index("cups_id")
                idx_use = cols.index("use")
                idx_raw = cols.index("raw_consumption")
                idx_cons = cols.index("consumption")
                idx_rec = cols.index("reconciled")
                idx_comm = cols.index("community_demand")
                idx_gen = cols.index("generation")
                idx_sc = cols.index("self_consumption")
                idx_exp = cols.index("exported_energy")
                idx_imp = cols.index("imported_energy")
                idx_temp = cols.index("temperature")
                idx_cloud = cols.index("cloud_cover")
                idx_wcode = cols.index("weather_code")
                idx_is_day = cols.index("is_day")

                records_out: list[CuratedHourRecord] = []
                current_ts: str | None = None
                current_cups: list[CuratedCupsReading] = []
                current_meta: tuple[
                    float | None,
                    float | None,
                    float | None,
                    int | None,
                    int | None,
                    bool | None,
                ] = (None, None, None, None, None, None)

                for row in df.itertuples(index=False, name=None):
                    ts_val = str(row[idx_ts])
                    if ts_val != current_ts:
                        if current_ts is not None:
                            records_out.append(
                                CuratedHourRecord(
                                    timestamp=current_ts,
                                    generation=current_meta[0],
                                    cups=current_cups,
                                    total_consumption=current_meta[1],
                                    temperature=current_meta[2],
                                    cloud_cover=current_meta[3],
                                    weather_code=current_meta[4],
                                    is_day=current_meta[5],
                                )
                            )
                        current_ts = ts_val
                        current_cups = []
                        current_meta = (
                            _opt_float(row[idx_gen]),
                            _opt_float(row[idx_comm]),
                            _opt_float(row[idx_temp]),
                            _opt_int(row[idx_cloud]),
                            _opt_int(row[idx_wcode]),
                            _opt_bool(row[idx_is_day]),
                        )
                    cid_val = str(row[idx_cid])
                    current_cups.append(
                        CuratedCupsReading(
                            id=cid_val,
                            use=str(row[idx_use] or ""),
                            consumption=_opt_float(row[idx_cons]),
                            raw_consumption=_opt_float(row[idx_raw]),
                            primary=cid_val in primary_set,
                            reconciled=bool(row[idx_rec]),
                            self_consumption=_opt_float(row[idx_sc]),
                            exported_energy=_opt_float(row[idx_exp]),
                            imported_energy=_opt_float(row[idx_imp]),
                        )
                    )

                if current_ts is not None:
                    records_out.append(
                        CuratedHourRecord(
                            timestamp=current_ts,
                            generation=current_meta[0],
                            cups=current_cups,
                            total_consumption=current_meta[1],
                            temperature=current_meta[2],
                            cloud_cover=current_meta[3],
                            weather_code=current_meta[4],
                            is_day=current_meta[5],
                        )
                    )
                self._records = records_out
        return self._records

    @records.setter
    def records(self, value: list[CuratedHourRecord]) -> None:
        self._records = value
        self._df = None

    def to_dataframe(self, copy: bool = True) -> pd.DataFrame:
        """Flatten hourly records into a tidy master ESD DataFrame for CSV/Excel export.

        Columns are grouped logically by analytical role:
        1. Temporal coordinates: timestamp, year, month, day, hour, day_of_week, is_weekend
        2. Individual consumer: cups_id, use, raw_consumption, consumption, reconciled
        3. Community & solar balance: community_demand, generation, self_consumption, exported_energy, imported_energy
        4. Weather context: temperature, cloud_cover, weather_code, is_day
        """
        columns = list(ESD_COLUMNS)
        if self._df is not None:
            return self._df.copy() if copy else self._df
        records = self._records or []
        if not records:
            empty_df = pd.DataFrame(columns=columns)
            self._df = empty_df
            return empty_df.copy() if copy else empty_df

        ts_col: list[str] = []
        cups_col: list[str] = []
        use_col: list[str] = []
        raw_cons_col: list[float | None] = []
        cons_col: list[float | None] = []
        rec_col: list[bool] = []
        comm_col: list[float | None] = []
        gen_col: list[float | None] = []
        sc_col: list[float | None] = []
        exp_col: list[float | None] = []
        imp_col: list[float | None] = []
        temp_col: list[float | None] = []
        cloud_col: list[int | float | None] = []
        wcode_col: list[int | None] = []
        is_day_col: list[bool | None] = []

        for r in records:
            ts = r.timestamp
            comm = r.total_consumption
            gen = r.generation
            temp = r.temperature
            cloud = r.cloud_cover
            wcode = r.weather_code
            is_day = r.is_day
            for c in r.cups:
                ts_col.append(ts)
                cups_col.append(c.id)
                use_col.append(c.use)
                raw_cons_col.append(c.raw_consumption)
                cons_col.append(c.consumption)
                rec_col.append(bool(c.reconciled))
                comm_col.append(comm)
                gen_col.append(gen)
                sc_col.append(c.self_consumption)
                exp_col.append(c.exported_energy)
                imp_col.append(c.imported_energy)
                temp_col.append(temp)
                cloud_col.append(cloud)
                wcode_col.append(wcode)
                is_day_col.append(is_day)

        if not ts_col:
            empty_df = pd.DataFrame(columns=columns)
            self._df = empty_df
            return empty_df.copy() if copy else empty_df

        df = pd.DataFrame(
            {
                "timestamp": ts_col,
                "cups_id": cups_col,
                "use": use_col,
                "raw_consumption": raw_cons_col,
                "consumption": cons_col,
                "reconciled": rec_col,
                "community_demand": comm_col,
                "generation": gen_col,
                "self_consumption": sc_col,
                "exported_energy": exp_col,
                "imported_energy": imp_col,
                "temperature": temp_col,
                "cloud_cover": cloud_col,
                "weather_code": wcode_col,
                "is_day": is_day_col,
            }
        )

        _add_calendar_columns(df)

        df["cloud_cover"] = pd.to_numeric(df["cloud_cover"], errors="coerce").astype("Int64")
        df["temperature"] = pd.to_numeric(df["temperature"], errors="coerce")
        df["weather_code"] = pd.to_numeric(df["weather_code"], errors="coerce").astype("Int64")
        df["is_day"] = pd.array(is_day_col, dtype="boolean")

        sorted_df = _sort_by_timestamp_use_cups(df[columns], ["timestamp", "use", "cups_id"])
        self._df = sorted_df
        return sorted_df.copy() if copy else sorted_df

    def to_aligned_dataset(
        self,
        year: int | None = None,
        month: int | None = None,
    ) -> AlignedDataset:
        """Convert in-memory curated dataset into AlignedDataset for calculation."""
        from src.curation.curator import dataframe_to_aligned_dataset

        primary = self.summary.primary_cups
        if not primary and self.cups_configs:
            primary = next((c.cups for c in self.cups_configs.values() if c.primary), None)

        return dataframe_to_aligned_dataset(
            self.to_dataframe(copy=False),
            year=year,
            month=month,
            primary_cups=primary,
            cups_configs=self.cups_configs or None,
        )


# Domain alias for master ESD dataset
EsdDataset = CuratedDataset
