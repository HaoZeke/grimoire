"""Post-process the rendered Grimoire static archive with public discovery metadata."""

from __future__ import annotations

import argparse
import html as html_lib
import json
import re
import shutil
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SITE_URL = "https://grimoire.science"
SITE_NAME = "Grimoire"
DEFAULT_DESCRIPTION = (
    "Historical archive of code, Linux, Jupyter, and chemical engineering notes "
    "by Rohit Goswami."
)
OG_IMAGE_URL = f"{SITE_URL}/og-card.png"
OG_IMAGE_ALT = "Grimoire historical code and chemical engineering archive preview card"
ROBOTS_TEXT = (
    "User-agent: *\n"
    "Content-Signal: ai-train=yes, search=yes, ai-input=yes\n"
    "Allow: /\n\n"
    f"Sitemap: {SITE_URL}/sitemap.xml\n"
)

_HTML_TAG_RE = re.compile(r"<html\b([^>]*)>", re.IGNORECASE)
_TITLE_RE = re.compile(r"<title>(.*?)</title>", re.IGNORECASE | re.DOTALL)
_DESC_RE = re.compile(
    r'<meta\s+name=["\']description["\']\s+content=["\']([^"\']*)["\']\s*/?>',
    re.IGNORECASE,
)
_HEAD_CLOSE_RE = re.compile(r"</head>", re.IGNORECASE)
_H1_RE = re.compile(r"<h1\b([^>]*)>(.*?)</h1>", re.IGNORECASE | re.DOTALL)
_HEADER_H1_RE = re.compile(
    r'(<header\s+class="header gridHead headContent">)\s*<h1>(.*?)</h1>\s*(</header>)',
    re.IGNORECASE | re.DOTALL,
)
_CANONICAL_RE = re.compile(r'<link\s+rel=["\']canonical["\']', re.IGNORECASE)
_INLINE_ANTICS_RE = re.compile(
    r"<script>\s*window\.antics\s*=\s*window\.antics\|\|\{.*?</script>",
    re.IGNORECASE | re.DOTALL,
)
_SOTA_HEAD_TAGS = (
    '<meta name="color-scheme" content="light">'
    '<link rel="stylesheet" href="/css/sota-fonts.css">'
    f'<link rel="alternate" type="text/markdown" title="LLMs Index" href="{SITE_URL}/llms.txt">'
    f'<link rel="describedby" type="text/markdown" href="{SITE_URL}/llms.txt">'
    '<link rel="https://agentskills.io/rel/index" type="application/json" href="/.well-known/agent-skills/index.json">'
    '<script defer src="/js/sota-agent.js"></script>'
)
_SITEMAP_NS = "http://www.sitemaps.org/schemas/sitemap/0.9"


def canonical_url_for(rel_posix: str) -> str:
    """Compute the canonical URL for an HTML file relative to the archive root."""
    rel = rel_posix.lstrip("/")
    if rel == "index.html":
        return f"{SITE_URL}/"
    if rel.endswith("/index.html"):
        prefix = rel[: -len("index.html")]
        return f"{SITE_URL}/{prefix}"
    return f"{SITE_URL}/{rel}"


def _clean_text(raw: str) -> str:
    plain = re.sub(r"<[^>]+>", "", html_lib.unescape(raw))
    return re.sub(r"\s+", " ", plain).strip()


def _page_kind(rel_posix: str) -> str:
    rel = rel_posix.lstrip("/")
    if rel == "index.html":
        return "website"
    if rel.startswith("topics/") or rel.startswith("tag-index/"):
        return "collection"
    return "article"


def _build_json_ld(kind: str, title: str, description: str, canonical: str) -> str:
    author = {
        "@type": "Person",
        "name": "Rohit Goswami",
        "url": "https://rgoswami.me/",
        "sameAs": ["https://orcid.org/0000-0002-2393-8056"],
    }
    if kind == "website":
        data: dict[str, object] = {
            "@context": "https://schema.org",
            "@type": "WebSite",
            "name": SITE_NAME,
            "description": description,
            "url": canonical,
            "author": author,
            "sameAs": ["https://github.com/HaoZeke/grimoire"],
        }
    elif kind == "collection":
        data = {
            "@context": "https://schema.org",
            "@type": "CollectionPage",
            "name": title,
            "description": description,
            "url": canonical,
            "isPartOf": {"@type": "WebSite", "name": SITE_NAME, "url": f"{SITE_URL}/"},
            "author": author,
        }
    else:
        data = {
            "@context": "https://schema.org",
            "@type": "Article",
            "headline": title.removesuffix(" - Grimoire").strip() or title,
            "description": description,
            "url": canonical,
            "image": OG_IMAGE_URL,
            "isPartOf": {"@type": "WebSite", "name": SITE_NAME, "url": f"{SITE_URL}/"},
            "author": author,
        }
    return json.dumps(data, separators=(",", ":"))


def enhance_html(content: str, rel_posix: str) -> str:
    """Idempotently add language, canonical, OG/Twitter, JSON-LD, and single-H1 fixes."""
    match = _HTML_TAG_RE.search(content)
    if match and "lang=" not in match.group(1).lower():
        attrs = match.group(1)
        replacement = f'<html lang="en"{attrs}>'
        content = content[: match.start()] + replacement + content[match.end() :]

    if len(_H1_RE.findall(content)) > 1:
        content = _HEADER_H1_RE.sub(
            r'\1<p class="site-title" '
            r'style="font-size:2em;font-weight:700;margin:.67em 0">\2</p>\3',
            content,
            count=1,
        )

    if len(_H1_RE.findall(content)) > 1:
        seen_h1 = 0

        def _demote_extra_h1(m: re.Match[str]) -> str:
            nonlocal seen_h1
            seen_h1 += 1
            if seen_h1 == 1:
                return m.group(0)
            return f"<h2{m.group(1)}>{m.group(2)}</h2>"

        content = _H1_RE.sub(_demote_extra_h1, content)

    content = _INLINE_ANTICS_RE.sub("", content)

    head_match = _HEAD_CLOSE_RE.search(content)
    if not head_match:
        raise ValueError(f"{rel_posix}: missing </head>")

    extra_blocks: list[str] = []
    if 'name="color-scheme"' not in content:
        extra_blocks.append(_SOTA_HEAD_TAGS)

    if not _CANONICAL_RE.search(content):
        title_match = _TITLE_RE.search(content)
        title = _clean_text(title_match.group(1)) if title_match else SITE_NAME
        desc_match = _DESC_RE.search(content)
        description = (
            _clean_text(desc_match.group(1))
            if desc_match and _clean_text(desc_match.group(1))
            else DEFAULT_DESCRIPTION
        )
        canonical = canonical_url_for(rel_posix)
        kind = _page_kind(rel_posix)
        og_type = "article" if kind == "article" else "website"
        json_ld = _build_json_ld(kind, title, description, canonical)

        esc_title = html_lib.escape(title, quote=True)
        esc_desc = html_lib.escape(description, quote=True)
        esc_url = html_lib.escape(canonical, quote=True)
        esc_img = html_lib.escape(OG_IMAGE_URL, quote=True)
        esc_alt = html_lib.escape(OG_IMAGE_ALT, quote=True)

        extra_blocks.append(
            f'<link rel="canonical" href="{esc_url}">'
            f'<meta property="og:type" content="{og_type}">'
            f'<meta property="og:site_name" content="{SITE_NAME}">'
            f'<meta property="og:title" content="{esc_title}">'
            f'<meta property="og:description" content="{esc_desc}">'
            f'<meta property="og:url" content="{esc_url}">'
            f'<meta property="og:image" content="{esc_img}">'
            '<meta property="og:image:width" content="1200">'
            '<meta property="og:image:height" content="630">'
            f'<meta property="og:image:alt" content="{esc_alt}">'
            '<meta name="twitter:card" content="summary_large_image">'
            f'<meta name="twitter:title" content="{esc_title}">'
            f'<meta name="twitter:description" content="{esc_desc}">'
            f'<meta name="twitter:image" content="{esc_img}">'
            f'<meta name="twitter:image:alt" content="{esc_alt}">'
            f'<script type="application/ld+json">{json_ld}</script>'
        )

    if not extra_blocks:
        return content

    return (
        content[: head_match.start()]
        + "".join(extra_blocks)
        + content[head_match.start() :]
    )


def write_sitemap(archive_dir: Path) -> list[str]:
    """Generate sitemap.xml with canonical URLs matching every archived HTML route."""
    urls: list[str] = []
    for path in sorted(archive_dir.rglob("*.html")):
        rel = path.relative_to(archive_dir).as_posix()
        urls.append(canonical_url_for(rel))
    urlset = ET.Element("urlset", xmlns=_SITEMAP_NS)
    for loc in urls:
        url_el = ET.SubElement(urlset, "url")
        loc_el = ET.SubElement(url_el, "loc")
        loc_el.text = loc
    xml_bytes = ET.tostring(urlset, encoding="utf-8", xml_declaration=True)
    (archive_dir / "sitemap.xml").write_bytes(xml_bytes + b"\n")
    return urls


def enhance_archive(
    archive_dir: Path,
    manifest_src: Path | None = None,
    og_card_src: Path | None = None,
) -> dict[str, int]:
    """Apply metadata, crawler routes, and preview card to a rendered archive."""
    manifest_path = manifest_src or (ROOT / "src" / "llms.txt")
    og_path = og_card_src or (ROOT / "src" / "assets" / "static" / "og-card.png")

    html_count = 0
    for path in sorted(archive_dir.rglob("*.html")):
        rel = path.relative_to(archive_dir).as_posix()
        updated = enhance_html(path.read_text(encoding="utf-8"), rel)
        path.write_text(updated, encoding="utf-8")
        html_count += 1

    (archive_dir / "robots.txt").write_text(ROBOTS_TEXT, encoding="utf-8")
    urls = write_sitemap(archive_dir)
    if manifest_path.is_file():
        shutil.copy2(manifest_path, archive_dir / "llms.txt")
    if og_path.is_file():
        shutil.copy2(og_path, archive_dir / "og-card.png")
    sota_root = ROOT / "src" / "sota_root"
    if sota_root.is_dir():
        for src in sorted(sota_root.rglob("*")):
            if src.is_file():
                dst = archive_dir / src.relative_to(sota_root)
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, dst)
    return {"html_files": html_count, "sitemap_urls": len(urls)}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Enhance a rendered Grimoire archive with discovery metadata."
    )
    parser.add_argument("archive_dir", type=Path)
    parser.add_argument("--manifest-src", type=Path, default=None)
    parser.add_argument("--og-card-src", type=Path, default=None)
    args = parser.parse_args(argv)
    summary = enhance_archive(args.archive_dir, args.manifest_src, args.og_card_src)
    print(
        f"Enhanced {summary['html_files']} HTML files and "
        f"{summary['sitemap_urls']} sitemap URLs in {args.archive_dir}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
