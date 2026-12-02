# Superteam Earn submission draft — Solana Hidden Gems Screener

**Track:** Analytics, Data & Media with CoinGecko Data
**Entrant:** Ocean Wavye — https://superteam.fun/earn/t/Oceanwavye
**Status:** DRAFT — do not submit until the placeholders below are filled.

## Project title

Solana Hidden Gems Screener

## Description

A live dashboard that ranks newly-active, hidden-gem Solana DEX pools
and explains what's driving hidden gems today. Every row is a real Solana
pool from CoinGecko, ranked by a transparent Gem score (0–100) built
from liquidity, 24h volume, momentum, pool age and trader activity,
with risk flags shown separately — never hidden inside the score. On
top of the ranking, a "Today's takeaway" insight box reads the whole
live feed and reports volume concentration, new-pool survival, and the
day's biggest mover (only counted on real volume, so a tiny pool can't
fake a move). It answers the Analytics question — is the insight
original, accurate, and worth sharing? — rather than giving a trading
verdict: the app gives no Buy / Watch / Avoid call.

## Live demo

https://muse.ai/s/solana-long-tail-screener-xvxm7lxk4xrl42j/BUynjAsd-fN7r9w91Bzviug9LAhtdlQlleAlAhY1pHQ

## Public GitHub repo

**PLACEHOLDER — repo URL to be filled when the repo is pushed.**
Local repo is committed and ready; pushing needs the user's GitHub
username. Expected form: https://github.com/<GITHUB_USERNAME>/solana-hidden-gems-screener

## Demo video

**PLACEHOLDER — video URL to be filled after recording.**
Record from `app/DEMO_SCRIPT.md`, max 3 minutes, upload to YouTube /
Loom / X, viewable by anyone with the link.

## Screenshots

In the repo at `app/screenshots/` (2–4 for the submission form):

- `01-dashboard-trending.png` — Trending feed, ranked board
- `02-newest-feed.png` — Newest Solana pools feed
- `03-detail-view.png` — Detail view with score breakdown and chart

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

All of it. This project was built from 1 Dec 2026 for this hackathon,
as the rules require (only new work from 1 Dec onwards). No code is
reused from our earlier Token Radar entry — only the *concept* of a
transparent, checkable score. Every file in `app/` and `demo-static/`
was written fresh for this entry, including the Gem score model,
the insight layer, the server proxy and the static demo build.

## Attribution

"Data by CoinGecko API" is shown in the header, footer, detail view
and API responses, wherever CoinGecko data appears.
