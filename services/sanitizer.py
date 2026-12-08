"""
modules/melodi_blog/services/sanitizer.py
=========================================
Assainissement HTML pur Python (zéro dépendance externe) pour les contenus produits par Quill.js,
génération de slugs URL-safe et calcul du temps de lecture.
"""
from __future__ import annotations

import html
import math
import re
import unicodedata
from html.parser import HTMLParser

from modules.melodi_blog.config import BlogConfig

ALLOWED_TAGS: frozenset[str] = frozenset(
    {
        "p",
        "br",
        "hr",
        "h1",
        "h2",
        "h3",
        "h4",
        "h5",
        "h6",
        "strong",
        "b",
        "em",
        "i",
        "u",
        "s",
        "sub",
        "sup",
        "blockquote",
        "pre",
        "code",
        "ul",
        "ol",
        "li",
        "a",
        "img",
        "span",
        "div",
        "figure",
        "figcaption",
    }
)

VOID_TAGS: frozenset[str] = frozenset({"br", "hr", "img"})

DROP_CONTENT_TAGS: frozenset[str] = frozenset({"script", "style", "iframe", "object", "embed", "noscript"})

ALLOWED_ATTRS: dict[str, frozenset[str]] = {
    "a": frozenset({"href", "title", "target", "rel", "class"}),
    "img": frozenset({"src", "alt", "title", "width", "height", "class"}),
    "*": frozenset({"class"}),
}

SAFE_URL_SCHEMES = ("http://", "https://", "mailto:", "/", "#")


def _is_safe_url(value: str) -> bool:
    clean = value.strip()
    if not clean:
        return False
    lower = re.sub(r"[\x00-\x20]+", "", clean).lower()
    if lower.startswith(("javascript:", "vbscript:", "data:text/html")):
        return False
    if lower.startswith("data:image/"):
        return True
    return lower.startswith(SAFE_URL_SCHEMES)


class _QuillHTMLSanitizer(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self._drop_depth = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        t = tag.lower()
        if t in DROP_CONTENT_TAGS:
            self._drop_depth += 1
            return
        if self._drop_depth > 0 or t not in ALLOWED_TAGS:
            return

        allowed = ALLOWED_ATTRS.get(t, frozenset()) | ALLOWED_ATTRS["*"]
        clean_attrs: list[str] = []
        has_target_blank = False
        has_rel = False

        for attr_name, attr_val in attrs:
            name = (attr_name or "").lower().strip()
            if not name or name.startswith("on") or name not in allowed:
                continue
            val = (attr_val or "").strip()
            if name in ("href", "src") and not _is_safe_url(val):
                continue
            if name == "target" and val == "_blank":
                has_target_blank = True
            if name == "rel":
                has_rel = True
            clean_attrs.append(f'{name}="{html.escape(val, quote=True)}"')

        if t == "a" and has_target_blank and not has_rel:
            clean_attrs.append('rel="noopener noreferrer"')

        attr_str = f" {' '.join(clean_attrs)}" if clean_attrs else ""
        self.parts.append(f"<{t}{attr_str}>")

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t in DROP_CONTENT_TAGS:
            if self._drop_depth > 0:
                self._drop_depth -= 1
            return
        if self._drop_depth > 0 or t not in ALLOWED_TAGS or t in VOID_TAGS:
            return
        self.parts.append(f"</{t}>")

    def handle_data(self, data: str) -> None:
        if self._drop_depth > 0:
            return
        self.parts.append(html.escape(data, quote=False))


def sanitize_html(raw_html: str | None) -> str:
    """Assainit un fragment HTML issu de Quill.js contre XSS."""
    if not raw_html:
        return ""
    parser = _QuillHTMLSanitizer()
    parser.feed(str(raw_html))
    parser.close()
    return "".join(parser.parts).strip()


def strip_html(raw_html: str | None) -> str:
    """Extrait le texte brut d'un fragment HTML."""
    if not raw_html:
        return ""
    text = re.sub(r"<[^>]+>", " ", str(raw_html))
    text = html.unescape(text)
    return re.sub(r"\s+", " ", text).strip()


def compute_reading_time(raw_html: str | None) -> int:
    """Estime le temps de lecture en minutes (minimum 1 min)."""
    text = strip_html(raw_html)
    words = len(text.split()) if text else 0
    return max(1, int(math.ceil(words / max(1, BlogConfig.WORDS_PER_MINUTE))))


def slugify(value: str | None, fallback: str = "article") -> str:
    """Génère un slug ASCII URL-safe en minuscules."""
    raw = str(value or "").strip()
    if not raw:
        return fallback
    normalized = unicodedata.normalize("NFKD", raw).encode("ascii", "ignore").decode("ascii")
    slug = re.sub(r"[^a-zA-Z0-9]+", "-", normalized).strip("-").lower()
    slug = re.sub(r"-{2,}", "-", slug)
    return slug[:240] or fallback
