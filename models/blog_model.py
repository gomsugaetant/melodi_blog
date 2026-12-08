"""
modules/melodi_blog/models/blog_model.py
========================================
Modèles autonomes du CMS éditorial Headless `melodi_blog`.
- Préfixes SQL dynamiques via `BlogTables`.
- Contraintes et index tous préfixés dynamiquement.
- Zéro FK SQL physique vers d'autres modules (`author_user_id`, `cover_media_id` sont des identifiants logiques).
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any, Optional

from sqlalchemy import ForeignKey, Index, UniqueConstraint
from core.orm.model import (
    BaseModel,
    Boolean,
    DateTime,
    Integer,
    Mapped,
    String,
    Text,
    mapped_column,
)
from modules.melodi_blog.config import BlogConfig, BlogTables


def _utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _loads_json(raw: str | None, fallback: Any) -> Any:
    if not raw:
        return fallback
    try:
        return json.loads(raw)
    except Exception:
        return fallback


class BlogCategoryModel(BaseModel):
    """Catégorie éditoriale hiérarchique."""

    __tablename__ = BlogTables.CATEGORIES
    __table_args__ = (
        UniqueConstraint("slug", name=f"uq_{BlogTables.CATEGORIES}_slug"),
        Index(f"ix_{BlogTables.CATEGORIES}_active_sort", "is_active", "sort_order"),
        Index(f"ix_{BlogTables.CATEGORIES}_parent_id", "parent_id"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(140), nullable=False)
    slug: Mapped[str] = mapped_column(String(160), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    parent_id: Mapped[Optional[str]] = mapped_column(
        String(64),
        ForeignKey(
            f"{BlogTables.CATEGORIES}.id",
            name=f"fk_{BlogTables.CATEGORIES}_parent_id",
            ondelete="SET NULL",
        ),
        nullable=True,
    )
    # Identifiant logique vers melodi_media (zéro FK SQL inter-module)
    cover_media_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)

    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    seo_title: Mapped[Optional[str]] = mapped_column(String(180), nullable=True)
    seo_description: Mapped[Optional[str]] = mapped_column(String(320), nullable=True)
    source_module: Mapped[str] = mapped_column(
        String(80), default=BlogConfig.DEFAULT_SOURCE_MODULE, nullable=False
    )
    metadata_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=_utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=_utcnow, onupdate=_utcnow, nullable=False)

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "slug": self.slug,
            "description": self.description,
            "parent_id": self.parent_id,
            "cover_media_id": self.cover_media_id,
            "sort_order": self.sort_order,
            "is_active": self.is_active,
            "seo_title": self.seo_title,
            "seo_description": self.seo_description,
            "source_module": self.source_module,
            "metadata": _loads_json(self.metadata_json, {}),
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


class BlogTagModel(BaseModel):
    """Étiquette / mot-clé transversal d'articles."""

    __tablename__ = BlogTables.TAGS
    __table_args__ = (
        UniqueConstraint("slug", name=f"uq_{BlogTables.TAGS}_slug"),
        Index(f"ix_{BlogTables.TAGS}_name", "name"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    slug: Mapped[str] = mapped_column(String(100), nullable=False)
    color: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_utcnow, nullable=False)

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "slug": self.slug,
            "color": self.color,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class BlogPostModel(BaseModel):
    """Article de blog stocké en HTML assaini (Quill.js) + Delta optionnel et métadonnées SEO."""

    __tablename__ = BlogTables.POSTS
    __table_args__ = (
        UniqueConstraint("slug", name=f"uq_{BlogTables.POSTS}_slug"),
        Index(f"ix_{BlogTables.POSTS}_status_pub", "status", "published_at"),
        Index(f"ix_{BlogTables.POSTS}_category_id", "category_id"),
        Index(f"ix_{BlogTables.POSTS}_author_user_id", "author_user_id"),
        Index(f"ix_{BlogTables.POSTS}_featured_locale", "is_featured", "locale"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    title: Mapped[str] = mapped_column(String(240), nullable=False)
    slug: Mapped[str] = mapped_column(String(260), nullable=False)
    excerpt: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    content_html: Mapped[str] = mapped_column(Text, default="", nullable=False)
    content_delta_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    status: Mapped[str] = mapped_column(String(24), default="draft", nullable=False)
    published_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    scheduled_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)

    is_featured: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    allow_comments: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    reading_time_min: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    view_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    category_id: Mapped[Optional[str]] = mapped_column(
        String(64),
        ForeignKey(
            f"{BlogTables.CATEGORIES}.id",
            name=f"fk_{BlogTables.POSTS}_category_id",
            ondelete="SET NULL",
        ),
        nullable=True,
    )

    # Identifiants logiques inter-modules (zéro FK SQL physique)
    author_user_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    author_name: Mapped[Optional[str]] = mapped_column(String(140), nullable=True)
    cover_media_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    cover_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)

    # Métadonnées SEO & OpenGraph
    seo_title: Mapped[Optional[str]] = mapped_column(String(180), nullable=True)
    seo_description: Mapped[Optional[str]] = mapped_column(String(320), nullable=True)
    seo_keywords: Mapped[Optional[str]] = mapped_column(String(320), nullable=True)
    og_image_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)

    locale: Mapped[str] = mapped_column(String(12), default=BlogConfig.DEFAULT_LOCALE, nullable=False)
    source_module: Mapped[str] = mapped_column(
        String(80), default=BlogConfig.DEFAULT_SOURCE_MODULE, nullable=False
    )
    metadata_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=_utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=_utcnow, onupdate=_utcnow, nullable=False)

    def to_dict(
        self,
        *,
        include_content: bool = True,
        category: dict[str, Any] | None = None,
        tags: list[dict[str, Any]] | None = None,
        comments_count: int | None = None,
    ) -> dict[str, Any]:
        data: dict[str, Any] = {
            "id": self.id,
            "title": self.title,
            "slug": self.slug,
            "excerpt": self.excerpt,
            "status": self.status,
            "published_at": self.published_at.isoformat() if self.published_at else None,
            "scheduled_at": self.scheduled_at.isoformat() if self.scheduled_at else None,
            "is_featured": self.is_featured,
            "allow_comments": self.allow_comments,
            "reading_time_min": self.reading_time_min,
            "view_count": self.view_count,
            "category_id": self.category_id,
            "author_user_id": self.author_user_id,
            "author_name": self.author_name,
            "cover_media_id": self.cover_media_id,
            "cover_url": self.cover_url,
            "seo": {
                "title": self.seo_title or self.title,
                "description": self.seo_description or self.excerpt or "",
                "keywords": self.seo_keywords or "",
                "og_image_url": self.og_image_url or self.cover_url or "",
            },
            "seo_title": self.seo_title,
            "seo_description": self.seo_description,
            "seo_keywords": self.seo_keywords,
            "og_image_url": self.og_image_url,
            "locale": self.locale,
            "source_module": self.source_module,
            "metadata": _loads_json(self.metadata_json, {}),
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }
        if include_content:
            data["content_html"] = self.content_html
            data["content_delta"] = _loads_json(self.content_delta_json, None)
        if category is not None:
            data["category"] = category
        if tags is not None:
            data["tags"] = tags
            data["tag_ids"] = [t["id"] for t in tags]
        if comments_count is not None:
            data["comments_count"] = comments_count
        return data


class BlogPostTagModel(BaseModel):
    """Table d'association intra-module entre articles et tags."""

    __tablename__ = BlogTables.POST_TAGS
    __table_args__ = (
        UniqueConstraint("post_id", "tag_id", name=f"uq_{BlogTables.POST_TAGS}_post_tag"),
        Index(f"ix_{BlogTables.POST_TAGS}_tag_id", "tag_id"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    post_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey(
            f"{BlogTables.POSTS}.id",
            name=f"fk_{BlogTables.POST_TAGS}_post_id",
            ondelete="CASCADE",
        ),
        nullable=False,
    )
    tag_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey(
            f"{BlogTables.TAGS}.id",
            name=f"fk_{BlogTables.POST_TAGS}_tag_id",
            ondelete="CASCADE",
        ),
        nullable=False,
    )


class BlogCommentModel(BaseModel):
    """Commentaire lecteur avec modération et support de réponses imbriquées."""

    __tablename__ = BlogTables.COMMENTS
    __table_args__ = (
        Index(f"ix_{BlogTables.COMMENTS}_post_status", "post_id", "status"),
        Index(f"ix_{BlogTables.COMMENTS}_status_created", "status", "created_at"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    post_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey(
            f"{BlogTables.POSTS}.id",
            name=f"fk_{BlogTables.COMMENTS}_post_id",
            ondelete="CASCADE",
        ),
        nullable=False,
    )
    parent_comment_id: Mapped[Optional[str]] = mapped_column(
        String(64),
        ForeignKey(
            f"{BlogTables.COMMENTS}.id",
            name=f"fk_{BlogTables.COMMENTS}_parent_comment_id",
            ondelete="CASCADE",
        ),
        nullable=True,
    )
    # Identifiant logique vers base.user
    author_user_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    author_name: Mapped[str] = mapped_column(String(120), nullable=False)
    author_email: Mapped[Optional[str]] = mapped_column(String(160), nullable=True)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="pending", nullable=False)
    ip_address: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=_utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=_utcnow, onupdate=_utcnow, nullable=False)

    def to_dict(self, *, post_title: str | None = None, post_slug: str | None = None) -> dict[str, Any]:
        data = {
            "id": self.id,
            "post_id": self.post_id,
            "parent_comment_id": self.parent_comment_id,
            "author_user_id": self.author_user_id,
            "author_name": self.author_name,
            "author_email": self.author_email,
            "content": self.content,
            "status": self.status,
            "ip_address": self.ip_address,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }
        if post_title is not None:
            data["post_title"] = post_title
        if post_slug is not None:
            data["post_slug"] = post_slug
        return data
