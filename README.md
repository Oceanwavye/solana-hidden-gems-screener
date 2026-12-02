# Solana Hidden Gems Screener — v1

> **Branding note:** the product is branded **Hidden Gems** in the UI —
> "Tokens beyond the top 100 — the small, new and overlooked coins on
> Solana, ranked so you can spot the interesting ones early." The event
> itself is still officially the **Long Tail hackathon** (see below), and
> the scoring model is still internally called tail-1 (UI label: Gem score).

Analytics-track entry for the **Superteam + CoinGecko Long Tail hackathon**
(1–15 Dec 2026, submit on Superteam Earn before 15 Dec 23:59 UTC, results 22 Dec).
Official listing: https://superteam.fun/earn/hackathon/long-tail
Builder Kit: https://gcko.io/ao8aje5
Entrant: Oceanwavye — https://superteam.fun/earn/t/Oceanwavye

**Prize aim: top 3 or nothing in cash.** Analytics track pays
1st $3,000 USDC + 1-year Lite API plan, 2nd $2,000 USDC + Lite plan,
3rd $1,250 USDC + Lite plan; 4th–5th get an Analyst plan only, no cash.
9 Analytics submissions had been counted at the 2 Dec check, so the
insight layer below is what this entry is competing on.

**Freshness:** built from 1 Dec 2026 for this hackathon, as the rules
require (only new work from 1 Dec onwards). No code is reused from our
earlier Token Radar entry — only the *concept* of a transparent,
checkable score. Every file in `app/` was written fresh for this entry.

A live web dashboard that ranks newly-active, hidden-gem Solana DEX pools.
Every screen carries **“Data by CoinGecko API”** attribution.

## Live demo

**Public live demo:** https://muse.ai/s/solana-long-tail-screener-xvxm7lxk4xrl42j/BUynjAsd-fN7r9w91Bzviug9LAhtdlQlleAlAhY1pHQ

The live demo is the **static build** of this same app (`demo-static/` at the
repo root): same tail-1 scoring, same insight layer, same feeds / filters /
search / detail view, calling the CoinGecko keyless GeckoTerminal API
(`api.geckoterminal.com/api/v2`) directly from the browser — verified
`access-control-allow-origin: *` on 2026-12-02, no API key, no mock data,
60-second in-memory cache per URL. Verified live 2026-12-02 02:36 UTC in a
headless browser: 20 trending pools loaded (CLAUDIA first, Gem score
90.8/100), newest feed loaded 20 pools, detail view opened with 30-day
daily-close chart. Screenshots in `app/screenshots/` (dashboard trending,
newest feed, detail view). Note: the VM's egress proxy blocks `muse.ai`,
so the live URL itself was verified through the artifact builder's audit
(zero console errors) and the identical static build was verified live
with real data from this machine — see the screenshots.

## What it does

- **Feeds:** Trending Solana pools, or Newest Solana pools
- **Ranking:** transparent Gem score, 0–100 (see below)
- **Filters:** minimum liquidity, minimum 24h volume; sort by score / volume /
  newest / 24h change
- **Search:** token name, symbol or contract address (Solana only)
- **Detail view:** price, volume, liquidity, FDV, 24h trades/traders, the five
  score components with plain-English reasons, risk flags, token details,
  and a 30-day daily-close chart, with a link out to GeckoTerminal
- **Today's takeaway (the Analytics lens):** a short narrative generated
  from the live feed — volume concentration (top-3 share of 24h volume),
  new-pool survival (how many newest pools already clear $5k liquidity
  and $1k volume), the day's biggest mover, and how many pools carry a
  risk flag. This is the insight the Analytics judges score on
  ("is the insight original and accurate, and would people share it?"),
  not a trading signal: the app gives no Buy/Watch/Avoid verdict.

## Scoring — tail-1 (fresh model, written for this entry)

Inspired by the *idea* of a transparent score, but none of the arithmetic
is copied from our earlier Token Radar model (that ranked pre-token
protocols by an implied dollar value from TVL). Tail-1 scores **live
on-chain Solana pools** from the pool's own CoinGecko fields:

| Component | Max | Formula |
|---|---|---|
| Liquidity | 25 | `25 * min(1, log10(reserve_usd + 10) / 6)` |
| Volume | 25 | `25 * min(1, log10(vol24_usd + 10) / 7)` |
| Momentum | 20 | `clamp(10 + h24_change_pct * 0.08, 0, 20)` |
| Age | 15 | <1d: 5, 1–7d: 12, 7–30d: 15, 30–180d: 10, >180d: 6, unknown: 8 |
| Activity | 15 | `15 * min(1, log10(unique_traders_24h + 1) / 4)` |

Risk flags are **shown, not hidden in the score**: low liquidity (<$5k),
thin volume (<$1k/24h), extreme 24h move (>150%), pool <1h old, one-sided
trading (>3:1 buys/sells), high FDV (>$50M) on low liquidity (<$50k).

## How CoinGecko API is used

- **Discovery:** trending Solana pools and newest Solana pools
  (`/networks/solana/trending_pools`, `/networks/solana/new_pools`,
  `include=base_token,dex`) — the two feeds the whole board is built from.
- **Token detail:** `/networks/solana/tokens/{address}?include=top_pools`
  for supply, market cap, CoinGecko coin id and the token's top pools.
- **Pool detail & chart:** `/networks/solana/pools/{address}` and
  `/networks/solana/pools/{address}/ohlcv/day` (30 daily closes).
- **Search:** `/search/pools?query=…&network=solana`.
- Every screen shows “Data by CoinGecko API”. The server caches upstream
  calls for 60 seconds and, when a key is configured, uses the matching
  CoinGecko Pro/Demo `/onchain/*` paths instead of the keyless
  GeckoTerminal surface — same response shape, higher limits.

## How Solana is used

- Everything in the product is Solana-only: every pool, token and search
  is scoped to the `solana` network, every token is addressed by its
  Solana mint address, and every pool is a Solana DEX pool (Raydium,
  Orca, PumpSwap, Meteora, Jupiter and the other Solana DEXes the API
  returns). Pool age is the Solana pool's creation time, and the
  “newest pools” feed is literally Solana pools minted minutes ago.
  Nothing in v1 touches another chain.

## CoinGecko endpoints actually used — verified live 2026-12-02

Verified with `curl` from this machine (no key):

| Endpoint | Result |
|---|---|
| `GET https://api.geckoterminal.com/api/v2/networks/solana/trending_pools?include=base_token,dex` | **200**, 20 pools |
| `GET https://api.geckoterminal.com/api/v2/networks/solana/new_pools?include=base_token,dex` | **200**, 20 pools, newest minted ~1 min before the call |
| `GET https://api.geckoterminal.com/api/v2/networks/solana/tokens/{address}?include=top_pools` | **200** |
| `GET https://api.geckoterminal.com/api/v2/networks/solana/pools/{address}` | **200** |
| `GET https://api.geckoterminal.com/api/v2/search/pools?query=…&network=solana` | **200** |
| `GET https://api.geckoterminal.com/api/v2/networks/solana/pools/{address}/ohlcv/day?aggregate=1&limit=30` | **200** |
| `GET https://api.geckoterminal.com/api/v2/networks/solana/tokens/{address}/info` | **200** (not used in v1 UI) |
| `GET https://api.coingecko.com/api/v3/simple/price?ids=solana…` | **200** (keyless, SOL context only) |
| `GET https://api.coingecko.com/api/v3/onchain/networks/solana/trending_pools` (no key) | **401** — “Requests without API key are not allowed” |
| `GET https://api.coingecko.com/api/v3/onchain/simple/networks/solana/token_price/…` (no key) | **401**, same reason |
| `GET https://api.coingecko.com/api/v3/onchain/pools/megafilter` (no key) | **401**, same reason |

So v1 works **without any key** via the documented Keyless Public API
(GeckoTerminal surface). When `COINGECKO_API_KEY` is set, the server
switches to the CoinGecko Pro/Demo `/onchain/*` paths with the matching
`x-cg-pro-api-key` / `x-cg-demo-api-key` header and the same response
shape. The key is read from the environment or `app/.env` and is never
sent to the browser, logged, or committed (see `.env.example`, `.gitignore`).

## How to run

```bash
cd app
python3 server.py          # http://127.0.0.1:8000  (Python 3.12, stdlib only, no deps)
```

Optional, for higher rate limits:

```bash
cp .env.example .env       # fill in COINGECKO_API_KEY, COINGECKO_API_PLAN=demo|pro
python3 server.py
```

Tests (no network):

```bash
python3 tests/test_scoring.py
python3 tests/test_insights.py
```

## Files

```
app/
  server.py        stdlib HTTP server + CoinGecko proxy + 60s cache
  scoring.py       tail-1 model (pure, tested)
  static/
    index.html     dashboard shell (attribution on every screen)
    app.js         filters, search, detail view, OHLCV chart
    styles.css     dark theme, no CDN
  tests/test_scoring.py
  .env.example     key template — never commit a real .env
  README.md        this file
```

## Live vs mocked

- **Live:** every pool row, price, volume, liquidity, age, trader count and
  OHLCV point comes from CoinGecko/GeckoTerminal at request time
  (60-second server cache). No mock or seed data anywhere in v1.
- **Known limits:** the keyless feed returns 20 pools per page (trending /
  new); pagination beyond page 1 is not wired up yet. The `megafilter`
  screener endpoint needs a key and is not used in v1. The 30-day chart is
  daily closes only.

## Still missing for submission

- [x] Exact per-place Analytics prizes + prior-work rule — confirmed:
      top 3 cash ($3,000 / $2,000 / $1,250 USDC), 4th–5th Analyst plan
      only; only new work from 1 Dec; this build is fresh, no Token Radar code
- [x] Insight layer (Today's takeaway) for the Analytics lens
- [ ] Public GitHub repo (this `app/` tree, with `.env` excluded by `.gitignore`)
- [x] Live app link — public demo at https://muse.ai/s/solana-long-tail-screener-xvxm7lxk4xrl42j/BUynjAsd-fN7r9w91Bzviug9LAhtdlQlleAlAhY1pHQ (static build in `demo-static/`, same scoring/insight as `app/`)
- [ ] Demo video, up to 3 min (feed → filter → detail view → takeaway)
- [x] 2–4 screenshots / GIFs of the dashboard and detail view — `app/screenshots/01-dashboard-trending.png`, `02-newest-feed.png`, `03-detail-view.png`, captured live 2026-12-02
- [ ] Build-in-public post on X tagging @coingecko_api and @superteam
- [ ] Superteam Earn submission (live link, repo, video, README) before
      15 Dec 23:59 UTC
- [ ] API key claim — **handled separately by the user, not by this build:**
      form https://tally.so/r/4arjxO closes 12 Dec; Analyst plan, 500k calls,
      500 RPM, free until 31 Dec. Do not fill it in here.
- [ ] Page 2+ pagination, megafilter when a key is present, token
      `info` (GT score / safety) in the detail view

## Disclaimer

A screener, not investment advice. Long-tail Solana tokens can lose most
of their value in minutes.
