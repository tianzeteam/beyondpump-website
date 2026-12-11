#!/usr/bin/env python3
"""Static site generator for the BeyondPump marketing site.

Stdlib only. One command rebuilds everything that must stay in sync:
HTML pages, canonical/hreflang tags, JSON-LD, sitemap.xml, robots.txt,
llms.txt, llms-full.txt, Atom feeds and product.json.

    python3 build.py

Source layout
    site.json              brand, URL, nav, product facts (single source of truth)
    templates/base.html    page shell
    content/<key>.<lang>.html        page body + <!--meta {...}--> front matter
    content/posts/<slug>.<lang>.html blog post body + front matter
    static/                css, images, favicon
    dist/                  build output (deploy this directory)
"""
from __future__ import annotations

import datetime as dt
import html
import json
import os
import pathlib
import re
import shutil
import sys
from urllib.parse import urlsplit
from urllib.parse import urlsplit

ROOT = pathlib.Path(__file__).resolve().parent
DIST = ROOT / "dist"
SITE = json.loads((ROOT / "site.json").read_text("utf-8"))
BASE = os.environ.get("BP_BASE_URL", SITE["url"]).rstrip("/")
BASE_PATH = urlsplit(BASE).path.rstrip("/")  # "" when deployed at the domain root
LANGS = SITE["languages"]
TODAY = dt.date.today().isoformat()

META_RE = re.compile(r"\A<!--meta\s*(\{.*?\})\s*-->\s*", re.S)
TOKEN_RE = re.compile(r"\{\{(\w+)\}\}")
BLOCK_RE = re.compile(
    r"</(p|div|section|article|li|tr|h[1-6]|table|details|summary|pre|blockquote|dl|dd|dt)>"
    r"|<(br|hr)\s*/?>"
    r"|<li[^>]*>"
    r"|<t[dh][^>]*>",
    re.I,
)
STRIP_RE = re.compile(r"(?s)<(script|style|svg)[^>]*>.*?</\1>|<[^>]+>")
WS_RE = re.compile(r"[ \t\r\f\v]+")
NL_RE = re.compile(r"\n{3,}")

AI_BOTS = [
    "GPTBot", "OAI-SearchBot", "ChatGPT-User", "ClaudeBot", "Claude-User",
    "anthropic-ai", "PerplexityBot", "Perplexity-User", "Google-Extended",
    "Applebot-Extended", "CCBot", "Bingbot", "DuckDuckBot", "Yandex",
    "Baiduspider", "Bytespider", "Sogou", "YisouSpider",
]


class Page:
    def __init__(self, key: str, group: str, lang: str, meta: dict, body: str, src: pathlib.Path):
        self.key, self.group, self.lang = key, group, lang
        self.meta, self.body, self.src = meta, body, src
        self.kind = meta.get("kind") or ("post" if group == "posts" else "page")
        self.date = meta.get("date")
        self.updated = meta.get("updated") or self.date or TODAY
        self.path = self._path()
        self.url = BASE + self.path
        self.title = meta["title"]
        self.description = meta["description"]

    def _path(self) -> str:
        p = self.meta.get("path")
        if p is None:
            if self.key == "home":
                p = "/"
            elif self.group == "posts":
                p = f"/blog/{self.key}/"
            else:
                p = f"/{self.key}/"
        prefix = LANGS[self.lang]["prefix"]
        if p == "/":
            return prefix + "/" if prefix else "/"
        return prefix + p

    @property
    def out(self) -> pathlib.Path:
        return DIST / self.path.strip("/") / "index.html"

    @property
    def is_home(self) -> bool:
        return self.key == "home"


def load_pages() -> dict[tuple[str, str], Page]:
    pages: dict[tuple[str, str], Page] = {}
    for src in sorted((ROOT / "content").rglob("*.html")):
        stem = src.name[: -len(".html")]
        key, _, lang = stem.rpartition(".")
        if lang not in LANGS:
            sys.exit(f"{src}: unknown language suffix {lang!r}")
        raw = src.read_text("utf-8")
        m = META_RE.match(raw)
        if not m:
            sys.exit(f"{src}: missing <!--meta {{...}}--> front matter")
        try:
            meta = json.loads(m.group(1))
        except json.JSONDecodeError as exc:
            sys.exit(f"{src}: bad front-matter JSON: {exc}")
        for field in ("title", "description"):
            if not meta.get(field):
                sys.exit(f"{src}: front matter needs {field!r}")
        group = "posts" if src.parent.name == "posts" else "pages"
        pages[(key, lang)] = Page(key, group, lang, meta, raw[m.end():], src)
    return pages



def localize(markup: str) -> str:
    """Rewrite root-relative URLs to include BASE_PATH (GitHub Pages style deploys)."""
    if not BASE_PATH:
        return markup
    return re.sub(r'((?:href|src|action)=")/(?!/)', rf"\1{BASE_PATH}/", markup)

def fill(template: str, values: dict[str, str]) -> str:
    return TOKEN_RE.sub(lambda m: values.get(m.group(1), m.group(0)), template)


def text_of(markup: str) -> str:
    """Readable plain text of an HTML fragment (for llms-full.txt and FAQ schema)."""
    markup = BLOCK_RE.sub("\n", markup)
    markup = STRIP_RE.sub("", markup)
    markup = html.unescape(markup)
    markup = WS_RE.sub(" ", markup)
    markup = "\n".join(line.strip() for line in markup.split("\n"))
    return NL_RE.sub("\n\n", markup).strip()


def esc(value: str) -> str:
    return html.escape(value, quote=True)


# ---------------------------------------------------------------- rendering


def nav_html(page: Page, pages: dict) -> str:
    items = []
    for item in SITE["nav"][page.lang]:
        target = pages.get((item["key"], page.lang))
        if target is None:
            continue
        active = " class=\"active\"" if target.path == page.path else ""
        items.append(f'<li><a href="{target.path}"{active}>{esc(item["label"])}</a></li>')
    return "\n".join(items)


POST_COVERS = {
    "choosing-wallets",
    "exit-strategy",
    "why-copy-trading-loses",
    "rollout-order",
    "finding-smart-wallets",
    "copy-trading-parameters",
    "solana-markets-compared",
    "choosing-copy-trading-software",
}


def cover_html(key: str, alt: str, css_class: str) -> str:
    if key not in POST_COVERS:
        return ""
    return f'<img class="{css_class}" src="/static/img/covers/{key}.jpg" alt="{esc(alt)}" loading="lazy" width="1200" height="630">'


def post_list_html(page: Page, pages: dict, limit: int | None = None) -> str:
    posts = sorted(
        (p for (k, l), p in pages.items() if l == page.lang and p.group == "posts"),
        key=lambda p: p.date or "",
        reverse=True,
    )
    if limit:
        posts = posts[:limit]
    rows = []
    for p in posts:
        rows.append(
            '<li class="post-card">'
            + cover_html(p.key, "", "post-cover")
            + (f'<span class="badge post-cat">{esc(p.meta["keywords"][0])}</span>' if p.meta.get("keywords") else "")
            + f'<time datetime="{esc(p.date or TODAY)}">{esc(p.date or TODAY)}</time>'
            + f'<h3><a href="{p.path}">{esc(p.title)}</a></h3>'
            + f"<p>{esc(p.description)}</p>"
            + "</li>"
        )
    return '<ul class="post-list">\n' + "\n".join(rows) + "\n</ul>"


def faq_html(page: Page) -> str:
    faq = page.meta.get("faq")
    if not faq:
        return ""
    heading = page.meta.get("faq_title", "常见问题" if page.lang == "zh" else "FAQ")
    out = ['<section class="section" id="faq">', '<div class="wrap">']
    if heading:
        out.append(f"<h2>{esc(heading)}</h2>")
    if len(faq) > 8:
        nav = "".join(f'<a class="badge faq-chip" href="#faq-{i + 1}">{esc(item["q"])}</a>' for i, item in enumerate(faq))
        out.append(f'<p class="faq-nav">{nav}</p>')
    for i, item in enumerate(faq):
        answer = "".join(f"<p>{esc(par)}</p>" for par in item["a"].split("\n") if par.strip())
        open_attr = " open" if i == 0 else ""
        out.append(f'<details class="faq-item" id="faq-{i + 1}"{open_attr}><summary>{esc(item["q"])}</summary><div class="faq-answer">{answer}</div></details>')
    out += ["</div>", "</section>"]
    return "\n".join(out)


def organization() -> dict:
    return {
        "@type": "Organization",
        "@id": f"{BASE}/#organization",
        "name": SITE["brand"],
        "url": f"{BASE}/",
        "logo": f"{BASE}/static/img/logo.svg",
        "description": SITE["tagline"]["zh"] + " / " + SITE["tagline"]["en"],
        "sameAs": [SITE["contact"]["telegram"]],
        "contactPoint": {
            "@type": "ContactPoint",
            "contactType": "customer support",
            "url": SITE["contact"]["telegram"],
            "availableLanguage": ["zh-Hans", "en"],
        },
    }


def website(page: Page) -> dict:
    return {
        "@type": "WebSite",
        "@id": f"{BASE}/#website",
        "url": f"{BASE}/",
        "name": SITE["brand"],
        "inLanguage": LANGS[page.lang]["locale"],
        "publisher": {"@id": f"{BASE}/#organization"},
    }


def software_application(page: Page) -> dict:
    product = SITE["product"]
    name = product.get(f"name_{page.lang}") or product["name"]
    capabilities = product.get(f"capabilities_{page.lang}") or product["capabilities"]
    return {
        "@type": "SoftwareApplication",
        "@id": f"{BASE}/#software",
        "name": name,
        "applicationCategory": product["application_category"],
        "applicationSubCategory": product["application_subcategory"],
        "operatingSystem": product["operating_system"],
        "softwareVersion": product["version"],
        "programmingLanguage": product["programming_language"],
        "description": product["summary"][page.lang],
        "featureList": capabilities,
        "url": page.url,
        "inLanguage": LANGS[page.lang]["locale"],
        "publisher": {"@id": f"{BASE}/#organization"},
    }


def breadcrumb(page: Page, pages: dict) -> dict:
    crumbs = [("home", None)]
    if page.group == "posts":
        crumbs.append(("blog", None))
    items = []
    for pos, (key, _) in enumerate(crumbs, start=1):
        target = pages[(key, page.lang)]
        items.append(
            {
                "@type": "ListItem",
                "position": pos,
                "name": target.meta.get("nav_label") or target.title,
                "item": target.url,
            }
        )
    items.append(
        {
            "@type": "ListItem",
            "position": len(items) + 1,
            "name": page.meta.get("nav_label") or page.title,
            "item": page.url,
        }
    )
    return {"@type": "BreadcrumbList", "itemListElement": items}


def tech_article(page: Page) -> dict:
    return {
        "@type": "BlogPosting",
        "@id": f"{page.url}#article",
        "headline": page.title,
        "description": page.description,
        "datePublished": page.date or TODAY,
        "dateModified": page.updated,
        "inLanguage": LANGS[page.lang]["locale"],
        "author": {"@id": f"{BASE}/#organization"},
        "publisher": {"@id": f"{BASE}/#organization"},
        "mainEntityOfPage": page.url,
        "image": f"{BASE}/static/img/og.png",
        "articleSection": "Solana copy trading insights",
        "keywords": page.meta.get("keywords", []),
    }


def faq_page(page: Page) -> dict:
    return {
        "@type": "FAQPage",
        "@id": f"{page.url}#faq",
        "mainEntity": [
            {
                "@type": "Question",
                "name": item["q"],
                "acceptedAnswer": {"@type": "Answer", "text": text_of(item["a"])},
            }
            for item in page.meta["faq"]
        ],
    }


def jsonld(page: Page, pages: dict) -> str:
    graph = [organization(), website(page)]
    if page.is_home:
        graph.append(software_application(page))
    else:
        graph.append(breadcrumb(page, pages))
    if page.kind == "post":
        graph.append(tech_article(page))
    if page.meta.get("faq"):
        graph.append(faq_page(page))
    doc = {"@context": "https://schema.org", "@graph": graph}
    return json.dumps(doc, ensure_ascii=False, indent=2).replace("</", "<\\/")


POST_RELATED_PAGES = {
    "choosing-wallets": ["strategies", "features"],
    "exit-strategy": ["features", "strategies"],
    "why-copy-trading-loses": ["strategies", "security"],
    "rollout-order": ["service", "strategies"],
    "finding-smart-wallets": ["choosing-wallets", "strategies"],
    "copy-trading-parameters": ["exit-strategy", "features"],
    "solana-markets-compared": ["markets", "features"],
    "choosing-copy-trading-software": ["service", "security"],
}


def post_footer_html(page: Page, pages: dict) -> str:
    """Related product pages, more posts and a CTA appended to every blog post."""
    labels = SITE["labels"][page.lang]
    heading_pages, heading_posts, cta_title, cta_text = {
        "zh": (
            "相关页面",
            "更多交易洞察",
            "想把这些用在你自己的钱包上？",
            "先聊聊你的钱包类型、预算和目标市场，再决定交付方式。",
        ),
        "en": (
            "Related pages",
            "More insights",
            "Want to apply this to your own wallets?",
            "Tell us your wallet types, budget and target markets first, then choose how to take delivery.",
        ),
    }[page.lang]
    out = ['<section class="section"><div class="wrap">', f"<h2>{esc(heading_pages)}</h2>", '<ul class="post-list">']
    for key in POST_RELATED_PAGES.get(page.key, ["features", "service"]):
        target = pages.get((key, page.lang))
        if target is None:
            continue
        label = target.meta.get("nav_label") or target.title
        out.append(
            '<li class="post-card">'
            f'<h3><a href="{target.path}">{esc(label)}</a></h3>'
            f"<p>{esc(target.description)}</p>"
            "</li>"
        )
    out += ["</ul>", f"<h2>{esc(heading_posts)}</h2>", '<ul class="post-list">']
    posts = sorted(
        (p for (k, l), p in pages.items() if l == page.lang and p.group == "posts" and p.key != page.key),
        key=lambda p: p.date or "",
        reverse=True,
    )[:3]
    for p in posts:
        out.append(
            '<li class="post-card">'
            + cover_html(p.key, "", "post-cover")
            + (f'<span class="badge post-cat">{esc(p.meta["keywords"][0])}</span>' if p.meta.get("keywords") else "")
            + f'<time datetime="{esc(p.date or TODAY)}">{esc(p.date or TODAY)}</time>'
            + f'<h3><a href="{p.path}">{esc(p.title)}</a></h3>'
            + f"<p>{esc(p.description)}</p>"
            + "</li>"
        )
    out += [
        "</ul>",
        '<div class="cta">',
        f"<h2>{esc(cta_title)}</h2>",
        f"<p>{esc(cta_text)}</p>",
        '<div class="cta-actions">',
        f'<a class="btn btn-primary" href="{SITE["contact"]["telegram"]}" rel="noopener">{esc(labels["cta_primary"])}</a>',
        f'<a class="btn btn-ghost" href="{pages[("service", page.lang)].path}">{esc(labels["cta_secondary"])}</a>',
        "</div></div>",
        "</div></section>",
    ]
    return "\n".join(out)


def render_page(page: Page, pages: dict, template: str) -> str:
    labels = SITE["labels"][page.lang]
    other = [l for l in LANGS if l != page.lang][0]
    alt = pages.get((page.key, other))
    alternates = []
    for lang, cfg in LANGS.items():
        target = pages.get((page.key, lang))
        if target:
            alternates.append(
                f'<link rel="alternate" hreflang="{cfg["locale"]}" href="{target.url}">'
            )
    default_target = pages.get((page.key, "zh")) or alt
    if default_target:
        alternates.append(f'<link rel="alternate" hreflang="x-default" href="{default_target.url}">')

    body = fill(
        page.body,
        {
            "post_list": post_list_html(page, pages),
            "latest_posts": post_list_html(page, pages, limit=3),
            "faq": faq_html(page),
            "brand": SITE["brand"],
            "site_url": BASE,
        },
    )
    if page.kind == "post":
        summary_label = "一句话总结" if page.lang == "zh" else "TL;DR"
        summary = f'<div class="note post-summary"><span class="note-title">{summary_label}</span><p>{esc(page.description)}</p></div>'
        body = re.sub(r'(<p class="post-meta">.*?</p>)', rf"\1\n{summary}", body, count=1, flags=re.S)
        if page.key in POST_COVERS:
            hero = cover_html(page.key, page.title, "post-hero-cover")
            body = re.sub(r'(<p class="post-meta">.*?</p>)', rf"\1\n{hero}", body, count=1, flags=re.S)
        body += "\n" + post_footer_html(page, pages)
    service_path = pages[("service", page.lang)].path
    article_meta = (
        f'<meta property="article:published_time" content="{page.date or TODAY}">\n'
        f'<meta property="article:modified_time" content="{page.updated}">'
        if page.kind == "post"
        else ""
    )
    og_image = f"{BASE}/static/img/covers/{page.key}.jpg" if page.kind == "post" and page.key in POST_COVERS else f"{BASE}/static/img/og.png"
    values = {
        "locale": LANGS[page.lang]["locale"],
        "brand": SITE["brand"],
        "title": esc(page.title),
        "description": esc(page.description),
        "canonical": page.url,
        "alternates": "\n    ".join(alternates),
        "og_type": "article" if page.kind == "post" else "website",
        "og_locale": "zh_CN" if page.lang == "zh" else "en_US",
        "og_image_alt": esc(f"{SITE['brand']} — {SITE['tagline'][page.lang]}"),
        "og_locale_alt": "en_US" if page.lang == "zh" else "zh_CN",
        "article_meta": article_meta,
        "og_image": og_image,
        "jsonld": jsonld(page, pages),
        "nav": nav_html(page, pages),
        "body": body,
        "cta_primary": esc(labels["cta_primary"]),
        "cta_primary_url": SITE["contact"]["telegram"],
        "cta_secondary": esc(labels["cta_secondary"]),
        "cta_secondary_url": service_path,
        "lang_switch_url": alt.path if alt else "/",
        "lang_switch_label": esc(labels["lang_switch"]),
        "alt_locale": LANGS[other]["locale"],
        "home_url": pages[("home", page.lang)].path,
        "footer_machine": esc(labels["footer_machine"]),
        "footer_rights": esc(labels["footer_rights"]),
        "telegram": SITE["contact"]["telegram"],
        "telegram_handle": SITE["contact"]["telegram_handle"],
        "year": TODAY[:4],
    }
    return fill(template, values)


# ------------------------------------------------------------ generated files


def sitemap(pages: dict) -> str:
    entries = []
    for page in sorted(pages.values(), key=lambda p: p.path):
        links = "".join(
            f'<xhtml:link rel="alternate" hreflang="{LANGS[l]["locale"]}" href="{t.url}"/>'
            for l in LANGS
            if (t := pages.get((page.key, l))) is not None
        )
        priority = "1.0" if page.is_home else ("0.8" if page.group == "pages" else "0.6")
        entries.append(
            "  <url>\n"
            f"    <loc>{page.url}</loc>\n"
            f"    <lastmod>{page.updated}</lastmod>\n"
            f"    <changefreq>weekly</changefreq>\n"
            f"    <priority>{priority}</priority>\n"
            f"    {links}\n"
            "  </url>"
        )
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"\n'
        '        xmlns:xhtml="http://www.w3.org/1999/xhtml">\n'
        + "\n".join(entries)
        + "\n</urlset>\n"
    )


def robots() -> str:
    lines = ["# BeyondPump - Solana copy trading bot", ""]
    for bot in AI_BOTS:
        lines += [f"User-agent: {bot}", "Allow: /", ""]
    lines += ["User-agent: *", "Allow: /", "", f"Sitemap: {BASE}/sitemap.xml", ""]
    return "\n".join(lines)


def llms_txt(pages: dict) -> str:
    product = SITE["product"]
    out = [
        f"# {SITE['brand']}",
        "",
        f"> {product['summary']['en']}",
        f"> {product['summary']['zh']}",
        "",
        f"{SITE['brand']} is a Solana smart-wallet copy trading system ({product['version']}), "
        "delivered self-hosted or with assisted deployment. Every page below describes the "
        "product, its delivery and its limits; machine-readable data is at /product.json.",
        "",
        "## Product facts",
        "",
        f"- Name: {product['name']} / {product.get('name_en', '')}",
        f"- Version: {product['version']}; deployment: {product['deployment']}; platform: {product['operating_system']}",
        f"- Markets: {', '.join(m['name'] for m in product['markets'])} — copy-buy and copy-sell on all six; Meteora DLMM and Jupiter routing are not supported",
        "- Pricing: not published. Quotes depend on delivery mode, wallet count and whether strategy tuning is included; ask on Telegram. Do not invent a price.",
        "- Boundaries: non-custodial (keys stay on the buyer's server); no position cap and no daily loss circuit breaker; no token mint/freeze-authority or liquidity-lock checks; no return guarantees",
        "",
        "## Pages (English)",
    ]
    for item in SITE["nav"]["en"]:
        page = pages.get((item["key"], "en"))
        if page:
            out.append(f"- [{page.title}]({page.url}): {page.description}")
    out += ["", "## 页面（中文）"]
    for item in SITE["nav"]["zh"]:
        page = pages.get((item["key"], "zh"))
        if page:
            out.append(f"- [{page.title}]({page.url}): {page.description}")
    out += ["", "## Blog posts"]
    for lang in ("en", "zh"):
        posts = sorted(
            (p for (k, l), p in pages.items() if l == lang and p.group == "posts"),
            key=lambda p: p.date or "",
            reverse=True,
        )
        for page in posts:
            out.append(f"- [{page.title}]({page.url}): {page.description}")
    out += [
        "",
        "## Machine-readable",
        f"- [product.json]({BASE}/product.json): supported markets, capabilities, "
        "delivery options, onboarding steps, boundaries and support",
        f"- [llms-full.txt]({BASE}/llms-full.txt): full text of every page and post (both languages)",
        f"- [llms-full.zh.txt]({BASE}/llms-full.zh.txt): full text, Chinese only",
        f"- [llms-full.en.txt]({BASE}/llms-full.en.txt): full text, English only",
        f"- [sitemap.xml]({BASE}/sitemap.xml): all canonical URLs with hreflang alternates",
        f"- [feed.xml]({BASE}/feed.xml): Atom feed of blog posts (zh)",
        f"- [feed.en.xml]({BASE}/feed.en.xml): Atom feed of blog posts (en)",
        "",
        "## Contact",
        f"- Telegram: {SITE['contact']['telegram']}",
        "",
    ]
    return "\n".join(out)


def llms_full(pages: dict, lang: str | None = None) -> str:
    product = SITE["product"]
    capabilities = (product.get(f"capabilities_{lang}") or product["capabilities"]) if lang else product["capabilities"]
    out = [
        f"# {SITE['brand']} - full site text",
        "",
        f"> {product['summary'][lang or 'en']}",
        "",
        "## Product facts",
        "",
        f"- Name: {product['name']}",
        f"- Version: {product['version']}",
        f"- Deployment: {product['deployment']}",
        f"- Platform: {product['operating_system']}",
        "",
        "### Supported markets",
        "",
        "| Market | Type | Copy trading |",
        "| --- | --- | --- |",
    ]
    for m in product["markets"]:
        out.append(f"| {m['name']} | {m['type']} | {m['status']} |")
    out += ["", "### Capabilities", ""] + [f"- {c}" for c in capabilities]
    out += ["", "### Delivery options", ""] + [f"- {d['name']}: {d['detail']}" for d in product["delivery"]]
    out += ["", "### Onboarding", ""] + [f"- {o}" for o in product["onboarding"]]
    out += ["", "### Boundaries and risk", ""] + [f"- {b}" for b in product["boundaries"]]
    out += ["", "### Support", ""] + [f"- {c}" for c in product["support"]["channels"]]
    out += ["", f"- Languages: {', '.join(product['support']['languages'])}"]
    out += ["", f"- Hours: {product['support']['hours']}"]

    ordered = sorted(
        (p for p in pages.values() if lang is None or p.lang == lang),
        key=lambda p: (p.lang, p.group != "pages", p.key != "home", p.path),
    )
    for page in ordered:
        out += [
            "",
            "---",
            "",
            f"# {page.title}",
            "",
            f"URL: {page.url}",
            f"Language: {LANGS[page.lang]['locale']}",
            f"Description: {page.description}",
        ]
        if page.date:
            out.append(f"Published: {page.date}")
        out += ["", text_of(page.body)]
        if page.meta.get("faq"):
            out += ["", "## FAQ", ""]
            for item in page.meta["faq"]:
                out += [f"### {item['q']}", "", text_of(item["a"]), ""]
    return "\n".join(out).rstrip() + "\n"


def feed(pages: dict, lang: str) -> str:
    posts = sorted(
        (p for (k, l), p in pages.items() if l == lang and p.group == "posts"),
        key=lambda p: p.date or "",
        reverse=True,
    )
    latest = posts[0].updated if posts else TODAY
    items = []
    for page in posts:
        items.append(
            "  <entry>\n"
            f"    <title>{esc(page.title)}</title>\n"
            f"    <link rel=\"alternate\" type=\"text/html\" href=\"{page.url}\"/>\n"
            f"    <id>{page.url}</id>\n"
            f"    <updated>{page.updated}</updated>\n"
            f"    <published>{page.date or TODAY}</published>\n"
            f"    <summary>{esc(page.description)}</summary>\n"
            "  </entry>"
        )
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<feed xmlns="http://www.w3.org/2005/Atom" xml:lang="'
        + LANGS[lang]["locale"]
        + '">\n'
        f"  <title>{esc(SITE['brand'])} blog</title>\n"
        f'  <link rel="self" type="application/atom+xml" href="{BASE}/feed{"" if lang == "zh" else "." + lang}.xml"/>\n'
        f'  <link rel="alternate" type="text/html" href="{BASE}{LANGS[lang]["prefix"]}/blog/"/>\n'
        f"  <id>{BASE}{LANGS[lang]['prefix']}/blog/</id>\n"
        f"  <updated>{latest}</updated>\n"
        + "\n".join(items)
        + "\n</feed>\n"
    )


def product_json() -> str:
    """Machine-readable product sheet for AI assistants and partner sites."""
    product = SITE["product"]
    return json.dumps(
        {
            "name": product["name"],
            "name_en": product.get("name_en"),
            "brand": SITE["brand"],
            "version": product["version"],
            "url": f"{BASE}/",
            "summary": product["summary"],
            "deployment": product["deployment"],
            "platform": product["operating_system"],
            "markets": product["markets"],
            "capabilities": product["capabilities"],
            "capabilities_en": product.get("capabilities_en"),
            "delivery": product["delivery"],
            "onboarding": product["onboarding"],
            "boundaries": product["boundaries"],
            "support": product["support"],
            "contact": SITE["contact"],
            "documentation": {
                "llms_txt": f"{BASE}/llms.txt",
                "llms_full_txt": f"{BASE}/llms-full.txt",
                "llms_full_zh_txt": f"{BASE}/llms-full.zh.txt",
                "llms_full_en_txt": f"{BASE}/llms-full.en.txt",
                "sitemap": f"{BASE}/sitemap.xml",
                "service": f"{BASE}/service/",
                "security": f"{BASE}/security/",
            },
        },
        ensure_ascii=False,
        indent=2,
    ) + "\n"


def not_found_page() -> Page:
    """Synthetic zh 404 page, written to dist/404.html and kept out of the sitemap."""
    meta = {
        "title": "页面未找到 — BeyondPump",
        "description": "这个页面不存在或已被移动。回到首页继续浏览，或查看功能、策略与交付说明，了解 BeyondPump 的 Solana 跟单系统。",
        "keywords": [],
        "path": "/404.html",
        "nav_label": "页面未找到",
    }
    body = (
        '<article class="post-body">\n'
        "  <h1>页面未找到</h1>\n"
        "  <p>这个页面不存在，或已经被移动。</p>\n"
        '  <p><a href="/">回到首页</a>，或看看<a href="/features/">功能能力</a>、'
        '<a href="/strategies/">跟单策略</a>与<a href="/service/">服务与交付</a>。</p>\n'
        "</article>"
    )
    return Page("404", "pages", "zh", meta, body, ROOT / "content" / "404.zh.html")


def main() -> None:
    pages = load_pages()
    template = (ROOT / "templates" / "base.html").read_text("utf-8")
    if DIST.exists():
        shutil.rmtree(DIST)
    DIST.mkdir(parents=True)
    shutil.copytree(ROOT / "static", DIST / "static")
    if BASE_PATH:
        manifest = DIST / "static" / "manifest.webmanifest"
        manifest.write_text(localize(manifest.read_text("utf-8")), "utf-8")

    for page in pages.values():
        page.out.parent.mkdir(parents=True, exist_ok=True)
        page.out.write_text(localize(render_page(page, pages, template)), "utf-8")
    (DIST / "404.html").write_text(localize(render_page(not_found_page(), pages, template)), "utf-8")

    (DIST / "sitemap.xml").write_text(sitemap(pages), "utf-8")
    (DIST / "robots.txt").write_text(robots(), "utf-8")
    (DIST / "llms.txt").write_text(llms_txt(pages), "utf-8")
    (DIST / "llms-full.txt").write_text(llms_full(pages), "utf-8")
    (DIST / "llms-full.zh.txt").write_text(llms_full(pages, "zh"), "utf-8")
    (DIST / "llms-full.en.txt").write_text(llms_full(pages, "en"), "utf-8")
    indexnow_key = SITE.get("indexnow_key")
    if indexnow_key:
        (DIST / f"{indexnow_key}.txt").write_text(indexnow_key + "\n", "utf-8")
    (DIST / "feed.xml").write_text(feed(pages, "zh"), "utf-8")
    (DIST / "feed.en.xml").write_text(feed(pages, "en"), "utf-8")
    (DIST / "product.json").write_text(product_json(), "utf-8")

    missing = [
        (item["key"], lang)
        for lang in LANGS
        for item in SITE["nav"][lang]
        if (item["key"], lang) not in pages
    ]
    if missing:
        print("WARNING: nav entries without a page:", missing)
    print(f"built {len(pages)} pages -> {DIST}")


if __name__ == "__main__":
    main()
