from __future__ import annotations

from typing import Any

from core.routing import Request, Response
from core.routing.decorator import require_permission
from modules.melodi_blog.config import BlogConfig
from modules.melodi_blog.services import BlogError, BlogService


class BlogAPIController:
    """Contrôleur API REST JSON pour `melodi_blog` (Admin + Headless Public)."""

    @staticmethod
    def _get_service(request: Request) -> BlogService:
        module = getattr(request, "module", None) or request.app.module_manager.modules.get("melodi_blog")
        if module and getattr(module, "blog_service", None):
            return module.blog_service
        return BlogService(module)

    @staticmethod
    async def _read_json(request: Request) -> dict[str, Any]:
        if hasattr(request, "get_json"):
            data = request.get_json()
            if hasattr(data, "__await__"):
                data = await data
            return data if isinstance(data, dict) else {}
        data = getattr(request, "json", None)
        return data if isinstance(data, dict) else {}

    @staticmethod
    def _query(request: Request) -> dict[str, Any]:
        return getattr(request, "args", None) or getattr(request, "query", None) or {}

    @staticmethod
    def _parse_pagination(q: dict[str, Any]) -> tuple[int, int]:
        try:
            limit = int(q.get("limit", BlogConfig.DEFAULT_LIMIT))
        except (TypeError, ValueError):
            limit = BlogConfig.DEFAULT_LIMIT
        try:
            offset = int(q.get("offset", 0))
        except (TypeError, ValueError):
            offset = 0
        return limit, offset

    @staticmethod
    def _parse_opt_bool(val: Any) -> bool | None:
        if val is None or val == "":
            return None
        if isinstance(val, bool):
            return val
        return str(val).strip().lower() in {"1", "true", "yes", "on"}

    @staticmethod
    def _current_user(request: Request) -> tuple[str | None, str | None]:
        user = getattr(request, "user", None)
        if not user:
            return None, None
        uid = getattr(user, "id", None) or (user.get("id") if isinstance(user, dict) else None)
        uname = (
            getattr(user, "full_name", None)
            or getattr(user, "username", None)
            or (user.get("full_name") or user.get("username") if isinstance(user, dict) else None)
        )
        return (str(uid) if uid else None), (str(uname) if uname else None)

    @staticmethod
    def _error_response(response: Response, exc: Exception):
        if isinstance(exc, BlogError):
            return response.render_json(
                {"success": False, "error": {"code": exc.code, "message": exc.message, "details": exc.details}},
                status_code=exc.status_code,
            )
        return response.render_json(
            {"success": False, "error": {"code": "INTERNAL_ERROR", "message": str(exc)}},
            status_code=500,
        )

    # ─── Admin Endpoints ───────────────────────────────────────────────────────

    @staticmethod
    @require_permission("melodi_blog.blog:read")
    async def stats(request: Request, response: Response):
        try:
            data = await BlogAPIController._get_service(request).get_stats()
            return response.render_json({"success": True, "data": data})
        except Exception as exc:
            return BlogAPIController._error_response(response, exc)

    @staticmethod
    @require_permission("melodi_blog.blog:read")
    async def list_posts(request: Request, response: Response):
        try:
            q = BlogAPIController._query(request)
            limit, offset = BlogAPIController._parse_pagination(q)
            res = await BlogAPIController._get_service(request).list_posts(
                include_content=bool(BlogAPIController._parse_opt_bool(q.get("include_content"))),
                search=q.get("search") or q.get("q") or None,
                status=q.get("status") or None,
                category_id=q.get("category_id") or None,
                tag_id=q.get("tag_id") or None,
                featured=BlogAPIController._parse_opt_bool(q.get("featured")),
                locale=q.get("locale") or None,
                limit=limit,
                offset=offset,
            )
            return response.render_json(
                {"success": True, "data": res["items"], "meta": {"total": res["total"], "limit": limit, "offset": offset}}
            )
        except Exception as exc:
            return BlogAPIController._error_response(response, exc)

    @staticmethod
    @require_permission("melodi_blog.blog:read")
    async def get_post(request: Request, response: Response):
        try:
            pid = request.params.get("post_id") or BlogAPIController._query(request).get("post_id")
            data = await BlogAPIController._get_service(request).get_post(str(pid or ""))
            return response.render_json({"success": True, "data": data})
        except Exception as exc:
            return BlogAPIController._error_response(response, exc)

    @staticmethod
    @require_permission("melodi_blog.blog:write")
    async def save_post(request: Request, response: Response):
        try:
            body = await BlogAPIController._read_json(request)
            override = request.params.get("post_id")
            uid, uname = BlogAPIController._current_user(request)
            data = await BlogAPIController._get_service(request).save_post(
                body, post_id_override=override, current_user_id=uid, current_user_name=uname
            )
            return response.render_json({"success": True, "data": data}, status_code=200 if override else 201)
        except Exception as exc:
            return BlogAPIController._error_response(response, exc)

    @staticmethod
    @require_permission("melodi_blog.blog:publish")
    async def publish_post(request: Request, response: Response):
        try:
            body = await BlogAPIController._read_json(request)
            q = BlogAPIController._query(request)
            pid = body.get("post_id") or body.get("id") or q.get("id")
            status = body.get("status") or "published"
            data = await BlogAPIController._get_service(request).set_post_status(str(pid or ""), str(status))
            return response.render_json({"success": True, "data": data})
        except Exception as exc:
            return BlogAPIController._error_response(response, exc)

    @staticmethod
    @require_permission("melodi_blog.blog:publish")
    async def delete_post(request: Request, response: Response):
        try:
            pid = request.params.get("post_id") or BlogAPIController._query(request).get("id")
            data = await BlogAPIController._get_service(request).delete_post(str(pid or ""))
            return response.render_json({"success": True, "data": data})
        except Exception as exc:
            return BlogAPIController._error_response(response, exc)

    # ─── Categories ────────────────────────────────────────────────────────────

    @staticmethod
    @require_permission("melodi_blog.blog:read")
    async def list_categories(request: Request, response: Response):
        try:
            q = BlogAPIController._query(request)
            data = await BlogAPIController._get_service(request).list_categories(
                active_only=bool(BlogAPIController._parse_opt_bool(q.get("active_only"))),
                search=q.get("search") or None,
                with_counts=True,
            )
            return response.render_json({"success": True, "data": data})
        except Exception as exc:
            return BlogAPIController._error_response(response, exc)

    @staticmethod
    @require_permission("melodi_blog.blog:write")
    async def save_category(request: Request, response: Response):
        try:
            body = await BlogAPIController._read_json(request)
            override = request.params.get("category_id")
            data = await BlogAPIController._get_service(request).save_category(body, category_id_override=override)
            return response.render_json({"success": True, "data": data}, status_code=200 if override else 201)
        except Exception as exc:
            return BlogAPIController._error_response(response, exc)

    @staticmethod
    @require_permission("melodi_blog.blog:write")
    async def delete_category(request: Request, response: Response):
        try:
            cid = request.params.get("category_id") or BlogAPIController._query(request).get("id")
            data = await BlogAPIController._get_service(request).delete_category(str(cid or ""))
            return response.render_json({"success": True, "data": data})
        except Exception as exc:
            return BlogAPIController._error_response(response, exc)

    # ─── Tags ──────────────────────────────────────────────────────────────────

    @staticmethod
    @require_permission("melodi_blog.blog:read")
    async def list_tags(request: Request, response: Response):
        try:
            q = BlogAPIController._query(request)
            data = await BlogAPIController._get_service(request).list_tags(search=q.get("search") or None, with_counts=True)
            return response.render_json({"success": True, "data": data})
        except Exception as exc:
            return BlogAPIController._error_response(response, exc)

    @staticmethod
    @require_permission("melodi_blog.blog:write")
    async def save_tag(request: Request, response: Response):
        try:
            body = await BlogAPIController._read_json(request)
            override = request.params.get("tag_id")
            data = await BlogAPIController._get_service(request).save_tag(body, tag_id_override=override)
            return response.render_json({"success": True, "data": data}, status_code=200 if override else 201)
        except Exception as exc:
            return BlogAPIController._error_response(response, exc)

    @staticmethod
    @require_permission("melodi_blog.blog:write")
    async def delete_tag(request: Request, response: Response):
        try:
            tid = request.params.get("tag_id") or BlogAPIController._query(request).get("id")
            data = await BlogAPIController._get_service(request).delete_tag(str(tid or ""))
            return response.render_json({"success": True, "data": data})
        except Exception as exc:
            return BlogAPIController._error_response(response, exc)

    # ─── Comments (Moderation) ─────────────────────────────────────────────────

    @staticmethod
    @require_permission("melodi_blog.blog:moderate")
    async def list_comments(request: Request, response: Response):
        try:
            q = BlogAPIController._query(request)
            limit, offset = BlogAPIController._parse_pagination(q)
            res = await BlogAPIController._get_service(request).list_comments(
                post_id=q.get("post_id") or None,
                status=q.get("status") or None,
                search=q.get("search") or None,
                limit=limit,
                offset=offset,
            )
            return response.render_json(
                {"success": True, "data": res["items"], "meta": {"total": res["total"], "limit": limit, "offset": offset}}
            )
        except Exception as exc:
            return BlogAPIController._error_response(response, exc)

    @staticmethod
    @require_permission("melodi_blog.blog:moderate")
    async def moderate_comment(request: Request, response: Response):
        try:
            body = await BlogAPIController._read_json(request)
            cid = body.get("comment_id") or body.get("id")
            status = body.get("status") or "approved"
            data = await BlogAPIController._get_service(request).moderate_comment(str(cid or ""), str(status))
            return response.render_json({"success": True, "data": data})
        except Exception as exc:
            return BlogAPIController._error_response(response, exc)

    @staticmethod
    @require_permission("melodi_blog.blog:moderate")
    async def delete_comment(request: Request, response: Response):
        try:
            cid = request.params.get("comment_id") or BlogAPIController._query(request).get("id")
            data = await BlogAPIController._get_service(request).delete_comment(str(cid or ""))
            return response.render_json({"success": True, "data": data})
        except Exception as exc:
            return BlogAPIController._error_response(response, exc)

    # ─── Public Headless REST API (sans @require_permission) ────────────────────

    @staticmethod
    async def public_list_posts(request: Request, response: Response):
        try:
            q = BlogAPIController._query(request)
            limit, offset = BlogAPIController._parse_pagination(q)
            res = await BlogAPIController._get_service(request).list_posts(
                include_content=bool(BlogAPIController._parse_opt_bool(q.get("include_content"))),
                status="published",
                search=q.get("search") or q.get("q") or None,
                category_slug=q.get("category") or None,
                tag_slug=q.get("tag") or None,
                featured=BlogAPIController._parse_opt_bool(q.get("featured")),
                locale=q.get("locale") or None,
                limit=limit,
                offset=offset,
            )
            return response.render_json(
                {"success": True, "data": res["items"], "meta": {"total": res["total"], "limit": limit, "offset": offset}}
            )
        except Exception as exc:
            return BlogAPIController._error_response(response, exc)

    @staticmethod
    async def public_get_post(request: Request, response: Response):
        try:
            slug = request.params.get("slug") or BlogAPIController._query(request).get("slug")
            data = await BlogAPIController._get_service(request).get_public_post_by_slug(str(slug or ""))
            return response.render_json({"success": True, "data": data})
        except Exception as exc:
            return BlogAPIController._error_response(response, exc)

    @staticmethod
    async def public_list_categories(request: Request, response: Response):
        try:
            data = await BlogAPIController._get_service(request).list_categories(active_only=True, with_counts=True)
            return response.render_json({"success": True, "data": data})
        except Exception as exc:
            return BlogAPIController._error_response(response, exc)

    @staticmethod
    async def public_list_tags(request: Request, response: Response):
        try:
            data = await BlogAPIController._get_service(request).list_tags(with_counts=True)
            return response.render_json({"success": True, "data": data})
        except Exception as exc:
            return BlogAPIController._error_response(response, exc)

    @staticmethod
    async def public_create_comment(request: Request, response: Response):
        try:
            body = await BlogAPIController._read_json(request)
            uid, _ = BlogAPIController._current_user(request)
            if uid and not body.get("author_user_id"):
                body["author_user_id"] = uid
            data = await BlogAPIController._get_service(request).create_comment(body, is_public=True)
            return response.render_json({"success": True, "data": data}, status_code=201)
        except Exception as exc:
            return BlogAPIController._error_response(response, exc)
