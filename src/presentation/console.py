"""Console configuration, themes, and visual formatting utilities using Rich for esd."""

from __future__ import annotations

import os
import re

from rich import box
from rich.console import Console
from rich.theme import Theme

CUSTOM_THEME = Theme(
    {
        "info": "cyan",
        "warning": "yellow",
        "danger": "bold red",
        "success": "bold green",
        "highlight": "bold magenta",
        "metric": "bold bright_cyan",
        "dimmed": "dim white",
        "subtitle": "dim italic",
        "solar": "bold yellow",
        "solar.muted": "yellow",
        "solar.surplus": "dim yellow",
        "value": "white",
        "value.strong": "bold white",
        "header": "bold white on dark_blue",
        "title": "bold bright_yellow",
        "panel.title": "bold bright_cyan",
        "panel.border": "cyan",
        "panel.border.success": "green",
        "panel.border.warning": "yellow",
        "panel.border.danger": "red",
        "table.header": "bold cyan",
        "cups": "bold white",
        "cups.use": "dim cyan",
        "delta.saving": "bold green",
        "delta.increase": "bold red",
        "delta.neutral": "dim white",
        "badge.dominant": "bold yellow",
        "badge.inactive": "dim yellow",
        "status.ok": "green",
        "status.warn": "yellow",
        "status.fail": "red",
        "heatmap.zero": "dim white",
        "heatmap.low": "bright_cyan",
        "heatmap.mid": "bright_yellow",
        "heatmap.high": "bold bright_green",
        "bar.high": "bold green",
        "bar.mid": "bold yellow",
        "bar.low": "bold red",
    }
)

_plain_override: bool | None = None
_no_color_override: bool | None = None

_EMOJI_STRIP_RE = re.compile(r"[\u2600-\u26ff\u2700-\u27bf\U0001f300-\U0001faff\ufe0f]\s*")
_PLAIN_SYMBOL_MAP: dict[str, str] = {
    "⚠️": "[WARN] ",
    "➔": "->",
    "•": "*",
    "—": "-",
    "…": "...",
    "★": "*",
    "✔": "[OK] ",
    "✓": "[OK] ",
    "✗": "[ERR] ",
    "▲": "^",
    "▼": "v",
    "ℹ": "[i] ",
    "⚠": "[WARN] ",
    "β": "beta",
    "₂": "2",
    "°": " deg ",
}


def is_plain_mode() -> bool:
    """Return True when ASCII-safe plain output is requested via --plain or ESD_PLAIN."""
    if _plain_override is not None:
        return _plain_override
    return os.environ.get("ESD_PLAIN", "").strip().lower() in ("1", "true", "yes")


def is_no_color() -> bool:
    """Return True when ANSI colors should be disabled (NO_COLOR, TERM=dumb, ESD_PLAIN, or --plain)."""
    if _no_color_override is not None:
        return _no_color_override
    term_dumb = os.environ.get("TERM", "").strip().lower() == "dumb"
    return bool(os.environ.get("NO_COLOR")) or term_dumb or is_plain_mode()


def get_box_style() -> box.Box:
    """Return ASCII box borders in plain mode, or rounded Unicode borders otherwise."""
    return box.ASCII if is_plain_mode() else box.ROUNDED


def plain_sanitize(text: str) -> str:
    """Replace emojis and Unicode symbols with clean ASCII equivalents when in plain mode."""
    if not is_plain_mode():
        return text
    out = text
    for src_sym, ascii_rep in _PLAIN_SYMBOL_MAP.items():
        out = out.replace(src_sym, ascii_rep)
    out = _EMOJI_STRIP_RE.sub("", out)
    out = out.replace("\ufe0f", "")
    # Tidy doubled spaces around inline replacements while keeping newlines intact
    lines = [re.sub(r" {2,}", " ", line).rstrip() for line in out.split("\n")]
    return "\n".join(lines)


def configure_console(plain: bool | None = None, no_color: bool | None = None) -> None:
    """Configure runtime plain and no-color accessibility flags on the shared Rich console."""
    global _plain_override, _no_color_override
    _plain_override = plain
    if plain is True and no_color is None:
        _no_color_override = True
    else:
        _no_color_override = no_color

    effective_no_color = is_no_color()
    console.no_color = effective_no_color
    console._color_system = None if effective_no_color else "auto"


console = Console(theme=CUSTOM_THEME, no_color=is_no_color())


def format_kwh(val: float) -> str:
    """Format energy value in kilowatt-hours with thousands separator and 2 decimal places."""
    return f"{val:,.2f} kWh"


def format_pct(val: float) -> str:
    """Format percentage value with 2 decimal places."""
    return f"{val:5.2f}%"


def format_beta(val: float) -> str:
    """Format allocation coefficient beta (0.0000 - 1.0000)."""
    return f"{val:6.4f}"


def make_percentage_bar(pct: float, width: int = 16) -> str:
    """Create a sleek visual block bar showing a percentage share (0.0 to 100.0).

    Args:
        pct: Percentage (0.0 to 100.0).
        width: Character width of the progress bar.

    Returns:
        Colorized string with filled and empty blocks (ASCII '#'/'-' in plain mode).
    """
    pct_clamped = max(0.0, min(100.0, pct))
    filled_len = round((pct_clamped / 100.0) * width)
    empty_len = width - filled_len

    if pct >= 50.0:
        bar_color = "metric"
    elif pct >= 20.0:
        bar_color = "warning"
    elif pct > 0.0:
        bar_color = "highlight"
    else:
        bar_color = "dimmed"

    fill_ch, empty_ch = ("#", "-") if is_plain_mode() else ("█", "░")
    bar = fill_ch * filled_len + empty_ch * empty_len
    return f"[{bar_color}]{bar}[/{bar_color}]"


def format_cups_label(cups: str, use: str = "", mask: bool = False, badge: str = "") -> str:
    """Format a CUPS identifier with optional masking, community use label, and status badge."""
    display_cups = f"{cups[:6]}...{cups[-4:]}" if (mask and len(cups) > 12) else cups
    label = f"[cups]{display_cups}[/cups]"
    if use:
        label += f" [cups.use]({use})[/cups.use]"
    if badge:
        clean_badge = plain_sanitize(badge)
        if "★" in badge or badge == "*":
            label += f" [badge.dominant]{clean_badge}[/badge.dominant]"
        elif "(0)" in badge:
            label += f" [badge.inactive]{clean_badge}[/badge.inactive]"
        else:
            label += f" [warning]{clean_badge}[/warning]"
    return label
