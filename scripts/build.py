#!/usr/bin/env python3
"""Static blog generator for GitHub Pages (outputs to docs/)."""

from __future__ import annotations

import html
import json
import re
import shutil
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE_CONFIG_PATH = ROOT / "site.json"
CONTENT_POSTS_DIR = ROOT / "content" / "posts"
CONTENT_IMAGES_DIR = ROOT / "content" / "images"
DOCS_DIR = ROOT / "docs"


def load_site_config() -> dict:
    with SITE_CONFIG_PATH.open("r", encoding="utf-8") as f:
        return json.load(f)


def parse_frontmatter(raw: str) -> tuple[dict, str]:
    """Parse simple YAML-like frontmatter without external dependencies."""
    if not raw.startswith("---"):
        return {}, raw

    parts = raw.split("---", 2)
    if len(parts) < 3:
        return {}, raw

    meta: dict = {}
    for line in parts[1].strip().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or ":" not in line:
            continue
        key, value = line.split(":", 1)
        key = key.strip()
        value = value.strip()
        if value.startswith("[") and value.endswith("]"):
            items = [v.strip().strip("\"'") for v in value[1:-1].split(",") if v.strip()]
            meta[key] = items
        else:
            meta[key] = value.strip("\"'")
    return meta, parts[2].lstrip("\r\n")


def format_inline(text: str, asset_prefix: str) -> str:
    """Convert inline markdown (links, bold, italic, inline code) to HTML."""
    escaped = html.escape(text)

    # Inline images: ![alt](src)
    def repl_img(match: re.Match) -> str:
        alt = match.group(1)
        src = match.group(2)
        resolved = resolve_asset(src, asset_prefix)
        return (
            f'<figure class="post-figure">'
            f'<img src="{html.escape(resolved)}" alt="{alt}" loading="lazy" />'
            f"{f'<figcaption>{alt}</figcaption>' if alt else ''}"
            f"</figure>"
        )

    escaped = re.sub(r"!\[([^\]]*)\]\(([^)]+)\)", repl_img, escaped)

    # CTA button syntax: [CTA:text](url)
    def repl_cta(match: re.Match) -> str:
        label = match.group(1)
        url = match.group(2)
        return (
            f'<div class="cta-box">'
            f'<a class="cta-button" href="{url}" target="_blank" rel="noopener noreferrer sponsored">'
            f"{label} →</a>"
            f"</div>"
        )

    escaped = re.sub(r"\[CTA:([^\]]+)\]\(([^)]+)\)", repl_cta, escaped)

    # Standard links: [text](url)
    escaped = re.sub(
        r"\[([^\]]+)\]\(([^)]+)\)",
        r'<a href="\2" target="_blank" rel="noopener noreferrer sponsored">\1</a>',
        escaped,
    )

    # Bold & highlight
    escaped = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", escaped)
    escaped = re.sub(r"==([^=]+)==", r"<mark>\1</mark>", escaped)
    escaped = re.sub(r"\*([^*]+)\*", r"<em>\1</em>", escaped)
    return escaped


def resolve_asset(src: str, asset_prefix: str) -> str:
    if src.startswith(("http://", "https://", "/")):
        return src
    clean = src.lstrip("./")
    if clean.startswith("images/"):
        return f"{asset_prefix}/assets/{clean}"
    return f"{asset_prefix}/assets/images/{clean}"


def markdown_to_html(body: str, asset_prefix: str) -> str:
    """Convert clean markdown blocks into semantic HTML."""
    lines = body.splitlines()
    blocks: list[str] = []
    paragraph_buf: list[str] = []
    list_buf: list[str] = []
    quote_buf: list[str] = []

    def flush_paragraph() -> None:
        if paragraph_buf:
            joined = "<br />\n".join(format_inline(ln, asset_prefix) for ln in paragraph_buf)
            # If the paragraph is purely a figure or cta-box, unwrap <p>
            stripped = joined.strip()
            if stripped.startswith(("<figure ", '<div class="cta-box">')) and stripped.endswith(("</figure>", "</div>")):
                blocks.append(stripped)
            else:
                blocks.append(f"<p>{joined}</p>")
            paragraph_buf.clear()

    def flush_list() -> None:
        if list_buf:
            items = "".join(f"<li>{format_inline(item, asset_prefix)}</li>" for item in list_buf)
            blocks.append(f"<ul>{items}</ul>")
            list_buf.clear()

    def flush_quote() -> None:
        if quote_buf:
            joined = "<br />\n".join(format_inline(ln, asset_prefix) for ln in quote_buf)
            blocks.append(f"<blockquote>{joined}</blockquote>")
            quote_buf.clear()

    for raw_line in lines:
        line = raw_line.rstrip()
        stripped = line.strip()

        if not stripped:
            flush_paragraph()
            flush_list()
            flush_quote()
            continue

        if stripped == "---":
            flush_paragraph()
            flush_list()
            flush_quote()
            blocks.append("<hr />")
            continue

        if stripped.startswith("### "):
            flush_paragraph()
            flush_list()
            flush_quote()
            blocks.append(f"<h3>{format_inline(stripped[4:], asset_prefix)}</h3>")
            continue

        if stripped.startswith("## "):
            flush_paragraph()
            flush_list()
            flush_quote()
            blocks.append(f"<h2>{format_inline(stripped[3:], asset_prefix)}</h2>")
            continue

        if stripped.startswith("> "):
            flush_paragraph()
            flush_list()
            quote_buf.append(stripped[2:])
            continue

        if stripped.startswith("- "):
            flush_paragraph()
            flush_quote()
            list_buf.append(stripped[2:])
            continue

        flush_list()
        flush_quote()
        paragraph_buf.append(stripped)

    flush_paragraph()
    flush_list()
    flush_quote()
    return "\n".join(blocks)


def write_stylesheet(assets_dir: Path) -> None:
    css = """
:root {
  --bg: #fdfaf6;
  --surface: #ffffff;
  --text: #2c2c2c;
  --muted: #6e675f;
  --border: #eee5da;
  --accent: #e05a36;
  --accent-soft: #fff2ec;
  --mint: #247261;
  --mint-soft: #eef8f5;
  --amber: #8d5b13;
  --amber-soft: #fff9eb;
}

* { box-sizing: border-box; }

body {
  margin: 0;
  background: var(--bg);
  color: var(--text);
  font-family: -apple-system, BlinkMacSystemFont, "Apple SD Gothic Neo", "Pretendard", "Noto Sans KR", sans-serif;
  line-height: 1.8;
  -webkit-font-smoothing: antialiased;
}

a {
  color: #0056d6;
  text-decoration: none;
}
a:hover { text-decoration: underline; }

.container {
  max-width: 760px;
  margin: 0 auto;
  padding: 0 20px;
}

.site-header {
  background: var(--surface);
  border-bottom: 1px solid var(--border);
  padding: 22px 0;
  margin-bottom: 32px;
}

.site-title {
  margin: 0;
  font-size: 22px;
  font-weight: 800;
}
.site-title a {
  color: var(--text);
  text-decoration: none;
}

.site-subtitle {
  margin: 4px 0 0;
  font-size: 14px;
  color: var(--muted);
}

.post-list {
  display: grid;
  gap: 18px;
}

.post-card {
  display: block;
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: 16px;
  padding: 24px;
  color: inherit;
  transition: transform 0.12s ease, box-shadow 0.12s ease;
}
.post-card:hover {
  text-decoration: none;
  transform: translateY(-2px);
  box-shadow: 0 8px 24px rgba(0, 0, 0, 0.05);
}

.post-meta {
  display: flex;
  align-items: center;
  gap: 10px;
  font-size: 13px;
  color: var(--muted);
  margin-bottom: 8px;
}

.badge {
  display: inline-block;
  padding: 2px 10px;
  border-radius: 999px;
  background: var(--accent-soft);
  color: var(--accent);
  font-weight: 700;
  font-size: 12px;
}

.post-card h2 {
  margin: 0 0 8px;
  font-size: 20px;
  line-height: 1.45;
  color: var(--text);
}

.post-card p {
  margin: 0;
  font-size: 15px;
  color: var(--muted);
}

.article-wrap {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: 18px;
  padding: 36px 32px;
  box-shadow: 0 4px 20px rgba(0, 0, 0, 0.03);
}

.article-header {
  margin-bottom: 24px;
  padding-bottom: 18px;
  border-bottom: 1px solid var(--border);
}

.article-header h1 {
  margin: 8px 0 0;
  font-size: 26px;
  line-height: 1.4;
}

.disclosure {
  background: var(--amber-soft);
  border: 1px solid #f2dc9b;
  border-radius: 10px;
  padding: 12px 16px;
  font-size: 13.5px;
  color: #5c4920;
  margin-bottom: 24px;
}

.article-body p {
  margin: 0 0 18px;
  font-size: 16.5px;
  line-height: 1.9;
}

.article-body h2 {
  font-size: 21px;
  color: var(--accent);
  border-left: 5px solid #ff8a65;
  background: var(--accent-soft);
  padding: 6px 14px;
  margin: 34px 0 14px;
  border-radius: 0 8px 8px 0;
}

.article-body h3 {
  font-size: 18.5px;
  color: var(--mint);
  border-left: 4px solid #4db69c;
  background: var(--mint-soft);
  padding: 5px 12px;
  margin: 30px 0 12px;
  border-radius: 0 8px 8px 0;
}

.article-body mark {
  background: #fff1bf;
  padding: 2px 5px;
  border-radius: 4px;
}

.article-body blockquote {
  margin: 20px 0;
  padding: 14px 18px;
  background: #f5f9ff;
  border-left: 4px solid #75b4f5;
  color: #385c82;
  border-radius: 0 10px 10px 0;
  font-size: 14.5px;
}

.article-body ul {
  margin: 0 0 20px;
  padding-left: 20px;
}

.article-body li {
  margin-bottom: 8px;
  font-size: 16px;
}

.article-body hr {
  border: none;
  border-top: 1px solid var(--border);
  margin: 28px 0;
}

.post-figure {
  margin: 22px 0;
  text-align: center;
}

.post-figure img {
  max-width: 100%;
  border-radius: 12px;
  border: 1px solid var(--border);
}

.post-figure figcaption {
  margin-top: 6px;
  font-size: 13px;
  color: var(--muted);
}

.cta-box {
  margin: 26px 0;
  padding: 20px;
  background: var(--accent-soft);
  border: 2px solid #ff9b78;
  border-radius: 14px;
  text-align: center;
}

.cta-button {
  display: inline-block;
  background: var(--accent);
  color: #ffffff !important;
  font-weight: 700;
  font-size: 16px;
  padding: 13px 24px;
  border-radius: 10px;
  text-decoration: none !important;
}
.cta-button:hover {
  opacity: 0.92;
}

.tags {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-top: 24px;
}

.tag {
  font-size: 13px;
  color: var(--muted);
  background: #f4efe8;
  padding: 4px 10px;
  border-radius: 999px;
}

.back-link {
  display: inline-block;
  margin-top: 24px;
  font-size: 14px;
  font-weight: 600;
  color: var(--muted);
}

.site-footer {
  text-align: center;
  padding: 36px 20px 48px;
  font-size: 13px;
  color: var(--muted);
}

@media (max-width: 600px) {
  .article-wrap { padding: 24px 18px; }
  .article-header h1 { font-size: 22px; }
}
""".strip()
    (assets_dir / "style.css").write_text(css + "\n", encoding="utf-8")


def render_verification_meta(site: dict) -> str:
    """Render optional search-engine verification meta tags."""
    tags: list[str] = []
    google_code = site.get("google_site_verification", "").strip()
    naver_code = site.get("naver_site_verification", "").strip()
    if google_code:
        tags.append(f'  <meta name="google-site-verification" content="{html.escape(google_code)}" />')
    if naver_code:
        tags.append(f'  <meta name="naver-site-verification" content="{html.escape(naver_code)}" />')
    return "\n".join(tags)


def render_post_page(site: dict, post: dict) -> str:
    title = html.escape(post["title"])
    site_title = html.escape(site["title"])
    desc = html.escape(post["summary"])
    disclosure = html.escape(site["disclosure"])
    category = html.escape(post["category"])
    date = html.escape(post["date"])
    tags_html = "".join(f'<span class="tag">#{html.escape(t)}</span>' for t in post["tags"])
    verify_meta = render_verification_meta(site)

    return f"""<!DOCTYPE html>
<html lang="{html.escape(site.get('language', 'ko'))}">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{title} | {site_title}</title>
  <meta name="description" content="{desc}" />
{verify_meta}
  <meta property="og:type" content="article" />
  <meta property="og:title" content="{title}" />
  <meta property="og:description" content="{desc}" />
  <link rel="stylesheet" href="../../assets/style.css" />
</head>
<body>
  <header class="site-header">
    <div class="container">
      <p class="site-title"><a href="../../index.html">{site_title}</a></p>
      <p class="site-subtitle">{html.escape(site['subtitle'])}</p>
    </div>
  </header>

  <main class="container">
    <article class="article-wrap">
      <div class="disclosure">※ {disclosure}</div>

      <header class="article-header">
        <div class="post-meta">
          <span class="badge">{category}</span>
          <time datetime="{date}">{date}</time>
        </div>
        <h1>{title}</h1>
      </header>

      <div class="article-body">
        {post['body_html']}
      </div>

      {f'<div class="tags">{tags_html}</div>' if tags_html else ''}

      <hr />
      <div class="disclosure" style="margin-bottom: 0;">※ {disclosure}</div>
    </article>

    <a class="back-link" href="../../index.html">← 전체 글 목록으로</a>
  </main>

  <footer class="site-footer">
    © {datetime.now().year} {site_title}
  </footer>
</body>
</html>
"""


def render_index_page(site: dict, posts: list[dict]) -> str:
    site_title = html.escape(site["title"])
    verify_meta = render_verification_meta(site)
    cards = []
    for post in posts:
        cards.append(
            f"""<a class="post-card" href="posts/{html.escape(post['slug'])}/index.html">
      <div class="post-meta">
        <span class="badge">{html.escape(post['category'])}</span>
        <time datetime="{html.escape(post['date'])}">{html.escape(post['date'])}</time>
      </div>
      <h2>{html.escape(post['title'])}</h2>
      <p>{html.escape(post['summary'])}</p>
    </a>"""
        )

    cards_html = "\n    ".join(cards) if cards else "<p>아직 등록된 글이 없습니다.</p>"
    return f"""<!DOCTYPE html>
<html lang="{html.escape(site.get('language', 'ko'))}">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{site_title}</title>
  <meta name="description" content="{html.escape(site['description'])}" />
{verify_meta}
  <meta property="og:type" content="website" />
  <meta property="og:title" content="{site_title}" />
  <meta property="og:description" content="{html.escape(site['description'])}" />
  <link rel="stylesheet" href="assets/style.css" />
</head>
<body>
  <header class="site-header">
    <div class="container">
      <h1 class="site-title"><a href="index.html">{site_title}</a></h1>
      <p class="site-subtitle">{html.escape(site['subtitle'])}</p>
    </div>
  </header>

  <main class="container">
    <section class="post-list">
      {cards_html}
    </section>
  </main>

  <footer class="site-footer">
    © {datetime.now().year} {site_title}
  </footer>
</body>
</html>
"""


def write_seo_files(site: dict, posts: list[dict]) -> None:
    base_url = site.get("base_url", "").rstrip("/")
    robots_lines = ["User-agent: *", "Allow: /"]
    if base_url:
        robots_lines.append(f"Sitemap: {base_url}/sitemap.xml")
    (DOCS_DIR / "robots.txt").write_text("\n".join(robots_lines) + "\n", encoding="utf-8")

    if not base_url:
        return

    urls = [f"  <url><loc>{html.escape(base_url)}/</loc></url>"]
    for post in posts:
        urls.append(
            f"  <url><loc>{html.escape(base_url)}/posts/{html.escape(post['slug'])}/</loc>"
            f"<lastmod>{html.escape(post['date'])}</lastmod></url>"
        )
    sitemap = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + "\n".join(urls)
        + "\n</urlset>\n"
    )
    (DOCS_DIR / "sitemap.xml").write_text(sitemap, encoding="utf-8")


def build() -> None:
    site = load_site_config()

    if DOCS_DIR.exists():
        shutil.rmtree(DOCS_DIR)
    assets_dir = DOCS_DIR / "assets"
    assets_dir.mkdir(parents=True, exist_ok=True)
    (DOCS_DIR / ".nojekyll").write_text("", encoding="utf-8")

    write_stylesheet(assets_dir)

    if CONTENT_IMAGES_DIR.exists():
        shutil.copytree(CONTENT_IMAGES_DIR, assets_dir / "images", dirs_exist_ok=True)

    posts: list[dict] = []
    if CONTENT_POSTS_DIR.exists():
        for md_path in sorted(CONTENT_POSTS_DIR.glob("*.md")):
            raw = md_path.read_text(encoding="utf-8")
            meta, body = parse_frontmatter(raw)
            slug = meta.get("slug") or md_path.stem
            post = {
                "slug": slug,
                "title": meta.get("title", slug),
                "date": meta.get("date", datetime.now().strftime("%Y-%m-%d")),
                "category": meta.get("category", "육아템"),
                "summary": meta.get("summary", ""),
                "tags": meta.get("tags", []),
                "body_html": markdown_to_html(body, "../.."),
            }
            posts.append(post)

            post_dir = DOCS_DIR / "posts" / slug
            post_dir.mkdir(parents=True, exist_ok=True)
            (post_dir / "index.html").write_text(render_post_page(site, post), encoding="utf-8")

    posts.sort(key=lambda p: p["date"], reverse=True)
    (DOCS_DIR / "index.html").write_text(render_index_page(site, posts), encoding="utf-8")
    write_seo_files(site, posts)
    print(f"Built {len(posts)} post(s) into {DOCS_DIR}")


if __name__ == "__main__":
    build()
