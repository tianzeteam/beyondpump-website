# BeyondPump marketing site

Static, bilingual (zh-Hans / en) site for the copy-trade bot in this repository.
No framework, no runtime dependencies: `build.py` is stdlib Python.

## Build

```bash
python3 website/build.py     # writes website/dist/
python3 website/check.py     # links, JSON-LD, sitemap, hreflang, machine files
```

Deploy by uploading `website/dist/` to any static host or to a Vercel/Netlify
project. `dist/` is generated and gitignored; never edit it by hand.

## Layout

| Path | Purpose |
| --- | --- |
| `site.json` | Brand, canonical URL, nav, product facts. **Single source of truth.** |
| `templates/base.html` | Page shell: meta, hreflang, OG, JSON-LD slot, nav, footer |
| `content/<key>.<lang>.html` | Page body + `<!--meta {…}-->` front matter (JSON) |
| `content/posts/<slug>.<lang>.html` | Blog post body + front matter with `date` |
| `static/` | CSS, icons, OG image, manifest (copied verbatim to `dist/static/`) |
| `dist/` | Build output (generated) |

Front-matter fields: `title`, `description` (both required), `keywords`,
`nav_label`, `date` (posts), `faq` (`[{"q": …, "a": …}]`) plus `faq_title`.
`faq` renders visible Q&A **and** the `FAQPage` JSON-LD from one source.

## Generated for search and AI indexing

`build.py` regenerates all of these from the same page registry, so they cannot
drift from the HTML:

- `sitemap.xml` — every canonical URL with `xhtml:link` hreflang alternates
- `robots.txt` — explicit blocks for search and AI crawlers, sitemap reference
- `llms.txt` / `llms-full.txt` — curated index and full text ([llmstxt.org](https://llmstxt.org/))
- `product.json` — machine-readable venues (program IDs), features, risk controls, API routes, known limitations
- `feed.xml` / `feed.en.xml` — Atom feeds for blog posts
- per-page JSON-LD: Organization, WebSite, SoftwareApplication,
  BreadcrumbList, TechArticle, FAQPage

## Changing the domain

Edit `url` in `site.json`, then rebuild. Canonical tags, hreflang, sitemap,
feeds, `llms*.txt` and `product.json` all follow it.

## Adding a page

1. Create `content/<key>.zh.html` and `content/<key>.en.html` with front matter.
2. Add `{"key": "<key>", "label": "…"}` to both `nav` arrays in `site.json`
   (skip this for blog posts).
3. `python3 website/build.py && python3 website/check.py`.

## Content rules

Pages are written from the shipped source, not from marketing claims. When the
code contradicts the README, the code wins, and the site states the limitation
(for example: `batch_sell_config` is not wired into any live sell path; max hold
time is recorded but never read; `simulate_mode` only guards the Raydium V4 buy
path). Keep that property when editing: no latency numbers, no invented
benchmarks, no testimonials.
