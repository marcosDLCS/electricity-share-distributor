"""Open-Meteo hourly weather data downloader and ingestion loader for esd."""

from __future__ import annotations

import json
import subprocess
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import TYPE_CHECKING, Final

import pandas as pd

from src.ingestion.schema import IngestionError, ValidationError

if TYPE_CHECKING:
    from src.config import AppConfig
    from src.domain.models import SupplyPoint


def format_weather_filename(year: int, latitude: float, longitude: float) -> str:
    """Format concise weather CSV filename: {year}_{lat}_{lon}_weather.csv.

    Example:
        format_weather_filename(2024, 39.469912, -0.376312)
        -> '2024_39.4699_-0.3763_weather.csv'
    """
    lat_str = f"{latitude:.4f}".rstrip("0").rstrip(".") or "0"
    lon_str = f"{longitude:.4f}".rstrip("0").rstrip(".") or "0"
    return f"{year}_{lat_str}_{lon_str}_weather.csv"


def parse_coordinate_pair(item: Mapping[str, object]) -> tuple[float, float] | None:
    """Extract and validate a (latitude, longitude) pair from a dictionary.

    Supports alternate keys for latitude ('lat', 'latitude', 'latitud') and
    longitude ('long', 'lon', 'lng', 'longitude', 'longitud').
    Returns (latitude, longitude) if valid, or None if missing or outside standard bounds (-90..90, -180..180).
    """
    raw_lat = item.get("lat") or item.get("latitude") or item.get("latitud")
    raw_lon = (
        item.get("long")
        or item.get("lon")
        or item.get("lng")
        or item.get("longitude")
        or item.get("longitud")
    )
    if (
        not isinstance(raw_lat, (int, float, str))
        or isinstance(raw_lat, bool)
        or not isinstance(raw_lon, (int, float, str))
        or isinstance(raw_lon, bool)
    ):
        return None
    try:
        lat_val = float(raw_lat)
        lon_val = float(raw_lon)
    except ValueError, TypeError:
        return None

    if not (-90.0 <= lat_val <= 90.0) or not (-180.0 <= lon_val <= 180.0):
        return None

    return (lat_val, lon_val)


def extract_coordinates_from_cups_data(
    data: list[object] | dict[str, object],
    precision: int = 4,
) -> list[tuple[float, float]]:
    """Extract and deduplicate geographical coordinates (lat, lon) from CUPS configuration.

    Args:
        data: Parsed JSON data (list of dictionaries or dictionary containing items).
        precision: Decimal rounding precision for deduplication and concise filenames.

    Returns:
        List of unique (latitude, longitude) tuples.
    """
    items: list[object] = []
    if isinstance(data, list):
        items = data
    elif isinstance(data, dict):
        for key in ("cups", "items", "data", "points"):
            val = data.get(key)
            if isinstance(val, list):
                items = val
                break
        if not items:
            items = [data]

    unique_coords: list[tuple[float, float]] = []
    seen: set[tuple[float, float]] = set()

    ordered_items = [
        item for item in items if isinstance(item, dict) and bool(item.get("primary", False))
    ] + [item for item in items if isinstance(item, dict) and not bool(item.get("primary", False))]

    for item in ordered_items:
        coords = parse_coordinate_pair(item)
        if coords is None:
            continue

        lat_val, lon_val = coords
        rounded_coord = (round(lat_val, precision), round(lon_val, precision))
        if rounded_coord not in seen:
            seen.add(rounded_coord)
            unique_coords.append(rounded_coord)

    return unique_coords


def extract_coordinates_from_cups_file(
    file_path: Path | str,
    precision: int = 4,
) -> list[tuple[float, float]]:
    """Load CUPS JSON file and extract unique coordinates.

    Args:
        file_path: Path to cups.json file.
        precision: Decimal rounding precision for deduplication.

    Returns:
        List of unique (latitude, longitude) tuples.
    """
    path = Path(file_path)
    if not path.exists() or not path.is_file():
        return []
    try:
        content = path.read_text(encoding="utf-8")
        data = json.loads(content)
        return extract_coordinates_from_cups_data(data, precision=precision)
    except Exception:
        return []


def resolve_community_coordinates(
    latitude: float | None = None,
    longitude: float | None = None,
    cups_configs: dict[str, SupplyPoint] | None = None,
    cups_file: Path | str | None = None,
    config: AppConfig | None = None,
    allow_config_fallback: bool = True,
    resolve_default_cups: bool = True,
    precision: int = 4,
) -> list[tuple[float, float]]:
    """Resolve community coordinates using the single deterministic priority chain.

    Resolution order:
        1. Explicit manual coordinates (both latitude and longitude required).
        2. Parsed CUPS configs (primary supply point first, then participating points).
        3. CUPS JSON file (explicit cups_file or workspace default when resolve_default_cups=True).
        4. Persistent AppConfig coordinates (when allow_config_fallback=True).

    Raises:
        ValidationError: If only one of latitude or longitude is specified.
    """
    from src.config import load_config, resolve_cups_config_path

    if latitude is not None and longitude is not None:
        return [(latitude, longitude)]

    if latitude is not None or longitude is not None:
        raise ValidationError(
            "Both --latitude and --longitude must be provided when specifying manual coordinates."
        )

    if cups_configs:
        ordered_cfgs = [c for c in cups_configs.values() if c.primary] + [
            c for c in cups_configs.values() if not c.primary
        ]
        unique_coords: list[tuple[float, float]] = []
        seen: set[tuple[float, float]] = set()
        for cfg_point in ordered_cfgs:
            if cfg_point.latitude is not None and cfg_point.longitude is not None:
                coord = (
                    round(cfg_point.latitude, precision),
                    round(cfg_point.longitude, precision),
                )
                if coord not in seen:
                    seen.add(coord)
                    unique_coords.append(coord)
        if unique_coords:
            return unique_coords

    cfg = config or load_config()

    if cups_file is not None:
        cups_path = Path(cups_file)
        if cups_path.exists() and cups_path.is_file():
            coords = extract_coordinates_from_cups_file(cups_path, precision=precision)
            if coords:
                return coords
    elif resolve_default_cups:
        default_cups_path = resolve_cups_config_path(config=cfg)
        if default_cups_path:
            coords = extract_coordinates_from_cups_file(default_cups_path, precision=precision)
            if coords:
                return coords

    if allow_config_fallback and cfg.latitude is not None and cfg.longitude is not None:
        return [(round(float(cfg.latitude), precision), round(float(cfg.longitude), precision))]

    return []


# Official WMO weather code descriptions
WMO_WEATHER_CODES: Final[dict[int, str]] = {
    0: "Clear sky",
    1: "Mainly clear",
    2: "Partly cloudy",
    3: "Overcast",
    45: "Fog",
    48: "Depositing rime fog",
    51: "Light drizzle",
    53: "Moderate drizzle",
    55: "Dense drizzle",
    56: "Light freezing drizzle",
    57: "Dense freezing drizzle",
    61: "Slight rain",
    63: "Moderate rain",
    65: "Heavy rain",
    66: "Light freezing rain",
    67: "Heavy freezing rain",
    71: "Slight snow fall",
    73: "Moderate snow fall",
    75: "Heavy snow fall",
    77: "Snow grains",
    80: "Slight rain showers",
    81: "Moderate rain showers",
    82: "Violent rain showers",
    85: "Slight snow showers",
    86: "Heavy snow showers",
    95: "Thunderstorm",
    96: "Thunderstorm with slight hail",
    99: "Thunderstorm with heavy hail",
}


@dataclass
class WeatherDownloadResult:
    """Outcome and summary metrics of an Open-Meteo weather download operation.

    Attributes:
        year: Downloaded calendar year.
        latitude: Geographical latitude coordinate.
        longitude: Geographical longitude coordinate.
        start_date: Start date string (YYYY-MM-DD).
        end_date: End date string (YYYY-MM-DD).
        total_hours: Total number of hourly intervals retrieved.
        file_path: Destination path of the saved CSV file.
        avg_temperature: Mean temperature (°C) across the period.
        min_temperature: Minimum recorded temperature (°C).
        max_temperature: Maximum recorded temperature (°C).
        avg_cloud_cover: Mean cloud cover percentage (0-100%).
        overwritten: Whether an existing file was overwritten.
    """

    year: int
    latitude: float
    longitude: float
    start_date: str
    end_date: str
    total_hours: int
    file_path: Path
    avg_temperature: float
    min_temperature: float
    max_temperature: float
    avg_cloud_cover: float
    overwritten: bool


ALLOWED_WEATHER_HOST: Final[str] = "archive-api.open-meteo.com"
MAX_RESPONSE_BYTES: Final[int] = 10 * 1024 * 1024  # 10 MB payload ceiling


class OpenMeteoWeatherDownloader:
    """Downloads hourly historical weather data from the Open-Meteo Archive API."""

    DEFAULT_BASE_URL: Final[str] = "https://archive-api.open-meteo.com/v1/archive"
    ALLOWED_HOST: Final[str] = ALLOWED_WEATHER_HOST
    MAX_RESPONSE_BYTES: Final[int] = MAX_RESPONSE_BYTES

    def __init__(
        self,
        weather_dir: Path | str,
        base_url: str | None = None,
    ) -> None:
        self.weather_dir = Path(weather_dir)
        self.base_url = base_url or self.DEFAULT_BASE_URL
        self.validate_url(self.base_url)

    @classmethod
    def validate_url(cls, url: str) -> None:
        """Validate URL scheme and hostname against allowed HTTPS Open-Meteo endpoint.

        Raises:
            IngestionError: If the scheme is not HTTPS or the hostname is not permitted.
        """
        parsed = urllib.parse.urlparse(url)
        if parsed.scheme.lower() != "https":
            raise IngestionError(
                f"Insecure or invalid URL scheme '{parsed.scheme}' for URL '{url}'. Only HTTPS is permitted."
            )
        hostname = (parsed.hostname or "").lower()
        if hostname != cls.ALLOWED_HOST:
            raise IngestionError(
                f"Untrusted host '{hostname}' in URL '{url}'. "
                f"Only '{cls.ALLOWED_HOST}' is permitted."
            )

    @staticmethod
    def validate_coordinates(latitude: float, longitude: float) -> None:
        """Validate latitude and longitude ranges.

        Raises:
            IngestionError: If coordinates are out of standard bounds.
        """
        if not (-90.0 <= latitude <= 90.0):
            raise IngestionError(f"Latitude must be between -90.0 and 90.0 (got {latitude}).")
        if not (-180.0 <= longitude <= 180.0):
            raise IngestionError(f"Longitude must be between -180.0 and 180.0 (got {longitude}).")

    @staticmethod
    def validate_year(year: int) -> tuple[str, str]:
        """Validate requested calendar year and calculate start and end dates.

        Raises:
            IngestionError: If the year is before 1940 or completely in the future.
        """
        if year < 1940:
            raise IngestionError(
                f"Year must be 1940 or later. Open-Meteo historical archive begins in 1940 (got {year})."
            )

        today = date.today()
        current_year = today.year

        if year > current_year:
            raise IngestionError(
                f"Cannot download historical weather for future year {year}. "
                f"Open-Meteo historical archive only covers past dates up to the present."
            )

        start_date = f"{year}-01-01"
        if year == current_year:
            end_date = min(date(year, 12, 31), today).strftime("%Y-%m-%d")
        else:
            end_date = f"{year}-12-31"

        return start_date, end_date

    @classmethod
    def _fetch_via_curl(cls, url: str, timeout_seconds: int) -> bytes:
        """Fallback HTTPS fetcher using system curl when Python's ssl module is unavailable."""
        cls.validate_url(url)
        try:
            proc = subprocess.run(
                [
                    "curl",
                    "-sS",
                    "-f",
                    "--max-time",
                    str(timeout_seconds),
                    "-A",
                    "esd/1.0 (electricity-share-distributor)",
                    url,
                ],
                capture_output=True,
                check=False,
                timeout=timeout_seconds + 5,
            )
        except subprocess.TimeoutExpired as err:
            raise IngestionError(
                f"Connection to Open-Meteo timed out after {timeout_seconds} seconds."
            ) from err
        except Exception as err:
            raise IngestionError(f"Failed to connect to Open-Meteo API: {err}") from err

        if proc.returncode != 0:
            err_msg = proc.stderr.decode("utf-8", errors="replace").strip() or (
                f"curl exited with code {proc.returncode}"
            )
            raise IngestionError(f"Failed to connect to Open-Meteo API: {err_msg}")

        return proc.stdout

    def download_year(
        self,
        year: int,
        latitude: float,
        longitude: float,
        timezone: str = "auto",
        timeout_seconds: int = 30,
    ) -> tuple[Path, pd.DataFrame, WeatherDownloadResult]:
        """Fetch hourly weather records from Open-Meteo for an entire year and save to CSV.

        If a file already exists for that year, it is automatically overwritten.

        Args:
            year: Calendar year to query (e.g. 2024).
            latitude: Geographical latitude.
            longitude: Geographical longitude.
            timezone: Timezone for timestamps (default: 'auto').
            timeout_seconds: Network request timeout in seconds.

        Returns:
            Tuple of (saved_file_path, weather_dataframe, download_result).

        Raises:
            IngestionError: On invalid parameters, network failures, or API errors.
        """
        self.validate_coordinates(latitude, longitude)
        start_date, end_date = self.validate_year(year)

        query_params = {
            "latitude": latitude,
            "longitude": longitude,
            "start_date": start_date,
            "end_date": end_date,
            "hourly": "temperature_2m,cloud_cover,weather_code,is_day",
            "timezone": timezone,
        }
        url = f"{self.base_url}?{urllib.parse.urlencode(query_params)}"
        self.validate_url(url)

        req = urllib.request.Request(
            url,
            headers={"User-Agent": "esd/1.0 (electricity-share-distributor)"},
        )

        try:
            with urllib.request.urlopen(req, timeout=timeout_seconds) as response:
                raw_bytes = response.read(self.MAX_RESPONSE_BYTES + 1)
                if len(raw_bytes) > self.MAX_RESPONSE_BYTES:
                    raise IngestionError(
                        f"Open-Meteo API response exceeded maximum allowable size of "
                        f"{self.MAX_RESPONSE_BYTES} bytes (10 MB)."
                    )
                data = json.loads(raw_bytes.decode("utf-8"))
        except IngestionError:
            raise
        except urllib.error.HTTPError as err:
            error_body = ""
            try:
                error_body = err.read(self.MAX_RESPONSE_BYTES + 1).decode("utf-8")
                parsed_err = json.loads(error_body)
                reason = parsed_err.get("reason", error_body)
            except Exception:
                reason = error_body or str(err)
            raise IngestionError(f"Open-Meteo API HTTP Error {err.code}: {reason}") from err
        except urllib.error.URLError as err:
            if "unknown url type: https" in str(err.reason).lower():
                raw_bytes = self._fetch_via_curl(url, timeout_seconds)
                if len(raw_bytes) > self.MAX_RESPONSE_BYTES:
                    raise IngestionError(
                        f"Open-Meteo API response exceeded maximum allowable size of "
                        f"{self.MAX_RESPONSE_BYTES} bytes (10 MB)."
                    ) from err
                try:
                    data = json.loads(raw_bytes.decode("utf-8"))
                except Exception as parse_err:
                    raise IngestionError(
                        f"Unexpected error retrieving Open-Meteo data: {parse_err}"
                    ) from parse_err
            else:
                raise IngestionError(f"Failed to connect to Open-Meteo API: {err.reason}") from err
        except TimeoutError as err:
            raise IngestionError(
                f"Connection to Open-Meteo timed out after {timeout_seconds} seconds."
            ) from err
        except Exception as err:
            raise IngestionError(f"Unexpected error retrieving Open-Meteo data: {err}") from err

        hourly = data.get("hourly")
        if not hourly or "time" not in hourly:
            raise IngestionError(
                f"Malformed Open-Meteo response: 'hourly' field missing or empty for year {year}."
            )

        times = hourly.get("time", [])
        temps = hourly.get("temperature_2m", [])
        clouds = hourly.get("cloud_cover", [])
        codes = hourly.get("weather_code", [])
        is_days = hourly.get("is_day", [])

        if not times or len(times) != len(temps):
            raise IngestionError(
                f"No hourly weather records returned by Open-Meteo for year {year}."
            )

        # Standardize timestamp to YYYY-MM-DD HH:MM:SS
        formatted_timestamps = (
            pd.to_datetime(times, errors="coerce").strftime("%Y-%m-%d %H:%M:%S").tolist()
        )

        is_day_series = (
            pd.array([int(d) if d is not None else pd.NA for d in is_days], dtype="Int64")
            if len(is_days) == len(times)
            else pd.array([pd.NA] * len(times), dtype="Int64")
        )

        df = pd.DataFrame(
            {
                "timestamp": formatted_timestamps,
                "temperature": [float(t) if t is not None else float("nan") for t in temps],
                "cloud_cover": [int(c) if c is not None else 0 for c in clouds],
                "weather_code": [int(w) if w is not None else 0 for w in codes],
                "is_day": is_day_series,
            }
        )

        # Ensure weather directory exists
        self.weather_dir.mkdir(parents=True, exist_ok=True)
        filename = format_weather_filename(year, latitude, longitude)
        out_file = self.weather_dir / filename
        overwritten = out_file.exists()

        # Save to CSV (overwriting if it already exists)
        df.to_csv(out_file, index=False)

        valid_temps = df["temperature"].dropna()
        avg_temp = float(valid_temps.mean()) if not valid_temps.empty else 0.0
        min_temp = float(valid_temps.min()) if not valid_temps.empty else 0.0
        max_temp = float(valid_temps.max()) if not valid_temps.empty else 0.0
        avg_cloud = float(df["cloud_cover"].mean()) if not df.empty else 0.0

        result = WeatherDownloadResult(
            year=year,
            latitude=latitude,
            longitude=longitude,
            start_date=start_date,
            end_date=end_date,
            total_hours=len(df),
            file_path=out_file,
            avg_temperature=avg_temp,
            min_temperature=min_temp,
            max_temperature=max_temp,
            avg_cloud_cover=avg_cloud,
            overwritten=overwritten,
        )

        return out_file, df, result


class WeatherLoader:
    """Discovers, validates, and loads local weather CSV files from .input/weather."""

    REQUIRED_COLUMNS: Final[list[str]] = [
        "timestamp",
        "temperature",
        "cloud_cover",
        "weather_code",
    ]

    def __init__(self, weather_dir: Path | str) -> None:
        self.weather_dir = Path(weather_dir)

    def discover_files(self) -> list[Path]:
        """Find all weather CSV files in the weather directory."""
        if not self.weather_dir.exists():
            return []

        return sorted(
            [
                f
                for f in self.weather_dir.iterdir()
                if f.is_file() and f.suffix.lower() == ".csv" and not f.name.startswith(".")
            ]
        )

    def load_year(
        self,
        year: int,
        latitude: float | None = None,
        longitude: float | None = None,
    ) -> pd.DataFrame:
        """Load weather data for a specific calendar year and optional coordinates.

        Looks for:
        1. Exact coordinate file {year}_{lat}_{lon}_weather.csv (if coordinates specified)
        2. Any {year}_*_weather.csv file
        3. Legacy weather_{year}.csv or {year}.csv
        """
        candidates: list[Path] = []
        if latitude is not None and longitude is not None:
            exact_name = format_weather_filename(year, latitude, longitude)
            candidates.append(self.weather_dir / exact_name)

        if self.weather_dir.exists():
            for f in sorted(self.weather_dir.iterdir()):
                if not f.is_file() or f.suffix.lower() != ".csv" or f.name.startswith("."):
                    continue
                fname = f.name.lower()
                year_str = str(year)
                if (
                    fname.startswith(f"{year_str}_")
                    or fname.startswith(f"weather_{year_str}")
                    or fname == f"{year_str}.csv"
                ):
                    if f not in candidates:
                        candidates.append(f)

        for candidate in candidates:
            if candidate.exists():
                return self.parse_file(candidate)

        raise IngestionError(
            f"No weather CSV found for year {year} in {self.weather_dir}. "
            f"Run 'esd weather --year {year}' to download it."
        )

    def parse_file(self, file_path: Path) -> pd.DataFrame:
        """Parse and validate a single weather CSV file."""
        try:
            df = pd.read_csv(file_path)
        except Exception as err:
            raise IngestionError(f"Failed to read weather CSV '{file_path}': {err}") from err

        # Normalize column names to lowercase
        df.columns = df.columns.str.strip().str.lower()

        # Check required columns
        for col in self.REQUIRED_COLUMNS:
            if col not in df.columns:
                raise IngestionError(
                    f"Weather CSV '{file_path.name}' is missing required column: '{col}'. "
                    f"Expected columns: {self.REQUIRED_COLUMNS}"
                )

        df["timestamp"] = pd.to_datetime(df["timestamp"])
        df["temperature"] = pd.to_numeric(df["temperature"], errors="coerce")
        df["cloud_cover"] = pd.to_numeric(df["cloud_cover"], errors="coerce")
        df["weather_code"] = pd.to_numeric(df["weather_code"], errors="coerce")
        if "is_day" in df.columns:
            df["is_day"] = pd.to_numeric(df["is_day"], errors="coerce").astype("Int64")

        return df.sort_values("timestamp").reset_index(drop=True)

    def load_all(self) -> pd.DataFrame:
        """Load and concatenate all weather CSV files discovered in weather_dir."""
        files = self.discover_files()
        if not files:
            raise IngestionError(f"No weather CSV files found in {self.weather_dir}")

        dfs = [self.parse_file(f) for f in files]
        combined = pd.concat(dfs, ignore_index=True)
        return (
            combined.drop_duplicates(subset=["timestamp"], keep="last")
            .sort_values("timestamp")
            .reset_index(drop=True)
        )
