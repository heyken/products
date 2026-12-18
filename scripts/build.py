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
NAVER_TOOLS_DIR = ROOT / "naver-tools"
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
            f"</figure>"
        )

    escaped = re.sub(r"!\[([^\]]*)\]\(([^)]+)\)", repl_img, escaped)

    # CTA link syntax: [CTA:text](url)
    def repl_cta(match: re.Match) -> str:
        label = match.group(1)
        url = match.group(2)
        return (
            f'<div class="cta-box">'
            f'<a class="cta-link" href="{url}" target="_blank" rel="noopener noreferrer sponsored">'
            f'<span class="cta-label">{label}</span>'
            f'<span class="cta-arrow">쿠팡에서 보기 ↗</span>'
            f"</a>"
            f"</div>"
        )

    escaped = re.sub(r"\[CTA:([^\]]+)\]\(([^)]+)\)", repl_cta, escaped)

    # Internal product recommendation: [내부:표시 문구](post-slug)
    escaped = re.sub(
        r"\[내부:([^\]]+)\]\(([a-z0-9-]+)\)",
        lambda match: (
            f'<a class="related-product-link" '
            f'href="{asset_prefix}/posts/{match.group(2)}/index.html">'
            f'{match.group(1)}<span class="related-product-arrow" aria-hidden="true"> ↗</span></a>'
        ),
        escaped,
    )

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
  --bg: #ffffff;
  --text: #222222;
  --muted: #767676;
  --border: #eeeeee;
  --soft: #f8f8f7;
  --link: #1a5fb4;
}

* { box-sizing: border-box; }

body {
  margin: 0;
  background: var(--bg);
  color: var(--text);
  font-family: -apple-system, BlinkMacSystemFont, "Apple SD Gothic Neo", "Pretendard", "Noto Sans KR", sans-serif;
  line-height: 1.85;
  -webkit-font-smoothing: antialiased;
}

a {
  color: var(--link);
  text-decoration: none;
}
a:hover { text-decoration: underline; }

.container {
  max-width: 680px;
  margin: 0 auto;
  padding: 0 20px;
}

.site-header {
  border-bottom: 1px solid var(--border);
  padding: 24px 0 20px;
  margin-bottom: 36px;
}

.site-title {
  margin: 0;
  font-size: 19px;
  font-weight: 700;
  letter-spacing: -0.02em;
}
.site-title a {
  color: var(--text);
  text-decoration: none;
}

.site-subtitle {
  margin: 4px 0 0;
  font-size: 13.5px;
  color: var(--muted);
}

.post-list {
  display: block;
}

.post-card {
  display: block;
  padding: 24px 0;
  border-bottom: 1px solid var(--border);
  color: inherit;
}
.post-card:first-child {
  padding-top: 4px;
}
.post-card:hover {
  text-decoration: none;
}
.post-card:hover h2 {
  color: var(--link);
}

.post-meta {
  font-size: 13px;
  color: var(--muted);
  margin-bottom: 6px;
}

.post-card h2 {
  margin: 0 0 8px;
  font-size: 20px;
  font-weight: 700;
  line-height: 1.45;
  letter-spacing: -0.02em;
  color: var(--text);
  transition: color 0.12s ease;
}

.post-card p {
  margin: 0;
  font-size: 15px;
  line-height: 1.65;
  color: #555555;
}

.pagination {
  display: flex;
  justify-content: center;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
  margin: 36px 0 52px;
}

.pagination a,
.pagination span {
  display: inline-flex;
  min-width: 38px;
  height: 38px;
  align-items: center;
  justify-content: center;
  padding: 0 10px;
  border: 1px solid var(--border);
  border-radius: 4px;
  color: var(--text);
  font-size: 14px;
}

.pagination .current {
  border-color: #a9492e;
  background: #a9492e;
  color: #ffffff;
  font-weight: 700;
}

.pagination .disabled,
.pagination .ellipsis {
  border-color: transparent;
  color: var(--muted);
}

.article-wrap {
  padding: 4px 0 24px;
}

.article-header {
  margin-bottom: 28px;
}

.article-header h1 {
  margin: 8px 0 0;
  font-size: 27px;
  font-weight: 700;
  line-height: 1.38;
  letter-spacing: -0.025em;
}

.article-header h1,
.article-body h2 {
  font-family: "Jua", "Apple SD Gothic Neo", sans-serif;
  font-weight: 400;
  letter-spacing: -0.01em;
}

.disclosure {
  font-size: 15px;
  line-height: 1.6;
  color: #555555;
  background: var(--soft);
  padding: 10px 14px;
  border-radius: 6px;
  margin-bottom: 26px;
}

.article-body p {
  margin: 0 0 20px;
  font-size: 16.5px;
  line-height: 1.9;
  color: #2b2b2b;
}

.article-body strong {
  color: #a9492e;
  font-weight: 700;
}

.article-body .related-product-link {
  display: inline;
  padding: 2px 5px;
  border: 1px solid #d2def7;
  border-radius: 4px;
  background: #eef3ff;
  color: #163f91;
  font-weight: 700;
  text-decoration: underline;
  text-decoration-thickness: 1px;
  text-underline-offset: 3px;
  -webkit-box-decoration-break: clone;
  box-decoration-break: clone;
}

.article-body .related-product-link:hover {
  background: #e3ebff;
  border-color: #a9bee9;
}

.related-product-arrow {
  white-space: nowrap;
  font-size: 0.86em;
  text-decoration: none;
}

.article-body h2 {
  font-size: 20.5px;
  font-weight: 700;
  letter-spacing: -0.02em;
  color: #111111;
  margin: 42px 0 14px;
  padding-bottom: 8px;
  border-bottom: 1px solid var(--border);
}

.article-body h3 {
  font-size: 18px;
  font-weight: 700;
  letter-spacing: -0.015em;
  color: #222222;
  margin: 34px 0 12px;
}

.article-body mark {
  background: #f5f0dc;
  padding: 1px 4px;
}

.article-body blockquote {
  margin: 22px 0;
  padding: 4px 0 4px 16px;
  border-left: 3px solid #dddddd;
  color: #555555;
  font-size: 15.5px;
}

.article-body ul {
  margin: 0 0 22px;
  padding-left: 20px;
}

.article-body li {
  margin-bottom: 8px;
  font-size: 16px;
  line-height: 1.8;
}

.article-body hr {
  border: none;
  border-top: 1px solid var(--border);
  margin: 32px 0;
}

.post-figure {
  margin: 26px 0;
  text-align: center;
}

.post-figure img {
  max-width: 100%;
  border-radius: 6px;
}

.cta-box {
  margin: 30px 0;
}

.cta-link {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
  padding: 15px 18px;
  background: #f7e2ca;
  border: 1px solid #e7c49f;
  border-radius: 8px;
  color: #51351e !important;
  text-decoration: none !important;
  transition: border-color 0.15s ease, background 0.15s ease;
}
.cta-link:hover {
  border-color: #ddb487;
  background: #f3d6b6;
}

.cta-label {
  font-size: 15.5px;
  font-weight: 600;
  color: #51351e;
}

.cta-arrow {
  font-size: 13.5px;
  color: #914b1d;
  font-weight: 600;
  white-space: nowrap;
}

.tags {
  margin-top: 32px;
  font-size: 13.5px;
  color: var(--muted);
  line-height: 1.8;
}

.tag {
  margin-right: 10px;
}

.title-product {
  color: #a9492e;
  font-weight: 800;
}

.back-link {
  display: inline-block;
  margin-top: 28px;
  font-size: 14px;
  color: var(--muted);
}

.site-footer {
  border-top: 1px solid var(--border);
  margin-top: 56px;
  padding: 28px 20px 44px;
  text-align: center;
  font-size: 13px;
  color: var(--muted);
}

@media (max-width: 600px) {
  .article-header h1 { font-size: 23px; }
  .cta-link { flex-direction: column; align-items: flex-start; gap: 4px; }
}
""".strip()
    (assets_dir / "style.css").write_text(css + "\n", encoding="utf-8")


def format_title_html(raw_title: str) -> str:
    """Highlight leading [Product Name] tag cleanly in rendered headings."""
    match = re.match(r"^(\[[^\]]+\])\s*(.*)$", raw_title.strip())
    if not match:
        return html.escape(raw_title)
    product_part = html.escape(match.group(1))
    rest_part = html.escape(match.group(2))
    return f'<span class="title-product">{product_part}</span> {rest_part}'.strip()


def render_head_tags(site: dict) -> str:
    """Render search-engine verification tags and optional GA4 tracking."""
    tags: list[str] = []
    google_code = site.get("google_site_verification", "").strip()
    naver_code = site.get("naver_site_verification", "").strip()
    analytics_id = site.get("google_analytics_id", "").strip()
    if google_code:
        tags.append(f'  <meta name="google-site-verification" content="{html.escape(google_code)}" />')
    if naver_code:
        tags.append(f'  <meta name="naver-site-verification" content="{html.escape(naver_code)}" />')
    if re.fullmatch(r"G-[A-Z0-9]+", analytics_id):
        safe_id = html.escape(analytics_id)
        tags.append(
            f'''  <script async src="https://www.googletagmanager.com/gtag/js?id={safe_id}"></script>
  <script>
    window.dataLayer = window.dataLayer || [];
    function gtag(){{window.dataLayer.push(arguments);}}
    gtag('js', new Date());
    gtag('config', '{safe_id}');
  </script>'''
        )
    return "\n".join(tags)


def render_post_page(site: dict, post: dict) -> str:
    title = html.escape(post["title"])
    site_title = html.escape(site["title"])
    desc = html.escape(post["summary"])
    disclosure = html.escape(site["disclosure"])
    category = html.escape(post["category"])
    date = html.escape(post["date"])
    tags_html = "".join(f'<span class="tag">#{html.escape(t)}</span>' for t in post["tags"])
    verify_meta = render_head_tags(site)
    font_links = '''
  <link rel="preconnect" href="https://fonts.googleapis.com" />
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
  <link href="https://fonts.googleapis.com/css2?family=Jua&display=swap" rel="stylesheet" />'''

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
{font_links}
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
    <article class="article-wrap article-{html.escape(post['slug'])}">
      <div class="disclosure">※ {disclosure}</div>

      <header class="article-header">
        <div class="post-meta">
          <span>{category}</span> · <time datetime="{date}">{date}</time>
        </div>
        <h1>{format_title_html(post["title"])}</h1>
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


def render_index_page(site: dict, posts: list[dict], page_number: int, total_pages: int) -> str:
    site_title = html.escape(site["title"])
    verify_meta = render_head_tags(site)
    path_prefix = "" if page_number == 1 else "../../"

    def page_href(target_page: int) -> str:
        if target_page == 1:
            return "index.html" if page_number == 1 else "../../index.html"
        return f"page/{target_page}/index.html" if page_number == 1 else f"../{target_page}/index.html"

    cards = []
    for post in posts:
        cards.append(
            f"""<a class="post-card" href="{path_prefix}posts/{html.escape(post['slug'])}/index.html">
      <div class="post-meta">
        <span>{html.escape(post['category'])}</span> · <time datetime="{html.escape(post['date'])}">{html.escape(post['date'])}</time>
      </div>
      <h2>{format_title_html(post['title'])}</h2>
      <p>{html.escape(post['summary'])}</p>
    </a>"""
        )

    cards_html = "\n    ".join(cards) if cards else "<p>아직 등록된 글이 없습니다.</p>"
    pagination_html = ""
    if total_pages > 1:
        page_items: list[str] = []
        visible_pages = sorted({1, total_pages, *range(max(1, page_number - 2), min(total_pages, page_number + 2) + 1)})
        previous_page = 0
        for number in visible_pages:
            if previous_page and number - previous_page > 1:
                page_items.append('<span class="ellipsis" aria-hidden="true">…</span>')
            if number == page_number:
                page_items.append(f'<span class="current" aria-current="page">{number}</span>')
            else:
                page_items.append(f'<a href="{page_href(number)}">{number}</a>')
            previous_page = number
        previous = (
            f'<a href="{page_href(page_number - 1)}" rel="prev">이전</a>'
            if page_number > 1 else '<span class="disabled">이전</span>'
        )
        following = (
            f'<a href="{page_href(page_number + 1)}" rel="next">다음</a>'
            if page_number < total_pages else '<span class="disabled">다음</span>'
        )
        pagination_html = (
            f'<nav class="pagination" aria-label="글 목록 페이지">{previous}'
            + "".join(page_items)
            + f'{following}</nav>'
        )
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
  <link rel="stylesheet" href="{path_prefix}assets/style.css" />
</head>
<body>
  <header class="site-header">
    <div class="container">
      <h1 class="site-title"><a href="{path_prefix}index.html">{site_title}</a></h1>
      <p class="site-subtitle">{html.escape(site['subtitle'])}</p>
    </div>
  </header>

  <main class="container">
    <section class="post-list">
      {cards_html}
    </section>
{pagination_html}
  </main>

  <footer class="site-footer">
    © {datetime.now().year} {site_title}
  </footer>
</body>
</html>
"""


def write_seo_files(site: dict, posts: list[dict], total_pages: int) -> None:
    base_url = site.get("base_url", "").rstrip("/")
    robots_lines = ["User-agent: *", "Allow: /"]
    if base_url:
        robots_lines.append(f"Sitemap: {base_url}/sitemap.xml")
    (DOCS_DIR / "robots.txt").write_text("\n".join(robots_lines) + "\n", encoding="utf-8")

    if not base_url:
        return

    urls = [f"  <url><loc>{html.escape(base_url)}/</loc></url>"]
    for page_number in range(2, total_pages + 1):
        urls.append(f"  <url><loc>{html.escape(base_url)}/page/{page_number}/</loc></url>")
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

    if NAVER_TOOLS_DIR.exists():
        shutil.copytree(NAVER_TOOLS_DIR, DOCS_DIR / "tools", dirs_exist_ok=True)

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
                # Numeric post prefixes represent publishing order. Use them as
                # a tie-breaker so a later post stays above older posts from
                # the same date on the paginated index.
                "order": int(md_path.stem.split("-", 1)[0]) if md_path.stem.split("-", 1)[0].isdigit() else 0,
                "category": meta.get("category", "육아템"),
                "summary": meta.get("summary", ""),
                "tags": meta.get("tags", []),
                "body_html": markdown_to_html(body, "../.."),
            }
            posts.append(post)

            post_dir = DOCS_DIR / "posts" / slug
            post_dir.mkdir(parents=True, exist_ok=True)
            (post_dir / "index.html").write_text(render_post_page(site, post), encoding="utf-8")

    posts.sort(key=lambda p: (p["date"], p["order"]), reverse=True)
    posts_per_page = 20
    total_pages = max(1, (len(posts) + posts_per_page - 1) // posts_per_page)
    for page_number in range(1, total_pages + 1):
        start = (page_number - 1) * posts_per_page
        page_posts = posts[start : start + posts_per_page]
        page_html = render_index_page(site, page_posts, page_number, total_pages)
        if page_number == 1:
            (DOCS_DIR / "index.html").write_text(page_html, encoding="utf-8")
        else:
            page_dir = DOCS_DIR / "page" / str(page_number)
            page_dir.mkdir(parents=True, exist_ok=True)
            (page_dir / "index.html").write_text(page_html, encoding="utf-8")
    write_seo_files(site, posts, total_pages)
    print(f"Built {len(posts)} post(s) into {DOCS_DIR}")


if __name__ == "__main__":
    build()
