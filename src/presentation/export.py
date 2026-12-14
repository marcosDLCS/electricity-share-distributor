"""Report exporters (CSV, Excel, HTML) and unified ReportExporter architecture."""

from __future__ import annotations

import calendar
import csv
import io
from datetime import datetime
from pathlib import Path
from typing import TYPE_CHECKING, Final, overload

import numpy as np
import pandas as pd

from src.domain.calendar import (
    SOLAR_EXPECTED_HOURS_PER_DAY,
    classify_fortnights_vectorized,
    classify_months_vectorized,
)
from src.ingestion.csv_utils import clean_numeric_series
from src.ingestion.schema import AlignedDataset, IngestionSummary
from src.optimization.models import OptimizationResult
from src.presentation.story_data import (
    _extract_calendar_columns,
    _fallback_year_from_summary,
    parse_month_int,
)

if TYPE_CHECKING:
    from src.curation.models import ConsumptionDataset, CuratedDataset, GenerationDataset
    from src.presentation.story_data import StoryReportContext

FORMULA_INJECTION_PREFIXES: Final[tuple[str, ...]] = ("=", "+", "-", "@", "\t", "\r")


@overload
def sanitize_formula_injection(value: str) -> str: ...


@overload
def sanitize_formula_injection[T](value: T) -> T: ...


def sanitize_formula_injection(value: object) -> object:
    """Neutralize spreadsheet formula injection by prefixing risky strings with a single quote.

    Prefixes string values starting with '=', '+', '-', '@', '\\t', or '\\r'
    (either directly or after leading whitespace) with a single quote ('),
    preventing formula execution when opened in Excel/Calc. Non-string values
    or safe strings are returned unaltered.

    Args:
        value: Any cell value (string, float, int, None, etc.).

    Returns:
        Sanitized value safe for spreadsheet export.
    """
    if isinstance(value, str) and (
        value.startswith(FORMULA_INJECTION_PREFIXES)
        or value.lstrip().startswith(FORMULA_INJECTION_PREFIXES)
    ):
        return f"'{value}"
    return value


def _write_csv_fast(
    df: pd.DataFrame,
    file_path: Path,
    sep: str,
    decimal_char: str,
) -> None:
    """Write CSV using Pandas' fast C serializer when non-numeric text contains no dots."""
    if decimal_char == "." or df.empty:
        df.to_csv(file_path, index=False, sep=sep, decimal=decimal_char, encoding="utf-8")
        return

    has_dot_text = any("." in str(col) for col in df.columns)
    if not has_dot_text:
        for col in df.columns:
            dtype = df[col].dtype
            if pd.api.types.is_object_dtype(dtype) or pd.api.types.is_string_dtype(dtype):
                for val in df[col].unique():
                    if isinstance(val, str) and "." in val:
                        has_dot_text = True
                        break
            if has_dot_text:
                break

    if has_dot_text:
        df.to_csv(file_path, index=False, sep=sep, decimal=decimal_char, encoding="utf-8")
        return

    col_lists: list[list[object]] = []
    for col in df.columns:
        ser = df[col]
        if isinstance(ser.dtype, pd.api.extensions.ExtensionDtype):
            if bool(ser.isna().any()):
                col_lists.append(
                    ["" if (v is None or v is pd.NA or v != v) else v for v in ser.tolist()]
                )
            else:
                col_lists.append(ser.tolist())
        elif pd.api.types.is_float_dtype(ser.dtype):
            if bool(ser.isna().any()):
                col_lists.append(["" if v != v else v for v in ser.tolist()])
            else:
                col_lists.append(ser.tolist())
        else:
            if bool(ser.isna().any()):
                col_lists.append(["" if (v is None or v != v) else v for v in ser.tolist()])
            else:
                col_lists.append(ser.tolist())

    buf = io.StringIO()
    buf.write(sep.join(str(c) for c in df.columns) + "\n")
    csv.writer(buf, delimiter=sep, lineterminator="\n").writerows(zip(*col_lists, strict=True))
    file_path.write_text(buf.getvalue().replace(".", decimal_char), encoding="utf-8")


def _format_export_kwh(val: float, decimals: int | None) -> float:
    """Preserve full float precision by default, rounding only when decimals is specified."""
    val_f = float(val)
    return round(val_f, decimals) if decimals is not None else val_f


def _sanitize_dataframe_strings(df: pd.DataFrame) -> pd.DataFrame:
    """Neutralize spreadsheet formula injection across all string/object columns."""
    if df.empty:
        return df

    formula_prefixes = FORMULA_INJECTION_PREFIXES
    df_out: pd.DataFrame | None = None
    for col in df.columns:
        series = df[col]
        dtype = series.dtype
        if not (pd.api.types.is_object_dtype(dtype) or pd.api.types.is_string_dtype(dtype)):
            continue
        uniques = series.unique()
        risky_map: dict[str, str] = {}
        for val in uniques:
            if isinstance(val, str) and (
                val.startswith(formula_prefixes) or val.lstrip().startswith(formula_prefixes)
            ):
                risky_map[val] = f"'{val}"
        if not risky_map:
            continue
        if df_out is None:
            df_out = df.copy()
        if pd.api.types.is_object_dtype(dtype):
            df_out[col] = series.map(
                lambda v, rm=risky_map: rm.get(v, v) if isinstance(v, str) else v
            )
        else:
            df_out[col] = series.replace(risky_map)
    return df_out if df_out is not None else df


def get_export_timestamp() -> str:
    """Generate standardized export timestamp string: YYYYMMDD_HHMMSS."""
    return datetime.now().strftime("%Y%m%d_%H%M%S")


def _extract_generation_source_df(
    generation_df: pd.DataFrame | None,
    aligned_dataset: AlignedDataset | None,
) -> pd.DataFrame | None:
    """Normalize generation timestamps and kWh values from generation_df or aligned_dataset."""
    if generation_df is not None and not generation_df.empty:
        val_col = (
            "generation"
            if "generation" in generation_df.columns
            else ("generation_kwh" if "generation_kwh" in generation_df.columns else None)
        )
        if "timestamp" in generation_df.columns and val_col is not None:
            return pd.DataFrame(
                {
                    "timestamp": generation_df["timestamp"],
                    "_val": clean_numeric_series(generation_df[val_col]).astype(float),
                }
            )
    if (
        aligned_dataset is not None
        and not aligned_dataset.data.empty
        and "generation_kwh" in aligned_dataset.data.columns
    ):
        return pd.DataFrame(
            {
                "timestamp": aligned_dataset.data.index,
                "_val": pd.to_numeric(
                    aligned_dataset.data["generation_kwh"], errors="coerce"
                ).to_numpy(dtype=float),
            }
        )
    return None


class ReportExporter:
    """Unified exporter for calculation shares, interactive HTML reports, and curated datasets.

    Encapsulates output directory management, timestamp formatting, delimiter conventions (';' or ','),
    decimal formatting, and artifact generation across CSV, Excel, and HTML formats.
    """

    def __init__(
        self,
        output_dir: Path | str,
        delimiter: str = ";",
        decimal_char: str | None = None,
        timestamp: str | None = None,
    ) -> None:
        self.output_dir = Path(output_dir)
        self.delimiter = delimiter
        self.decimal_char = (
            decimal_char if decimal_char is not None else ("," if delimiter == ";" else ".")
        )
        self.timestamp = timestamp or get_export_timestamp()
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def _export_dataframe_csv(
        self,
        df: pd.DataFrame,
        target_dir: Path | str | None,
        base_name: str,
    ) -> Path:
        """Write a canonical DataFrame to CSV with formula injection sanitization."""
        out_dir = Path(target_dir) if target_dir is not None else self.output_dir
        out_dir.mkdir(parents=True, exist_ok=True)
        csv_file = out_dir / f"{base_name}.csv"
        df_out = _sanitize_dataframe_strings(df)
        _write_csv_fast(df_out, csv_file, sep=self.delimiter, decimal_char=self.decimal_char)
        return csv_file

    def _export_styled_dataframe_excel(
        self,
        df: pd.DataFrame,
        target_dir: Path | str | None,
        base_name: str,
        sheet_title: str,
    ) -> Path:
        """Export a canonical time-series DataFrame to a styled Excel (.xlsx) workbook.

        Features:
        - Harmonious header group colors for similar semantic columns.
        - Hour-grouped zebra pattern (alternating between white and soft tint per hour block).
        - Boolean columns (is_weekend) formatted with intuitive emojis (✅ / ❌).
        - Centered, right, and left alignments per column domain.
        - Auto-fit column widths, freeze panes on header row, and native AutoFilter.
        """
        import openpyxl
        from openpyxl.cell import WriteOnlyCell
        from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
        from openpyxl.utils import get_column_letter

        out_dir = Path(target_dir) if target_dir is not None else self.output_dir
        out_dir.mkdir(parents=True, exist_ok=True)
        excel_file = out_dir / f"{base_name}.xlsx"

        df_out = _sanitize_dataframe_strings(df)
        if "is_weekend" in df_out.columns:
            df_out["is_weekend"] = df_out["is_weekend"].astype(bool).map({True: "✅", False: "❌"})
        if "reconciled" in df_out.columns:
            df_out["reconciled"] = df_out["reconciled"].astype(bool).map({True: "✅", False: "❌"})
        if "is_day" in df_out.columns:
            df_out["is_day"] = (
                df_out["is_day"]
                .astype(object)
                .map(
                    lambda v: (
                        None
                        if pd.isna(v)
                        else (
                            "✅"
                            if str(v).strip().lower() in ("true", "1", "1.0")
                            else ("❌" if str(v).strip().lower() in ("false", "0", "0.0") else None)
                        )
                    )
                )
            )

        wb = openpyxl.Workbook(write_only=True)
        ws = wb.create_sheet(title=sheet_title)
        if ws.views.sheetView:
            ws.views.sheetView[0].showGridLines = True

        header_group_colors: dict[str, str] = {
            # 1. Temporal coordinates: Steel Slate Blue
            "timestamp": "2B4C7E",
            "year": "2B4C7E",
            "month": "2B4C7E",
            "day": "2B4C7E",
            "hour": "2B4C7E",
            "day_of_week": "2B4C7E",
            "is_weekend": "2B4C7E",
            # 2. CUPS supply point identification: Deep Petrol Teal
            "cups_id": "1A535C",
            "use": "1A535C",
            # 3. Electricity demand & community consumption: Warm Terracotta
            "raw_consumption": "9C5B28",
            "consumption": "9C5B28",
            "reconciled": "9C5B28",
            "community_demand": "9C5B28",
            # 4. Solar PV generation & balance: Solar Emerald Forest
            "generation": "2D6A4F",
            "self_consumption": "2D6A4F",
            "exported_energy": "2D6A4F",
            "imported_energy": "2D6A4F",
            # 5. Weather context: Royal Amethyst Plum
            "temperature": "5C4D7D",
            "cloud_cover": "5C4D7D",
            "weather_code": "5C4D7D",
            "is_day": "5C4D7D",
        }

        col_widths: dict[str, int] = {
            "timestamp": 21,
            "year": 8,
            "month": 8,
            "day": 8,
            "hour": 8,
            "day_of_week": 14,
            "is_weekend": 12,
            "cups_id": 24,
            "use": 24,
            "raw_consumption": 16,
            "consumption": 14,
            "reconciled": 12,
            "community_demand": 18,
            "generation": 14,
            "self_consumption": 18,
            "exported_energy": 16,
            "imported_energy": 16,
            "temperature": 14,
            "cloud_cover": 13,
            "weather_code": 14,
            "is_day": 10,
        }

        headers = list(df_out.columns)
        ws.freeze_panes = "A2"
        for col_idx, h in enumerate(headers, 1):
            ws.column_dimensions[get_column_letter(col_idx)].width = col_widths.get(h, 15)
        if headers:
            ws.auto_filter.ref = f"A1:{get_column_letter(len(headers))}{len(df_out) + 1}"

        header_font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
        header_align = Alignment(horizontal="center", vertical="center")
        header_fills: dict[str, PatternFill] = {}
        header_cells: list[WriteOnlyCell] = []
        for h in headers:
            color = header_group_colors.get(h, "2B4C7E")
            fill = header_fills.get(color)
            if fill is None:
                fill = PatternFill(start_color=color, end_color=color, fill_type="solid")
                header_fills[color] = fill
            cell = WriteOnlyCell(ws, value=h)
            cell.fill = fill
            cell.font = header_font
            cell.alignment = header_align
            header_cells.append(cell)
        ws.append(header_cells)

        fill_tint = PatternFill(start_color="F4F6F9", end_color="F4F6F9", fill_type="solid")
        thin_side = Side(style="thin", color="E2E8F0")
        cell_border = Border(top=thin_side, bottom=thin_side, left=thin_side, right=thin_side)
        align_center = Alignment(horizontal="center", vertical="center")

        center_col_mask = tuple(
            h
            in (
                "timestamp",
                "year",
                "month",
                "day",
                "hour",
                "day_of_week",
                "is_weekend",
                "reconciled",
                "cloud_cover",
                "weather_code",
                "is_day",
            )
            for h in headers
        )

        ts_idx = headers.index("timestamp") if "timestamp" in headers else None
        df_clean = df_out.astype(object).where(pd.notna(df_out), None)

        current_hour_key: object = None
        hour_toggle = 0
        for row_vals in df_clean.itertuples(index=False, name=None):
            h_key = row_vals[ts_idx] if ts_idx is not None else None
            if h_key != current_hour_key:
                if current_hour_key is not None:
                    hour_toggle = 1 - hour_toggle
                current_hour_key = h_key

            if hour_toggle == 1:
                row_cells: list[WriteOnlyCell] = []
                for val, is_center in zip(row_vals, center_col_mask, strict=True):
                    cell = WriteOnlyCell(ws, value=val)
                    cell.fill = fill_tint
                    cell.border = cell_border
                    if is_center:
                        cell.alignment = align_center
                    row_cells.append(cell)
                ws.append(row_cells)
            else:
                ws.append(row_vals)

        wb.save(excel_file)
        return excel_file

    def export_dataset(
        self,
        dataset: GenerationDataset | ConsumptionDataset | CuratedDataset,
        curated_dir: Path | str | None = None,
        base_name: str = "esd",
        sheet_title: str | None = None,
        export_excel: bool = True,
        df: pd.DataFrame | None = None,
    ) -> tuple[Path, Path]:
        """Export a canonical dataset to CSV and optional sibling styled Excel (.xlsx) file."""
        default_titles: dict[str, str] = {
            "generation": "Generation Data",
            "consumption": "Consumption Data",
            "esd": "ESD Data",
        }
        out_dir = Path(curated_dir) if curated_dir is not None else self.output_dir
        target_df = df if df is not None else dataset.to_dataframe(copy=False)
        csv_path = self._export_dataframe_csv(
            df=target_df,
            target_dir=out_dir,
            base_name=base_name,
        )
        if export_excel:
            excel_path = self._export_styled_dataframe_excel(
                df=target_df,
                target_dir=out_dir,
                base_name=base_name,
                sheet_title=sheet_title or default_titles.get(base_name, "ESD Data"),
            )
        else:
            excel_path = out_dir / f"{base_name}.xlsx"
        return csv_path, excel_path

    def export_curated_dataset(
        self,
        dataset: CuratedDataset,
        curated_dir: Path | str | None = None,
        base_name: str = "esd",
        df: pd.DataFrame | None = None,
    ) -> Path:
        """Export master ESD curated dataset to a clean CSV file."""
        return self._export_dataframe_csv(
            df=df if df is not None else dataset.to_dataframe(copy=False),
            target_dir=curated_dir,
            base_name=base_name,
        )

    def export_curated_excel(
        self,
        dataset: CuratedDataset,
        curated_dir: Path | str | None = None,
        base_name: str = "esd",
        df: pd.DataFrame | None = None,
    ) -> Path:
        """Export master ESD curated dataset to a beautifully styled Excel (.xlsx) file."""
        return self._export_styled_dataframe_excel(
            df=df if df is not None else dataset.to_dataframe(copy=False),
            target_dir=curated_dir,
            base_name=base_name,
            sheet_title="ESD Data",
        )

    def export_monthly_shares_csv(
        self,
        opt_result: OptimizationResult,
        precision: int | None = None,
        timestamp: str | None = None,
        decimals: int | None = None,
    ) -> Path:
        """Export monthly distribution shares and energy balance per CUPS as CSV."""
        from src.config import get_precision

        prec = get_precision() if precision is None else precision
        ts = timestamp or self.timestamp
        file_path = self.output_dir / f"{ts}_esd_monthly_shares.csv"

        rows: list[dict[str, object]] = []
        for m in opt_result.monthly_results:
            if not m.has_data:
                continue
            for c in m.cups_metrics:
                use_val = c.use or opt_result.cups_uses.get(c.cups, "")
                rows.append(
                    {
                        "month": c.month,
                        "cups": c.cups,
                        "use": use_val,
                        "consumption_kwh": _format_export_kwh(c.consumption_kwh, decimals),
                        "generation_kwh": _format_export_kwh(m.total_generation_kwh, decimals),
                        "share_pct": f"{c.beta * 100:.{prec}f}%".replace(".", self.decimal_char),
                        "self_consumed_kwh": _format_export_kwh(c.self_consumed_kwh, decimals),
                        "surplus_kwh": _format_export_kwh(c.surplus_kwh, decimals),
                        "grid_demand_kwh": _format_export_kwh(c.grid_demand_kwh, decimals),
                    }
                )

        columns = [
            "month",
            "cups",
            "use",
            "consumption_kwh",
            "generation_kwh",
            "share_pct",
            "self_consumed_kwh",
            "surplus_kwh",
            "grid_demand_kwh",
        ]
        df = pd.DataFrame(rows, columns=columns)
        if not df.empty:
            sort_cols = [col for col in ["month", "use", "cups"] if col in df.columns]
            df = df.sort_values(
                by=sort_cols,
                key=lambda col: col.astype(str).str.lower() if col.name in ("use", "cups") else col,
                ascending=[True] * len(sort_cols),
            ).reset_index(drop=True)

        df = _sanitize_dataframe_strings(df)
        _write_csv_fast(df, file_path, sep=self.delimiter, decimal_char=self.decimal_char)
        return file_path

    def export_monthly_shares_lite_csv(
        self,
        opt_result: OptimizationResult,
        precision: int | None = None,
        timestamp: str | None = None,
    ) -> Path:
        """Export lite monthly distribution shares matrix (CUPS in Y, Months 01..12 in X) as CSV."""
        from src.config import get_precision

        prec = get_precision() if precision is None else precision
        ts = timestamp or self.timestamp
        file_path = self.output_dir / f"{ts}_esd_monthly_shares_lite.csv"

        calendar_months = [f"{m:02d}" for m in range(1, 13)]
        cups_set: list[str] = list(opt_result.cups_list)
        if not cups_set:
            seen: set[str] = set()
            for m in opt_result.monthly_results:
                for cm in m.cups_metrics:
                    if cm.cups not in seen:
                        seen.add(cm.cups)
                        cups_set.append(cm.cups)

        uses_map: dict[str, str] = dict(opt_result.cups_uses)
        share_lookup: dict[tuple[str, str], str] = {}
        for m in opt_result.monthly_results:
            if not m.has_data:
                continue
            m_key = m.month[-2:] if len(m.month) >= 2 else f"{int(m.month):02d}"
            for cm in m.cups_metrics:
                if cm.use and not uses_map.get(cm.cups):
                    uses_map[cm.cups] = cm.use
                share_lookup[(cm.cups, m_key)] = f"{cm.beta * 100:.{prec}f}%".replace(
                    ".", self.decimal_char
                )

        rows: list[dict[str, object]] = []
        for cups_id in cups_set:
            use_val = uses_map.get(cups_id, "")
            row: dict[str, object] = {
                "cups": cups_id,
                "use": use_val,
            }
            for m_str in calendar_months:
                row[m_str] = share_lookup.get((cups_id, m_str), "")
            rows.append(row)

        columns = ["cups", "use", *calendar_months]
        df = pd.DataFrame(rows, columns=columns)
        if not df.empty:
            df = df.sort_values(
                by=["use", "cups"],
                key=lambda col: col.astype(str).str.lower(),
                ascending=[True, True],
            ).reset_index(drop=True)

        df = _sanitize_dataframe_strings(df)
        _write_csv_fast(df, file_path, sep=self.delimiter, decimal_char=self.decimal_char)
        return file_path

    def export_fortnight_shares_csv(
        self,
        opt_result: OptimizationResult,
        precision: int | None = None,
        timestamp: str | None = None,
        decimals: int | None = None,
    ) -> Path:
        """Export fortnight (half-month) distribution shares and energy balance per CUPS as CSV."""
        from src.config import get_precision

        prec = get_precision() if precision is None else precision
        ts = timestamp or self.timestamp
        file_path = self.output_dir / f"{ts}_esd_fortnight_shares.csv"

        rows: list[dict[str, object]] = []
        source_results = (
            opt_result.fortnight_results
            if opt_result.fortnight_results
            else opt_result.monthly_results
        )
        for f_res in source_results:
            if not f_res.has_data:
                continue
            raw_period = str(f_res.month)
            if "-" in raw_period:
                parts = raw_period.split("-")
                if len(parts) == 2 and len(parts[0]) == 2:
                    month_val = parts[0]
                    try:
                        fortnight_val: int | str = int(parts[1].lstrip("Ff"))
                    except ValueError:
                        fortnight_val = parts[1]
                elif len(parts) >= 3:
                    month_val = f"{parts[0]}-{parts[1]}"
                    try:
                        fortnight_val = int(parts[2].lstrip("Ff"))
                    except ValueError:
                        fortnight_val = parts[2]
                else:
                    month_val = raw_period
                    fortnight_val = 1
            else:
                month_val = raw_period
                fortnight_val = 1

            for c in f_res.cups_metrics:
                use_val = c.use or opt_result.cups_uses.get(c.cups, "")
                rows.append(
                    {
                        "month": month_val,
                        "fortnight": fortnight_val,
                        "cups": c.cups,
                        "use": use_val,
                        "consumption_kwh": _format_export_kwh(c.consumption_kwh, decimals),
                        "generation_kwh": _format_export_kwh(f_res.total_generation_kwh, decimals),
                        "share_pct": f"{c.beta * 100:.{prec}f}%".replace(".", self.decimal_char),
                        "self_consumed_kwh": _format_export_kwh(c.self_consumed_kwh, decimals),
                        "surplus_kwh": _format_export_kwh(c.surplus_kwh, decimals),
                        "grid_demand_kwh": _format_export_kwh(c.grid_demand_kwh, decimals),
                    }
                )

        columns = [
            "month",
            "fortnight",
            "cups",
            "use",
            "consumption_kwh",
            "generation_kwh",
            "share_pct",
            "self_consumed_kwh",
            "surplus_kwh",
            "grid_demand_kwh",
        ]
        df = pd.DataFrame(rows, columns=columns)
        if not df.empty:
            sort_cols = [col for col in ["month", "fortnight", "use", "cups"] if col in df.columns]
            df = df.sort_values(
                by=sort_cols,
                key=lambda col: col.astype(str).str.lower() if col.name in ("use", "cups") else col,
                ascending=[True] * len(sort_cols),
            ).reset_index(drop=True)

        df = _sanitize_dataframe_strings(df)
        _write_csv_fast(df, file_path, sep=self.delimiter, decimal_char=self.decimal_char)
        return file_path

    def export_fortnight_shares_lite_csv(
        self,
        opt_result: OptimizationResult,
        precision: int | None = None,
        timestamp: str | None = None,
    ) -> Path:
        """Export lite fortnight distribution shares matrix (CUPS in Y, Fortnights 01-1..12-2 in X) as CSV."""
        from src.config import get_precision

        prec = get_precision() if precision is None else precision
        ts = timestamp or self.timestamp
        file_path = self.output_dir / f"{ts}_esd_fortnight_shares_lite.csv"

        calendar_fortnights = [f"{m:02d}-{f}" for m in range(1, 13) for f in (1, 2)]
        source_results = (
            opt_result.fortnight_results
            if opt_result.fortnight_results
            else opt_result.monthly_results
        )

        cups_set: list[str] = list(opt_result.cups_list)
        if not cups_set:
            seen: set[str] = set()
            for f_res in source_results:
                for cm in f_res.cups_metrics:
                    if cm.cups not in seen:
                        seen.add(cm.cups)
                        cups_set.append(cm.cups)

        uses_map: dict[str, str] = dict(opt_result.cups_uses)
        share_lookup: dict[tuple[str, str], str] = {}
        for f_res in source_results:
            if not f_res.has_data:
                continue
            raw_period = str(f_res.month)
            if "-" in raw_period:
                parts = raw_period.split("-")
                if len(parts) == 2 and len(parts[0]) == 2:
                    f_keys = [f"{parts[0]}-{parts[1].lstrip('Ff')}"]
                elif len(parts) >= 3:
                    f_keys = [f"{parts[1]}-{parts[2].lstrip('Ff')}"]
                else:
                    m_two = raw_period[-2:] if len(raw_period) >= 2 else f"{int(raw_period):02d}"
                    f_keys = [f"{m_two}-1", f"{m_two}-2"]
            else:
                m_two = raw_period[-2:] if len(raw_period) >= 2 else f"{int(raw_period):02d}"
                f_keys = [f"{m_two}-1", f"{m_two}-2"]

            for cm in f_res.cups_metrics:
                if cm.use and not uses_map.get(cm.cups):
                    uses_map[cm.cups] = cm.use
                formatted_pct = f"{cm.beta * 100:.{prec}f}%".replace(".", self.decimal_char)
                for fk in f_keys:
                    share_lookup[(cm.cups, fk)] = formatted_pct

        rows: list[dict[str, object]] = []
        for cups_id in cups_set:
            use_val = uses_map.get(cups_id, "")
            row: dict[str, object] = {
                "cups": cups_id,
                "use": use_val,
            }
            for f_str in calendar_fortnights:
                row[f_str] = share_lookup.get((cups_id, f_str), "")
            rows.append(row)

        columns = ["cups", "use", *calendar_fortnights]
        df = pd.DataFrame(rows, columns=columns)
        if not df.empty:
            df = df.sort_values(
                by=["use", "cups"],
                key=lambda col: col.astype(str).str.lower(),
                ascending=[True, True],
            ).reset_index(drop=True)

        df = _sanitize_dataframe_strings(df)
        _write_csv_fast(df, file_path, sep=self.delimiter, decimal_char=self.decimal_char)
        return file_path

    def export_hourly_shares_csv(
        self,
        opt_result: OptimizationResult,
        timestamp: str | None = None,
    ) -> Path:
        """Export full hourly time-series distribution coefficients and energy balance as CSV."""
        if opt_result.hourly_result is None or opt_result.hourly_result.time_series_df.empty:
            raise ValueError("No hourly results available for export.")

        ts = timestamp or self.timestamp
        file_path = self.output_dir / f"{ts}_esd_hourly_shares.csv"

        df = opt_result.hourly_result.time_series_df.copy()
        if not df.empty:
            if not df.attrs.get("_sorted_ts_use_cups"):
                sort_cols = [c for c in ["timestamp", "use", "cups"] if c in df.columns]
                df = df.sort_values(
                    by=sort_cols,
                    key=lambda col: (
                        col.map({v: str(v).lower() for v in col.unique()})
                        if col.name in ("use", "cups")
                        else col
                    ),
                    ascending=[True] * len(sort_cols),
                ).reset_index(drop=True)

            if self.decimal_char != ".":
                for col in ["share_pct", "estimated_share_pct"]:
                    if col in df.columns:
                        uniques = df[col].unique()
                        dec_map = {v: str(v).replace(".", self.decimal_char) for v in uniques}
                        df[col] = df[col].map(dec_map)

        df = _sanitize_dataframe_strings(df)
        _write_csv_fast(df, file_path, sep=self.delimiter, decimal_char=self.decimal_char)
        return file_path

    def export_monthly_generation_csv(
        self,
        opt_result: OptimizationResult | None = None,
        ingestion_summary: IngestionSummary | None = None,
        generation_df: pd.DataFrame | None = None,
        aligned_dataset: AlignedDataset | None = None,
        timestamp: str | None = None,
        decimals: int | None = None,
    ) -> Path:
        """Export monthly solar PV generation totals across all available generation data as CSV."""
        ts = timestamp or self.timestamp
        file_path = self.output_dir / f"{ts}_esd_monthly_generation.csv"
        columns = [
            "year",
            "month",
            "period",
            "generation_kwh",
            "daily_avg_kwh",
            "days_observed",
            "days_in_month",
            "hours_observed",
            "complete_month",
        ]

        df_src = _extract_generation_source_df(generation_df, aligned_dataset)

        df = pd.DataFrame(columns=columns)
        if df_src is not None and not df_src.empty:
            _, codes, year_uniq, month_uniq, day_uniq, valid_mask = _extract_calendar_columns(
                df_src["timestamp"]
            )
            valid_mask = valid_mask & df_src["_val"].notna().to_numpy()
            if bool(valid_mask.any()):
                valid_codes = codes[valid_mask]
                df_valid = pd.DataFrame(
                    {
                        "_val": df_src.loc[valid_mask, "_val"].to_numpy(dtype=float),
                        "_ts_code": valid_codes,
                        "_year": year_uniq[valid_codes],
                        "_month": month_uniq[valid_codes],
                        "_day": day_uniq[valid_codes],
                    }
                )
                grouped = df_valid.groupby(["_year", "_month"], sort=True, as_index=False).agg(
                    sum_kwh=("_val", "sum"),
                    unique_days=("_day", "nunique"),
                    min_day=("_day", "min"),
                    max_day=("_day", "max"),
                    unique_hours=("_ts_code", "nunique"),
                )
                yrs = grouped["_year"].to_numpy(dtype=int)
                mos = grouped["_month"].to_numpy(dtype=int)
                u_days = grouped["unique_days"].to_numpy(dtype=int)
                u_hrs = grouped["unique_hours"].to_numpy(dtype=int)
                complete_mask, days_in_m = classify_months_vectorized(
                    yrs,
                    mos,
                    u_days,
                    grouped["min_day"].to_numpy(dtype=int),
                    grouped["max_day"].to_numpy(dtype=int),
                    u_hrs,
                    expected_hours_per_day=SOLAR_EXPECTED_HOURS_PER_DAY,
                )
                raw_gen = grouped["sum_kwh"].to_numpy(dtype=float)
                raw_avg = np.where(u_days > 0, raw_gen / np.where(u_days > 0, u_days, 1), 0.0)
                if decimals is not None:
                    raw_gen = np.round(raw_gen, decimals)
                    raw_avg = np.round(raw_avg, decimals)
                m_strs = [f"{int(m):02d}" for m in mos]
                periods = [f"{int(y):04d}-{int(m):02d}" for y, m in zip(yrs, mos, strict=True)]
                df = pd.DataFrame(
                    {
                        "year": yrs,
                        "month": m_strs,
                        "period": periods,
                        "generation_kwh": raw_gen,
                        "daily_avg_kwh": raw_avg,
                        "days_observed": u_days,
                        "days_in_month": days_in_m,
                        "hours_observed": u_hrs,
                        "complete_month": complete_mask,
                    },
                    columns=columns,
                )

        if df.empty and opt_result is not None:
            rows: list[dict[str, object]] = []
            fallback_year = (
                _fallback_year_from_summary(ingestion_summary)
                if ingestion_summary is not None
                else 2026
            )
            for m_res in opt_result.monthly_results:
                if not m_res.has_data:
                    continue
                raw_m = str(m_res.month).strip()
                if "-" in raw_m and len(raw_m.split("-")[0]) == 4 and raw_m.split("-")[0].isdigit():
                    yr = int(raw_m.split("-")[0])
                else:
                    yr = fallback_year
                m_int = parse_month_int(raw_m)
                days_in_m = calendar.monthrange(yr, m_int)[1]
                raw_gen_kwh = float(m_res.total_generation_kwh)
                raw_daily_avg = raw_gen_kwh / days_in_m if days_in_m > 0 else 0.0
                gen_kwh = _format_export_kwh(raw_gen_kwh, decimals)
                daily_avg = _format_export_kwh(raw_daily_avg, decimals)
                rows.append(
                    {
                        "year": yr,
                        "month": f"{m_int:02d}",
                        "period": f"{yr:04d}-{m_int:02d}",
                        "generation_kwh": gen_kwh,
                        "daily_avg_kwh": daily_avg,
                        "days_observed": days_in_m,
                        "days_in_month": days_in_m,
                        "hours_observed": days_in_m * 24,
                        "complete_month": True,
                    }
                )
            rows.sort(key=lambda r: (int(r["year"]), str(r["month"])))
            df = pd.DataFrame(rows, columns=columns)

        df = _sanitize_dataframe_strings(df)
        df.to_csv(
            file_path,
            index=False,
            sep=self.delimiter,
            decimal=self.decimal_char,
            encoding="utf-8",
        )
        return file_path

    def export_fortnight_generation_csv(
        self,
        opt_result: OptimizationResult | None = None,
        ingestion_summary: IngestionSummary | None = None,
        generation_df: pd.DataFrame | None = None,
        aligned_dataset: AlignedDataset | None = None,
        timestamp: str | None = None,
        decimals: int | None = None,
    ) -> Path:
        """Export fortnight (half-month) solar PV generation totals across available data as CSV."""
        ts = timestamp or self.timestamp
        file_path = self.output_dir / f"{ts}_esd_fortnight_generation.csv"
        columns = [
            "year",
            "month",
            "fortnight",
            "period",
            "generation_kwh",
            "daily_avg_kwh",
            "days_observed",
            "days_in_fortnight",
            "hours_observed",
            "complete_fortnight",
        ]

        df_src = _extract_generation_source_df(generation_df, aligned_dataset)
        df = pd.DataFrame(columns=columns)
        if df_src is not None and not df_src.empty:
            _, codes, year_uniq, month_uniq, day_uniq, valid_mask = _extract_calendar_columns(
                df_src["timestamp"]
            )
            valid_mask = valid_mask & df_src["_val"].notna().to_numpy()
            if bool(valid_mask.any()):
                valid_codes = codes[valid_mask]
                days_arr = day_uniq[valid_codes]
                df_valid = pd.DataFrame(
                    {
                        "_val": df_src.loc[valid_mask, "_val"].to_numpy(dtype=float),
                        "_ts_code": valid_codes,
                        "_year": year_uniq[valid_codes],
                        "_month": month_uniq[valid_codes],
                        "_day": days_arr,
                        "_fortnight": np.where(days_arr <= 15, 1, 2),
                    }
                )
                grouped = df_valid.groupby(
                    ["_year", "_month", "_fortnight"], sort=True, as_index=False
                ).agg(
                    sum_kwh=("_val", "sum"),
                    unique_days=("_day", "nunique"),
                    min_day=("_day", "min"),
                    max_day=("_day", "max"),
                    unique_hours=("_ts_code", "nunique"),
                )
                yrs = grouped["_year"].to_numpy(dtype=int)
                mos = grouped["_month"].to_numpy(dtype=int)
                fns = grouped["_fortnight"].to_numpy(dtype=int)
                u_days = grouped["unique_days"].to_numpy(dtype=int)
                u_hrs = grouped["unique_hours"].to_numpy(dtype=int)
                complete_mask, days_in_fn = classify_fortnights_vectorized(
                    yrs,
                    mos,
                    fns,
                    u_days,
                    grouped["min_day"].to_numpy(dtype=int),
                    grouped["max_day"].to_numpy(dtype=int),
                    u_hrs,
                    expected_hours_per_day=SOLAR_EXPECTED_HOURS_PER_DAY,
                )
                raw_gen = grouped["sum_kwh"].to_numpy(dtype=float)
                raw_avg = np.where(u_days > 0, raw_gen / np.where(u_days > 0, u_days, 1), 0.0)
                if decimals is not None:
                    raw_gen = np.round(raw_gen, decimals)
                    raw_avg = np.round(raw_avg, decimals)
                m_strs = [f"{int(m):02d}" for m in mos]
                periods = [
                    f"{int(y):04d}-{int(m):02d}-{int(fn)}"
                    for y, m, fn in zip(yrs, mos, fns, strict=True)
                ]
                df = pd.DataFrame(
                    {
                        "year": yrs,
                        "month": m_strs,
                        "fortnight": fns,
                        "period": periods,
                        "generation_kwh": raw_gen,
                        "daily_avg_kwh": raw_avg,
                        "days_observed": u_days,
                        "days_in_fortnight": days_in_fn,
                        "hours_observed": u_hrs,
                        "complete_fortnight": complete_mask,
                    },
                    columns=columns,
                )

        if df.empty and opt_result is not None and opt_result.fortnight_results:
            rows: list[dict[str, object]] = []
            fallback_year = (
                _fallback_year_from_summary(ingestion_summary)
                if ingestion_summary is not None
                else 2026
            )
            for f_res in opt_result.fortnight_results:
                if not f_res.has_data:
                    continue
                raw_p = str(f_res.month).strip()
                parts = raw_p.split("-")
                if len(parts) >= 3 and len(parts[0]) == 4 and parts[0].isdigit():
                    yr = int(parts[0])
                    m_int = parse_month_int(parts[1])
                    fn_str = parts[2].lstrip("Ff")
                    fn_int = int(fn_str) if fn_str.isdigit() else 1
                elif len(parts) == 2:
                    yr = fallback_year
                    m_int = parse_month_int(parts[0])
                    fn_str = parts[1].lstrip("Ff")
                    fn_int = int(fn_str) if fn_str.isdigit() else 1
                else:
                    yr = fallback_year
                    m_int = parse_month_int(raw_p)
                    fn_int = 1

                fn_int = 1 if fn_int <= 1 else 2
                days_in_fn = 15 if fn_int == 1 else (calendar.monthrange(yr, m_int)[1] - 15)
                raw_gen_kwh = float(f_res.total_generation_kwh)
                raw_daily_avg = raw_gen_kwh / days_in_fn if days_in_fn > 0 else 0.0
                gen_kwh = _format_export_kwh(raw_gen_kwh, decimals)
                daily_avg = _format_export_kwh(raw_daily_avg, decimals)
                rows.append(
                    {
                        "year": yr,
                        "month": f"{m_int:02d}",
                        "fortnight": fn_int,
                        "period": f"{yr:04d}-{m_int:02d}-{fn_int}",
                        "generation_kwh": gen_kwh,
                        "daily_avg_kwh": daily_avg,
                        "days_observed": days_in_fn,
                        "days_in_fortnight": days_in_fn,
                        "hours_observed": days_in_fn * 24,
                        "complete_fortnight": True,
                    }
                )
            rows.sort(key=lambda r: (int(r["year"]), str(r["month"]), int(r["fortnight"])))
            df = pd.DataFrame(rows, columns=columns)

        df = _sanitize_dataframe_strings(df)
        df.to_csv(
            file_path,
            index=False,
            sep=self.delimiter,
            decimal=self.decimal_char,
            encoding="utf-8",
        )
        return file_path

    def export_all(
        self,
        opt_result: OptimizationResult,
        ingestion_summary: IngestionSummary,
        formats: str = "all",
        lang: str | None = None,
        precision: int | None = None,
        aligned_dataset: AlignedDataset | None = None,
        story_context: StoryReportContext | None = None,
        generation_df: pd.DataFrame | None = None,
    ) -> list[Path]:
        """Execute exports according to the specified format flag.

        Supported formats: 'all', 'table', 'csv', 'html'.
        """
        fmt = formats.lower().strip()
        if fmt in ("table", "none"):
            return []

        exported: list[Path] = []

        if fmt in ("all", "csv", "html") and (
            not opt_result.fortnight_results and aligned_dataset is not None
        ):
            from src.optimization.engine import DistributionOptimizer
            from src.optimization.models import OptimizationStrategy

            opt_result.fortnight_results = DistributionOptimizer._evaluate_calendar_fortnights(
                aligned_dataset=aligned_dataset,
                cups_list=aligned_dataset.cups_list,
                strategy=OptimizationStrategy(opt_result.strategy),
                precision=precision or 0,
                cups_uses=opt_result.cups_uses,
                constraints=opt_result.constraints,
            )

        if fmt in ("all", "csv"):
            exported.append(self.export_monthly_shares_csv(opt_result, precision=precision))
            exported.append(self.export_monthly_shares_lite_csv(opt_result, precision=precision))
            exported.append(
                self.export_monthly_generation_csv(
                    opt_result=opt_result,
                    ingestion_summary=ingestion_summary,
                    generation_df=generation_df,
                    aligned_dataset=aligned_dataset,
                )
            )
            exported.append(
                self.export_fortnight_generation_csv(
                    opt_result=opt_result,
                    ingestion_summary=ingestion_summary,
                    generation_df=generation_df,
                    aligned_dataset=aligned_dataset,
                )
            )
            exported.append(self.export_fortnight_shares_csv(opt_result, precision=precision))
            exported.append(self.export_fortnight_shares_lite_csv(opt_result, precision=precision))
            if opt_result.hourly_result is None and aligned_dataset is not None:
                from src.optimization.engine import DistributionOptimizer
                from src.optimization.models import OptimizationStrategy

                opt_result.hourly_result = DistributionOptimizer.compute_hourly_optimization(
                    aligned_dataset=aligned_dataset,
                    strategy=OptimizationStrategy(opt_result.strategy),
                    precision=precision or 0,
                    primary_cups=opt_result.primary_cups,
                    constraints=opt_result.constraints,
                )
            if (
                opt_result.hourly_result is not None
                and not opt_result.hourly_result.time_series_df.empty
            ):
                exported.append(self.export_hourly_shares_csv(opt_result))

        if fmt in ("all", "html"):
            exported.append(
                self.export_interactive_html(
                    opt_result,
                    ingestion_summary,
                    lang=lang,
                    precision=precision,
                    story_context=story_context,
                    aligned_dataset=aligned_dataset,
                )
            )

        return exported

    def export_interactive_html(
        self,
        opt_result: OptimizationResult,
        ingestion_summary: IngestionSummary,
        lang: str | None = None,
        precision: int | None = None,
        timestamp: str | None = None,
        story_context: StoryReportContext | None = None,
        aligned_dataset: AlignedDataset | None = None,
    ) -> Path:
        """Export standalone offline interactive HTML report."""
        from src.presentation.html_report import generate_interactive_html_report

        ts = timestamp or self.timestamp
        file_path = self.output_dir / f"{ts}_esd_interactive_report.html"
        html_content = generate_interactive_html_report(
            opt_result,
            ingestion_summary,
            lang=lang,
            precision=precision,
            story_context=story_context,
            aligned_dataset=aligned_dataset,
        )
        file_path.write_text(html_content, encoding="utf-8")
        return file_path
