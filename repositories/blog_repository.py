from __future__ import annotations

from typing import Any, Sequence

from sqlalchemy import delete as sqla_delete, func, or_, select

from modules.melodi_blog.config import BlogConfig
from modules.melodi_blog.models.blog_model import (
    BlogCategoryModel,
    BlogCommentModel,
    BlogPostModel,
    BlogPostTagModel,
    BlogTagModel,
)


class BlogRepository:
    def __init__(self, module: Any) -> None:
        self.module = module

    def _clamp_pagination(self, limit: int | None, offset: int | None) -> tuple[int, int]:
        lim = BlogConfig.DEFAULT_LIMIT if limit is None else max(1, min(int(limit), BlogConfig.MAX_LIMIT))
        off = 0 if offset is None else max(0, int(offset))
        return lim, off

    # ─── Stats ─────────────────────────────────────────────────────────────────

    async def get_stats(self) -> dict[str, int]:
        async with self.module.app.db.get_session() as session:
            total_posts = int((await session.execute(select(func.count(BlogPostModel.id)))).scalar() or 0)
            published = int(
                (await session.execute(select(func.count(BlogPostModel.id)).where(BlogPostModel.status == "published"))).scalar()
                or 0
            )
            drafts = int(
                (await session.execute(select(func.count(BlogPostModel.id)).where(BlogPostModel.status == "draft"))).scalar()
                or 0
            )
            categories = int((await session.execute(select(func.count(BlogCategoryModel.id)))).scalar() or 0)
            tags = int((await session.execute(select(func.count(BlogTagModel.id)))).scalar() or 0)
            pending_comments = int(
                (await session.execute(select(func.count(BlogCommentModel.id)).where(BlogCommentModel.status == "pending"))).scalar()
                or 0
            )
            total_views = int((await session.execute(select(func.coalesce(func.sum(BlogPostModel.view_count), 0)))).scalar() or 0)
            return {
                "total_posts": total_posts,
                "published_posts": published,
                "draft_posts": drafts,
                "categories": categories,
                "tags": tags,
                "pending_comments": pending_comments,
                "total_views": total_views,
            }

    # ─── Categories ────────────────────────────────────────────────────────────

    async def list_categories(self, *, active_only: bool = False, search: str | None = None) -> list[BlogCategoryModel]:
        async with self.module.app.db.get_session() as session:
            stmt = select(BlogCategoryModel)
            if active_only:
                stmt = stmt.where(BlogCategoryModel.is_active.is_(True))
            if search:
                like = f"%{search.strip()}%"
                stmt = stmt.where(or_(BlogCategoryModel.name.ilike(like), BlogCategoryModel.slug.ilike(like)))
            stmt = stmt.order_by(BlogCategoryModel.sort_order.asc(), BlogCategoryModel.name.asc())
            return list((await session.execute(stmt)).scalars().all())

    async def get_category(self, category_id: str, *, session: Any | None = None) -> BlogCategoryModel | None:
        if session is not None:
            return (await session.execute(select(BlogCategoryModel).where(BlogCategoryModel.id == category_id))).scalar_one_or_none()
        async with self.module.app.db.get_session() as s:
            return (await s.execute(select(BlogCategoryModel).where(BlogCategoryModel.id == category_id))).scalar_one_or_none()

    async def get_category_by_slug(self, slug: str, *, session: Any | None = None) -> BlogCategoryModel | None:
        if session is not None:
            return (await session.execute(select(BlogCategoryModel).where(BlogCategoryModel.slug == slug))).scalar_one_or_none()
        async with self.module.app.db.get_session() as s:
            return (await s.execute(select(BlogCategoryModel).where(BlogCategoryModel.slug == slug))).scalar_one_or_none()

    async def count_published_posts_by_category(self) -> dict[str, int]:
        async with self.module.app.db.get_session() as session:
            rows = (
                await session.execute(
                    select(BlogPostModel.category_id, func.count(BlogPostModel.id))
                    .where(BlogPostModel.status == "published", BlogPostModel.category_id.is_not(None))
                    .group_by(BlogPostModel.category_id)
                )
            ).all()
            return {str(cid): int(cnt) for cid, cnt in rows if cid}

    # ─── Tags ──────────────────────────────────────────────────────────────────

    async def list_tags(self, *, search: str | None = None) -> list[BlogTagModel]:
        async with self.module.app.db.get_session() as session:
            stmt = select(BlogTagModel)
            if search:
                like = f"%{search.strip()}%"
                stmt = stmt.where(or_(BlogTagModel.name.ilike(like), BlogTagModel.slug.ilike(like)))
            stmt = stmt.order_by(BlogTagModel.name.asc())
            return list((await session.execute(stmt)).scalars().all())

    async def get_tag(self, tag_id: str, *, session: Any | None = None) -> BlogTagModel | None:
        if session is not None:
            return (await session.execute(select(BlogTagModel).where(BlogTagModel.id == tag_id))).scalar_one_or_none()
        async with self.module.app.db.get_session() as s:
            return (await s.execute(select(BlogTagModel).where(BlogTagModel.id == tag_id))).scalar_one_or_none()

    async def get_tag_by_slug(self, slug: str, *, session: Any | None = None) -> BlogTagModel | None:
        if session is not None:
            return (await session.execute(select(BlogTagModel).where(BlogTagModel.slug == slug))).scalar_one_or_none()
        async with self.module.app.db.get_session() as s:
            return (await s.execute(select(BlogTagModel).where(BlogTagModel.slug == slug))).scalar_one_or_none()

    async def count_published_posts_by_tag(self) -> dict[str, int]:
        async with self.module.app.db.get_session() as session:
            rows = (
                await session.execute(
                    select(BlogPostTagModel.tag_id, func.count(BlogPostTagModel.post_id))
                    .join(BlogPostModel, BlogPostModel.id == BlogPostTagModel.post_id)
                    .where(BlogPostModel.status == "published")
                    .group_by(BlogPostTagModel.tag_id)
                )
            ).all()
            return {str(tid): int(cnt) for tid, cnt in rows if tid}

    # ─── Posts ─────────────────────────────────────────────────────────────────

    async def list_posts(
        self,
        *,
        search: str | None = None,
        status: str | None = None,
        category_id: str | None = None,
        category_slug: str | None = None,
        tag_id: str | None = None,
        tag_slug: str | None = None,
        featured: bool | None = None,
        locale: str | None = None,
        author_user_id: str | None = None,
        limit: int | None = None,
        offset: int | None = None,
    ) -> tuple[list[BlogPostModel], int]:
        lim, off = self._clamp_pagination(limit, offset)
        async with self.module.app.db.get_session() as session:
            stmt = select(BlogPostModel)
            if status in BlogConfig.VALID_POST_STATUSES:
                stmt = stmt.where(BlogPostModel.status == status)
            if category_id:
                stmt = stmt.where(BlogPostModel.category_id == category_id.strip())
            if category_slug:
                cat = await self.get_category_by_slug(category_slug.strip(), session=session)
                if not cat:
                    return [], 0
                stmt = stmt.where(BlogPostModel.category_id == cat.id)
            if tag_id or tag_slug:
                resolved_tag_id = tag_id.strip() if tag_id else None
                if not resolved_tag_id and tag_slug:
                    tag_obj = await self.get_tag_by_slug(tag_slug.strip(), session=session)
                    if not tag_obj:
                        return [], 0
                    resolved_tag_id = tag_obj.id
                post_ids_subq = select(BlogPostTagModel.post_id).where(BlogPostTagModel.tag_id == resolved_tag_id)
                stmt = stmt.where(BlogPostModel.id.in_(post_ids_subq))
            if featured is True:
                stmt = stmt.where(BlogPostModel.is_featured.is_(True))
            if locale:
                stmt = stmt.where(BlogPostModel.locale == locale.strip().lower())
            if author_user_id:
                stmt = stmt.where(BlogPostModel.author_user_id == author_user_id.strip())
            if search:
                like = f"%{search.strip()}%"
                stmt = stmt.where(
                    or_(
                        BlogPostModel.title.ilike(like),
                        BlogPostModel.slug.ilike(like),
                        BlogPostModel.excerpt.ilike(like),
                        BlogPostModel.seo_keywords.ilike(like),
                    )
                )

            count_stmt = select(func.count()).select_from(stmt.subquery())
            total = int((await session.execute(count_stmt)).scalar() or 0)
            stmt = stmt.order_by(BlogPostModel.published_at.desc().nulls_last(), BlogPostModel.created_at.desc()).limit(lim).offset(off)
            items = list((await session.execute(stmt)).scalars().all())
            return items, total

    async def get_post(self, post_id: str, *, session: Any | None = None) -> BlogPostModel | None:
        if session is not None:
            return (await session.execute(select(BlogPostModel).where(BlogPostModel.id == post_id))).scalar_one_or_none()
        async with self.module.app.db.get_session() as s:
            return (await s.execute(select(BlogPostModel).where(BlogPostModel.id == post_id))).scalar_one_or_none()

    async def get_post_by_slug(self, slug: str, *, session: Any | None = None) -> BlogPostModel | None:
        if session is not None:
            return (await session.execute(select(BlogPostModel).where(BlogPostModel.slug == slug))).scalar_one_or_none()
        async with self.module.app.db.get_session() as s:
            return (await s.execute(select(BlogPostModel).where(BlogPostModel.slug == slug))).scalar_one_or_none()

    async def get_tags_for_posts(self, post_ids: Sequence[str]) -> dict[str, list[dict[str, Any]]]:
        if not post_ids:
            return {}
        async with self.module.app.db.get_session() as session:
            rows = (
                await session.execute(
                    select(BlogPostTagModel.post_id, BlogTagModel)
                    .join(BlogTagModel, BlogTagModel.id == BlogPostTagModel.tag_id)
                    .where(BlogPostTagModel.post_id.in_(list(post_ids)))
                    .order_by(BlogTagModel.name.asc())
                )
            ).all()
            out: dict[str, list[dict[str, Any]]] = {pid: [] for pid in post_ids}
            for pid, tag in rows:
                out.setdefault(pid, []).append(tag.to_dict())
            return out

    async def get_categories_map(self, category_ids: Sequence[str]) -> dict[str, dict[str, Any]]:
        clean = [c for c in set(category_ids) if c]
        if not clean:
            return {}
        async with self.module.app.db.get_session() as session:
            rows = (await session.execute(select(BlogCategoryModel).where(BlogCategoryModel.id.in_(clean)))).scalars().all()
            return {c.id: c.to_dict() for c in rows}

    async def get_approved_comments_counts(self, post_ids: Sequence[str]) -> dict[str, int]:
        if not post_ids:
            return {}
        async with self.module.app.db.get_session() as session:
            rows = (
                await session.execute(
                    select(BlogCommentModel.post_id, func.count(BlogCommentModel.id))
                    .where(BlogCommentModel.post_id.in_(list(post_ids)), BlogCommentModel.status == "approved")
                    .group_by(BlogCommentModel.post_id)
                )
            ).all()
            return {str(pid): int(cnt) for pid, cnt in rows}

    # ─── Comments ──────────────────────────────────────────────────────────────

    async def list_comments(
        self,
        *,
        post_id: str | None = None,
        status: str | None = None,
        search: str | None = None,
        limit: int | None = None,
        offset: int | None = None,
    ) -> tuple[list[tuple[BlogCommentModel, str | None, str | None]], int]:
        lim, off = self._clamp_pagination(limit, offset)
        async with self.module.app.db.get_session() as session:
            stmt = select(BlogCommentModel, BlogPostModel.title, BlogPostModel.slug).outerjoin(
                BlogPostModel, BlogPostModel.id == BlogCommentModel.post_id
            )
            if post_id:
                stmt = stmt.where(BlogCommentModel.post_id == post_id.strip())
            if status in BlogConfig.VALID_COMMENT_STATUSES:
                stmt = stmt.where(BlogCommentModel.status == status)
            if search:
                like = f"%{search.strip()}%"
                stmt = stmt.where(
                    or_(
                        BlogCommentModel.author_name.ilike(like),
                        BlogCommentModel.author_email.ilike(like),
                        BlogCommentModel.content.ilike(like),
                    )
                )

            count_stmt = select(func.count()).select_from(stmt.subquery())
            total = int((await session.execute(count_stmt)).scalar() or 0)
            stmt = stmt.order_by(BlogCommentModel.created_at.desc()).limit(lim).offset(off)
            rows = list((await session.execute(stmt)).all())
            return rows, total

    async def get_comment(self, comment_id: str, *, session: Any | None = None) -> BlogCommentModel | None:
        if session is not None:
            return (await session.execute(select(BlogCommentModel).where(BlogCommentModel.id == comment_id))).scalar_one_or_none()
        async with self.module.app.db.get_session() as s:
            return (await s.execute(select(BlogCommentModel).where(BlogCommentModel.id == comment_id))).scalar_one_or_none()

    async def replace_post_tags(self, session: Any, post_id: str, tag_ids: Sequence[str], id_factory: Any) -> None:
        await session.execute(sqla_delete(BlogPostTagModel).where(BlogPostTagModel.post_id == post_id))
        seen: set[str] = set()
        for tid in tag_ids:
            clean = str(tid).strip()
            if clean and clean not in seen:
                seen.add(clean)
                session.add(BlogPostTagModel(id=id_factory(), post_id=post_id, tag_id=clean))
