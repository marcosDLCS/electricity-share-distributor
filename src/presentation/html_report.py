"""Interactive standalone HTML report façade for collective PV self-consumption."""

from __future__ import annotations

from typing import TYPE_CHECKING

from src.presentation.story_data import (
    calculate_hourly_prevision as _calculate_hourly_prevision,
)
from src.presentation.story_data import (
    calculate_monthly_efficiency as _calculate_monthly_efficiency,
)
from src.presentation.story_data import (
    parse_month_int as _parse_month_int,
)
from src.presentation.story_report import (
    build_story_i18n as _build_html_i18n,
)
from src.presentation.story_report import (
    generate_story_html_report,
)

if TYPE_CHECKING:
    from src.ingestion.schema import AlignedDataset, IngestionSummary
    from src.optimization.models import OptimizationResult
    from src.presentation.story_data import StoryReportContext

__all__ = [
    "_build_html_i18n",
    "_calculate_hourly_prevision",
    "_calculate_monthly_efficiency",
    "_parse_month_int",
    "generate_interactive_html_report",
]


def generate_interactive_html_report(
    opt_result: OptimizationResult,
    ingestion_summary: IngestionSummary,
    lang: str | None = None,
    precision: int | None = None,
    story_context: StoryReportContext | None = None,
    aligned_dataset: AlignedDataset | None = None,
) -> str:
    """Generate self-contained, offline interactive storytelling HTML report for neighbours."""
    return generate_story_html_report(
        opt_result=opt_result,
        ingestion_summary=ingestion_summary,
        lang=lang,
        precision=precision,
        story_context=story_context,
        aligned_dataset=aligned_dataset,
    )
