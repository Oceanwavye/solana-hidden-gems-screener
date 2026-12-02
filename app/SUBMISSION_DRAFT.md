# Superteam Earn submission draft — Solana Hidden Gems Screener

**Track:** Analytics, Data & Media with CoinGecko Data
**Entrant:** Ocean Wavye — https://superteam.fun/earn/t/Oceanwavye
**Status:** DRAFT — do not submit until the placeholders below are filled.

## Project title

Solana Hidden Gems Screener

## Description

A live dashboard that ranks newly-active, hidden-gem Solana DEX pools
and explains what's driving hidden gems today — and how that changed
since yesterday. Every row is a real Solana pool from CoinGecko, ranked
by a transparent Gem score (0–100) built from liquidity, 24h volume,
momentum, pool age and trader activity, with risk flags shown
separately — never hidden inside the score. On top of the ranking, a
"Today's takeaway" insight box reads the whole live feed and reports
volume concentration, new-pool survival, which DEX leads the feed, and
the day's biggest mover (only counted on real volume, so a tiny pool
can't fake a move) — and, when a snapshot from an earlier day exists,
how each of those numbers moved vs that day. The score is calibrated so
Sparkling (75+) is rare: on the 2 Dec trending feed the median was
57.7 and only 1 of 20 pools reached 75+. A third feed, Top filtered,
uses CoinGecko's megafilter to surface Solana pools clearing $5k
liquidity and $1k of 24h volume, and all feeds page through 10 pages
of 20 pools. It answers the Analytics question — is the insight
original, accurate, and worth sharing? — rather than giving a trading
verdict: the app gives no Buy / Watch / Avoid call.

## Live demo

https://oceanwavye.github.io/solana-hidden-gems-screener/

## Public GitHub repo

https://github.com/Oceanwavye/solana-hidden-gems-screener

## Demo video

**PLACEHOLDER — video URL to be filled after recording.**
Record from `app/DEMO_SCRIPT.md`, max 3 minutes, upload to YouTube /
Loom / X, viewable by anyone with the link.

## Screenshots

Fresh screenshots of the current light theme are still to be taken for
the submission form (2–4): dashboard (Trending feed), Newest feed,
and detail view with score breakdown and chart.

## How CoinGecko API is used

CoinGecko data is the core of the product — every row, price and chart
point comes from it at request time (60-second cache, no mock or seed
data anywhere):

- Discovery: trending and newest Solana pools
  (`/networks/solana/trending_pools`, `/networks/solana/new_pools`,
  `include=base_token,dex`)
- Token detail: `/networks/solana/tokens/{address}?include=top_pools`
  (supply, market cap, top pools)
- Pool detail and chart: `/networks/solana/pools/{address}` and
  `/networks/solana/pools/{address}/ohlcv/day` (30 daily closes)
- Search: `/search/pools?query=…&network=solana`

The Python server (`app/`) proxies CoinGecko so an API key never
reaches the browser; without a key it uses the documented keyless
GeckoTerminal public API, and with a key it switches to the CoinGecko
Pro/Demo `/onchain/*` paths. The public live demo is the static build
(`demo-static/`), which calls the keyless API directly from the browser.
The key lives in `app/.env` only, is gitignored, and is never committed.

## How Solana is used

Everything in the product is Solana-only: every pool, token and search
is scoped to the `solana` network, every token is addressed by its
Solana mint address, and every pool is a Solana DEX pool (Raydium,
Orca, PumpSwap, Meteora, Jupiter and the other Solana DEXes the API
returns). Pool age is the Solana pool's creation time, and the "newest
pools" feed is literally Solana pools minted minutes ago. Nothing in
v1 touches another chain.

## What was built fresh from 1 December

This project was built from 1 December 2026 for this hackathon, as the rules require (only new work from 1 December onwards). Every file was written fresh for this entry, including the Gem score model, the insight layer, the server proxy and the static demo build.

## Attribution

"Data by CoinGecko API" is shown in the header, footer, detail view
and API responses, wherever CoinGecko data appears.
