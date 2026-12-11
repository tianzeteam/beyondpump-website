#!/usr/bin/env python3
"""Post-build checks for the BeyondPump site.

    python3 build.py && python3 check.py

Fails (exit 1) on broken internal links, unparseable JSON-LD, sitemap entries
without a file, pages missing canonical/description/h1, or local assets that
point at a third-party host. Prints warnings for soft SEO issues.
"""
from __future__ import annotations

import html
import json
import pathlib
import re
import sys
import xml.etree.ElementTree as ET
from html.parser import HTMLParser

ROOT = pathlib.Path(__file__).resolve().parent
DIST = ROOT / "dist"
SITE = json.loads((ROOT / "site.json").read_text("utf-8"))
BASE = SITE["url"].rstrip("/")

ALLOWED_EXTERNAL_HOSTS = {"t.me"}
SITEMAP_NS = "{http://www.sitemaps.org/schemas/sitemap/0.9}"
XHTML_NS = "{http://www.w3.org/1999/xhtml}"


class Scanner(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.h1 = 0
        self.title = ""
        self.description = ""
        self.canonical = ""
        self.links: list[tuple[str, str]] = []  # (attr value, tag)
        self.jsonld: list[str] = []
        self._in_title = False
        self._in_jsonld = False
        self._buf: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        a = dict(attrs)
        if tag == "h1":
            self.h1 += 1
        elif tag == "title":
            self._in_title = True
        elif tag == "meta" and a.get("name") == "description":
            self.description = a.get("content") or ""
        elif tag == "link" and a.get("rel") == "canonical":
            self.canonical = a.get("href") or ""
        elif tag == "script" and a.get("type") == "application/ld+json":
            self._in_jsonld, self._buf = True, []
        for attr in ("href", "src"):
            if a.get(attr):
                self.links.append((a[attr], tag))

    def handle_endtag(self, tag: str) -> None:
        if tag == "title":
            self._in_title = False
        elif tag == "script" and self._in_jsonld:
            self.jsonld.append("".join(self._buf))
            self._in_jsonld = False

    def handle_data(self, data: str) -> None:
        if self._in_title:
            self.title += data
        if self._in_jsonld:
            self._buf.append(data)


def resolve(url: str) -> pathlib.Path | None:
    path = url.split("#", 1)[0].split("?", 1)[0]
    if not path or path == "/":
        return DIST / "index.html"
    target = DIST / path.lstrip("/")
    if target.is_dir() or path.endswith("/"):
        return target / "index.html"
    return target


def check_html(errors: list[str], warnings: list[str]) -> int:
    pages = sorted(DIST.rglob("*.html"))
    for page in pages:
        rel = page.relative_to(DIST)
        scan = Scanner()
        scan.feed(page.read_text("utf-8"))

        if scan.h1 != 1:
            errors.append(f"{rel}: expected exactly one <h1>, found {scan.h1}")
        if not scan.title.strip():
            errors.append(f"{rel}: empty <title>")
        lo, hi = (45, 110) if str(rel).startswith("en/") is False and "/en/" not in str(rel) and "en/" not in str(rel) and rel.parts[0] != "en" else (70, 165)
        if not scan.description:
            errors.append(f"{rel}: missing meta description")
        elif not lo <= len(scan.description) <= hi:
            warnings.append(f"{rel}: description is {len(scan.description)} chars (want {lo}-{hi})")
        if not scan.canonical.startswith(BASE):
            errors.append(f"{rel}: canonical {scan.canonical!r} is not under {BASE}")
        if not scan.jsonld:
            errors.append(f"{rel}: no JSON-LD block")
        for block in scan.jsonld:
            try:
                json.loads(block)
            except json.JSONDecodeError as exc:
                errors.append(f"{rel}: JSON-LD does not parse: {exc}")

        for url, tag in scan.links:
            if url.startswith(("mailto:", "tel:", "data:", "#")):
                continue
            if url.startswith(("http://", "https://")):
                host = url.split("//", 1)[1].split("/", 1)[0]
                if host == BASE.split("//", 1)[1]:
                    continue  # canonical / hreflang / og metadata
                if tag == "a":
                    if host not in ALLOWED_EXTERNAL_HOSTS:
                        warnings.append(f"{rel}: external link to {host}")
                else:
                    errors.append(f"{rel}: {tag} loads third-party resource {url}")
                continue
            target = resolve(url)
            if target is None or not target.exists():
                errors.append(f"{rel}: broken internal link {url}")
    return len(pages)


def check_sitemap(errors: list[str]) -> int:
    tree = ET.parse(DIST / "sitemap.xml")
    urls = tree.getroot().findall(f"{SITEMAP_NS}url")
    for url in urls:
        loc = url.find(f"{SITEMAP_NS}loc").text or ""
        path = loc.replace(BASE, "", 1)
        target = resolve(path)
        if target is None or not target.exists():
            errors.append(f"sitemap.xml: {loc} has no file in dist")
        if not url.findall(f"{XHTML_NS}link"):
            warnings.append(f"sitemap.xml: {loc} has no hreflang alternates")
    return len(urls)


def check_machine_files(errors: list[str], warnings: list[str]) -> None:
    robots = (DIST / "robots.txt").read_text("utf-8")
    if f"Sitemap: {BASE}/sitemap.xml" not in robots:
        errors.append("robots.txt: missing Sitemap directive")
    for bot in ("GPTBot", "ClaudeBot", "PerplexityBot", "Baiduspider"):
        if f"User-agent: {bot}" not in robots:
            errors.append(f"robots.txt: {bot} not addressed")

    llms = (DIST / "llms.txt").read_text("utf-8")
    if not llms.startswith(f"# {SITE['brand']}"):
        errors.append("llms.txt: must start with an H1 of the site name")
    for link in re.findall(r"\]\((https?://[^)]+)\)", llms):
        if not link.startswith(BASE):
            errors.append(f"llms.txt: off-site link {link}")

    product = json.loads((DIST / "product.json").read_text("utf-8"))
    for field in ("name", "version", "markets", "capabilities", "delivery", "boundaries", "support"):
        if not product.get(field):
            errors.append(f"product.json: missing {field}")

    full = (DIST / "llms-full.txt").read_text("utf-8")
    for page in sorted(DIST.rglob("*.html")):
        if page.name == "404.html":
            continue
        title = re.search(r"<title>(.*?)</title>", page.read_text("utf-8"), re.S)
        if title and html.unescape(title.group(1)).strip() not in full:
            warnings.append(f"llms-full.txt: no section for {page.relative_to(DIST)}")

    for feed in ("feed.xml", "feed.en.xml"):
        ET.parse(DIST / feed)


def main() -> int:
    errors: list[str] = []
    warnings: list[str] = []
    pages = check_html(errors, warnings)
    urls = check_sitemap(errors)
    check_machine_files(errors, warnings)

    for w in warnings:
        print("WARN ", w)
    for e in errors:
        print("ERROR", e)
    print(f"checked {pages} pages, {urls} sitemap URLs, {len(warnings)} warnings, {len(errors)} errors")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
