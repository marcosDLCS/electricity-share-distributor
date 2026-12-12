"""Modularized bilingual storytelling HTML report package."""

from src.presentation.story.i18n import StoryI18nMap, build_story_i18n
from src.presentation.story.renderer import generate_story_html_report

__all__ = [
    "StoryI18nMap",
    "build_story_i18n",
    "generate_story_html_report",
]
