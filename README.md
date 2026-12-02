# Solana Hidden Gems Screener

> Tokens beyond the top 100 — the small, new and overlooked coins on Solana, ranked so you can spot the interesting ones early.

A live dashboard that ranks newly active Solana DEX pools by a transparent **Gem score (0–100)**, and explains what is driving hidden gems today.

**Live demo:** https://oceanwavye.github.io/solana-hidden-gems-screener/

**Hackathon:** Analytics track, Superteam + CoinGecko Long Tail hackathon (1–15 December 2026).
**Entrant:** Oceanwavye — https://superteam.fun/earn/t/Oceanwavye

Data by CoinGecko API.

## What it does

- **Feeds:** Trending Solana pools, or Newest Solana pools — live from CoinGecko, no mock data.
- **Ranking:** every pool gets a Gem score from 0–100, with its five components shown on the row so the ranking can be checked.
- **Filters:** minimum liquidity, minimum 24h volume; sort by Gem score, 24h volume, newest pool, or 24h change.
- **Search:** token name, symbol, or Solana mint address.
- **Detail view:** price, volume, liquidity, FDV, 24h trades and traders, the five score components with a plain-English reason for each, risk flags, token details, and a 30-day daily-close chart, with a link out to GeckoTerminal.
- **Today's takeaway:** a short insight box generated from the live feed — volume concentration (top-3 share of 24h volume), new-pool survival (how many newest pools already clear $5k liquidity and $1k volume), and the day's biggest mover, counted only on real volume. It gives no Buy / Watch / Avoid verdict.

## How the Gem score works (0–100)

| Component | Max | Formula |
|---|---|---|
| Liquidity | 25 | `25 * min(1, log10(reserve_usd + 10) / 6)` |
| Volume | 25 | `25 * min(1, log10(vol24_usd + 10) / 7)` |
| Momentum | 20 | `clamp(10 + h24_change_pct * 0.08, 0, 20)` |
| Age | 15 | <1d: 5, 1–7d: 12, 7–30d: 15, 30–180d: 10, >180d: 6, unknown: 8 |
| Activity | 15 | `15 * min(1, log10(unique_traders_24h + 1) / 4)` |

Risk flags are shown separately and never hidden inside the score: low liquidity (<$5k), thin 24h volume (<$1k), extreme 24h move (>150%), pool less than 1 hour old, one-sided trading (>3:1 buys/sells), and high FDV (>$50M) on low liquidity (<$50k).

## How CoinGecko API is used

CoinGecko data is the core of the product — every row, price and chart point comes from it at request time (60-second cache, no mock or seed data):

- **Discovery:** trending and newest Solana pools (`/networks/solana/trending_pools`, `/networks/solana/new_pools`, `include=base_token,dex`).
- **Token detail:** `/networks/solana/tokens/{address}?include=top_pools` (supply, market cap, top pools).
- **Pool detail and chart:** `/networks/solana/pools/{address}` and `/networks/solana/pools/{address}/ohlcv/day` (30 daily closes).
- **Search:** `/search/pools?query=…&network=solana`.

The Python server (`app/`) proxies CoinGecko so an API key never reaches the browser. Without a key it uses the documented keyless GeckoTerminal public API; with a key it switches to the CoinGecko Pro/Demo `/onchain/*` paths. The public live demo is the static build at the repo root, which calls the keyless API directly from the browser. "Data by CoinGecko API" is shown in the header, footer, detail view and API responses.

## How Solana is used

Everything in the product is Solana-only: every pool, token and search is scoped to the `solana` network, every token is addressed by its Solana mint address, and every pool is a Solana DEX pool (Raydium, Orca, PumpSwap, Meteora, Jupiter and the other Solana DEXes the API returns). Pool age is the Solana pool's creation time, and the newest-pools feed is Solana pools created minutes ago. Nothing in this project touches another chain.

## Run it locally

```bash
cd app
python3 server.py          # http://127.0.0.1:8000 — Python 3.12, stdlib only, no dependencies
```

For higher rate limits, copy `.env.example` to `.env` and set `COINGECKO_API_KEY` and `COINGECKO_API_PLAN=demo|pro`. The key is read from the environment or `app/.env` only — it is never sent to the browser, logged, or committed.

To serve just the static demo:

```bash
python3 -m http.server 8001   # then open http://127.0.0.1:8001/
```

Tests (no network needed):

```bash
python3 app/tests/test_scoring.py
python3 app/tests/test_insights.py
```

## Project structure

```
.
├── index.html, app.js, scoring.js, styles.css   # static live demo (GitHub Pages)
├── app/
│   ├── server.py        # stdlib HTTP server + CoinGecko proxy + 60s cache
│   ├── scoring.py       # Gem score model (pure, tested)
│   ├── static/          # dashboard shell, app logic, styles
│   ├── tests/           # scoring and insight tests
│   ├── .env.example     # key template — never commit a real .env
│   ├── DEMO_SCRIPT.md   # 3-minute demo video script
│   └── SUBMISSION_DRAFT.md
└── README.md
```

## Limits

- The keyless feed returns 20 pools per page (trending / new); pagination beyond page 1 is not wired up yet.
- The 30-day chart shows daily closes only.

## Disclaimer

A screener, not investment advice. Small, new Solana tokens can lose most of their value in minutes; low-liquidity pools are easy to move and hard to exit.
