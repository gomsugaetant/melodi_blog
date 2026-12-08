from __future__ import annotations

from typing import Any

from core.module import ApplicationModule, Permission
from modules.melodi_blog.config import BlogTables
from modules.melodi_blog.controllers.api import BlogAPIController
from modules.melodi_blog.controllers.web import BlogWebController
from modules.melodi_blog.services import BlogService


class BlogModule(ApplicationModule):
    """Module CMS éditorial autonome en mode Headless (Admin SPA + API REST publique)."""

    def __init__(self) -> None:
        super().__init__(name="melodi_blog", router_name="melodi_blog")
        self.blog_service: BlogService | None = None

    def _get_permissions(self) -> list[Permission]:
        return [
            Permission(self, "blog:read", description="Consulter les articles, catégories et tags du blog"),
            Permission(self, "blog:write", description="Créer et modifier les articles, catégories et tags"),
            Permission(self, "blog:publish", description="Publier, archiver et supprimer les articles"),
            Permission(self, "blog:moderate", description="Modérer et supprimer les commentaires lecteurs"),
        ]

    async def run_dev_migrations(self) -> None:
        from modules.melodi_blog.models import (
            BlogCategoryModel,
            BlogCommentModel,
            BlogPostModel,
            BlogPostTagModel,
            BlogTagModel,
        )

        await self.app.db.create_all(
            [BlogCategoryModel, BlogTagModel, BlogPostModel, BlogPostTagModel, BlogCommentModel]
        )

    def _register_actions(self) -> None:
        self.add_action("blog.posts.list", self.action_list_posts)
        self.add_action("blog.posts.get", self.action_get_post)
        self.add_action("blog.posts.save", self.action_save_post)
        self.add_action("blog.posts.publish", self.action_publish_post)
        self.add_action("blog.posts.delete", self.action_delete_post)
        self.add_action("blog.categories.list", self.action_list_categories)
        self.add_action("blog.tags.list", self.action_list_tags)
        self.add_action("blog.comments.list", self.action_list_comments)
        self.add_action("blog.comments.moderate", self.action_moderate_comment)

    def _register_routes(self) -> None:
        for router in (self.api_router, self.api_admin_router):
            router.add_route("/stats", BlogAPIController.stats, methods=["GET"])

            router.add_route("/posts", BlogAPIController.list_posts, methods=["GET"])
            router.add_route("/posts", BlogAPIController.save_post, methods=["POST"])
            router.add_route("/posts/publish", BlogAPIController.publish_post, methods=["POST"])
            router.add_route("/posts/<post_id>", BlogAPIController.get_post, methods=["GET"])
            router.add_route("/posts/<post_id>", BlogAPIController.save_post, methods=["PUT"])
            router.add_route("/posts/<post_id>", BlogAPIController.delete_post, methods=["DELETE"])

            router.add_route("/categories", BlogAPIController.list_categories, methods=["GET"])
            router.add_route("/categories", BlogAPIController.save_category, methods=["POST"])
            router.add_route("/categories/<category_id>", BlogAPIController.save_category, methods=["PUT"])
            router.add_route("/categories/<category_id>", BlogAPIController.delete_category, methods=["DELETE"])

            router.add_route("/tags", BlogAPIController.list_tags, methods=["GET"])
            router.add_route("/tags", BlogAPIController.save_tag, methods=["POST"])
            router.add_route("/tags/<tag_id>", BlogAPIController.save_tag, methods=["PUT"])
            router.add_route("/tags/<tag_id>", BlogAPIController.delete_tag, methods=["DELETE"])

            router.add_route("/comments", BlogAPIController.list_comments, methods=["GET"])
            router.add_route("/comments/moderate", BlogAPIController.moderate_comment, methods=["POST"])
            router.add_route("/comments/<comment_id>", BlogAPIController.delete_comment, methods=["DELETE"])

        # API REST Publique Headless (lecture articles publiés + dépôt commentaires)
        self.api_router.add_route("/public/posts", BlogAPIController.public_list_posts, methods=["GET"])
        self.api_router.add_route("/public/posts/<slug>", BlogAPIController.public_get_post, methods=["GET"])
        self.api_router.add_route("/public/categories", BlogAPIController.public_list_categories, methods=["GET"])
        self.api_router.add_route("/public/tags", BlogAPIController.public_list_tags, methods=["GET"])
        self.api_router.add_route("/public/comments", BlogAPIController.public_create_comment, methods=["POST"])

        self.admin_router.add_route("", BlogWebController.index, methods=["GET"])
        self.admin_router.add_route("/", BlogWebController.index, methods=["GET"])

    def _register_navigation(self) -> None:
        perm_read = "melodi_blog.blog:read"
        perm_write = "melodi_blog.blog:write"
        perm_mod = "melodi_blog.blog:moderate"
        self.register_navigation(
            id="melodi_blog_root",
            label="Blog",
            icon="name=article&fill=white",
            url="/admin/melodi_blog/#/posts",
            priority=44,
            required_permission=perm_read,
            children=[
                {
                    "id": "melodi_blog_posts",
                    "label": "Articles",
                    "icon": "name=description&fill=white",
                    "url": "/admin/melodi_blog/#/posts",
                    "required_permission": perm_read,
                },
                {
                    "id": "melodi_blog_editor",
                    "label": "Nouvel article",
                    "icon": "name=edit_note&fill=white",
                    "url": "/admin/melodi_blog/#/editor",
                    "required_permission": perm_write,
                },
                {
                    "id": "melodi_blog_categories",
                    "label": "Catégories",
                    "icon": "name=category&fill=white",
                    "url": "/admin/melodi_blog/#/categories",
                    "required_permission": perm_read,
                },
                {
                    "id": "melodi_blog_tags",
                    "label": "Tags",
                    "icon": "name=sell&fill=white",
                    "url": "/admin/melodi_blog/#/tags",
                    "required_permission": perm_read,
                },
                {
                    "id": "melodi_blog_comments",
                    "label": "Commentaires",
                    "icon": "name=forum&fill=white",
                    "url": "/admin/melodi_blog/#/comments",
                    "required_permission": perm_mod,
                },
            ],
        )

    async def _integrate_with_base(self) -> None:
        await self.register_virtual_fk(
            target_module="base",
            hook_name="user.before_delete",
            source_table=BlogTables.POSTS,
            source_column="author_user_id",
            target_table="ml_base_users",
            target_column="id",
            on_delete="SET_NULL",
            description="Détache author_user_id d'un article si l'utilisateur est supprimé.",
        )
        await self.register_virtual_fk(
            target_module="base",
            hook_name="user.before_delete",
            source_table=BlogTables.COMMENTS,
            source_column="author_user_id",
            target_table="ml_base_users",
            target_column="id",
            on_delete="SET_NULL",
            description="Détache author_user_id d'un commentaire si l'utilisateur est supprimé.",
        )

    async def _integrate_with_media(self) -> None:
        await self.register_virtual_fk(
            target_module="melodi_media",
            hook_name="media.before_delete",
            source_table=BlogTables.POSTS,
            source_column="cover_media_id",
            target_table="ml_melodi_media_media",
            target_column="id",
            on_delete="SET_NULL",
            description="Détache cover_media_id d'un article si le média est supprimé.",
        )
        await self.register_virtual_fk(
            target_module="melodi_media",
            hook_name="media.before_delete",
            source_table=BlogTables.CATEGORIES,
            source_column="cover_media_id",
            target_table="ml_melodi_media_media",
            target_column="id",
            on_delete="SET_NULL",
            description="Détache cover_media_id d'une catégorie si le média est supprimé.",
        )

    async def _integrate_with_search(self, search_module: Any = None) -> None:
        try:
            hm = getattr(self.app, "hook_manager", None)
            if hm and getattr(hm, "action", None):
                await hm.action.execute(
                    "melodi_search",
                    "register_source",
                    {
                        "source": "melodi_blog_posts",
                        "module": "melodi_blog",
                        "label": "Articles de blog",
                        "icon": "article",
                        "required_permission": "melodi_blog.blog:read",
                    },
                )
        except Exception:
            pass

    async def _integrate_with_notifications(self, notif_module: Any = None) -> None:
        # La diffusion de notifications est déclenchée dynamiquement dans BlogService._notify_new_comment
        return None

    async def load(self) -> None:
        self.permissions = self._get_permissions()
        self.blog_service = BlogService(self)

        if getattr(getattr(self.app, "server", None), "app", None) and self.app.server.app.debug:
            await self.run_dev_migrations()

        self._register_actions()
        self._register_routes()
        self._register_navigation()

        # Intégrations 100 % optionnelles via integration_with_module
        await self.integration_with_module("base", self._integrate_with_base)
        await self.integration_with_module("melodi_media", self._integrate_with_media)
        await self.integration_with_module("melodi_search", self._integrate_with_search)
        await self.integration_with_module("melodi_notifications", self._integrate_with_notifications)

    # ─── Handlers d'Actions Inter-Modules ──────────────────────────────────────

    async def action_list_posts(self, payload: dict[str, Any] | None = None) -> dict[str, Any]:
        p = payload or {}
        assert self.blog_service is not None
        return await self.blog_service.list_posts(
            include_content=bool(p.get("include_content", False)),
            search=p.get("search"),
            status=p.get("status"),
            category_id=p.get("category_id"),
            category_slug=p.get("category_slug"),
            tag_id=p.get("tag_id"),
            tag_slug=p.get("tag_slug"),
            featured=p.get("featured"),
            locale=p.get("locale"),
            limit=p.get("limit"),
            offset=p.get("offset"),
        )

    async def action_get_post(self, payload: dict[str, Any] | None = None) -> dict[str, Any] | None:
        p = payload or {}
        assert self.blog_service is not None
        try:
            if p.get("slug"):
                return await self.blog_service.get_public_post_by_slug(str(p["slug"]), increment_views=False)
            return await self.blog_service.get_post(str(p.get("post_id") or p.get("id") or ""))
        except Exception:
            return None

    async def action_save_post(self, payload: dict[str, Any]) -> dict[str, Any]:
        assert self.blog_service is not None
        return await self.blog_service.save_post(payload or {})

    async def action_publish_post(self, payload: dict[str, Any]) -> dict[str, Any]:
        p = payload or {}
        assert self.blog_service is not None
        return await self.blog_service.set_post_status(str(p.get("post_id") or p.get("id") or ""), str(p.get("status") or "published"))

    async def action_delete_post(self, payload: dict[str, Any]) -> dict[str, Any]:
        p = payload or {}
        assert self.blog_service is not None
        return await self.blog_service.delete_post(str(p.get("post_id") or p.get("id") or ""))

    async def action_list_categories(self, payload: dict[str, Any] | None = None) -> list[dict[str, Any]]:
        p = payload or {}
        assert self.blog_service is not None
        return await self.blog_service.list_categories(active_only=bool(p.get("active_only", False)), with_counts=True)

    async def action_list_tags(self, payload: dict[str, Any] | None = None) -> list[dict[str, Any]]:
        assert self.blog_service is not None
        return await self.blog_service.list_tags(with_counts=True)

    async def action_list_comments(self, payload: dict[str, Any] | None = None) -> dict[str, Any]:
        p = payload or {}
        assert self.blog_service is not None
        return await self.blog_service.list_comments(
            post_id=p.get("post_id"),
            status=p.get("status"),
            limit=p.get("limit"),
            offset=p.get("offset"),
        )

    async def action_moderate_comment(self, payload: dict[str, Any]) -> dict[str, Any]:
        p = payload or {}
        assert self.blog_service is not None
        return await self.blog_service.moderate_comment(
            str(p.get("comment_id") or p.get("id") or ""),
            str(p.get("status") or "approved"),
        )


module = BlogModule()
