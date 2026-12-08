from __future__ import annotations

from core import get_prefix_table
from core.db.base_module_tables import BaseModuleTables

MODULE_NAME = "melodi_blog"
PREFIX_TABLE = get_prefix_table(MODULE_NAME)


class BlogTables(BaseModuleTables):
    """Tables SQL dynamiquement préfixées pour melodi_blog."""

    CATEGORIES = f"{PREFIX_TABLE}categories"
    TAGS = f"{PREFIX_TABLE}tags"
    POSTS = f"{PREFIX_TABLE}posts"
    POST_TAGS = f"{PREFIX_TABLE}post_tags"
    COMMENTS = f"{PREFIX_TABLE}comments"


class BlogConfig:
    DEFAULT_LIMIT = 20
    MAX_LIMIT = 200
    DEFAULT_LOCALE = "fr"
    DEFAULT_SOURCE_MODULE = "melodi_blog"
    VALID_POST_STATUSES = ("draft", "scheduled", "published", "archived")
    VALID_COMMENT_STATUSES = ("pending", "approved", "rejected", "spam")
    WORDS_PER_MINUTE = 200
