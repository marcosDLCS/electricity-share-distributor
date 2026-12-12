"""Engine and logic for aggregating, curating, reconciling, and exporting time-series datasets."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable, Sequence
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Final

import numpy as np
import pandas as pd

from src.config import (
    DEFAULT_CONSUMPTION_DIR,
    DEFAULT_CURATED_DIR,
    DEFAULT_GENERATION_DIR,
    DEFAULT_WEATHER_DIR,
    load_config,
    resolve_cups_config_path,
)
from src.curation.models import (
    ESD_COLUMNS,
    ConsumptionDataset,
    CuratedDataset,
    CuratedHourRecord,
    CuratedSummary,
    CurationError,
    GenerationDataset,
    _add_calendar_columns,
)
from src.domain.exceptions import EsdError
from src.domain.models import SupplyPoint
from src.ingestion.aligner import TimeSeriesAligner
from src.ingestion.consumption import (
    DatadisConsumptionLoader,
    filter_consumption_by_cups,
    load_cups_config_file,
    resolve_effective_cups_path,
)
from src.ingestion.csv_utils import clean_numeric_series, sniff_csv_delimiter
from src.ingestion.generation import HuaweiGenerationLoader
from src.ingestion.schema import (
    AlignedDataset,
    AlignmentError,
    IngestionSummary,
)
from src.ingestion.weather import (
    OpenMeteoWeatherDownloader,
    WeatherLoader,
    resolve_community_coordinates,
)

MANIFEST_FILENAME: Final[str] = ".esd_manifest.json"
CURATED_SCHEMA_VERSION: Final[int] = 4

_ALIGNED_LOAD_COLUMNS: Final[frozenset[str]] = frozenset(
    {
        "timestamp",
        "cups_id",
        "use",
        "consumption",
        "generation",
        "community_demand",
        "self_consumption",
        "exported_energy",
        "imported_energy",
        "temperature",
        "cloud_cover",
        "weather_code",
        "is_day",
        "primary",
    }
)

_BOOL_STRING_MAP: Final[dict[str, bool]] = {
    "true": True,
    "1": True,
    "1.0": True,
    "yes": True,
    "false": False,
    "0": False,
    "0.0": False,
    "no": False,
}


def _parse_nullable_bool_series(series: pd.Series) -> pd.Series:
    """Parse a Series of bool/int/str values into nullable pandas boolean dtype."""
    if pd.api.types.is_bool_dtype(series) or str(series.dtype) == "boolean":
        return series.astype("boolean")
    if pd.api.types.is_numeric_dtype(series):
        out = pd.Series(pd.NA, index=series.index, dtype="boolean")
        valid = series.notna()
        out.loc[valid & (series == 1)] = True
        out.loc[valid & (series == 0)] = False
        return out
    cleaned = series.astype("string").str.strip().str.lower()
    mapped = cleaned.map(_BOOL_STRING_MAP)
    return pd.Series(pd.array(mapped.tolist(), dtype="boolean"), index=series.index)


def read_curated_csv(
    path: Path,
    delimiter: str | None = None,
    dtype: dict[str, object] | None = None,
    dataset_label: str = "curated",
    usecols: Sequence[str] | Callable[[str], bool] | None = None,
) -> pd.DataFrame:
    """Read a curated CSV file with delimiter/decimal sniffing and CurationError wrapping."""
    sep = delimiter or sniff_csv_delimiter(path, encoding="utf-8", default=",")
    decimal_char = "," if sep == ";" else "."
    try:
        return pd.read_csv(
            path,
            sep=sep,
            decimal=decimal_char,
            dtype=dtype,
            usecols=usecols,
        )
    except Exception as err:
        raise CurationError(f"Failed to read {dataset_label} CSV '{path}': {err}") from err


def dataframe_to_aligned_dataset(
    df: pd.DataFrame,
    year: int | None = None,
    month: int | None = None,
    primary_cups: str | None = None,
    cups_config_path: Path | str | None = None,
    cups_configs: dict[str, SupplyPoint] | None = None,
) -> AlignedDataset:
    """Convert a curated ESD DataFrame into an AlignedDataset for calculation.

    Args:
        df: Curated ESD DataFrame containing timestamp, cups_id, consumption, and generation.
        year: Optional calendar year filter.
        month: Optional calendar month filter (1-12).
        primary_cups: Optional pre-resolved primary CUPS identifier.
        cups_config_path: Optional path to cups.json configuration file.

    Returns:
        AlignedDataset with pivoted consumption and generation series.

    Raises:
        CurationError: If required columns are missing or DataFrame is empty.
        AlignmentError: If no data points match the year/month filter.
    """
    if df.empty:
        raise AlignmentError("Curated dataset is empty.")

    required_cols = {"timestamp", "generation", "cups_id", "consumption"}
    missing_cols = required_cols - set(df.columns)
    if missing_cols:
        raise CurationError(f"Curated dataset is missing required columns: {sorted(missing_cols)}")

    df_clean = df.copy()
    for num_col in (
        "raw_consumption",
        "consumption",
        "generation",
        "community_demand",
        "self_consumption",
        "exported_energy",
        "imported_energy",
    ):
        if num_col in df_clean.columns:
            df_clean[num_col] = clean_numeric_series(df_clean[num_col])

    # Filter to CUPS present in cups.json if configured and non-empty
    cups_cfg: dict[str, SupplyPoint] = dict(cups_configs) if cups_configs is not None else {}
    if not cups_cfg and cups_config_path is not None:
        try:
            cups_cfg = DataCurator(cups_config_path=cups_config_path).load_cups_config()
        except Exception:
            cups_cfg = {}

    if cups_cfg:
        all_cups_before = set(df_clean["cups_id"].astype(str).str.strip().unique())
        df_clean, _ = filter_consumption_by_cups(df_clean, cups_cfg, cups_col="cups_id")
        if df_clean.empty:
            raise AlignmentError("No curated data points match the CUPS present in cups.json.")
        if "community_demand" in df_clean.columns and all_cups_before != set(cups_cfg.keys()):
            grp_sum = df_clean.groupby("timestamp")["consumption"].transform("sum")
            grp_cnt = df_clean.groupby("timestamp")["consumption"].transform("count")
            df_clean["community_demand"] = grp_sum.where(grp_cnt > 0, np.nan)

    # Apply year / month filters if specified
    if year is not None:
        prefix = f"{year:04d}"
        if month is not None:
            prefix = f"{year:04d}-{month:02d}"
        df_clean = df_clean[df_clean["timestamp"].str.startswith(prefix)]
        if df_clean.empty:
            raise AlignmentError(
                f"No aligned data points found for specified filter (year={year}, month={month})."
            )
    elif month is not None:
        m_str = f"-{month:02d}-"
        df_clean = df_clean[df_clean["timestamp"].str.contains(m_str)]
        if df_clean.empty:
            raise AlignmentError(f"No aligned data points found for month={month}.")

    # Pivot consumption: index=timestamp, columns=cups_id, values=consumption (preserve NaN)
    pivot_cons = df_clean.pivot(index="timestamp", columns="cups_id", values="consumption")
    cups_list = sorted(pivot_cons.columns.tolist())
    missing_count = int(pivot_cons.isna().sum().sum())

    # Combine temporal metrics into a single groupby pass and align with pivoted consumption
    agg_spec: dict[str, str] = {"generation": "first"}
    if "community_demand" in df_clean.columns:
        agg_spec["community_demand"] = "first"
    for add_col in ("self_consumption", "exported_energy", "imported_energy"):
        if add_col in df_clean.columns:
            agg_spec[add_col] = "sum"
    for weather_col in ("temperature", "cloud_cover", "weather_code", "is_day"):
        if weather_col in df_clean.columns:
            agg_spec[weather_col] = "first"

    ts_meta = df_clean.groupby("timestamp", sort=False).agg(agg_spec).reindex(pivot_cons.index)

    aligned_df = pivot_cons.copy()
    aligned_df["generation_kwh"] = ts_meta["generation"]
    for col in (
        "community_demand",
        "self_consumption",
        "exported_energy",
        "imported_energy",
        "temperature",
        "cloud_cover",
        "weather_code",
        "is_day",
    ):
        if col in ts_meta.columns:
            if col == "weather_code":
                aligned_df[col] = pd.to_numeric(ts_meta[col], errors="coerce").astype("Int64")
            elif col == "is_day":
                aligned_df[col] = _parse_nullable_bool_series(ts_meta[col])
            else:
                aligned_df[col] = ts_meta[col]
    aligned_df = aligned_df.sort_index()

    # Extract CUPS functional uses if available (vectorized deduplication preserving last value)
    cups_uses: dict[str, str] = {}
    if "use" in df_clean.columns:
        use_clean = df_clean["use"].astype("string").str.strip()
        valid_uses = df_clean.loc[
            df_clean["cups_id"].notna() & use_clean.notna() & (use_clean != ""),
            ["cups_id", "use"],
        ].drop_duplicates(subset=["cups_id"], keep="last")
        for cups, use_val in zip(valid_uses["cups_id"], valid_uses["use"], strict=False):
            cups_uses[str(cups)] = str(use_val).strip()
    for cid, c_point in cups_cfg.items():
        if cid in cups_list and c_point.use and cid not in cups_uses:
            cups_uses[cid] = c_point.use

    # Extract primary CUPS if available
    resolved_primary = primary_cups
    if not resolved_primary and "primary" in df_clean.columns:
        pri_vals = df_clean["primary"]
        pri_mask = (
            pri_vals
            if pd.api.types.is_bool_dtype(pri_vals)
            else pri_vals.astype(str).str.lower().isin(["true", "1"])
        )
        pri_rows = df_clean.loc[pri_mask, "cups_id"]
        if not pri_rows.empty:
            cand = str(pri_rows.iloc[0])
            if cand in cups_list:
                resolved_primary = cand

    if not resolved_primary and cups_cfg:
        cand = next((c.cups for c in cups_cfg.values() if c.primary), None)
        if cand and cand in cups_list:
            resolved_primary = cand

    # Summary metadata
    summary = IngestionSummary(
        cups_count=len(cups_list),
        cups_list=cups_list,
        consumption_files_loaded=len(cups_list),
        generation_files_loaded=1,
        start_time=str(aligned_df.index[0]),
        end_time=str(aligned_df.index[-1]),
        total_hours=len(aligned_df),
        missing_hours_count=missing_count,
    )

    # Monthly groups
    monthly_groups: dict[str, pd.DataFrame] = {}
    for ym, group in aligned_df.groupby(aligned_df.index.str.slice(0, 7)):
        monthly_groups[str(ym)] = group

    return AlignedDataset(
        data=aligned_df,
        cups_list=cups_list,
        metadata=summary,
        monthly_groups=monthly_groups,
        cups_uses=cups_uses,
        primary_cups=resolved_primary,
    )


class DataCurator:
    """Coordinates multi-stage aggregation, CUPS metadata enrichment, primary meter reconciliation, and export."""

    def __init__(
        self,
        consumption_dir: Path | str = DEFAULT_CONSUMPTION_DIR,
        generation_dir: Path | str = DEFAULT_GENERATION_DIR,
        cups_config_path: Path | str | None = None,
        curated_dir: Path | str = DEFAULT_CURATED_DIR,
        weather_dir: Path | str = DEFAULT_WEATHER_DIR,
    ) -> None:
        self.consumption_dir = Path(consumption_dir)
        self.generation_dir = Path(generation_dir)
        self.cups_config_path = Path(cups_config_path) if cups_config_path else None
        self.curated_dir = Path(curated_dir)
        self.weather_dir = Path(weather_dir)
        self._last_curated_dataset: CuratedDataset | None = None
        self._last_curated_df: pd.DataFrame | None = None
        self._last_aligned_dataset: AlignedDataset | None = None
        self._last_consumption_df: pd.DataFrame | None = None
        self._last_generation_df: pd.DataFrame | None = None

    def _resolve_cups_path(self) -> Path | None:
        """Resolve cups.json path, isolating custom test directories from global workspace config."""
        return resolve_effective_cups_path(self.consumption_dir, self.cups_config_path)

    def load_cups_config(self) -> dict[str, SupplyPoint]:
        """Discover and parse CUPS configuration file containing uses, primary flags, and coordinates.

        Returns:
            Dictionary mapping CUPS string identifiers to SupplyPoint instances.
        """
        try:
            return load_cups_config_file(self._resolve_cups_path())
        except EsdError as err:
            raise CurationError(str(err)) from err

    def get_default_location(
        self,
        cups_configs: dict[str, SupplyPoint] | None = None,
    ) -> tuple[float, float] | None:
        """Resolve the default geographical location (latitude, longitude) for the community.

        Resolution order:
        1. Primary CUPS coordinates from cups.json.
        2. First available CUPS coordinates from cups.json.
        3. Coordinates extracted directly from cups_config_path file.
        4. Global persistent configuration coordinates (cfg.latitude, cfg.longitude).

        Returns:
            Tuple of (latitude, longitude) rounded to 4 decimals, or None if not configured.
        """
        configs = cups_configs if cups_configs is not None else self.load_cups_config()
        found_path = self._resolve_cups_path()
        app_cfg = load_config()
        default_cons_dirs = {
            DEFAULT_CONSUMPTION_DIR.resolve(),
            Path(app_cfg.consumption_dir).resolve(),
        }
        allow_cfg = (
            self.cups_config_path is None and self.consumption_dir.resolve() in default_cons_dirs
        )
        coords = resolve_community_coordinates(
            cups_configs=configs,
            cups_file=found_path,
            config=app_cfg,
            allow_config_fallback=allow_cfg,
            resolve_default_cups=False,
        )
        return coords[0] if coords else None

    @staticmethod
    def _filter_df_by_period(
        df: pd.DataFrame,
        year: int | None = None,
        month: int | None = None,
    ) -> pd.DataFrame:
        """Filter a DataFrame with a 'timestamp' column by optional calendar year and/or month."""
        if df.empty or (year is None and month is None):
            return df
        ts_col = df["timestamp"].astype(str)
        if year is not None:
            prefix = f"{year:04d}-{month:02d}" if month is not None else f"{year:04d}"
            return df[ts_col.str.startswith(prefix)].reset_index(drop=True)
        m_str = f"-{month:02d}-"
        return df[ts_col.str.contains(m_str)].reset_index(drop=True)

    def aggregate_generation(
        self,
        year: int | None = None,
        month: int | None = None,
    ) -> GenerationDataset:
        """Stage 1: Ingest raw solar inverter files and aggregate into canonical GenerationDataset.

        Args:
            year: Optional calendar year filter.
            month: Optional calendar month filter (1-12).

        Returns:
            GenerationDataset decoupled from vendor-specific column names.

        Raises:
            CurationError: If raw generation ingestion fails.
        """
        try:
            g_loader = HuaweiGenerationLoader(self.generation_dir)
            g_files_count = len(g_loader.discover_files())
            g_df = self._filter_df_by_period(g_loader.load_all(), year=year, month=month)
            return GenerationDataset.from_dataframe(g_df, source_files_count=g_files_count)
        except Exception as err:
            raise CurationError(f"Generation aggregation failed: {err}") from err

    @classmethod
    def _export_dataset_files(
        cls,
        dataset: GenerationDataset | ConsumptionDataset | CuratedDataset,
        curated_dir: Path | str,
        base_name: str,
        delimiter: str = ";",
        export_excel: bool = True,
        df: pd.DataFrame | None = None,
    ) -> tuple[Path, Path]:
        """Export a canonical dataset to CSV and optional sibling styled Excel (.xlsx)."""
        from src.presentation.export import ReportExporter

        exporter = ReportExporter(
            output_dir=curated_dir,
            delimiter=delimiter,
            decimal_char="," if delimiter == ";" else ".",
        )
        return exporter.export_dataset(
            dataset=dataset,
            curated_dir=curated_dir,
            base_name=base_name,
            export_excel=export_excel,
            df=df,
        )

    @classmethod
    def export_generation(
        cls,
        dataset: GenerationDataset,
        curated_dir: Path | str,
        base_name: str = "generation",
        delimiter: str = ";",
        export_excel: bool = True,
        df: pd.DataFrame | None = None,
    ) -> tuple[Path, Path]:
        """Export canonical GenerationDataset to CSV and optionally styled Excel (.xlsx) in curated_dir."""
        return cls._export_dataset_files(
            dataset=dataset,
            curated_dir=curated_dir,
            base_name=base_name,
            delimiter=delimiter,
            export_excel=export_excel,
            df=df,
        )

    @classmethod
    def load_generation_dataset(
        cls,
        generation_path: Path | str,
        delimiter: str | None = None,
    ) -> GenerationDataset:
        """Load canonical generation.csv from disk into a GenerationDataset instance."""
        path = Path(generation_path)
        if path.is_dir():
            path = path / "generation.csv"
        if not path.exists() or not path.is_file():
            raise CurationError(f"Aggregated generation file '{path}' does not exist.")

        df = read_curated_csv(
            path,
            delimiter=delimiter,
            dtype={"timestamp": str},
            dataset_label="generation",
        )

        return GenerationDataset.from_dataframe(df)

    def aggregate_consumption(
        self,
        cups_configs: dict[str, SupplyPoint] | None = None,
        year: int | None = None,
        month: int | None = None,
    ) -> ConsumptionDataset:
        """Stage 2: Ingest raw DSO/DATADIS files and aggregate into canonical ConsumptionDataset.

        Args:
            cups_configs: Optional pre-loaded SupplyPoint metadata mapping.
            year: Optional calendar year filter.
            month: Optional calendar month filter (1-12).

        Returns:
            ConsumptionDataset decoupled from source DSO column names.

        Raises:
            CurationError: If raw consumption ingestion fails.
        """
        configs = cups_configs if cups_configs is not None else self.load_cups_config()
        cups_uses = {cid: cfg.use for cid, cfg in configs.items()}
        try:
            c_loader = DatadisConsumptionLoader(self.consumption_dir)
            c_files_count = len(c_loader.discover_files())
            c_df = self._filter_df_by_period(c_loader.load_all(), year=year, month=month)
            if configs and not c_df.empty and "cups" in c_df.columns:
                c_df, _ = filter_consumption_by_cups(c_df, configs, cups_col="cups")
                if c_df.empty:
                    raise CurationError(
                        "No consumption records found matching the CUPS defined in cups.json."
                    )
            return ConsumptionDataset.from_dataframe(
                c_df,
                source_files_count=c_files_count,
                cups_uses=cups_uses,
            )
        except CurationError:
            raise
        except Exception as err:
            raise CurationError(f"Consumption aggregation failed: {err}") from err

    @classmethod
    def export_consumption(
        cls,
        dataset: ConsumptionDataset,
        curated_dir: Path | str,
        base_name: str = "consumption",
        delimiter: str = ";",
        export_excel: bool = True,
        df: pd.DataFrame | None = None,
    ) -> tuple[Path, Path]:
        """Export canonical ConsumptionDataset to CSV and optionally styled Excel (.xlsx) in curated_dir."""
        return cls._export_dataset_files(
            dataset=dataset,
            curated_dir=curated_dir,
            base_name=base_name,
            delimiter=delimiter,
            export_excel=export_excel,
            df=df,
        )

    @classmethod
    def load_consumption_dataset(
        cls,
        consumption_path: Path | str,
        delimiter: str | None = None,
        cups_config_path: Path | str | None = None,
    ) -> ConsumptionDataset:
        """Load canonical consumption.csv from disk into a ConsumptionDataset instance."""
        path = Path(consumption_path)
        if path.is_dir():
            path = path / "consumption.csv"
        if not path.exists() or not path.is_file():
            raise CurationError(f"Aggregated consumption file '{path}' does not exist.")

        df = read_curated_csv(
            path,
            delimiter=delimiter,
            dtype={"cups_id": str, "timestamp": str},
            dataset_label="consumption",
        )

        cups_uses: dict[str, str] = {}
        try:
            cfg = (
                load_cups_config_file(resolve_effective_cups_path(Path.cwd(), cups_config_path))
                if cups_config_path is not None
                else {}
            )
            if cfg and not df.empty and "cups_id" in df.columns:
                df, _ = filter_consumption_by_cups(df, cfg, cups_col="cups_id")
            cups_uses = {cid: c.use for cid, c in cfg.items()}
        except Exception:
            pass

        return ConsumptionDataset.from_dataframe(df, cups_uses=cups_uses)

    def curate(
        self,
        year: int | None = None,
        month: int | None = None,
        generation_dataset: GenerationDataset | None = None,
        consumption_dataset: ConsumptionDataset | None = None,
    ) -> CuratedDataset:
        """Stage 3: Build master ESD CuratedDataset from aggregated GenerationDataset and ConsumptionDataset.

        Pipeline algorithm:
        1. Obtain canonical aggregated GenerationDataset and ConsumptionDataset.
        2. Align datasets on common hourly timestamps, respecting any year/month filters.
        3. For each participating CUPS:
           - Retrieve the human-readable 'use' from cups.json config.
           - If marked as 'primary' and the canonical generation dataset records an active plant
             consumption reading, reconcile by adopting the inverter consumption to correct
             fake-zero readings caused by direct behind-the-meter PV self-consumption.
           - Otherwise, use the canonical aggregated consumption reading.
        4. Calculate hourly community totals, solar surplus, and residual grid demand, and enrich
           with Open-Meteo hourly weather context (temperature, cloud_cover).
        5. Return structured CuratedDataset (master ESD dataset) with full metadata and summary metrics.

        Args:
            year: Optional calendar year filter.
            month: Optional calendar month filter (1-12).
            generation_dataset: Optional pre-aggregated canonical GenerationDataset.
            consumption_dataset: Optional pre-aggregated canonical ConsumptionDataset.

        Returns:
            CuratedDataset containing aligned hourly records and summary metrics.

        Raises:
            CurationError: If aggregation or alignment fails.
        """
        cups_configs = self.load_cups_config()

        try:
            gen_ds = (
                generation_dataset
                if generation_dataset is not None
                else self.aggregate_generation()
            )
            cons_ds = (
                consumption_dataset
                if consumption_dataset is not None
                else self.aggregate_consumption(cups_configs=cups_configs)
            )

            gen_df = gen_ds.to_dataframe(copy=False)
            cons_df = cons_ds.to_dataframe(copy=False)

            allowed_cups = set(cups_configs.keys()) if cups_configs else None
            if allowed_cups is not None and not cons_df.empty:
                cons_cups_clean = cons_df["cups_id"].astype(str).str.strip()
                cons_filtered = cons_df.loc[cons_cups_clean.isin(allowed_cups)]
            else:
                cons_filtered = cons_df

            if allowed_cups is not None and cons_filtered.empty:
                raise CurationError(
                    "No consumption records found matching the CUPS defined in cups.json."
                )

            c_df = pd.DataFrame(
                {
                    "cups": cons_filtered["cups_id"].astype(str).to_numpy(),
                    "timestamp": cons_filtered["timestamp"].astype(str).to_numpy(),
                    "consumption_kwh": pd.to_numeric(
                        cons_filtered["consumption"], errors="coerce"
                    ).to_numpy(dtype=float),
                },
                columns=["cups", "timestamp", "consumption_kwh"],
            )
            g_df = pd.DataFrame(
                {
                    "timestamp": gen_df["timestamp"].astype(str).to_numpy(),
                    "generation_kwh": pd.to_numeric(gen_df["generation"], errors="coerce").to_numpy(
                        dtype=float
                    ),
                },
                columns=["timestamp", "generation_kwh"],
            )

            aligner = TimeSeriesAligner(
                c_df,
                g_df,
                consumption_files_loaded=cons_ds.summary.source_files_count,
                generation_files_loaded=gen_ds.summary.source_files_count,
            )
            aligned = aligner.align(year=year, month=month)
        except CurationError:
            raise
        except Exception as err:
            raise CurationError(f"Curation pre-flight ingestion failed: {err}") from err

        primary_cups: str | None = next(
            (c.cups for c in cups_configs.values() if c.primary),
            None,
        )

        # Pre-sort CUPS metadata once so every hour emits CUPS in deterministic alphabetical (use, id) order
        cups_entries = [
            (cid, cups_configs.get(cid, SupplyPoint(cups=cid, use="", primary=False)))
            for cid in aligned.cups_list
        ]
        cups_entries.sort(
            key=lambda item: (str(item[1].use or "").strip().lower(), str(item[0]).lower())
        )
        sorted_cups = [cid for cid, _ in cups_entries]
        sorted_cfgs = [cfg for _, cfg in cups_entries]

        t_steps = len(aligned.data.index)
        n_cups = len(sorted_cups)

        if t_steps == 0:
            summary = CuratedSummary(
                total_hours=0,
                reconciled_hours_count=0,
                recovered_kwh=0.0,
                total_generation_kwh=0.0,
                total_consumption_kwh=0.0,
                start_time="",
                end_time="",
                cups_count=len(aligned.cups_list),
                primary_cups=primary_cups,
                cups_reconciled_hours=dict.fromkeys(aligned.cups_list, 0),
                cups_total_consumption=dict.fromkeys(aligned.cups_list, 0.0),
            )
            return CuratedDataset(
                records=[],
                summary=summary,
                cups_configs=cups_configs,
                df=pd.DataFrame(columns=list(ESD_COLUMNS)),
            )

        timestamps = aligned.data.index.astype(str)
        gen_arr = aligned.data["generation_kwh"].to_numpy(dtype=float)

        if not gen_df.empty:
            gen_reindexed = (
                gen_df.drop_duplicates(subset=["timestamp"], keep="last")
                .set_index("timestamp")
                .reindex(timestamps)
            )
            hw_cons_arr = (
                pd.to_numeric(gen_reindexed["consumption"], errors="coerce").to_numpy(dtype=float)
                if "consumption" in gen_reindexed.columns
                else np.full(t_steps, np.nan)
            )
            hw_sc_arr = (
                pd.to_numeric(gen_reindexed["self_consumption"], errors="coerce").to_numpy(
                    dtype=float
                )
                if "self_consumption" in gen_reindexed.columns
                else np.full(t_steps, np.nan)
            )
            hw_exp_arr = (
                pd.to_numeric(gen_reindexed["exported_energy"], errors="coerce").to_numpy(
                    dtype=float
                )
                if "exported_energy" in gen_reindexed.columns
                else np.full(t_steps, np.nan)
            )
            hw_imp_arr = (
                pd.to_numeric(gen_reindexed["imported_energy"], errors="coerce").to_numpy(
                    dtype=float
                )
                if "imported_energy" in gen_reindexed.columns
                else np.full(t_steps, np.nan)
            )
        else:
            hw_cons_arr = np.full(t_steps, np.nan)
            hw_sc_arr = np.full(t_steps, np.nan)
            hw_exp_arr = np.full(t_steps, np.nan)
            hw_imp_arr = np.full(t_steps, np.nan)

        # Vectorized hourly weather lookup aligned to timestamps
        years_present = sorted({int(str(ts)[:4]) for ts in timestamps})
        default_coords = self.get_default_location(cups_configs)
        weather_loader = WeatherLoader(self.weather_dir)
        weather_downloader = OpenMeteoWeatherDownloader(self.weather_dir)
        weather_frames: list[pd.DataFrame] = []
        lat = default_coords[0] if default_coords else None
        lon = default_coords[1] if default_coords else None
        for yr in years_present:
            yr_df: pd.DataFrame | None = None
            try:
                yr_df = weather_loader.load_year(year=yr, latitude=lat, longitude=lon)
            except Exception:
                yr_df = None
            if yr_df is None and default_coords is not None:
                try:
                    _, yr_df, _ = weather_downloader.download_year(
                        year=yr,
                        latitude=default_coords[0],
                        longitude=default_coords[1],
                    )
                except Exception:
                    yr_df = None
            if yr_df is not None and not yr_df.empty:
                weather_frames.append(yr_df)

        if weather_frames:
            w_all = (
                weather_frames[0]
                if len(weather_frames) == 1
                else pd.concat(weather_frames, ignore_index=True)
            )
            w_ts = pd.to_datetime(w_all["timestamp"], errors="coerce").dt.strftime(
                "%Y-%m-%d %H:%M:%S"
            )
            valid_w = w_ts.notna()
            w_work = w_all.loc[valid_w].copy()
            w_work["_ts"] = w_ts.loc[valid_w]
            w_reindexed = (
                w_work.drop_duplicates(subset=["_ts"], keep="last")
                .set_index("_ts")
                .reindex(timestamps)
            )
            temp_arr = pd.to_numeric(w_reindexed["temperature"], errors="coerce").to_numpy(
                dtype=float
            )
            cloud_arr = (
                pd.to_numeric(w_reindexed["cloud_cover"], errors="coerce").round().astype("Int64")
            )
            wcode_arr = (
                pd.to_numeric(w_reindexed["weather_code"], errors="coerce").round().astype("Int64")
                if "weather_code" in w_reindexed.columns
                else pd.array([pd.NA] * t_steps, dtype="Int64")
            )
            is_day_arr = (
                _parse_nullable_bool_series(w_reindexed["is_day"])
                if "is_day" in w_reindexed.columns
                else pd.Series(pd.array([pd.NA] * t_steps, dtype="boolean"), index=timestamps)
            )
        else:
            temp_arr = np.full(t_steps, np.nan)
            cloud_arr = pd.array([pd.NA] * t_steps, dtype="Int64")
            wcode_arr = pd.array([pd.NA] * t_steps, dtype="Int64")
            is_day_arr = pd.Series(pd.array([pd.NA] * t_steps, dtype="boolean"), index=timestamps)

        total_gen_kwh = float(np.nansum(gen_arr))

        if n_cups > 0:
            datadis_mat = aligned.data[sorted_cups].to_numpy(dtype=float)
            raw_is_nan = np.isnan(datadis_mat)
            is_primary_mask = np.array([cfg.primary for cfg in sorted_cfgs], dtype=bool)
            has_hw = (~np.isnan(hw_cons_arr))[:, np.newaxis]
            hw_cons_2d = np.where(has_hw, hw_cons_arr[:, np.newaxis], 0.0)
            use_hw = (
                is_primary_mask[np.newaxis, :]
                & has_hw
                & (
                    (hw_cons_2d > 0.0)
                    | raw_is_nan
                    | (np.where(raw_is_nan, 0.0, datadis_mat) <= 0.0)
                )
            )

            final_cons_mat = np.where(use_hw, hw_cons_2d, datadis_mat)
            diff_mat = np.where(raw_is_nan, final_cons_mat, final_cons_mat - datadis_mat)
            reconciled_mat = use_hw & (~np.isnan(diff_mat)) & (diff_mat > 0.001)

            recovered_kwh = float(np.sum(np.where(reconciled_mat, diff_mat, 0.0)))
            reconciled_hours_count = int(np.sum(np.any(reconciled_mat, axis=1)))
            cups_reconciled_counts = {
                cid: int(cnt)
                for cid, cnt in zip(sorted_cups, np.sum(reconciled_mat, axis=0), strict=True)
            }
            cups_total_cons = {
                cid: float(tot)
                for cid, tot in zip(sorted_cups, np.nansum(final_cons_mat, axis=0), strict=True)
            }
            has_any_cons = np.any(~np.isnan(final_cons_mat), axis=1)
            hour_cons_sums = np.where(has_any_cons, np.nansum(final_cons_mat, axis=1), np.nan)

            sc_bound = np.where(
                np.isnan(gen_arr[:, np.newaxis]),
                np.inf,
                np.maximum(0.0, gen_arr[:, np.newaxis]),
            )
            cons_bound = np.where(
                np.isnan(final_cons_mat),
                np.inf,
                np.maximum(0.0, final_cons_mat),
            )
            pri_sc = np.where(
                np.isnan(hw_sc_arr[:, np.newaxis]),
                np.nan,
                np.maximum(
                    0.0,
                    np.minimum(np.minimum(hw_sc_arr[:, np.newaxis], sc_bound), cons_bound),
                ),
            )
            self_cons_mat = np.where(is_primary_mask[np.newaxis, :], pri_sc, 0.0)
            exp_mat = np.where(is_primary_mask[np.newaxis, :], hw_exp_arr[:, np.newaxis], 0.0)
            imp_mat = np.where(is_primary_mask[np.newaxis, :], hw_imp_arr[:, np.newaxis], 0.0)

            total_cons_kwh = float(np.nansum(hour_cons_sums))
            ts_np = timestamps.to_numpy(dtype=object)
            curated_df = pd.DataFrame(
                {
                    "timestamp": np.repeat(ts_np, n_cups),
                    "cups_id": np.tile(np.array(sorted_cups, dtype=object), t_steps),
                    "use": np.tile(
                        np.array([cfg.use for cfg in sorted_cfgs], dtype=object), t_steps
                    ),
                    "raw_consumption": datadis_mat.ravel(),
                    "consumption": final_cons_mat.ravel(),
                    "reconciled": reconciled_mat.ravel(),
                    "community_demand": np.repeat(hour_cons_sums, n_cups),
                    "generation": np.repeat(gen_arr, n_cups),
                    "self_consumption": self_cons_mat.ravel(),
                    "exported_energy": exp_mat.ravel(),
                    "imported_energy": imp_mat.ravel(),
                    "temperature": np.repeat(temp_arr, n_cups),
                    "cloud_cover": pd.array(
                        np.repeat(cloud_arr.to_numpy(dtype=object, na_value=pd.NA), n_cups),
                        dtype="Int64",
                    ),
                    "weather_code": pd.array(
                        np.repeat(wcode_arr.to_numpy(dtype=object, na_value=pd.NA), n_cups),
                        dtype="Int64",
                    ),
                    "is_day": pd.array(
                        np.repeat(is_day_arr.to_numpy(dtype=object, na_value=pd.NA), n_cups),
                        dtype="boolean",
                    ),
                }
            )
            _add_calendar_columns(curated_df)
            curated_df = curated_df[list(ESD_COLUMNS)]

            summary = CuratedSummary(
                total_hours=t_steps,
                reconciled_hours_count=reconciled_hours_count,
                recovered_kwh=recovered_kwh,
                total_generation_kwh=total_gen_kwh,
                total_consumption_kwh=total_cons_kwh,
                start_time=str(timestamps[0]),
                end_time=str(timestamps[-1]),
                cups_count=len(aligned.cups_list),
                primary_cups=primary_cups,
                cups_reconciled_hours=cups_reconciled_counts,
                cups_total_consumption=dict(cups_total_cons),
            )
            aligned_cups_sorted = sorted(sorted_cups)
            aligned_df = pd.DataFrame(final_cons_mat, index=timestamps, columns=sorted_cups)[
                aligned_cups_sorted
            ]
            aligned_df["generation_kwh"] = gen_arr
            aligned_df["community_demand"] = hour_cons_sums
            aligned_df["self_consumption"] = np.nansum(self_cons_mat, axis=1)
            aligned_df["exported_energy"] = np.nansum(exp_mat, axis=1)
            aligned_df["imported_energy"] = np.nansum(imp_mat, axis=1)
            aligned_df["temperature"] = temp_arr
            aligned_df["cloud_cover"] = pd.to_numeric(cloud_arr, errors="coerce")
            aligned_df["weather_code"] = pd.array(wcode_arr, dtype="Int64")
            aligned_df["is_day"] = pd.array(is_day_arr, dtype="boolean")
            aligned_df = aligned_df.sort_index()
            cups_uses_map = {cfg.cups: cfg.use for cfg in sorted_cfgs if cfg.use}
            monthly_groups = {
                str(ym): grp
                for ym, grp in aligned_df.groupby(aligned_df.index.astype(str).str.slice(0, 7))
            }
            self._last_aligned_dataset = AlignedDataset(
                data=aligned_df,
                cups_list=aligned_cups_sorted,
                metadata=IngestionSummary(
                    cups_count=len(aligned_cups_sorted),
                    cups_list=aligned_cups_sorted,
                    consumption_files_loaded=len(aligned_cups_sorted),
                    generation_files_loaded=1,
                    start_time=str(aligned_df.index[0]),
                    end_time=str(aligned_df.index[-1]),
                    total_hours=len(aligned_df),
                    missing_hours_count=int(np.isnan(final_cons_mat).sum()),
                ),
                monthly_groups=monthly_groups,
                cups_uses=cups_uses_map,
                primary_cups=primary_cups,
            )
            return CuratedDataset(
                summary=summary,
                cups_configs=cups_configs,
                df=curated_df,
            )

        hour_cons_sums = np.zeros(t_steps, dtype=float)
        total_cons_kwh = 0.0
        records: list[CuratedHourRecord] = [
            CuratedHourRecord(
                timestamp=str(ts_str),
                generation=None if np.isnan(g_v) else float(g_v),
                cups=[],
                total_consumption=float(c_v),
                temperature=None if np.isnan(t_v) else float(t_v),
                cloud_cover=None if pd.isna(cl_v) else int(cl_v),
                weather_code=None if pd.isna(wc_v) else int(wc_v),
                is_day=None if pd.isna(id_v) else bool(id_v),
            )
            for ts_str, g_v, c_v, t_v, cl_v, wc_v, id_v in zip(
                timestamps,
                gen_arr,
                hour_cons_sums,
                temp_arr,
                cloud_arr,
                wcode_arr,
                is_day_arr,
                strict=True,
            )
        ]

        summary = CuratedSummary(
            total_hours=len(records),
            reconciled_hours_count=0,
            recovered_kwh=0.0,
            total_generation_kwh=total_gen_kwh,
            total_consumption_kwh=total_cons_kwh,
            start_time=records[0].timestamp if records else "",
            end_time=records[-1].timestamp if records else "",
            cups_count=len(aligned.cups_list),
            primary_cups=primary_cups,
            cups_reconciled_hours={},
            cups_total_consumption={},
        )

        return CuratedDataset(
            records=records,
            summary=summary,
            cups_configs=cups_configs,
        )

    @classmethod
    def export_excel(
        cls,
        dataset: CuratedDataset,
        curated_dir: Path | str,
        base_name: str = "esd",
        df: pd.DataFrame | None = None,
    ) -> Path:
        """Export master ESD curated dataset to a styled Excel (.xlsx) file."""
        from src.presentation.export import ReportExporter

        return ReportExporter(output_dir=curated_dir).export_curated_excel(
            dataset=dataset,
            curated_dir=curated_dir,
            base_name=base_name,
            df=df,
        )

    @classmethod
    def export_csv(
        cls,
        dataset: CuratedDataset,
        curated_dir: Path | str,
        base_name: str = "esd",
        delimiter: str = ";",
        export_excel: bool = True,
        df: pd.DataFrame | None = None,
    ) -> Path:
        """Export master ESD curated dataset to a clean CSV file and optional sibling styled Excel (.xlsx) file."""
        csv_file, _ = cls._export_dataset_files(
            dataset=dataset,
            curated_dir=curated_dir,
            base_name=base_name,
            delimiter=delimiter,
            export_excel=export_excel,
            df=df,
        )
        return csv_file

    @staticmethod
    def _stat_directory_files(
        base_dir: Path,
        extensions: tuple[str, ...],
        recursive: bool,
    ) -> list[list[str | int]]:
        """Collect lightweight [relpath, size, mtime_ns] entries for O(1) cache validation."""
        if not base_dir.exists() or not base_dir.is_dir():
            return []
        iterator = base_dir.rglob("*") if recursive else base_dir.iterdir()
        entries: list[list[str | int]] = []
        for f in iterator:
            if (
                not f.is_file()
                or f.suffix.lower() not in extensions
                or f.name.startswith(".")
                or f.name.startswith("~$")
            ):
                continue
            st = f.stat()
            rel = str(f.relative_to(base_dir)) if recursive else f.name
            entries.append([rel, int(st.st_size), int(st.st_mtime_ns)])
        entries.sort(key=lambda item: str(item[0]))
        return entries

    def _build_manifest(
        self,
        base_name: str,
        delimiter: str,
        has_excel: bool,
        cups_configs: dict[str, SupplyPoint],
    ) -> dict[str, object]:
        """Build lightweight hashed input/config fingerprint for O(1) curated cache validation."""
        resolved_cups = self._resolve_cups_path()
        cups_entry: dict[str, str] | None = None
        if resolved_cups is not None and resolved_cups.is_file():
            resolved_path_str = str(resolved_cups.resolve()).encode("utf-8")
            cups_entry = {
                "path_sha256": hashlib.sha256(resolved_path_str).hexdigest(),
                "sha256": hashlib.sha256(resolved_cups.read_bytes()).hexdigest(),
            }
        default_loc = self.get_default_location(cups_configs)
        location_sha256: str | None = None
        if default_loc is not None:
            loc_bytes = f"{default_loc[0]:.6f},{default_loc[1]:.6f}".encode()
            location_sha256 = hashlib.sha256(loc_bytes).hexdigest()
        return {
            "schema_version": CURATED_SCHEMA_VERSION,
            "base_name": base_name,
            "delimiter": delimiter,
            "has_excel": has_excel,
            "cups_config": cups_entry,
            "location_sha256": location_sha256,
            "consumption_files": self._stat_directory_files(
                self.consumption_dir, (".csv",), recursive=True
            ),
            "generation_files": self._stat_directory_files(
                self.generation_dir, (".xlsx", ".xls"), recursive=False
            ),
            "weather_files": self._stat_directory_files(
                self.weather_dir, (".csv",), recursive=False
            ),
        }

    @staticmethod
    def _is_manifest_valid(
        stored: dict[str, object],
        expected: dict[str, object],
        export_excel: bool,
    ) -> bool:
        """Return True iff stored manifest fingerprint matches current workspace inputs/settings."""
        if export_excel and not bool(stored.get("has_excel")):
            return False
        for key in (
            "schema_version",
            "base_name",
            "delimiter",
            "cups_config",
            "location_sha256",
            "consumption_files",
            "generation_files",
            "weather_files",
        ):
            if stored.get(key) != expected.get(key):
                return False
        return True

    def ensure_curated(
        self,
        force: bool = False,
        base_name: str = "esd",
        delimiter: str = ";",
        export_excel: bool = True,
    ) -> Path:
        """Ensure aggregated generation, consumption, and master ESD CSV (and optional Excel) files exist.

        Executes the full 3-stage pipeline if missing, stale, or forced:
        1. Aggregate generation -> generation.csv (+ generation.xlsx if export_excel)
        2. Aggregate consumption -> consumption.csv (+ consumption.xlsx if export_excel)
        3. Curate master ESD dataset -> esd.csv (+ esd.xlsx if export_excel)

        Args:
            force: If True, re-runs full aggregation and curation even if files already exist.
            base_name: Base filename for master dataset (defaults to 'esd').
            delimiter: CSV separator (defaults to ';').
            export_excel: Whether to generate sibling styled .xlsx files (defaults to True).

        Returns:
            Path to the verified master ESD CSV file.
        """
        self._last_curated_dataset = None
        self._last_curated_df = None
        self._last_aligned_dataset = None
        self._last_consumption_df = None
        self._last_generation_df = None

        target_dir = self.curated_dir
        if target_dir.is_file():
            target_dir = target_dir.parent

        target_dir.mkdir(parents=True, exist_ok=True)
        csv_path = target_dir / f"{base_name}.csv"
        xlsx_path = target_dir / f"{base_name}.xlsx"
        gen_csv = target_dir / "generation.csv"
        gen_xlsx = target_dir / "generation.xlsx"
        cons_csv = target_dir / "consumption.csv"
        cons_xlsx = target_dir / "consumption.xlsx"
        manifest_path = target_dir / MANIFEST_FILENAME

        cups_configs = self.load_cups_config()

        excel_ok = not export_excel or (
            xlsx_path.exists()
            and xlsx_path.stat().st_size > 0
            and gen_xlsx.exists()
            and cons_xlsx.exists()
        )
        outputs_present = (
            not force
            and csv_path.exists()
            and csv_path.stat().st_size > 0
            and gen_csv.exists()
            and cons_csv.exists()
            and excel_ok
        )
        if outputs_present and manifest_path.is_file():
            try:
                stored_manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
                expected_manifest = self._build_manifest(
                    base_name=base_name,
                    delimiter=delimiter,
                    has_excel=export_excel,
                    cups_configs=cups_configs,
                )
                if isinstance(stored_manifest, dict) and self._is_manifest_valid(
                    stored_manifest,
                    expected_manifest,
                    export_excel=export_excel,
                ):
                    return csv_path
            except Exception:
                pass

        gen_dataset = self.aggregate_generation()
        gen_df = gen_dataset.to_dataframe(copy=False)
        self._last_generation_df = gen_df

        cons_dataset = self.aggregate_consumption(cups_configs=cups_configs)
        cons_df = cons_dataset.to_dataframe(copy=False)
        self._last_consumption_df = cons_df

        dataset = self.curate(
            generation_dataset=gen_dataset,
            consumption_dataset=cons_dataset,
        )
        curated_df = dataset.to_dataframe(copy=False)
        self._last_curated_dataset = dataset
        self._last_curated_df = curated_df

        with ThreadPoolExecutor(max_workers=3) as pool:
            fut_gen = pool.submit(
                self.export_generation,
                gen_dataset,
                curated_dir=target_dir,
                delimiter=delimiter,
                export_excel=export_excel,
                df=gen_df,
            )
            fut_cons = pool.submit(
                self.export_consumption,
                cons_dataset,
                curated_dir=target_dir,
                delimiter=delimiter,
                export_excel=export_excel,
                df=cons_df,
            )
            fut_esd = pool.submit(
                self.export_csv,
                dataset,
                curated_dir=target_dir,
                base_name=base_name,
                delimiter=delimiter,
                export_excel=export_excel,
                df=curated_df,
            )
            fut_gen.result()
            fut_cons.result()
            out_csv = fut_esd.result()
        try:
            fresh_manifest = self._build_manifest(
                base_name=base_name,
                delimiter=delimiter,
                has_excel=export_excel,
                cups_configs=cups_configs,
            )
            manifest_path.write_text(json.dumps(fresh_manifest, indent=2), encoding="utf-8")
        except Exception:
            pass
        return out_csv

    @classmethod
    def load_aligned_dataset(
        cls,
        curated_path: Path | str,
        year: int | None = None,
        month: int | None = None,
        delimiter: str | None = None,
        cups_config_path: Path | str | None = None,
        cups_configs: dict[str, SupplyPoint] | None = None,
    ) -> AlignedDataset:
        """Load master ESD curated CSV file and reconstruct an AlignedDataset for calculation.

        Args:
            curated_path: Path to esd.csv file or directory containing it.
            year: Optional calendar year filter.
            month: Optional calendar month filter (1-12).
            delimiter: Optional CSV delimiter character. If None, auto-detected.

        Returns:
            AlignedDataset ready for optimization and evaluation.

        Raises:
            CurationError: If the file does not exist or schema is invalid.
            AlignmentError: If no rows match the specified filters.
        """
        path = Path(curated_path)
        if path.is_dir():
            esd_candidate = path / "esd.csv"
            if esd_candidate.exists():
                path = esd_candidate
            else:
                csvs = [
                    f
                    for f in sorted(path.glob("*.csv"))
                    if f.name not in ("generation.csv", "consumption.csv")
                ]
                if not csvs:
                    raise CurationError(f"No curated ESD CSV files found in directory '{path}'.")
                path = csvs[0]

        if not path.exists() or not path.is_file():
            raise CurationError(f"Curated file '{path}' does not exist.")

        df = read_curated_csv(
            path,
            delimiter=delimiter,
            dtype={"cups_id": str, "timestamp": str},
            dataset_label="curated",
            usecols=lambda c: c in _ALIGNED_LOAD_COLUMNS,
        )

        effective_cups_path: Path | str | None = cups_config_path
        if effective_cups_path is None and cups_configs is None:
            app_cfg = load_config()
            default_curated_dirs = {
                DEFAULT_CURATED_DIR.resolve(),
                Path(app_cfg.curated_dir).resolve(),
            }
            if path.parent.resolve() in default_curated_dirs:
                effective_cups_path = resolve_cups_config_path(config=app_cfg)
            else:
                parent = path.parent.resolve()
                for candidate in (
                    parent / "cups.json",
                    parent.parent / "cups" / "cups.json",
                    parent.parent / "cups.json",
                ):
                    if candidate.exists() and candidate.is_file():
                        effective_cups_path = candidate
                        break

        return dataframe_to_aligned_dataset(
            df,
            year=year,
            month=month,
            cups_config_path=effective_cups_path,
            cups_configs=cups_configs,
        )
