"""Domain layer containing pure business models, value objects, and domain exceptions."""

from src.domain.calendar import (
    COMPLETENESS_THRESHOLD,
    SOLAR_EXPECTED_HOURS_PER_DAY,
    classify_fortnight_status,
    classify_month_status,
    is_complete_fortnight_index,
    is_complete_month_index,
)
from src.domain.exceptions import (
    AlignmentError,
    CurationError,
    EsdError,
    IngestionError,
    OptimizationError,
)
from src.domain.models import (
    BylawConstraints,
    SupplyPoint,
    parse_share_fraction,
)
from src.domain.rounding import (
    hare_niemeyer_percentages,
    hare_niemeyer_round,
)

__all__ = [
    "COMPLETENESS_THRESHOLD",
    "SOLAR_EXPECTED_HOURS_PER_DAY",
    "AlignmentError",
    "BylawConstraints",
    "CurationError",
    "EsdError",
    "IngestionError",
    "OptimizationError",
    "SupplyPoint",
    "classify_fortnight_status",
    "classify_month_status",
    "hare_niemeyer_percentages",
    "hare_niemeyer_round",
    "is_complete_fortnight_index",
    "is_complete_month_index",
    "parse_share_fraction",
]
