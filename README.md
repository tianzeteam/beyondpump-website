# BeyondPump marketing site

Static, bilingual (zh-Hans / en) marketing site for BeyondPump, written for prospective buyers rather than engineers.
No framework, no runtime dependencies: `build.py` is stdlib Python.

## Build

```bash
python3 build.py     # writes dist/
python3 check.py     # links, JSON-LD, sitemap, hreflang, machine files
```

Production (beyondpump.app) is published to GitHub Pages via
`deploy-pages.sh`. A mirror is deployed on Vercel (project
`beyondpump-website`, config in `vercel.json`): the project is connected to
this repository, so pushes to `main` auto-deploy to production there.
`dist/` is generated and gitignored; never edit it by hand.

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
- `llms-full.zh.txt` / `llms-full.en.txt` — per-language full text
- IndexNow key file at the dist root (key in `site.json`); `deploy-pages.sh` pings all sitemap URLs after publishing
- `product.json` — machine-readable venues (program IDs), features, risk controls, API routes, known limitations
- `feed.xml` / `feed.en.xml` — Atom feeds for blog posts
- per-page JSON-LD: Organization, WebSite, SoftwareApplication,
  BreadcrumbList, TechArticle, FAQPage

## Changing the domain

Edit `url` in `site.json`, then rebuild. Canonical tags, hreflang, sitemap,
feeds, `llms*.txt` and `product.json` all follow it. Note that `.app` is on the
HSTS preload list, so production must serve HTTPS.

## Adding a page

1. Create `content/<key>.zh.html` and `content/<key>.en.html` with front matter.
2. Add `{"key": "<key>", "label": "…"}` to both `nav` arrays in `site.json`
   (skip this for blog posts).
3. Run `python3 build.py && python3 check.py`.

## Content rules

The site sells a product, not an implementation. Keep it commercial:

- Lead with the buyer's problem and the outcome, not with how it is built.
- No source code, file paths, config keys, program IDs, HTTP routes or stack
  names in customer-facing copy.
- No invented numbers: no latency benchmarks, win rates, AUM, testimonials or
  pricing. Pricing is "ask us" and is answered on Telegram.
- State the limits plainly (no position caps, no daily loss limits, no token
  authority checks, no return guarantees). It is a trust asset, not a weakness.
- Chinese copy is written natively, English copy is written natively; they carry
  the same facts but are not literal translations.

## SEO and AI indexing

`build.py` regenerates from one page registry: `sitemap.xml` (with hreflang
alternates), `robots.txt` (search + AI crawler blocks), `llms.txt` (product
facts + English and Chinese page lists), `llms-full.txt` / `llms-full.zh.txt`
/ `llms-full.en.txt`, `product.json` (markets, capabilities in both languages,
delivery, onboarding, boundaries, support), Atom feeds, the IndexNow key
file, and per-page JSON-LD (Organization, WebSite, SoftwareApplication,
BreadcrumbList, BlogPosting, FAQPage). FAQPage coverage includes home, the
FAQ page and the features/markets/service/security pages. Blog posts get a
templated footer (related pages, more posts, CTA) plus in-body contextual
links. Per-page `updated` dates in front matter drive sitemap `lastmod` —
no rebuild churn. Search-console submission and off-site distribution
checklist/drafts: `docs/distribution.md`.
