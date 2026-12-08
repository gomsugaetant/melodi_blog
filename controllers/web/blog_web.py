from __future__ import annotations

from base.components import admin_layout
from core.page_builder import Component, Page
from core.routing import Request, Response
from core.routing.decorator import require_permission


class BlogWebController:
    """Contrôleur Web SPA pour MELODI Blog (/admin/melodi_blog/). Zéro requête DB."""

    @staticmethod
    @require_permission("melodi_blog.blog:read")
    async def index(request: Request, response: Response):
        content = Component(module_name="melodi_blog", name="blog_shell")
        content.add_template("spa/blog_shell.html")
        page = Page("MELODI Blog", admin_layout(content))
        return await response.render_page(page)
