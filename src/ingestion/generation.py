"""Huawei FusionSolar PV generation Excel report parser and loader."""

from __future__ import annotations

import html
import re
import zipfile
from pathlib import Path

import pandas as pd

from src.ingestion.csv_utils import clean_numeric_series, is_autumn_dst_date
from src.ingestion.schema import IngestionError, ParseError, ValidationError

_RE_SI = re.compile(r"<si\b[^>]*>(.*?)</si>", re.DOTALL)
_RE_RPH = re.compile(r"<rPh\b[^>]*>.*?</rPh>", re.DOTALL)
_RE_T = re.compile(r"<t\b[^>]*>(.*?)</t>", re.DOTALL)
_RE_ROW = re.compile(r"<row\b([^>]*)>(.*?)</row>", re.DOTALL)
_RE_ROW_R = re.compile(r'\br="(\d+)"')
_RE_CELL = re.compile(r"<c\b([^/>]*)(?:/>|>(.*?)</c>)", re.DOTALL)
_RE_CELL_FAST = re.compile(
    r"<c\b([^/>]*)(?:/>|>(?:<is><t[^>]*>(.*?)</t></is>|<v>(.*?)</v>|(.*?))</c>)",
    re.DOTALL,
)
_RE_CELL_R = re.compile(r'\br="([A-Za-z]+)\d+"')
_RE_CELL_T = re.compile(r'\bt="([^"]+)"')
_RE_V = re.compile(r"<v>(.*?)</v>", re.DOTALL)
_RE_SHEET_RID = re.compile(r'<sheet\b[^>]*\br:id="([^"]+)"')
_RE_REL = re.compile(r"<Relationship\b([^>]+)>")
_RE_ATTR_ID = re.compile(r'\bId="([^"]+)"')
_RE_ATTR_TARGET = re.compile(r'\bTarget="([^"]+)"')


class HuaweiGenerationLoader:
    """Discovers, validates, and normalizes Huawei FusionSolar generation Excel reports."""

    def __init__(self, generation_dir: Path | str) -> None:
        self.generation_dir = Path(generation_dir)

    def discover_files(self) -> list[Path]:
        """Find all Excel files (.xlsx, .xls) in the generation directory."""
        if not self.generation_dir.exists():
            raise IngestionError(f"Generation directory not found: {self.generation_dir}")

        files = sorted(
            [
                f
                for f in self.generation_dir.iterdir()
                if f.is_file()
                and f.suffix.lower() in (".xlsx", ".xls")
                and not f.name.startswith("~$")
                and not f.name.startswith(".")
            ]
        )
        if not files:
            raise IngestionError(
                f"No Excel files found in generation directory: {self.generation_dir}"
            )
        return files

    @staticmethod
    def _locate_generation_columns(
        columns: list[str], file_name: str
    ) -> tuple[str, str, str | None, str | None, str | None, str | None]:
        """Identify canonical timestamp, PV generation, and optional balance column names."""
        ts_col = next(
            (
                col
                for col in columns
                if "período estadístico" in col.lower() or "periodo estadistico" in col.lower()
            ),
            columns[0],
        )

        gen_col = next((col for col in columns if "rendimiento fv" in col.lower()), None)
        if not gen_col:
            gen_col = next(
                (col for col in columns if "rendimiento del inversor" in col.lower()),
                None,
            )
        if not gen_col:
            raise ValidationError(
                f"File {file_name} does not contain 'Rendimiento FV' or 'Rendimiento del inversor' column."
            )

        cons_col = next(
            (
                col
                for col in columns
                if col.lower().startswith("consumo")
                or "consumo (kwh)" in col.lower()
                or col.lower().startswith("consumption")
            ),
            None,
        )
        self_cons_col = next(
            (
                col
                for col in columns
                if "autoconsumo" in col.lower()
                or "self-consumption" in col.lower()
                or "self_consumption" in col.lower()
            ),
            None,
        )
        exp_col = next(
            (
                col
                for col in columns
                if (
                    "exportada" in col.lower()
                    or "exported" in col.lower()
                    or "export" in col.lower()
                )
                and "pérdida" not in col.lower()
                and "perdida" not in col.lower()
            ),
            None,
        )
        imp_col = next(
            (
                col
                for col in columns
                if "importación" in col.lower()
                or "importacion" in col.lower()
                or "imported" in col.lower()
                or "import" in col.lower()
            ),
            None,
        )
        return ts_col, gen_col, cons_col, self_cons_col, exp_col, imp_col

    @staticmethod
    def _col_letters_to_index(cell_ref: str) -> int:
        """Convert an Excel cell reference (e.g. 'E3' -> 4) into a zero-based column index."""
        idx = 0
        for ch in cell_ref:
            if "A" <= ch <= "Z":
                idx = idx * 26 + (ord(ch) - ord("A") + 1)
            elif "a" <= ch <= "z":
                idx = idx * 26 + (ord(ch) - ord("a") + 1)
            else:
                break
        return idx - 1

    @classmethod
    def _read_xlsx_xml_fast(cls, file_path: Path) -> pd.DataFrame | None:
        """Stream-parse Huawei .xlsx XML directly via zipfile + compiled regex, selecting needed columns.

        Returns None when the sheet contains Excel serial numeric dates or a non-standard layout
        that requires openpyxl fallback.
        """
        with zipfile.ZipFile(file_path, "r") as zf:
            names = set(zf.namelist())

            sheet_path = "xl/worksheets/sheet1.xml"
            if "xl/workbook.xml" in names and "xl/_rels/workbook.xml.rels" in names:
                wb_xml = zf.read("xl/workbook.xml").decode("utf-8", errors="replace")
                rid_m = _RE_SHEET_RID.search(wb_xml)
                if rid_m:
                    first_rid = rid_m.group(1)
                    rels_xml = zf.read("xl/_rels/workbook.xml.rels").decode(
                        "utf-8", errors="replace"
                    )
                    for rel_m in _RE_REL.finditer(rels_xml):
                        attrs = rel_m.group(1)
                        id_m = _RE_ATTR_ID.search(attrs)
                        if id_m and id_m.group(1) == first_rid:
                            tgt_m = _RE_ATTR_TARGET.search(attrs)
                            if tgt_m:
                                target = tgt_m.group(1).lstrip("/")
                                if target and not target.startswith("xl/"):
                                    target = f"xl/{target}"
                                if target in names:
                                    sheet_path = target
                            break

            if sheet_path not in names:
                return None

            shared_strings: list[str] = []
            if "xl/sharedStrings.xml" in names:
                ss_xml = zf.read("xl/sharedStrings.xml").decode("utf-8", errors="replace")
                for si_m in _RE_SI.finditer(ss_xml):
                    si_body = si_m.group(1)
                    if "<rPh" in si_body:
                        si_body = _RE_RPH.sub("", si_body)
                    text = "".join(_RE_T.findall(si_body))
                    if "&" in text:
                        text = html.unescape(text)
                    shared_strings.append(text)

            sheet_xml = zf.read(sheet_path).decode("utf-8", errors="replace")
            selected_cols: list[str] = []
            col_indices: list[int] = []
            target_set: set[int] = set()
            ts_col_idx: int = -1
            col_data: dict[str, list[object]] = {}
            col_letter_cache: dict[str, int] = {}
            header_seen = False
            has_rows = False
            row_seq = 0

            for row_m in _RE_ROW.finditer(sheet_xml):
                row_attrs, row_body = row_m.group(1), row_m.group(2)
                r_m = _RE_ROW_R.search(row_attrs)
                if r_m:
                    row_num = int(r_m.group(1))
                else:
                    row_num = row_seq + 1
                row_seq = row_num

                if row_num == 1:
                    continue

                if row_num == 2:
                    row_vals: dict[int, object] = {}
                    col_counter = 0
                    for cell_m in _RE_CELL.finditer(row_body):
                        c_attrs, c_body = cell_m.group(1), cell_m.group(2)
                        ref_m = _RE_CELL_R.search(c_attrs)
                        if ref_m:
                            letters = ref_m.group(1)
                            col_idx = col_letter_cache.get(letters, -1)
                            if col_idx < 0:
                                col_idx = cls._col_letters_to_index(letters)
                                col_letter_cache[letters] = col_idx
                        else:
                            col_idx = col_counter
                        col_counter = col_idx + 1
                        if not c_body:
                            continue
                        t_m = _RE_CELL_T.search(c_attrs)
                        c_type = t_m.group(1) if t_m else ""
                        if c_type == "inlineStr":
                            val: object = "".join(_RE_T.findall(c_body))
                            if isinstance(val, str) and "&" in val:
                                val = html.unescape(val)
                        else:
                            v_m = _RE_V.search(c_body)
                            if not v_m:
                                continue
                            v_text = v_m.group(1)
                            if c_type == "s":
                                s_idx = int(v_text)
                                val = (
                                    shared_strings[s_idx]
                                    if 0 <= s_idx < len(shared_strings)
                                    else None
                                )
                            elif c_type in ("str", "e"):
                                val = html.unescape(v_text) if "&" in v_text else v_text
                            elif c_type == "b":
                                val = v_text == "1"
                            else:
                                try:
                                    val = float(v_text)
                                except ValueError:
                                    val = v_text
                        if val is not None:
                            row_vals[col_idx] = val

                    if not row_vals:
                        raise ValidationError(f"Excel file {file_path.name} is empty.")
                    max_col = max(row_vals.keys())
                    headers = [
                        str(row_vals.get(i, "")).strip() if row_vals.get(i) is not None else ""
                        for i in range(max_col + 1)
                    ]
                    if not any(headers):
                        raise ValidationError(f"Excel file {file_path.name} is empty.")
                    ts_col, gen_col, cons_col, self_cons_col, exp_col, imp_col = (
                        cls._locate_generation_columns(headers, file_path.name)
                    )
                    selected_cols = [
                        col
                        for col in (
                            ts_col,
                            gen_col,
                            cons_col,
                            self_cons_col,
                            exp_col,
                            imp_col,
                        )
                        if col is not None
                    ]
                    col_indices = [headers.index(col) for col in selected_cols]
                    target_set = set(col_indices)
                    ts_col_idx = col_indices[0]
                    col_data = {col: [] for col in selected_cols}
                    header_seen = True
                    continue

                if not header_seen:
                    return None

                row_vals = {}
                col_counter = 0
                for cell_m in _RE_CELL_FAST.finditer(row_body):
                    c_attrs = cell_m.group(1)
                    ref_m = _RE_CELL_R.search(c_attrs)
                    if ref_m:
                        letters = ref_m.group(1)
                        col_idx = col_letter_cache.get(letters, -1)
                        if col_idx < 0:
                            col_idx = cls._col_letters_to_index(letters)
                            col_letter_cache[letters] = col_idx
                    else:
                        col_idx = col_counter
                    col_counter = col_idx + 1

                    if col_idx not in target_set:
                        continue

                    inline_t, v_text, fallback_body = (
                        cell_m.group(2),
                        cell_m.group(3),
                        cell_m.group(4),
                    )
                    if inline_t is None and v_text is None and fallback_body is None:
                        continue

                    if 't="inlineStr"' in c_attrs:
                        if inline_t is not None:
                            val = html.unescape(inline_t) if "&" in inline_t else inline_t
                        elif fallback_body is not None:
                            raw_t = "".join(_RE_T.findall(fallback_body))
                            val = html.unescape(raw_t) if "&" in raw_t else raw_t
                        else:
                            continue
                    else:
                        if v_text is None and fallback_body is not None:
                            v_m = _RE_V.search(fallback_body)
                            if not v_m:
                                continue
                            v_text = v_m.group(1)
                        if v_text is None:
                            continue
                        if 't="s"' in c_attrs:
                            s_idx = int(v_text)
                            val = (
                                shared_strings[s_idx] if 0 <= s_idx < len(shared_strings) else None
                            )
                        elif 't="str"' in c_attrs or 't="e"' in c_attrs:
                            val = html.unescape(v_text) if "&" in v_text else v_text
                        elif 't="b"' in c_attrs:
                            val = v_text == "1"
                        else:
                            if col_idx == ts_col_idx:
                                return None
                            try:
                                val = float(v_text)
                            except ValueError:
                                val = v_text
                    if val is not None:
                        row_vals[col_idx] = val

                if row_vals:
                    has_rows = True
                    for col_name, idx in zip(selected_cols, col_indices, strict=True):
                        col_data[col_name].append(row_vals.get(idx))

            if not header_seen or not has_rows:
                raise ValidationError(f"Excel file {file_path.name} is empty.")
            return pd.DataFrame(col_data)

    @classmethod
    def _read_excel_fast(cls, file_path: Path) -> pd.DataFrame:
        """Read Huawei workbook row 1 headers + selected columns via streaming XML with openpyxl fallback."""
        if file_path.suffix.lower() != ".xlsx":
            df = pd.read_excel(file_path, header=1)
            if df.empty:
                raise ValidationError(f"Excel file {file_path.name} is empty.")
            df.columns = [str(c).strip() for c in df.columns]
            return df

        try:
            xml_df = cls._read_xlsx_xml_fast(file_path)
            if xml_df is not None:
                return xml_df
        except ValidationError:
            raise
        except Exception:
            pass

        import openpyxl

        wb = None
        try:
            wb = openpyxl.load_workbook(file_path, read_only=True, data_only=True)
            ws = wb.worksheets[0]
            rows_iter = ws.iter_rows(values_only=True)
            # Row 0 is the Huawei report title; row 1 contains headers.
            next(rows_iter, None)
            header_row = next(rows_iter, None)
            if header_row is None:
                raise ValidationError(f"Excel file {file_path.name} is empty.")

            headers = [str(c).strip() if c is not None else "" for c in header_row]
            if not any(headers):
                raise ValidationError(f"Excel file {file_path.name} is empty.")

            ts_col, gen_col, cons_col, self_cons_col, exp_col, imp_col = (
                cls._locate_generation_columns(headers, file_path.name)
            )
            selected_cols = [
                col
                for col in (ts_col, gen_col, cons_col, self_cons_col, exp_col, imp_col)
                if col is not None
            ]
            col_indices = [headers.index(col) for col in selected_cols]

            col_data: dict[str, list[object]] = {col: [] for col in selected_cols}
            has_rows = False
            for row in rows_iter:
                row_len = len(row)
                has_rows = True
                for col_name, idx in zip(selected_cols, col_indices, strict=True):
                    col_data[col_name].append(row[idx] if idx < row_len else None)

            if not has_rows:
                raise ValidationError(f"Excel file {file_path.name} is empty.")

            return pd.DataFrame(col_data)
        except ValidationError:
            raise
        except Exception as err:
            raise ParseError(f"Failed to read Excel file {file_path.name}: {err}") from err
        finally:
            if wb is not None:
                wb.close()

    @classmethod
    def parse_file(cls, file_path: Path) -> pd.DataFrame:
        """Parse a single Huawei FusionSolar generation report into a normalized DataFrame."""
        try:
            df = cls._read_excel_fast(file_path)
        except ValidationError, ParseError:
            raise
        except Exception as err:
            raise ParseError(f"Failed to read Excel file {file_path.name}: {err}") from err

        if df.empty:
            raise ValidationError(f"Excel file {file_path.name} is empty.")

        ts_col, gen_col, cons_col, self_cons_col, exp_col, imp_col = cls._locate_generation_columns(
            list(df.columns), file_path.name
        )

        # Drop rows where timestamp is NaN
        clean_df = df.dropna(subset=[ts_col]).copy()

        # Clean timestamps: remove ' DST' suffix and normalize whitespace
        timestamps = clean_df[ts_col].astype(str).str.replace(" DST", "", regex=False).str.strip()

        # Parse numeric telemetry without silent zero-filling
        gen_values = clean_numeric_series(clean_df[gen_col])
        cons_values = clean_numeric_series(clean_df[cons_col]) if cons_col else None
        self_cons_values = clean_numeric_series(clean_df[self_cons_col]) if self_cons_col else None
        exp_values = clean_numeric_series(clean_df[exp_col]) if exp_col else None
        imp_values = clean_numeric_series(clean_df[imp_col]) if imp_col else None

        data_dict: dict[str, object] = {
            "timestamp": timestamps,
            "generation_kwh": gen_values,
        }
        if cons_values is not None:
            data_dict["consumption_kwh"] = cons_values
        if self_cons_values is not None:
            data_dict["self_consumption_kwh"] = self_cons_values
        if exp_values is not None:
            data_dict["exported_energy_kwh"] = exp_values
        if imp_values is not None:
            data_dict["imported_energy_kwh"] = imp_values

        result_df = pd.DataFrame(data_dict)

        # Filter out header or invalid timestamp rows
        valid_mask = result_df["timestamp"].str.match(r"^\d{4}-\d{2}-\d{2}")
        result_df = result_df[valid_mask]

        return result_df

    @staticmethod
    def consolidate_autumn_dst(df: pd.DataFrame) -> pd.DataFrame:
        """Sum the repeated 02:00 interval on 25-hour European autumn DST days within a single file."""
        if df.empty or "timestamp" not in df.columns:
            return df

        ts_str = df["timestamp"].astype(str)
        is_oct_02 = ts_str.str.slice(5, 7).eq("10") & ts_str.str.endswith(" 02:00:00")
        if not is_oct_02.any():
            return df

        dates = ts_str.str.slice(0, 10)
        ts_counts = df.groupby("timestamp", sort=False)["generation_kwh"].transform("size")
        day_counts = (
            df.assign(_d=dates).groupby("_d", sort=False)["generation_kwh"].transform("size")
        )
        dst_dates = {str(d) for d in dates[is_oct_02].unique() if is_autumn_dst_date(str(d))}
        dst_mask = is_oct_02 & (ts_counts == 2) & (dates.isin(dst_dates) | (day_counts == 25))
        if not dst_mask.any():
            return df

        energy_cols = [
            col
            for col in (
                "generation_kwh",
                "consumption_kwh",
                "self_consumption_kwh",
                "exported_energy_kwh",
                "imported_energy_kwh",
            )
            if col in df.columns
        ]
        non_dst = df.loc[~dst_mask]
        dst_summed = (
            df.loc[dst_mask]
            .groupby("timestamp", as_index=False, sort=False)[energy_cols]
            .sum(min_count=1)
        )
        return pd.concat([non_dst, dst_summed], ignore_index=True)[df.columns]

    @staticmethod
    def deduplicate_authoritative(df: pd.DataFrame) -> pd.DataFrame:
        """Deduplicate timestamps across overlapping files by selecting an authoritative row."""
        if df.empty or "timestamp" not in df.columns:
            return df

        telemetry_cols = [
            col
            for col in (
                "generation_kwh",
                "consumption_kwh",
                "self_consumption_kwh",
                "exported_energy_kwh",
                "imported_energy_kwh",
            )
            if col in df.columns
        ]
        work = df.copy()
        work["_has_gen"] = (
            work["generation_kwh"].notna().astype(int) if "generation_kwh" in work.columns else 0
        )
        work["_non_null_cnt"] = work[telemetry_cols].notna().sum(axis=1) if telemetry_cols else 0
        work["_row_order"] = range(len(work))

        work = work.sort_values(
            by=["timestamp", "_has_gen", "_non_null_cnt", "_row_order"],
            kind="mergesort",
        ).drop_duplicates(subset=["timestamp"], keep="last")

        work = work.drop(columns=["_has_gen", "_non_null_cnt", "_row_order"])
        return work.sort_values("timestamp").reset_index(drop=True)

    def load_all(self) -> pd.DataFrame:
        """Load, validate, and deduplicate all generation reports in the directory.

        Returns:
            DataFrame with columns ['timestamp', 'generation_kwh'] (and optionally
            'consumption_kwh', 'self_consumption_kwh', 'exported_energy_kwh', 'imported_energy_kwh'
            if present in the reports) sorted chronologically.
        """
        files = self.discover_files()
        dfs = [self.consolidate_autumn_dst(self.parse_file(f)) for f in files]

        combined = pd.concat(dfs, ignore_index=True)
        return self.deduplicate_authoritative(combined)
