"""Matrix and coefficient tabular views rendered with Rich."""

from __future__ import annotations

from typing import TYPE_CHECKING

from rich.table import Table

from src.config import get_language, get_precision
from src.i18n import t
from src.presentation.console import (
    console,
    format_cups_label,
    get_box_style,
    is_plain_mode,
    plain_sanitize,
)
from src.presentation.views.common import MONTH_ABBR_EN, MONTH_ABBR_ES

if TYPE_CHECKING:
    from src.optimization.models import OptimizationResult


def _format_heatmap_cell(val: float | None, formatted: str) -> str:
    """Format table cell with semantic heatmap styling based on share magnitude."""
    clean_fmt = plain_sanitize(formatted)
    if val is None or formatted.strip() == "—":
        dash_ch = "-" if is_plain_mode() else "—"
        return f"[dimmed]{dash_ch}[/dimmed]"
    if val <= 0.05:
        return f"[heatmap.zero]{clean_fmt}[/heatmap.zero]"
    if val <= 0.20:
        return f"[heatmap.low]{clean_fmt}[/heatmap.low]"
    if val <= 0.50:
        return f"[heatmap.mid]{clean_fmt}[/heatmap.mid]"
    return f"[heatmap.high]{clean_fmt}[/heatmap.high]"


def _format_compact_row_label(cups: str, use_val: str, plain: bool) -> str:
    """Format a 12-char row label using facility use, falling back to masked CUPS."""
    ellipsis = "." if plain else "…"
    clean_use = plain_sanitize(use_val).strip()
    if clean_use:
        return clean_use if len(clean_use) <= 12 else f"{clean_use[:11]}{ellipsis}"
    if len(cups) > 12:
        return f"...{cups[-9:]}" if plain else f"…{cups[-10:]}"
    return cups


def render_coefficients_matrix_table(
    opt_result: OptimizationResult,
    lang: str | None = None,
    precision: int | None = None,
) -> None:
    """Render consolidated matrix table of monthly distribution shares (CUPS in Y, Months in X)."""
    matrix = opt_result.build_matrix()
    if not matrix.cups_list or not matrix.months:
        return

    prec = get_precision() if precision is None else precision
    current_lang = lang or get_language()
    plain = is_plain_mode()

    # Determine if compact layout is needed to guarantee 80-column terminal compliance
    compact_mode = len(matrix.months) > 5 and (console.width or 80) < 115
    tbl_padding = (0, 0) if compact_mode else (0, 1)

    named_refs: list[str] = []
    has_named = any(bool(matrix.cups_uses.get(c, "").strip()) for c in matrix.cups_list)
    if compact_mode and has_named:
        for cups in matrix.cups_list:
            use_val = plain_sanitize(matrix.cups_uses.get(cups, "")).strip()
            if use_val:
                short_id = f"...{cups[-10:]}" if plain else f"…{cups[-10:]}"
                named_refs.append(f"{use_val} ({short_id})")

    caption_lines = [plain_sanitize(t("desc_coefficients_matrix", lang=lang))]
    if named_refs:
        sep = " | " if plain else " • "
        ref_prefix = t("lbl_cups_ref", lang=lang)
        caption_lines.append(f"{ref_prefix}: {sep.join(named_refs)}")

    table = Table(
        title=f"[title]{plain_sanitize(t('title_coefficients_matrix', lang=lang))}[/title]",
        caption="\n".join(f"[dimmed]{line}[/dimmed]" for line in caption_lines),
        box=get_box_style(),
        header_style="table.header",
        border_style="panel.border",
        padding=tbl_padding,
        show_lines=False,
    )

    cups_width = 12 if compact_mode else 26
    if compact_mode:
        col_cups_title = t("col_facility", lang=lang) if has_named else t("col_cups", lang=lang)
    else:
        col_cups_title = t("col_cups_desc", lang=lang)
    table.add_column(col_cups_title, style="cups", width=cups_width, no_wrap=True)

    abbr_map = MONTH_ABBR_ES if current_lang == "es" else MONTH_ABBR_EN
    for m in matrix.months:
        header_name = abbr_map.get(m, m)
        col_width = 4 if compact_mode else None
        table.add_column(
            header_name, justify="right", style="solar.muted", width=col_width, no_wrap=True
        )

    annual_col = t("col_annual_avg", lang=lang)
    if compact_mode and len(annual_col) > 6:
        annual_col = "Media" if current_lang == "es" else "Avg"

    table.add_column(
        annual_col,
        justify="right",
        style="success",
        width=4 if compact_mode else None,
        no_wrap=True,
    )

    for cups in matrix.cups_list:
        use_val = matrix.cups_uses.get(cups, "") if hasattr(matrix, "cups_uses") else ""
        if compact_mode:
            display_cups = _format_compact_row_label(cups, use_val, plain=plain)
        else:
            display_cups = format_cups_label(cups, use=use_val[:11], mask=bool(use_val))
        row = [display_cups]
        for m in matrix.months:
            raw_val = matrix.matrix.get(cups, {}).get(m)
            cell_txt = matrix.format_cell(cups, m, precision=prec)
            row.append(_format_heatmap_cell(raw_val, cell_txt))
        ann_str = plain_sanitize(matrix.format_annual(cups, precision=prec))
        row.append(f"[success]{ann_str}[/success]")
        table.add_row(*row)

    table.add_section()
    total_lbl = "TOTAL" if compact_mode else t("lbl_total_rd244", lang=lang)
    total_row = [f"[value.strong]{total_lbl}[/value.strong]"]
    total_prec = 0 if compact_mode else prec
    for m in matrix.months:
        m_sum_str = plain_sanitize(matrix.format_month_sum(m, precision=total_prec))
        total_row.append(f"[success]{m_sum_str}[/success]")
    ann_sum_str = plain_sanitize(matrix.format_annual_sum(precision=total_prec))
    total_row.append(f"[success]{ann_sum_str}[/success]")
    table.add_row(*total_row)

    console.print(table)
    console.print()
