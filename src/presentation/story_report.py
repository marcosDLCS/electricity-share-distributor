"""Facade preserving legacy imports for the modularized storytelling HTML report package."""

from __future__ import annotations

from src.presentation.story.charts import (
    render_active_cups_table as _render_active_cups_table,
)
from src.presentation.story.charts import (
    render_monthly_balance_svg as _render_monthly_balance_svg,
)
from src.presentation.story.charts import (
    render_seasonal_spotlight as _render_seasonal_spotlight,
)
from src.presentation.story.i18n import StoryI18nMap, build_story_i18n
from src.presentation.story.renderer import (
    build_glossary_cards_html as _build_glossary_cards_html,
)
from src.presentation.story.renderer import generate_story_html_report
from src.presentation.story.scripts import STORY_SCRIPT_BODY as _SCRIPT_BODY
from src.presentation.story.scripts import safe_json_for_script as _safe_json_for_script
from src.presentation.story.styles import STORY_CSS_STYLES as _CSS_STYLES

__all__ = [
    "_CSS_STYLES",
    "_SCRIPT_BODY",
    "StoryI18nMap",
    "_build_glossary_cards_html",
    "_render_active_cups_table",
    "_render_monthly_balance_svg",
    "_render_seasonal_spotlight",
    "_safe_json_for_script",
    "build_story_i18n",
    "generate_story_html_report",
]
