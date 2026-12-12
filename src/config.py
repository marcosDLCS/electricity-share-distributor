"""Global configuration, schema constants, and persistent settings for Electricity Share Distributor."""

from __future__ import annotations

import json
import shutil
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Final

from src.domain.exceptions import ValidationError

# Default paths
DEFAULT_INPUT_DIR: Final[Path] = Path(".input")
DEFAULT_CONSUMPTION_DIR: Final[Path] = Path(".input/consumption")
DEFAULT_GENERATION_DIR: Final[Path] = Path(".input/generation")
DEFAULT_WEATHER_DIR: Final[Path] = Path(".input/weather")
DEFAULT_CUPS_DIR: Final[Path] = Path(".input/cups")
DEFAULT_CUPS_CONFIG_PATH: Final[Path] = Path(".input/cups/cups.json")
DEFAULT_OUTPUT_DIR: Final[Path] = Path(".output")
DEFAULT_CURATED_DIR: Final[Path] = Path(".curated")
CONFIG_FILE_PATH: Final[Path] = Path(".esd_config.json")

# Synthetic Madrid demo community defaults (GDPR-safe)
DEMO_LATITUDE: Final[float] = 40.4168
DEMO_LONGITUDE: Final[float] = -3.7038
_DEMO_SYNTHETIC_PREFIX: Final[str] = "ES00210000000000"
_DEMO_GENERATION_FILENAME: Final[str] = "demo_plant_2025_2026.xlsx"

# Default precision for share distribution percentages (0, 1, or 2 decimals)
DEFAULT_SHARE_PRECISION: Final[int] = 0
VALID_SHARE_PRECISIONS: Final[list[int]] = [0, 1, 2]

# Required DATADIS CSV columns (case-insensitive)
REQUIRED_CONSUMPTION_COLUMNS: Final[list[str]] = [
    "cups",
    "fecha",
    "hora",
    "consumo_kWh",
]

# Delimiters and encodings commonly encountered in DATADIS exports
SUPPORTED_DELIMITERS: Final[list[str]] = [";", ",", "\t"]
SUPPORTED_ENCODINGS: Final[list[str]] = ["utf-8", "utf-8-sig", "latin-1", "cp1252"]

# Supported application languages
SUPPORTED_LANGUAGES: Final[dict[str, str]] = {
    "en": "English",
    "english": "English",
    "es": "Español",
    "spanish": "Español",
    "español": "Español",
    "espanol": "Español",
}


@dataclass
class AppConfig:
    """Persistent user and application settings.

    Attributes:
        language: Active output language ('en' for English, 'es' for Spanish).
        share_precision: Decimal places for distribution percentage shares (0, 1, or 2).
        input_dir: Base input folder path.
        consumption_dir: Folder containing DATADIS hourly consumption CSVs.
        generation_dir: Folder containing solar inverter generation Excel reports.
        weather_dir: Folder containing Open-Meteo hourly weather CSV reports.
        output_dir: Folder for output reports, exports, and visualizations.
        curated_dir: Folder where curated datasets are written.
        cups_config_path: Path to CUPS descriptions and primary flags configuration JSON.
        latitude: Optional default geographical latitude coordinate for weather queries.
        longitude: Optional default geographical longitude coordinate for weather queries.
        initialized_at: ISO timestamp recording when 'esd init' was successfully run.
        version: Application version recorded at initialization time (CalVer YYYY.MM.NNN).
    """

    language: str = "en"
    share_precision: int = 0
    input_dir: str = ".input"
    consumption_dir: str = ".input/consumption"
    generation_dir: str = ".input/generation"
    weather_dir: str = ".input/weather"
    output_dir: str = ".output"
    curated_dir: str = ".curated"
    cups_config_path: str = ".input/cups/cups.json"
    latitude: float | None = None
    longitude: float | None = None
    initialized_at: str | None = None
    version: str | None = None


def validate_share_precision(precision: int) -> int:
    """Validate that share percentage precision is an integer between 0 and 2.

    Raises:
        ValueError: If precision is not in (0, 1, 2).
    """
    if precision not in VALID_SHARE_PRECISIONS:
        raise ValueError(
            f"Invalid share precision '{precision}'. Must be 0 (e.g. 53%), 1 (e.g. 52.8%), or 2 (e.g. 52.86%)."
        )
    return precision


def normalize_language_code(lang_raw: str) -> str:
    """Normalize input language string to standard two-letter ISO code ('en' or 'es').

    Raises:
        ValueError: If the language is not supported.
    """
    clean = lang_raw.strip().lower()
    if clean in ("en", "english"):
        return "en"
    if clean in ("es", "spanish", "español", "espanol"):
        return "es"
    raise ValueError(
        f"Unsupported language '{lang_raw}'. Supported options: 'en' (English), 'es' (Spanish)."
    )


def load_config(path: Path | None = None) -> AppConfig:
    """Load configuration from disk, returning default settings if the file does not exist."""
    target_path = path or CONFIG_FILE_PATH
    if not target_path.exists():
        return AppConfig()

    try:
        data = json.loads(target_path.read_text(encoding="utf-8"))
        lang = data.get("language", "en")
        try:
            normalized_lang = normalize_language_code(lang)
        except ValueError:
            normalized_lang = "en"

        prec = data.get("share_precision", DEFAULT_SHARE_PRECISION)
        try:
            valid_prec = validate_share_precision(int(prec))
        except ValueError, TypeError:
            valid_prec = DEFAULT_SHARE_PRECISION

        return AppConfig(
            language=normalized_lang,
            share_precision=valid_prec,
            input_dir=data.get("input_dir", ".input"),
            consumption_dir=data.get("consumption_dir", ".input/consumption"),
            generation_dir=data.get("generation_dir", ".input/generation"),
            weather_dir=data.get("weather_dir", ".input/weather"),
            output_dir=data.get("output_dir", ".output"),
            curated_dir=data.get("curated_dir", ".curated"),
            cups_config_path=data.get("cups_config_path", ".input/cups/cups.json"),
            latitude=data.get("latitude"),
            longitude=data.get("longitude"),
            initialized_at=data.get("initialized_at"),
            version=data.get("version"),
        )
    except Exception:
        return AppConfig()


def is_initialized(path: Path | None = None) -> bool:
    """Check whether the workspace configuration has been initialized via 'esd init'."""
    target_path = path or CONFIG_FILE_PATH
    if not target_path.exists():
        return False
    cfg = load_config(target_path)
    return bool(cfg.initialized_at)


def mark_initialized(
    path: Path | None = None,
    timestamp: str | None = None,
    version: str | None = None,
) -> str:
    """Record and persist an initialization timestamp and version in settings.

    Returns:
        The persisted ISO datetime string.
    """
    from datetime import datetime

    from src.version import get_version

    target_path = path or CONFIG_FILE_PATH
    cfg = load_config(target_path)
    ts = timestamp or datetime.now().isoformat()
    cfg.initialized_at = ts
    cfg.version = version or cfg.version or get_version()
    save_config(cfg, target_path)
    return ts


def save_config(config: AppConfig, path: Path | None = None) -> None:
    """Persist application configuration to disk as JSON."""
    target_path = path or CONFIG_FILE_PATH
    target_path.parent.mkdir(parents=True, exist_ok=True)
    target_path.write_text(json.dumps(asdict(config), indent=2) + "\n", encoding="utf-8")


def set_language(language: str, path: Path | None = None) -> str:
    """Update and persist the active language setting.

    Returns:
        The normalized two-letter language code ('en' or 'es').
    """
    code = normalize_language_code(language)
    cfg = load_config(path)
    cfg.language = code
    save_config(cfg, path)
    return code


def get_language(path: Path | None = None) -> str:
    """Retrieve the currently configured language code ('en' or 'es')."""
    return load_config(path).language


def set_precision(precision: int, path: Path | None = None) -> int:
    """Update and persist the active share percentage precision setting (0, 1, or 2).

    Returns:
        The validated precision integer.
    """
    valid_prec = validate_share_precision(precision)
    cfg = load_config(path)
    cfg.share_precision = valid_prec
    save_config(cfg, path)
    return valid_prec


def get_precision(path: Path | None = None) -> int:
    """Retrieve the currently configured share percentage precision (0, 1, or 2)."""
    return load_config(path).share_precision


def get_weather_dir(path: Path | None = None) -> Path:
    """Retrieve the configured weather directory path."""
    return Path(load_config(path).weather_dir)


def resolve_cups_config_path(
    custom_path: Path | str | None = None,
    config: AppConfig | None = None,
) -> Path | None:
    """Find existing cups.json configuration file path.

    Checks:
    1. custom_path (if provided, returns path if it exists, else None)
    2. config.cups_config_path (if configured)
    3. DEFAULT_CUPS_CONFIG_PATH (.input/cups/cups.json)
    4. .input/cups.json
    5. cups.json
    """
    if custom_path is not None:
        cp = Path(custom_path)
        return cp if cp.exists() and cp.is_file() else None

    candidates: list[Path] = []
    if config and config.cups_config_path:
        candidates.append(Path(config.cups_config_path))
    candidates.extend(
        [
            DEFAULT_CUPS_CONFIG_PATH,
            Path(".input/cups.json"),
            Path("cups.json"),
        ]
    )
    for cp in candidates:
        if cp.exists() and cp.is_file():
            return cp
    return None


def ensure_directories(
    config: AppConfig | None = None,
    config_path: Path | None = None,
) -> tuple[Path, Path, Path, Path]:
    """Ensure that the input, consumption, generation, weather, and output directories exist on disk.

    Returns:
        Tuple of (input_dir, consumption_dir, generation_dir, output_dir).
    """
    cfg = config or load_config(config_path)
    input_path = Path(cfg.input_dir)
    consumption_path = Path(cfg.consumption_dir)
    generation_path = Path(cfg.generation_dir)
    output_path = Path(cfg.output_dir)
    curated_path = Path(cfg.curated_dir)
    weather_path = Path(cfg.weather_dir)

    input_path.mkdir(parents=True, exist_ok=True)
    consumption_path.mkdir(parents=True, exist_ok=True)
    generation_path.mkdir(parents=True, exist_ok=True)
    weather_path.mkdir(parents=True, exist_ok=True)
    output_path.mkdir(parents=True, exist_ok=True)
    curated_path.mkdir(parents=True, exist_ok=True)

    return input_path, consumption_path, generation_path, output_path


def clear_output_directory(output_dir: Path | str = DEFAULT_OUTPUT_DIR) -> int:
    """Clear all generated report files and subdirectories from the output directory if it exists.

    Args:
        output_dir: Path to output directory to clear.

    Returns:
        Number of items successfully removed.
    """
    out_path = Path(output_dir)
    if not out_path.exists():
        return 0

    count = 0
    for item in out_path.iterdir():
        if item.name.startswith(".") and item.name != ".esd_manifest.json":
            continue
        try:
            if item.is_file() or item.is_symlink():
                item.unlink()
                count += 1
            elif item.is_dir():
                shutil.rmtree(item)
                count += 1
        except Exception:
            pass
    return count


def get_demo_community_dir() -> Path:
    """Return the bundled GDPR-safe synthetic sample community dataset directory."""
    return Path(__file__).resolve().parent.parent / "examples" / "sample_community"


def _ensure_no_real_user_data(config: AppConfig) -> None:
    """Abort demo seeding if non-synthetic consumption, generation, or CUPS files exist."""
    cons_dir = Path(config.consumption_dir)
    if cons_dir.exists():
        for csv_path in cons_dir.rglob("*.csv"):
            if csv_path.name.startswith("."):
                continue
            if not csv_path.name.startswith(_DEMO_SYNTHETIC_PREFIX):
                raise ValidationError(
                    f"Existing consumption data detected ('{csv_path.name}'). "
                    "Run 'esd clean' or move existing files before using '--demo'."
                )

    gen_dir = Path(config.generation_dir)
    if gen_dir.exists():
        for excel_path in gen_dir.iterdir():
            if (
                excel_path.is_file()
                and not excel_path.name.startswith(".")
                and excel_path.suffix.lower() in (".xlsx", ".xls")
                and excel_path.name != _DEMO_GENERATION_FILENAME
            ):
                raise ValidationError(
                    f"Existing generation data detected ('{excel_path.name}'). "
                    "Run 'esd clean' or move existing files before using '--demo'."
                )

    cups_path = Path(config.cups_config_path)
    if cups_path.is_file():
        try:
            raw_cups = json.loads(cups_path.read_text(encoding="utf-8"))
        except Exception:
            raw_cups = []
        if isinstance(raw_cups, list):
            for entry in raw_cups:
                if isinstance(entry, dict):
                    cid = str(entry.get("cups") or entry.get("id") or "").strip()
                    if cid and not cid.startswith(_DEMO_SYNTHETIC_PREFIX):
                        raise ValidationError(
                            f"Existing non-synthetic CUPS config detected in '{cups_path}'. "
                            "Back it up before running 'esd init --demo'."
                        )


def seed_demo_workspace(config: AppConfig, demo_dir: Path | None = None) -> int:
    """Copy the GDPR-safe synthetic demo dataset into the configured workspace directories.

    Refuses to overwrite existing non-synthetic community files, clears stale curated caches,
    and updates coordinates on ``config`` to Madrid (40.4168, -3.7038).

    Returns:
        Total number of synthetic files copied into the workspace.
    """
    source_dir = demo_dir or get_demo_community_dir()
    if not source_dir.is_dir():
        raise ValidationError(f"Bundled demo community dataset not found: {source_dir}")

    _ensure_no_real_user_data(config)
    ensure_directories(config=config)

    cons_dst = Path(config.consumption_dir)
    gen_dst = Path(config.generation_dir)
    weather_dst = Path(config.weather_dir)
    cups_dst = Path(config.cups_config_path)
    cups_dst.parent.mkdir(parents=True, exist_ok=True)

    copied = 0
    for src_csv in sorted((source_dir / "consumption").glob("*.csv")):
        shutil.copy2(src_csv, cons_dst / src_csv.name)
        copied += 1

    for src_xlsx in sorted((source_dir / "generation").glob("*.xlsx")):
        shutil.copy2(src_xlsx, gen_dst / src_xlsx.name)
        copied += 1

    for src_weather in sorted((source_dir / "weather").glob("*.csv")):
        shutil.copy2(src_weather, weather_dst / src_weather.name)
        copied += 1

    src_cups = source_dir / "cups" / "cups.json"
    if not src_cups.is_file():
        raise ValidationError(f"Demo CUPS configuration file not found: {src_cups}")
    shutil.copy2(src_cups, cups_dst)
    copied += 1

    clear_output_directory(Path(config.curated_dir))
    config.latitude = DEMO_LATITUDE
    config.longitude = DEMO_LONGITUDE
    return copied
