from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import update as sqla_update

from modules.melodi_blog.config import BlogConfig
from modules.melodi_blog.models.blog_model import (
    BlogCategoryModel,
    BlogCommentModel,
    BlogPostModel,
    BlogTagModel,
)
from modules.melodi_blog.repositories.blog_repository import BlogRepository
from modules.melodi_blog.services.sanitizer import compute_reading_time, sanitize_html, slugify, strip_html


def _utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _parse_iso_dt(value: Any) -> datetime | None:
    if not value:
        return None
    if isinstance(value, datetime):
        return value.replace(tzinfo=None)
    try:
        raw = str(value).strip().replace("Z", "+00:00")
        dt = datetime.fromisoformat(raw)
        return dt.astimezone(timezone.utc).replace(tzinfo=None) if dt.tzinfo else dt
    except Exception:
        return None


class BlogError(Exception):
    status_code = 400
    code = "BLOG_ERROR"

    def __init__(
        self,
        message: str,
        *,
        code: str | None = None,
        status_code: int | None = None,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        if code:
            self.code = code
        if status_code:
            self.status_code = status_code
        self.details = details or {}


class BlogValidationError(BlogError):
    status_code = 400
    code = "VALIDATION_FAILED"


class BlogNotFoundError(BlogError):
    status_code = 404
    code = "NOT_FOUND"


class BlogVetoError(BlogError):
    status_code = 409
    code = "DELETE_RESTRICTED"


class BlogService:
    def __init__(self, module: Any) -> None:
        self.module = module
        self.repo = BlogRepository(module)

    async def _emit_event(self, event_name: str, payload: dict[str, Any]) -> None:
        try:
            await self.module.notify_event_listener(event_name, payload)
        except Exception:
            pass
        event_bus = getattr(getattr(self.module, "app", None), "event_bus", None)
        if event_bus and hasattr(event_bus, "publish"):
            try:
                await event_bus.publish(self.module.dirname, event_name, payload)
            except Exception:
                pass

    async def _run_before_delete(self, hook_name: str, entity: Any, entity_id: str, session: Any) -> None:
        payload = {
            "entity": entity,
            "entity_id": entity_id,
            "session": session,
            "allowed": True,
            "reason": None,
        }
        result = await self.module.execute_filter(hook_name, payload)
        if isinstance(result, dict) and result.get("allowed", True) is False:
            raise BlogVetoError(
                result.get("reason") or "Suppression refusée par un module dépendant."
            )

    async def _unique_slug(self, base_slug: str, lookup_fn: Any, *, exclude_id: str | None = None, session: Any = None) -> str:
        candidate = base_slug
        counter = 2
        while True:
            existing = await lookup_fn(candidate, session=session)
            if not existing or (exclude_id and existing.id == exclude_id):
                return candidate
            candidate = f"{base_slug}-{counter}"
            counter += 1

    async def _sync_search_index(self, post_dict: dict[str, Any], *, remove: bool = False) -> None:
        hm = getattr(getattr(self.module, "app", None), "hook_manager", None)
        if not hm or not getattr(hm, "action", None):
            return
        try:
            if remove or post_dict.get("status") != "published":
                await hm.action.execute(
                    "melodi_search",
                    "remove_document",
                    {"source": "melodi_blog_posts", "document_id": post_dict["id"]},
                )
            else:
                await hm.action.execute(
                    "melodi_search",
                    "index_document",
                    {
                        "source": "melodi_blog_posts",
                        "document_id": post_dict["id"],
                        "title": post_dict.get("title", ""),
                        "content": strip_html(post_dict.get("content_html", ""))[:4000],
                        "url": f"/admin/melodi_blog/#/editor/{post_dict['id']}",
                        "metadata": {"slug": post_dict.get("slug"), "locale": post_dict.get("locale")},
                    },
                )
        except Exception:
            pass

    async def _notify_new_comment(self, comment_dict: dict[str, Any], post: BlogPostModel) -> None:
        if not post.author_user_id:
            return
        hm = getattr(getattr(self.module, "app", None), "hook_manager", None)
        if not hm or not getattr(hm, "action", None):
            return
        try:
            await hm.action.execute(
                "melodi_notifications",
                "notify",
                {
                    "user_id": post.author_user_id,
                    "title": f"Nouveau commentaire sur « {post.title} »",
                    "message": f"{comment_dict['author_name']} : {comment_dict['content'][:160]}",
                    "link": "/admin/melodi_blog/#/comments",
                    "source_module": "melodi_blog",
                },
            )
        except Exception:
            pass

    # ─── Stats ─────────────────────────────────────────────────────────────────

    async def get_stats(self) -> dict[str, int]:
        return await self.repo.get_stats()

    # ─── Categories ────────────────────────────────────────────────────────────

    async def list_categories(self, *, active_only: bool = False, search: str | None = None, with_counts: bool = False) -> list[dict[str, Any]]:
        cats = await self.repo.list_categories(active_only=active_only, search=search)
        counts = await self.repo.count_published_posts_by_category() if with_counts else {}
        out: list[dict[str, Any]] = []
        for c in cats:
            d = c.to_dict()
            if with_counts:
                d["published_posts_count"] = counts.get(c.id, 0)
            out.append(d)
        return out

    async def save_category(self, payload: dict[str, Any], *, category_id_override: str | None = None) -> dict[str, Any]:
        name = str(payload.get("name") or "").strip()
        if not name:
            raise BlogValidationError("Le nom de la catégorie est requis.", details={"name": ["Champ requis"]})

        cid = str(category_id_override or payload.get("id") or "").strip() or None
        raw_slug = slugify(payload.get("slug") or name, fallback="categorie")

        async with self.module.app.db.get_session() as session:
            is_new = False
            obj = await self.repo.get_category(cid, session=session) if cid else None
            if cid and not obj and category_id_override:
                raise BlogNotFoundError(f"Catégorie introuvable : {cid}")
            if obj is None:
                is_new = True
                obj = BlogCategoryModel(id=cid or str(uuid.uuid4()))

            parent_id = str(payload.get("parent_id") or "").strip() or None
            if parent_id and parent_id == obj.id:
                raise BlogValidationError("Une catégorie ne peut pas être son propre parent.")

            obj.name = name
            obj.slug = await self._unique_slug(raw_slug, self.repo.get_category_by_slug, exclude_id=obj.id, session=session)
            obj.description = str(payload.get("description") or "").strip() or None
            obj.parent_id = parent_id
            obj.cover_media_id = str(payload.get("cover_media_id") or "").strip() or None
            obj.sort_order = int(payload.get("sort_order") or 0)
            obj.is_active = bool(payload.get("is_active", True))
            obj.seo_title = str(payload.get("seo_title") or "").strip() or None
            obj.seo_description = str(payload.get("seo_description") or "").strip() or None
            if isinstance(payload.get("metadata"), dict):
                obj.metadata_json = json.dumps(payload["metadata"], ensure_ascii=False)
            if is_new:
                session.add(obj)
            await session.commit()
            await session.refresh(obj)
            data = obj.to_dict()

        await self._emit_event("category.created" if is_new else "category.updated", data)
        return data

    async def delete_category(self, category_id: str) -> dict[str, Any]:
        cid = str(category_id or "").strip()
        if not cid:
            raise BlogValidationError("category_id requis.")
        async with self.module.app.db.get_session() as session:
            obj = await self.repo.get_category(cid, session=session)
            if not obj:
                raise BlogNotFoundError(f"Catégorie introuvable : {cid}")
            await self._run_before_delete("category.before_delete", obj, cid, session)
            await session.execute(sqla_update(BlogPostModel).where(BlogPostModel.category_id == cid).values(category_id=None))
            await session.delete(obj)
            await session.commit()
        await self._emit_event("category.deleted", {"id": cid})
        return {"id": cid, "deleted": True}

    # ─── Tags ──────────────────────────────────────────────────────────────────

    async def list_tags(self, *, search: str | None = None, with_counts: bool = False) -> list[dict[str, Any]]:
        tags = await self.repo.list_tags(search=search)
        counts = await self.repo.count_published_posts_by_tag() if with_counts else {}
        out: list[dict[str, Any]] = []
        for t in tags:
            d = t.to_dict()
            if with_counts:
                d["published_posts_count"] = counts.get(t.id, 0)
            out.append(d)
        return out

    async def save_tag(self, payload: dict[str, Any], *, tag_id_override: str | None = None) -> dict[str, Any]:
        name = str(payload.get("name") or "").strip()
        if not name:
            raise BlogValidationError("Le nom du tag est requis.", details={"name": ["Champ requis"]})

        tid = str(tag_id_override or payload.get("id") or "").strip() or None
        raw_slug = slugify(payload.get("slug") or name, fallback="tag")

        async with self.module.app.db.get_session() as session:
            is_new = False
            obj = await self.repo.get_tag(tid, session=session) if tid else None
            if tid and not obj and tag_id_override:
                raise BlogNotFoundError(f"Tag introuvable : {tid}")
            if obj is None:
                is_new = True
                obj = BlogTagModel(id=tid or str(uuid.uuid4()))
            obj.name = name
            obj.slug = await self._unique_slug(raw_slug, self.repo.get_tag_by_slug, exclude_id=obj.id, session=session)
            obj.color = str(payload.get("color") or "").strip() or None
            if is_new:
                session.add(obj)
            await session.commit()
            await session.refresh(obj)
            return obj.to_dict()

    async def delete_tag(self, tag_id: str) -> dict[str, Any]:
        tid = str(tag_id or "").strip()
        if not tid:
            raise BlogValidationError("tag_id requis.")
        async with self.module.app.db.get_session() as session:
            obj = await self.repo.get_tag(tid, session=session)
            if not obj:
                raise BlogNotFoundError(f"Tag introuvable : {tid}")
            await self._run_before_delete("tag.before_delete", obj, tid, session)
            await session.delete(obj)
            await session.commit()
        await self._emit_event("tag.deleted", {"id": tid})
        return {"id": tid, "deleted": True}

    # ─── Posts ─────────────────────────────────────────────────────────────────

    async def _hydrate_posts(self, posts: list[BlogPostModel], *, include_content: bool = False) -> list[dict[str, Any]]:
        if not posts:
            return []
        pids = [p.id for p in posts]
        cat_ids = [p.category_id for p in posts if p.category_id]
        cats_map = await self.repo.get_categories_map(cat_ids)
        tags_map = await self.repo.get_tags_for_posts(pids)
        comments_counts = await self.repo.get_approved_comments_counts(pids)
        return [
            p.to_dict(
                include_content=include_content,
                category=cats_map.get(p.category_id) if p.category_id else None,
                tags=tags_map.get(p.id, []),
                comments_count=comments_counts.get(p.id, 0),
            )
            for p in posts
        ]

    async def list_posts(self, *, include_content: bool = False, **kwargs: Any) -> dict[str, Any]:
        posts, total = await self.repo.list_posts(**kwargs)
        items = await self._hydrate_posts(posts, include_content=include_content)
        return {"items": items, "total": total}

    async def get_post(self, post_id: str) -> dict[str, Any]:
        pid = str(post_id or "").strip()
        if not pid:
            raise BlogValidationError("post_id requis.")
        obj = await self.repo.get_post(pid)
        if not obj:
            raise BlogNotFoundError(f"Article introuvable : {pid}")
        hydrated = await self._hydrate_posts([obj], include_content=True)
        return hydrated[0]

    async def get_public_post_by_slug(self, slug: str, *, increment_views: bool = True) -> dict[str, Any]:
        clean_slug = str(slug or "").strip().lower()
        if not clean_slug:
            raise BlogValidationError("slug requis.")
        async with self.module.app.db.get_session() as session:
            obj = await self.repo.get_post_by_slug(clean_slug, session=session)
            if not obj or obj.status != "published":
                raise BlogNotFoundError(f"Article publié introuvable : {clean_slug}")
            if increment_views:
                obj.view_count = int(obj.view_count or 0) + 1
                await session.commit()
                await session.refresh(obj)

        hydrated = (await self._hydrate_posts([obj], include_content=True))[0]
        comments_rows, _ = await self.repo.list_comments(post_id=obj.id, status="approved", limit=200, offset=0)
        hydrated["comments"] = [c.to_dict() for c, _, _ in comments_rows]
        return hydrated

    async def save_post(
        self,
        payload: dict[str, Any],
        *,
        post_id_override: str | None = None,
        current_user_id: str | None = None,
        current_user_name: str | None = None,
    ) -> dict[str, Any]:
        title = str(payload.get("title") or "").strip()
        if not title:
            raise BlogValidationError("Le titre de l'article est requis.", details={"title": ["Champ requis"]})

        status = str(payload.get("status") or "draft").strip().lower()
        if status not in BlogConfig.VALID_POST_STATUSES:
            raise BlogValidationError(f"Statut invalide : {status}")

        pid = str(post_id_override or payload.get("id") or "").strip() or None
        raw_slug = slugify(payload.get("slug") or title, fallback="article")
        clean_html = sanitize_html(payload.get("content_html") or "")
        reading_time = compute_reading_time(clean_html)

        excerpt = str(payload.get("excerpt") or "").strip()
        if not excerpt and clean_html:
            plain = strip_html(clean_html)
            excerpt = (plain[:220] + "…") if len(plain) > 220 else plain

        async with self.module.app.db.get_session() as session:
            is_new = False
            obj = await self.repo.get_post(pid, session=session) if pid else None
            if pid and not obj and post_id_override:
                raise BlogNotFoundError(f"Article introuvable : {pid}")
            if obj is None:
                is_new = True
                obj = BlogPostModel(id=pid or str(uuid.uuid4()))

            prev_status = obj.status
            obj.title = title
            obj.slug = await self._unique_slug(raw_slug, self.repo.get_post_by_slug, exclude_id=obj.id, session=session)
            obj.excerpt = excerpt or None
            obj.content_html = clean_html
            if "content_delta" in payload:
                delta = payload.get("content_delta")
                obj.content_delta_json = json.dumps(delta, ensure_ascii=False) if delta is not None else None
            obj.status = status
            obj.reading_time_min = reading_time

            if status == "published":
                obj.published_at = _parse_iso_dt(payload.get("published_at")) or obj.published_at or _utcnow()
            elif "published_at" in payload:
                obj.published_at = _parse_iso_dt(payload.get("published_at"))

            if "scheduled_at" in payload:
                obj.scheduled_at = _parse_iso_dt(payload.get("scheduled_at"))

            obj.is_featured = bool(payload.get("is_featured", obj.is_featured if not is_new else False))
            obj.allow_comments = bool(payload.get("allow_comments", obj.allow_comments if not is_new else True))
            obj.category_id = str(payload.get("category_id") or "").strip() or None
            obj.author_user_id = str(payload.get("author_user_id") or "").strip() or obj.author_user_id or current_user_id
            obj.author_name = str(payload.get("author_name") or "").strip() or obj.author_name or current_user_name
            obj.cover_media_id = str(payload.get("cover_media_id") or "").strip() or None
            obj.cover_url = str(payload.get("cover_url") or "").strip() or None
            obj.seo_title = str(payload.get("seo_title") or "").strip() or None
            obj.seo_description = str(payload.get("seo_description") or "").strip() or None
            obj.seo_keywords = str(payload.get("seo_keywords") or "").strip() or None
            obj.og_image_url = str(payload.get("og_image_url") or "").strip() or None
            obj.locale = str(payload.get("locale") or BlogConfig.DEFAULT_LOCALE).strip().lower()[:12]
            if payload.get("source_module"):
                obj.source_module = str(payload["source_module"]).strip()[:80]
            if isinstance(payload.get("metadata"), dict):
                obj.metadata_json = json.dumps(payload["metadata"], ensure_ascii=False)

            if is_new:
                session.add(obj)
            await session.flush()

            # Résolution des tags par IDs ou noms
            resolved_tag_ids: list[str] = []
            if isinstance(payload.get("tag_ids"), list):
                resolved_tag_ids.extend(str(t).strip() for t in payload["tag_ids"] if str(t).strip())
            if isinstance(payload.get("tag_names"), list):
                for raw_tname in payload["tag_names"]:
                    tname = str(raw_tname).strip()
                    if not tname:
                        continue
                    tslug = slugify(tname, fallback="tag")
                    existing_tag = await self.repo.get_tag_by_slug(tslug, session=session)
                    if not existing_tag:
                        existing_tag = BlogTagModel(id=str(uuid.uuid4()), name=tname, slug=tslug)
                        session.add(existing_tag)
                        await session.flush()
                    resolved_tag_ids.append(existing_tag.id)

            if "tag_ids" in payload or "tag_names" in payload:
                await self.repo.replace_post_tags(session, obj.id, resolved_tag_ids, lambda: str(uuid.uuid4()))

            await session.commit()
            await session.refresh(obj)

        data = await self.get_post(obj.id)
        await self._sync_search_index(data)
        await self._emit_event("post.created" if is_new else "post.updated", data)
        if status == "published" and prev_status != "published":
            await self._emit_event("post.published", data)
        return data

    async def set_post_status(self, post_id: str, status: str) -> dict[str, Any]:
        pid = str(post_id or "").strip()
        st = str(status or "").strip().lower()
        if not pid:
            raise BlogValidationError("post_id requis.")
        if st not in BlogConfig.VALID_POST_STATUSES:
            raise BlogValidationError(f"Statut invalide : {st}")

        async with self.module.app.db.get_session() as session:
            obj = await self.repo.get_post(pid, session=session)
            if not obj:
                raise BlogNotFoundError(f"Article introuvable : {pid}")
            prev_status = obj.status
            obj.status = st
            if st == "published" and not obj.published_at:
                obj.published_at = _utcnow()
            await session.commit()

        data = await self.get_post(pid)
        await self._sync_search_index(data)
        await self._emit_event("post.updated", data)
        if st == "published" and prev_status != "published":
            await self._emit_event("post.published", data)
        return data

    async def delete_post(self, post_id: str) -> dict[str, Any]:
        pid = str(post_id or "").strip()
        if not pid:
            raise BlogValidationError("post_id requis.")
        async with self.module.app.db.get_session() as session:
            obj = await self.repo.get_post(pid, session=session)
            if not obj:
                raise BlogNotFoundError(f"Article introuvable : {pid}")
            await self._run_before_delete("post.before_delete", obj, pid, session)
            await session.delete(obj)
            await session.commit()

        await self._sync_search_index({"id": pid}, remove=True)
        await self._emit_event("post.deleted", {"id": pid})
        return {"id": pid, "deleted": True}

    # ─── Comments ──────────────────────────────────────────────────────────────

    async def list_comments(self, **kwargs: Any) -> dict[str, Any]:
        rows, total = await self.repo.list_comments(**kwargs)
        items = [c.to_dict(post_title=ptitle, post_slug=pslug) for c, ptitle, pslug in rows]
        return {"items": items, "total": total}

    async def create_comment(self, payload: dict[str, Any], *, is_public: bool = True) -> dict[str, Any]:
        author_name = str(payload.get("author_name") or "").strip()
        content = str(payload.get("content") or "").strip()
        if not author_name:
            raise BlogValidationError("Le nom de l'auteur est requis.", details={"author_name": ["Champ requis"]})
        if not content:
            raise BlogValidationError("Le contenu du commentaire est requis.", details={"content": ["Champ requis"]})

        post_id = str(payload.get("post_id") or "").strip()
        post_slug = str(payload.get("post_slug") or "").strip().lower()

        async with self.module.app.db.get_session() as session:
            post = await self.repo.get_post(post_id, session=session) if post_id else None
            if not post and post_slug:
                post = await self.repo.get_post_by_slug(post_slug, session=session)
            if not post:
                raise BlogNotFoundError("Article cible introuvable.")
            if is_public and post.status != "published":
                raise BlogValidationError("Impossible de commenter un article non publié.")
            if not post.allow_comments:
                raise BlogValidationError("Les commentaires sont désactivés sur cet article.")

            initial_status = "pending" if is_public else str(payload.get("status") or "approved").strip().lower()
            if initial_status not in BlogConfig.VALID_COMMENT_STATUSES:
                initial_status = "pending"

            obj = BlogCommentModel(
                id=str(uuid.uuid4()),
                post_id=post.id,
                parent_comment_id=str(payload.get("parent_comment_id") or "").strip() or None,
                author_user_id=str(payload.get("author_user_id") or "").strip() or None,
                author_name=author_name[:120],
                author_email=str(payload.get("author_email") or "").strip()[:160] or None,
                content=content,
                status=initial_status,
                ip_address=str(payload.get("ip_address") or "").strip()[:64] or None,
            )
            session.add(obj)
            await session.commit()
            await session.refresh(obj)
            data = obj.to_dict(post_title=post.title, post_slug=post.slug)

        await self._emit_event("comment.created", data)
        if is_public:
            await self._notify_new_comment(data, post)
        return data

    async def moderate_comment(self, comment_id: str, status: str) -> dict[str, Any]:
        cid = str(comment_id or "").strip()
        st = str(status or "").strip().lower()
        if not cid:
            raise BlogValidationError("comment_id requis.")
        if st not in BlogConfig.VALID_COMMENT_STATUSES:
            raise BlogValidationError(f"Statut de modération invalide : {st}")

        async with self.module.app.db.get_session() as session:
            obj = await self.repo.get_comment(cid, session=session)
            if not obj:
                raise BlogNotFoundError(f"Commentaire introuvable : {cid}")
            obj.status = st
            await session.commit()
            await session.refresh(obj)
            data = obj.to_dict()

        await self._emit_event("comment.moderated", data)
        return data

    async def delete_comment(self, comment_id: str) -> dict[str, Any]:
        cid = str(comment_id or "").strip()
        if not cid:
            raise BlogValidationError("comment_id requis.")
        async with self.module.app.db.get_session() as session:
            obj = await self.repo.get_comment(cid, session=session)
            if not obj:
                raise BlogNotFoundError(f"Commentaire introuvable : {cid}")
            await self._run_before_delete("comment.before_delete", obj, cid, session)
            await session.delete(obj)
            await session.commit()
        await self._emit_event("comment.deleted", {"id": cid})
        return {"id": cid, "deleted": True}
