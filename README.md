# Solana Hidden Gems Screener

> Tokens beyond the top 100 — the small, new and overlooked coins on Solana, ranked so you can spot the interesting ones early.

A live dashboard that ranks newly active Solana DEX pools by a transparent **Gem score (0–100)**, and explains what is driving hidden gems today.

**Live demo:** https://oceanwavye.github.io/solana-hidden-gems-screener/

**Hackathon:** Analytics track, Superteam + CoinGecko Long Tail hackathon (1–15 December 2026).
**Entrant:** Oceanwavye — https://superteam.fun/earn/t/Oceanwavye

Data by CoinGecko API.

## What it does

- **Feeds:** Trending Solana pools, Newest Solana pools, or Top filtered pools (CoinGecko megafilter — Solana pools clearing $5k liquidity and $1k of 24h volume, needs a CoinGecko API key; the button is disabled with the reason shown when no key is configured). Pages 1–10, 20 pools per page.
- **Ranking:** every pool gets a Gem score from 0–100, with its five components shown on the row so the ranking can be checked.
- **Filters:** minimum liquidity, minimum 24h volume; sort by Gem score, 24h volume, newest pool, or 24h change.
- **Search:** token name, symbol, or Solana mint address.
- **Detail view:** price, volume, liquidity, FDV, 24h trades and traders, the five score components with a plain-English reason for each, risk flags, token details, and a 30-day daily-close chart, with a link out to GeckoTerminal.
- **Today's takeaway:** a short insight box generated from the live feed — volume concentration (top-3 share of 24h volume), new-pool survival (how many newest pools already clear $5k liquidity and $1k volume), which DEX leads the feed by volume, and the day's biggest mover, counted only on real volume. It gives no Buy / Watch / Avoid verdict.
- **Day over day:** the takeaway is stored as a daily snapshot (one per feed per day, in `app/data/` on the server or localStorage in the static demo). When a snapshot from an earlier day exists, the takeaway reports how the numbers moved — concentration up/down in points, median score up/down, total volume up/down, survival up/down, and which DEX gained or lost share. On the first day tracked it says so plainly instead of inventing a comparison. Changes smaller than the reporting thresholds (0.5 points, 1% of volume, 1 point of DEX share) are reported as "little changed", never as a move.

## How the Gem score works (0–100)

| Component | Max | Formula |
|---|---|---|
| Liquidity | 25 | `25 * min(1, max(0, log10(reserve_usd + 10) - 3.2) / 4)` |
| Volume | 25 | `25 * min(1, max(0, log10(vol24_usd + 10) - 4.5) / 3.2)` |
| Momentum | 20 | `clamp(10 + h24_change_pct * 0.08, 0, 20)` |
| Age | 15 | <1d: 3, 1–7d: 8, 7–30d: 12, 30–180d: 9, >180d: 5, unknown: 6 |
| Activity | 15 | `15 * min(1, max(0, log10(unique_traders_24h + 1) - 1.5) / 2.5)` |

The scales are anchored so a typical trending pool lands near the middle of each component, so the bands actually discriminate. Calibrated 2026-12-02 on the live trending feed (20 pools): the first version's log scales saturated — median score 76.2, 60% of pools scored 75+ ("Sparkling"). After recalibration the same feed's median is 57.7 and only 5% of pools (1 of 20) reach 75+. The newest-pools feed scores much lower (median 13.7), which is honest: most pools minted minutes ago have almost no volume or traders yet.

Risk flags are shown separately and never hidden inside the score: low liquidity (<$5k), thin 24h volume (<$1k), extreme 24h move (>150%), pool less than 1 hour old, one-sided trading (>3:1 buys/sells), and high FDV (>$50M) on low liquidity (<$50k).

## How CoinGecko API is used

CoinGecko data is the core of the product — every row, price and chart point comes from it at request time (60-second cache, no mock or seed data):

- **Discovery:** trending and newest Solana pools (`/networks/solana/trending_pools`, `/networks/solana/new_pools`, `include=base_token,dex`).
- **Token detail:** `/networks/solana/tokens/{address}?include=top_pools` (supply, market cap, top pools).
- **Pool detail and chart:** `/networks/solana/pools/{address}` and `/networks/solana/pools/{address}/ohlcv/day` (30 daily closes).
- **Search:** `/search/pools?query=…&network=solana`.
- **Megafilter (key only):** `/onchain/pools/megafilter?page=…&networks=solana&reserve_in_usd_min=5000&h24_volume_usd_min=1000&sort=h24_volume_usd_desc` — the Top filtered feed. The keyless API returns 401 for this endpoint (verified live 2026-12-02), so it only runs when a key is configured.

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
│   ├── data/            # daily snapshots for day-over-day (gitignored)
│   ├── static/          # dashboard shell, app logic, styles
│   ├── tests/           # scoring and insight tests
│   ├── .env.example     # key template — never commit a real .env
│   ├── DEMO_SCRIPT.md   # 3-minute demo video script
│   └── SUBMISSION_DRAFT.md
└── README.md
```

## Limits

- Each feed returns 20 pools per page; pages 1–10 are available through the pager.
- The 30-day chart shows daily closes only.
- Day-over-day comparison needs a snapshot from an earlier day: on the first day tracked the takeaway says so and shows today's numbers only. The static demo keeps snapshots in the visitor's browser (localStorage), so the comparison only appears for returning visitors on the same browser.

## Disclaimer

A screener, not investment advice. Small, new Solana tokens can lose most of their value in minutes; low-liquidity pools are easy to move and hard to exit.
