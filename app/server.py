"""Solana Hidden Gems Screener — v1 server (Python standard library only).
   Product brand: Hidden Gems (see BRAND in static/app.js). The scoring model
   is still internally called tail-1; only user-facing wording changed.

Serves the static dashboard and proxies CoinGecko API calls so the
API key (when present) never reaches the browser.

Upstream selection, in order:
  1. If COINGECKO_API_KEY is set in the environment or in app/.env:
     CoinGecko Pro/Demo API — base https://pro-api.coingecko.com/api/v3
     (plan=pro) or https://api.coingecko.com/api/v3 (plan=demo),
     header x-cg-pro-api-key / x-cg-demo-api-key, paths /onchain/...
  2. Otherwise: the keyless GeckoTerminal public API —
     https://api.geckoterminal.com/api/v2/networks/solana/...
     This is the documented Keyless Public API surface. Verified live
     2026-12-02: trending_pools, new_pools, tokens/{address},
     pools/{address}, search/pools and pools/{address}/ohlcv/day all
     return 200 without a key. The CoinGecko /onchain/* endpoints on
     api.coingecko.com return 401 without a key (verified live), so
     they are only used in mode 1.

A 60-second in-memory cache per upstream URL keeps us well inside the
keyless ~5 calls/min limit and the Demo 30 calls/min limit.

Run:  python3 server.py            (serves http://127.0.0.1:8000)
      COINGECKO_API_KEY=... python3 server.py   (optional, keyed mode)
      PORT=8000 python3 server.py
Never put a real key in this file or in git — use .env (see .env.example).
"""

from __future__ import annotations

import json
import os
import time
import urllib.parse
import urllib.request
import urllib.error
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

from scoring import rank_pools

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
STATIC_DIR = os.path.join(BASE_DIR, "static")
ATTRIBUTION = "Data by CoinGecko API"

# ---------------------------------------------------------------- .env
def load_dotenv(path):
    if not os.path.exists(path):
        return
    for line in open(path, encoding="utf-8"):
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


load_dotenv(os.path.join(BASE_DIR, ".env"))

API_KEY = os.environ.get("COINGECKO_API_KEY", "").strip()
API_PLAN = os.environ.get("COINGECKO_API_PLAN", "demo").strip().lower()  # demo|pro
PORT = int(os.environ.get("PORT", "8000"))

if API_KEY:
    if API_PLAN == "pro":
        UPSTREAM_BASE = "https://pro-api.coingecko.com/api/v3/onchain"
        API_HEADER = "x-cg-pro-api-key"
    else:
        UPSTREAM_BASE = "https://api.coingecko.com/api/v3/onchain"
        API_HEADER = "x-cg-demo-api-key"
    UPSTREAM_MODE = f"coingecko-{API_PLAN}"
else:
    UPSTREAM_BASE = "https://api.geckoterminal.com/api/v2"
    API_HEADER = None
    UPSTREAM_MODE = "geckoterminal-keyless"

# ---------------------------------------------------------------- cache
_CACHE: dict = {}
CACHE_TTL = 60.0


def upstream_get(path, params=None):
    """GET one upstream URL (cached 60s). Returns (status, parsed_json)."""
    query = urllib.parse.urlencode(params or {})
    url = UPSTREAM_BASE + path + ("?" + query if query else "")
    now = time.time()
    hit = _CACHE.get(url)
    if hit and now - hit[0] < CACHE_TTL:
        return 200, hit[1]
    req = urllib.request.Request(url, headers={"Accept": "application/json"})
    if API_HEADER:
        req.add_header(API_HEADER, API_KEY)
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        _CACHE[url] = (now, data)
        return 200, data
    except urllib.error.HTTPError as exc:
        try:
            body = json.loads(exc.read().decode("utf-8"))
        except Exception:
            body = {"error": f"upstream HTTP {exc.code}"}
        return exc.code, body
    except Exception as exc:  # network / timeout / bad JSON
        return 502, {"error": str(exc)}


def upstream_path(kind, **kw):
    """Same logical resource, mapped onto whichever upstream is in use.
    Both upstreams share these relative paths: the CoinGecko base already
    ends in /onchain, the GeckoTerminal base is the API root."""
    if kind == "trending":
        return "/networks/solana/trending_pools"
    if kind == "new":
        return "/networks/solana/new_pools"
    if kind == "token":
        return f"/networks/solana/tokens/{kw['address']}"
    if kind == "pool":
        return f"/networks/solana/pools/{kw['address']}"
    if kind == "search":
        return "/search/pools"
    if kind == "ohlcv":
        return f"/networks/solana/pools/{kw['address']}/ohlcv/day"
    if kind == "megafilter":
        # Pro/Demo only: the keyless GeckoTerminal API returns 401 here.
        return "/pools/megafilter"
    raise ValueError(f"unknown upstream kind: {kind}")


# ------------------------------------------------------------- shaping
def _f(value, default=0.0):
    try:
        out = float(value)
        return out if out == out and abs(out) != float("inf") else default
    except (TypeError, ValueError):
        return default


def pool_row(pool, score, included):
    """One ranked row for the dashboard, from a JSON:API pool object."""
    attrs = pool.get("attributes") or {}
    rel = pool.get("relationships") or {}
    base_id = ((rel.get("base_token") or {}).get("data") or {}).get("id", "")
    dex_id = ((rel.get("dex") or {}).get("data") or {}).get("id", "")
    token = included.get(base_id, {})
    token_attrs = token.get("attributes") or {}
    # Search results carry no `included` block, so fall back to the pool
    # name ("CLAUDIA / SOL") for the token name/symbol and to the
    # relationship id for the token address.
    pool_name = attrs.get("name") or ""
    name_parts = [p.strip() for p in pool_name.split("/") if p.strip()]
    fallback_symbol = name_parts[0] if name_parts else ""
    fallback_address = base_id.replace("solana_", "") if base_id else ""
    vol = attrs.get("volume_usd") or {}
    change = attrs.get("price_change_percentage") or {}
    tx24 = (attrs.get("transactions") or {}).get("h24") or {}
    return {
        "rank": 0,  # filled in after sorting
        "pool_address": attrs.get("address"),
        "pool_name": attrs.get("name"),
        "token_address": token_attrs.get("address") or fallback_address,
        "token_name": token_attrs.get("name") or fallback_symbol,
        "token_symbol": token_attrs.get("symbol") or fallback_symbol,
        "token_image": token_attrs.get("image_url"),
        "dex": dex_id,
        "price_usd": _f(attrs.get("base_token_price_usd")),
        "change_24h_pct": _f(change.get("h24")),
        "change_1h_pct": _f(change.get("h1")),
        "volume_24h_usd": _f(vol.get("h24")),
        "volume_1h_usd": _f(vol.get("h1")),
        "liquidity_usd": _f(attrs.get("reserve_in_usd")),
        "fdv_usd": _f(attrs.get("fdv_usd")),
        "market_cap_usd": _f(attrs.get("market_cap_usd")),
        "pool_created_at": attrs.get("pool_created_at"),
        "trades_24h": int(_f(tx24.get("buys")) + _f(tx24.get("sells"))),
        "unique_traders_24h": int(_f(tx24.get("unique_traders"))),
        "score": score["score"],
        "model": score["model"],
        "components": score["components"],
        "age_days": score["age_days"],
        "risk_flags": score["risk_flags"],
        "why": score["why"],
    }


# ------------------------------------------------------------- insight
def _pct(part, whole):
    return round(100.0 * part / whole, 1) if whole else 0.0


# ------------------------------------------- daily snapshots (day-over-day)
# One snapshot per feed per UTC date, kept in app/data/snapshots.json.
# The file is gitignored: it is local history, not part of the product.
# A snapshot is only ever written from live rows fetched just now, and a
# change is only ever reported against a snapshot from an earlier date —
# never invented, never a same-day "change" of ~0.
DATA_DIR = os.path.join(BASE_DIR, "data")
SNAPSHOT_FILE = os.path.join(DATA_DIR, "snapshots.json")


def snapshot_for(feed, rows):
    """The feed's key numbers today, in a form a later day can compare to."""
    total_vol = sum(r["volume_24h_usd"] for r in rows)
    top3_vol = sum(r["volume_24h_usd"] for r in sorted(rows, key=lambda r: -r["volume_24h_usd"])[:3])
    scores = sorted(r["score"] for r in rows)
    median_score = scores[len(scores) // 2] if scores else 0.0
    survived = [r for r in rows if r["liquidity_usd"] >= 5_000 and r["volume_24h_usd"] >= 1_000]
    leaders = [r for r in rows if r["volume_24h_usd"] >= 1_000]
    mover = max(leaders, key=lambda r: r["change_24h_pct"], default=None)
    dex_vol = {}
    for r in rows:
        dex = (r.get("dex") or "").strip()
        if dex:
            dex_vol[dex] = dex_vol.get(dex, 0.0) + r["volume_24h_usd"]
    dex_shares = {d: _pct(v, total_vol) for d, v in dex_vol.items()}
    dex_top = max(dex_shares, key=lambda d: dex_shares[d], default=None)
    return {
        "date": time.strftime("%Y-%m-%d", time.gmtime()),
        "feed": feed,
        "pool_count": len(rows),
        "total_vol": round(total_vol, 2),
        "concentration": _pct(top3_vol, total_vol),
        "median_score": round(median_score, 1),
        "survival_count": len(survived),
        "survival_total": len(rows),
        "dex_top": dex_top,
        "dex_top_share": dex_shares.get(dex_top) if dex_top else None,
        "dex_shares": dex_shares,
        "mover_symbol": (mover["token_symbol"] or mover["token_name"]) if mover else None,
        "mover_change": round(mover["change_24h_pct"], 1) if mover else None,
        "mover_vol": round(mover["volume_24h_usd"], 2) if mover else None,
    }


def load_snapshots():
    try:
        with open(SNAPSHOT_FILE, encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def previous_snapshot(feed, today):
    """The latest snapshot for this feed from a date before today, or None."""
    best = None
    for snap in load_snapshots().values():
        if snap.get("feed") != feed or not snap.get("date") or snap["date"] >= today:
            continue
        if best is None or snap["date"] > best["date"]:
            best = snap
    return best


def save_snapshot(snap):
    try:
        os.makedirs(DATA_DIR, exist_ok=True)
        data = load_snapshots()
        data[f"{snap['feed']}:{snap['date']}"] = snap
        tmp = SNAPSHOT_FILE + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, sort_keys=True)
        os.replace(tmp, SNAPSHOT_FILE)
    except Exception as exc:  # snapshots must never break the board
        print(f"snapshot save failed: {exc}")


def _change_lines(today, prev):
    """Honest day-over-day lines: only changes big enough to mean something.
    Thresholds keep same-day noise and rounding out of the story."""
    lines = []
    d = today["concentration"] - prev["concentration"]
    if abs(d) >= 0.5:
        lines.append(
            f"Volume concentration is {'up' if d > 0 else 'down'} {abs(d):.1f} points "
            f"vs {prev['date']} ({prev['concentration']}% → {today['concentration']}% of 24h volume in the top 3)."
        )
    d = today["median_score"] - prev["median_score"]
    if abs(d) >= 0.5:
        lines.append(
            f"Median Gem score is {'up' if d > 0 else 'down'} {abs(d):.1f} points "
            f"vs {prev['date']} ({prev['median_score']} → {today['median_score']})."
        )
    if prev.get("total_vol") and today["total_vol"]:
        pct_change = 100.0 * (today["total_vol"] - prev["total_vol"]) / prev["total_vol"]
        if abs(pct_change) >= 1.0:
            lines.append(
                f"Total 24h volume is {'up' if pct_change > 0 else 'down'} {abs(pct_change):.0f}% "
                f"vs {prev['date']} (${prev['total_vol']:,.0f} → ${today['total_vol']:,.0f})."
            )
    if today["feed"] == "new" and prev.get("survival_total"):
        if today["survival_count"] != prev["survival_count"]:
            lines.append(
                f"New-pool survival is {'up' if today['survival_count'] > prev['survival_count'] else 'down'}: "
                f"{today['survival_count']} of {today['survival_total']} newest pools clear the bar today "
                f"vs {prev['survival_count']} of {prev['survival_total']} on {prev['date']}."
            )
    if today.get("dex_top") and prev.get("dex_top"):
        if today["dex_top"] == prev["dex_top"]:
            d = (today["dex_top_share"] or 0) - (prev["dex_top_share"] or 0)
            if abs(d) >= 1.0:
                lines.append(
                    f"{today['dex_top']} {'gained' if d > 0 else 'lost'} share: "
                    f"{today['dex_top_share']}% of 24h volume today vs {prev['dex_top_share']}% on {prev['date']}."
                )
        else:
            lines.append(
                f"{today['dex_top']} leads today with {today['dex_top_share']}% of 24h volume, "
                f"taking over from {prev['dex_top']} ({prev['dex_top_share']}% on {prev['date']})."
            )
    return lines


def build_insights(feed, rows, previous=None):
    """Analytics lens: a short, original takeaway from this feed's pools.

    This is what makes the entry Analytics, not just a screener: it answers
    "what's driving hidden gems today, and is it healthy?" from the live data
    itself — volume concentration, new-pool survival, DEX share, and the
    day's mover — and, when a snapshot from an earlier day exists, how each
    of those moved vs that day. Every line is computed here from the fetched
    pools; nothing is hand-written per token, and no Buy/Watch/Avoid verdict
    is given.
    """
    if not rows:
        return {"headline": "No pools in this feed right now.", "lines": []}
    snap = snapshot_for(feed, rows)
    total_vol = snap["total_vol"]
    concentration = snap["concentration"]
    median_score = snap["median_score"]
    leaders = [r for r in rows if r["volume_24h_usd"] >= 1_000]
    mover = max(leaders, key=lambda r: r["change_24h_pct"], default=None)
    lines = []
    if feed == "trending":
        lines.append(
            f"Volume is {'concentrated' if concentration >= 60 else 'spread out'}: "
            f"the top 3 trending pools take {concentration}% of this feed's 24h volume "
            f"(${total_vol:,.0f} across {len(rows)} pools)."
        )
    elif feed == "new":
        lines.append(
            f"New-pool survival: {snap['survival_count']} of {len(rows)} newest pools already have "
            f"at least $5k liquidity and $1k of 24h volume; the rest are still unproven — "
            f"most new Solana pools never clear that bar."
        )
    else:  # megafilter: a quality-filtered set, not a "newest" feed
        lines.append(
            f"Megafilter set: {len(rows)} Solana pools clearing $5k liquidity and $1k of "
            f"24h volume, ranked by Gem score — the filter, not the trend, picked these."
        )
    if snap["dex_top"]:
        lines.append(
            f"{snap['dex_top']} leads this feed: {snap['dex_top_share']}% of 24h volume "
            f"runs through it."
        )
    if mover is not None:
        lines.append(
            f"Biggest mover: {mover['token_symbol'] or mover['token_name']} "
            f"{mover['change_24h_pct']:+.1f}% in 24h on ${mover['volume_24h_usd']:,.0f} volume, "
            f"Gem score {mover['score']:.1f}/100 — momentum, not just price."
        )
    else:
        lines.append(
            "No pool in this feed moved on more than $1k of 24h volume, "
            "so there is no meaningful mover to call out today."
        )
    flagged = sum(1 for r in rows if r["risk_flags"])
    lines.append(
        f"Median Gem score is {median_score:.1f}/100, and {flagged} of {len(rows)} pools "
        f"carry at least one risk flag (low liquidity, extreme move, or one-sided trading)."
    )
    compared_to = None
    if previous is not None and previous.get("date") and previous["date"] != snap["date"]:
        changes = _change_lines(snap, previous)
        if changes:
            lines.extend(changes)
            compared_to = previous["date"]
        else:
            lines.append("Versus yesterday, the tracked numbers are little changed.")
            compared_to = previous["date"]
    elif previous is None:
        lines.append(
            "First day tracked: this is today's baseline — check back tomorrow "
            "to see how these numbers moved."
        )
    headline = (
        f"{'Trending is concentrated' if feed == 'trending' and concentration >= 60 else 'Hidden gems are spread out today'} — "
        f"top 3 take {concentration}% of 24h volume; median score {median_score:.1f}/100."
        if feed == "trending"
        else f"{snap['survival_count']} of {len(rows)} newest pools look alive so far; median score {median_score:.1f}/100."
        if feed == "new"
        else f"Filtered pools, ranked by Gem score — median {median_score:.1f}/100."
    )
    return {"headline": headline, "lines": lines, "compared_to": compared_to, "snapshot": snap}


def _fetch_feed(feed, page):
    """One upstream call for one page of one feed. Returns (status, data)."""
    if feed == "megafilter":
        return upstream_get(
            upstream_path("megafilter"),
            {"page": page, "networks": "solana",
             "reserve_in_usd_min": 5_000, "h24_volume_usd_min": 1_000,
             "include": "base_token,dex", "sort": "h24_volume_usd_desc"},
        )
    return upstream_get(
        upstream_path(feed), {"include": "base_token,dex", "page": page}
    )


def _rows_from(data):
    pools = data.get("data") or []
    included = {item.get("id"): item for item in data.get("included") or []}
    return [pool_row(pool, score, included) for score, pool in rank_pools(pools)]


def build_board(feed, min_liquidity, min_volume, sort, page=1):
    """Fetch one page of one feed, score it, and build the takeaway.

    feed: "trending" | "new" | "megafilter". Megafilter needs a CoinGecko
    API key (the keyless API returns 401 for it, verified live 2026-12-02):
    it returns Solana pools clearing $5k liquidity and $1k of 24h volume,
    sorted by 24h volume — the quality-filtered set the other feeds cannot
    express. page is clamped to 1..10; each page is 20 pools.

    The takeaway and the daily snapshot always describe page 1 of the feed,
    never a later page: page 2's pools are not "today's" numbers. On a
    later page the page-1 call is served from the 60s upstream cache, so
    it costs no extra upstream request in practice.
    """
    page = max(1, min(10, int(page or 1)))
    if feed == "megafilter" and not API_KEY:
        return 400, {"error": "megafilter needs a CoinGecko API key — "
                              "run with COINGECKO_API_KEY set, or use the Trending / Newest feeds"}
    status, data = _fetch_feed(feed, page)
    if status != 200:
        return status, data
    all_rows = _rows_from(data)
    today = time.strftime("%Y-%m-%d", time.gmtime())
    if page == 1:
        insights = build_insights(feed, all_rows, previous=previous_snapshot(feed, today))
        save_snapshot(insights["snapshot"])
    else:
        status1, data1 = _fetch_feed(feed, 1)
        if status1 == 200:
            insights = build_insights(feed, _rows_from(data1),
                                       previous=previous_snapshot(feed, today))
        else:
            insights = build_insights(feed, all_rows, previous=None)
    rows = [
        row for row in all_rows
        if row["liquidity_usd"] >= min_liquidity and row["volume_24h_usd"] >= min_volume
    ]
    if sort == "volume":
        rows.sort(key=lambda r: -r["volume_24h_usd"])
    elif sort == "newest":
        rows.sort(key=lambda r: r["pool_created_at"] or "", reverse=True)
    elif sort == "change":
        rows.sort(key=lambda r: -r["change_24h_pct"])
    else:  # score (default)
        rows.sort(key=lambda r: -r["score"])
    for i, row in enumerate(rows):
        row["rank"] = i + 1
    return 200, {
        "attribution": ATTRIBUTION,
        "source": UPSTREAM_MODE,
        "feed": feed,
        "page": page,
        "fetched_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "model": "tail-1",
        "count": len(rows),
        "insight": insights,
        "rows": rows,
    }


# ---------------------------------------------------------------- server
class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=STATIC_DIR, **kwargs)

    def log_message(self, fmt, *args):  # keep the console readable
        print(f"{self.address_string()} {fmt % args}")

    def send_json(self, status, payload):
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        query = urllib.parse.parse_qs(parsed.query)
        path = parsed.path

        if path == "/api/health":
            return self.send_json(200, {
                "ok": True,
                "source": UPSTREAM_MODE,
                "key_configured": bool(API_KEY),
                "attribution": ATTRIBUTION,
            })

        if path == "/api/pools":
            feed = (query.get("feed", ["trending"])[0] or "trending").lower()
            if feed not in ("trending", "new", "megafilter"):
                return self.send_json(400, {"error": "feed must be trending, new or megafilter"})
            sort = (query.get("sort", ["score"])[0] or "score").lower()
            try:
                min_liq = float(query.get("min_liquidity", ["0"])[0] or 0)
                min_vol = float(query.get("min_volume", ["0"])[0] or 0)
                page = int(query.get("page", ["1"])[0] or 1)
            except ValueError:
                return self.send_json(400, {"error": "min_liquidity/min_volume/page must be numbers"})
            status, payload = build_board(feed, min_liq, min_vol, sort, page=page)
            return self.send_json(status, payload)

        if path == "/api/search":
            q = (query.get("q", [""])[0] or "").strip()
            if not q:
                return self.send_json(400, {"error": "q is required"})
            status, data = upstream_get(
                upstream_path("search"), {"query": q, "network": "solana"}
            )
            if status != 200:
                return self.send_json(status, data)
            pools = data.get("data") or []
            included = {item.get("id"): item for item in data.get("included") or []}
            rows = []
            for score, pool in rank_pools(pools[:20]):
                rows.append(pool_row(pool, score, included))
            for i, row in enumerate(rows):
                row["rank"] = i + 1
            return self.send_json(200, {
                "attribution": ATTRIBUTION, "source": UPSTREAM_MODE,
                "query": q, "count": len(rows), "rows": rows,
            })

        if path.startswith("/api/token/"):
            address = urllib.parse.unquote(path[len("/api/token/"):]).strip()
            if not address:
                return self.send_json(400, {"error": "token address is required"})
            status, data = upstream_get(
                upstream_path("token", address=address),
                {"include": "top_pools"},
            )
            if status != 200:
                return self.send_json(status, data)
            return self.send_json(200, {
                "attribution": ATTRIBUTION, "source": UPSTREAM_MODE,
                "data": data.get("data"), "included": data.get("included") or [],
            })

        if path.startswith("/api/pool/") and path.endswith("/ohlcv"):
            address = path[len("/api/pool/"):-len("/ohlcv")].strip("/")
            status, data = upstream_get(
                upstream_path("ohlcv", address=address),
                {"aggregate": "1", "limit": "30"},
            )
            return self.send_json(status, data)

        # Static files live in app/static/ and are served at the root:
        # / -> index.html, /app.js, /styles.css. Anything else that is
        # not /api/* is a 404 (no directory listing, no path traversal).
        if path in ("/", "/index.html", "/app.js", "/styles.css"):
            return super().do_GET()
        return self.send_json(404, {"error": "not found"})


if __name__ == "__main__":
    print(f"Solana Hidden Gems Screener v1 — http://127.0.0.1:{PORT}")
    print(f"Upstream: {UPSTREAM_MODE} ({UPSTREAM_BASE}) — key configured: {bool(API_KEY)}")
    print(f"Attribution: {ATTRIBUTION}")
    ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
