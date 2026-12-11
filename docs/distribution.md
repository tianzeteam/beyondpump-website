# Distribution and submission checklist

Off-site work that supports the on-site SEO/AI indexing in `build.py`.
Status key: [tool] things already automated in this repo; [manual] things only
the project owner can do (accounts/credentials). Copy below is factual — no
win rates, user counts, or traction numbers, per the content rules in README.

## Search engines and AI crawlers

- [tool] `robots.txt` allows search and AI crawlers (GPTBot, OAI-SearchBot,
  ChatGPT-User, ClaudeBot/Claude-User, PerplexityBot/User, Google-Extended,
  Applebot-Extended, CCBot, Bingbot, Baiduspider, Bytespider, Sogou,
  YisouSpider) and references the sitemap.
- [tool] **IndexNow**: `site.json` carries `indexnow_key`; every build writes
  `/<key>.txt` at the dist root, and `deploy-pages.sh` POSTs all sitemap URLs
  to `api.indexnow.org` after publishing. Bing (and Yandex) pick the site up
  from that ping — no separate submission needed.
- [manual] Google Search Console: add `beyondpump.app`, verify (DNS TXT or
  deployed verification file), submit `sitemap.xml`.
- [manual] Bing Webmaster Tools: import from GSC or verify manually; IndexNow
  pings above keep URLs fresh afterwards.
- [manual] Baidu Ziyuan (百度资源平台) and Yandex Webmaster: submit
  `sitemap.xml` — mainly relevant for zh-CN (Baidu) discovery.
- [manual] After each deploy, spot-check: site appears for
  `BeyondPump` / `Solana 聪明钱包跟单系统` queries; re-submit changed URLs in
  GSC only if indexing lags.

## Entity presence (sameAs targets)

Create/claim, then these URLs can be added to `Organization.sameAs` in
`build.py:organization()`:

- [manual] X/Twitter brand account — post link to site; keep a pinned intro
  (draft below).
- [manual] Telegram channel (separate from the personal support handle) —
  publish the blog posts there on release; pin the demo CTA.
- [manual] GitHub organisation profile linking `beyondpump.app`.

## GitHub (marketing-site repo is public)

Repo description:

> BeyondPump — Solana smart-wallet copy trading system (self-hosted).
> Marketing site, bilingual zh/en, built for search and AI indexing.

Topics: `solana`, `copy-trading`, `trading-bot`, `pump-fun`, `raydium`,
`meteora`, `llms-txt`

If/when a public product repo exists, its README should carry the same
one-line summary, the six supported markets, the non-custodial boundary
statement, and a link to https://beyondpump.app — and the site nav/org schema
should list it in `sameAs`.

## Draft: X/Twitter intro pin

EN:
> BeyondPump follows Solana smart wallets you choose — per-wallet
> take-profit, stop-loss and sizing, across Pump.fun, PumpSwap, Raydium and
> Meteora. Self-hosted: your keys never leave your server. No position caps,
> no daily loss breaker, no return promises — stated plainly at
> beyondpump.app

ZH:
> BeyondPump 跟单你指定的 Solana 聪明钱包：每个钱包独立的止盈止损与仓位
> 规则，覆盖 Pump.fun、PumpSwap、Raydium 与 Meteora。自托管部署，私钥
> 不离你的服务器。没有仓位上限和单日熔断，也不承诺收益——边界都写在
> beyondpump.app

## Draft: Telegram pinned post

> BeyondPump — Solana 聪明钱包跟单系统
> 选好钱包、设好止盈止损，买入与卖出自动执行。六个市场：Pump.fun、
> PumpSwap、Raydium V4 / Launchpad / CPMM、Meteora DBC。
> 自托管或代部署，资金与私钥自持。不支持 DLMM 与 Jupiter 路由。
> 详情：https://beyondpump.app · 咨询请私聊

## Draft: Product Hunt

- Name: BeyondPump
- Tagline: Self-hosted Solana smart-wallet copy trading
- Description: Follow the wallets you choose; per-wallet take-profit,
  stop-loss and sizing rules execute automatically across six Solana
  markets, with a browser console. Non-custodial — keys stay on your server.
  Limits are published, not buried: no position caps, no daily loss breaker,
  no token-authority checks, DLMM/Jupiter unsupported, no return guarantees.

## Syndication rules

- Mirror/Substack/Medium reposts of blog posts are welcome **only** with a
  canonical link back to the `beyondpump.app` original — never the reverse.
- Community posts (X, Telegram groups, forums): answer the question first,
  link the relevant guide second. No link-spam; one useful answer beats ten
  advertisements for AI/search reputation signals.
