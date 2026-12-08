from __future__ import annotations

from typing import Any, TypedDict


class BlogPostPayload(TypedDict, total=False):
    id: str
    title: str
    slug: str
    excerpt: str
    content_html: str
    content_delta: dict[str, Any] | list[Any] | None
    status: str
    published_at: str | None
    scheduled_at: str | None
    is_featured: bool
    allow_comments: bool
    category_id: str | None
    author_user_id: str | None
    author_name: str | None
    cover_media_id: str | None
    cover_url: str | None
    seo_title: str | None
    seo_description: str | None
    seo_keywords: str | None
    og_image_url: str | None
    locale: str
    tag_ids: list[str]
    tag_names: list[str]
    source_module: str
    metadata: dict[str, Any]


class BlogCategoryPayload(TypedDict, total=False):
    id: str
    name: str
    slug: str
    description: str | None
    parent_id: str | None
    cover_media_id: str | None
    sort_order: int
    is_active: bool
    seo_title: str | None
    seo_description: str | None
    metadata: dict[str, Any]


class BlogTagPayload(TypedDict, total=False):
    id: str
    name: str
    slug: str
    color: str | None


class BlogCommentPayload(TypedDict, total=False):
    post_id: str
    post_slug: str
    parent_comment_id: str | None
    author_user_id: str | None
    author_name: str
    author_email: str | None
    content: str
    ip_address: str | None


class BlogBeforeDeleteFilterPayload(TypedDict):
    entity: Any
    entity_id: str
    session: Any
    allowed: bool
    reason: str | None
