import json
import unittest
from contextlib import asynccontextmanager
from unittest.mock import AsyncMock, MagicMock

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from core.module.module_manager import ModuleManager
from modules.melodi_blog.config import BlogTables, MODULE_NAME, PREFIX_TABLE
from modules.melodi_blog.models import (
    BlogCategoryModel,
    BlogCommentModel,
    BlogPostModel,
    BlogPostTagModel,
    BlogTagModel,
)
from modules.melodi_blog.module import BlogModule
from modules.melodi_blog.services import (
    BlogNotFoundError,
    BlogService,
    BlogValidationError,
    BlogVetoError,
    compute_reading_time,
    sanitize_html,
)


class _InMemoryDB:
    def __init__(self) -> None:
        self.engine = create_async_engine("sqlite+aiosqlite:///:memory:", echo=False)
        self.session_factory = async_sessionmaker(self.engine, class_=AsyncSession, expire_on_commit=False)

    async def create_tables(self) -> None:
        tables = [
            BlogCategoryModel.__table__,
            BlogTagModel.__table__,
            BlogPostModel.__table__,
            BlogPostTagModel.__table__,
            BlogCommentModel.__table__,
        ]
        async with self.engine.begin() as conn:
            await conn.run_sync(lambda sc: BlogPostModel.metadata.create_all(sc, tables=tables))

    @asynccontextmanager
    async def get_session(self):
        async with self.session_factory() as session:
            yield session

    async def close(self) -> None:
        await self.engine.dispose()


class TestMelodiBlogModule(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.db = _InMemoryDB()
        await self.db.create_tables()
        self.filters: dict[str, list] = {}
        self.events: list[tuple[str, dict]] = []

        self.app = MagicMock()
        self.app.db = self.db
        self.app.server = MagicMock()
        self.app.server.app = MagicMock()
        self.app.server.app.debug = False
        self.app.event_bus = None
        self.app.hook_manager = None

        self.mod = BlogModule()
        self.mod.app = self.app
        self.mod.dirname = MODULE_NAME
        self.mod.t = lambda key, default=None, context=None: default or key

        async def _exec_filter(hook_name, payload=None):
            current = payload
            for fn in self.filters.get(hook_name, []):
                current = await fn(current)
            return current

        async def _notify_event(event_name, data=None):
            self.events.append((event_name, data))

        self.mod.execute_filter = _exec_filter
        self.mod.notify_event_listener = _notify_event
        self.service = BlogService(self.mod)
        self.mod.blog_service = self.service

    async def asyncTearDown(self):
        await self.db.close()

    def test_01_manifest_prefixes_and_no_inter_module_fks(self):
        mm = ModuleManager.__new__(ModuleManager)
        self.assertTrue(mm.is_valid_module_name("melodi_blog"))
        self.assertIn("melodi_blog", PREFIX_TABLE)
        self.assertTrue(BlogTables.POSTS.startswith(PREFIX_TABLE))

        with open("modules/melodi_blog/infos.json", encoding="utf-8") as fh:
            info = json.load(fh)
        self.assertEqual(info["depends"], ["base"])

        own_tables = {
            BlogTables.CATEGORIES,
            BlogTables.TAGS,
            BlogTables.POSTS,
            BlogTables.POST_TAGS,
            BlogTables.COMMENTS,
        }
        for model in (BlogCategoryModel, BlogTagModel, BlogPostModel, BlogPostTagModel, BlogCommentModel):
            for fk in model.__table__.foreign_keys:
                self.assertIn(fk.column.table.name, own_tables)

    def test_02_i18n_fr_en_parity(self):
        with open("modules/melodi_blog/langs/fr/messages.json", encoding="utf-8") as f_fr:
            fr = json.load(f_fr)
        with open("modules/melodi_blog/langs/en/messages.json", encoding="utf-8") as f_en:
            en = json.load(f_en)
        self.assertEqual(set(fr.keys()), set(en.keys()))
        self.assertGreater(len(fr), 20)

    def test_03_quill_html_sanitizer_and_reading_time(self):
        dirty = '<h2>Titre</h2><p>Texte <strong>gras</strong></p><script>alert(1)</script><img src="javascript:alert(2)" onerror="evil()"><a href="https://melodi.io" target="_blank">Lien</a>'
        clean = sanitize_html(dirty)
        self.assertIn("<h2>Titre</h2>", clean)
        self.assertIn("<strong>gras</strong>", clean)
        self.assertNotIn("<script>", clean)
        self.assertNotIn("alert(1)", clean)
        self.assertNotIn("onerror", clean)
        self.assertNotIn("javascript:", clean)
        self.assertIn('rel="noopener noreferrer"', clean)
        self.assertEqual(compute_reading_time("<p>" + ("mot " * 450) + "</p>"), 3)

    async def test_04_module_load_rbac_nav_and_optional_integrations(self):
        mod = BlogModule()
        mod.app = self.app
        mod.api_router = MagicMock()
        mod.api_admin_router = MagicMock()
        mod.admin_router = MagicMock()
        mod.add_action = MagicMock()
        mod.register_navigation = MagicMock()
        mod.integration_with_module = AsyncMock()

        await mod.load()

        self.assertEqual(mod.integration_with_module.await_count, 4)
        nav_kwargs = mod.register_navigation.call_args.kwargs
        self.assertEqual(nav_kwargs["required_permission"], "melodi_blog.blog:read")
        for child in nav_kwargs["children"]:
            self.assertIn("required_permission", child)

    async def test_05_posts_lifecycle_headless_public_api_and_comments(self):
        cat = await self.service.save_category({"name": "Actualités Tech"})
        post = await self.service.save_post(
            {
                "title": "Lancement de MELODI 2.0",
                "content_html": "<p>Contenu riche <em>Quill.js</em></p><script>bad()</script>",
                "category_id": cat["id"],
                "tag_names": ["ERP", "Release"],
                "status": "draft",
            }
        )
        self.assertEqual(post["slug"], "lancement-de-melodi-2-0")
        self.assertNotIn("<script>", post["content_html"])
        self.assertEqual(len(post["tags"]), 2)

        # Un brouillon n'est pas accessible via l'endpoint public Headless
        with self.assertRaises(BlogNotFoundError):
            await self.service.get_public_post_by_slug(post["slug"])

        # Publication
        pub = await self.service.set_post_status(post["id"], "published")
        self.assertEqual(pub["status"], "published")
        self.assertIsNotNone(pub["published_at"])

        # Lecture publique + incrément de vues
        public_post = await self.service.get_public_post_by_slug(post["slug"])
        self.assertEqual(public_post["view_count"], 1)

        # Commentaire public -> statut pending, puis approbation
        comment = await self.service.create_comment(
            {"post_slug": post["slug"], "author_name": "Alice", "content": "Super article !"},
            is_public=True,
        )
        self.assertEqual(comment["status"], "pending")
        approved = await self.service.moderate_comment(comment["id"], "approved")
        self.assertEqual(approved["status"], "approved")

        public_post2 = await self.service.get_public_post_by_slug(post["slug"], increment_views=False)
        self.assertEqual(len(public_post2["comments"]), 1)

    async def test_06_before_delete_filter_veto(self):
        post = await self.service.save_post({"title": "Protégé", "content_html": "<p>Test</p>"})

        async def veto_hook(payload):
            payload["allowed"] = False
            payload["reason"] = "Référencé par une campagne."
            return payload

        self.filters["post.before_delete"] = [veto_hook]
        with self.assertRaises(BlogVetoError):
            await self.service.delete_post(post["id"])

        # L'article existe toujours
        still_here = await self.service.get_post(post["id"])
        self.assertEqual(still_here["id"], post["id"])


if __name__ == "__main__":
    unittest.main()
