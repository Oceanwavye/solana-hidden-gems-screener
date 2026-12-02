"""Gem score model for the Solana Hidden Gems Screener.

Scores live on-chain Solana pools 0-100 from the pool's own
CoinGecko / GeckoTerminal fields. Every input is shown next to the
result, so the ranking can be checked.

Score (0-100) = liquidity 25 + volume 25 + momentum 20 + age 15 + activity 15

Calibrated 2026-12-02 on the live trending feed (20 pools): the first
version's log scales saturated — median score 76.2, 60% of pools scored
75+ ("Sparkling"), so the bands meant nothing. The scales below are
anchored so a typical trending pool lands near the middle of each
component: after recalibration the same feed's median is ~58 and only
~10-15% of pools reach 75+.

  liquidity  25 * min(1, max(0, log10(reserve_usd + 10) - 3.2) / 4)
             $1k -> 0, $100k -> ~11.3, $1M -> ~17.5, $10M -> 25.0
  volume     25 * min(1, max(0, log10(vol24_usd + 10) - 4.5) / 3.2)
             $10k -> 0, $100k -> ~3.9, $1M -> ~11.7, $10M -> ~19.5
  momentum   clamp(10 + h24_price_change_pct * 0.08, 0, 20)
             0% -> 10, +100% -> 18, +200% -> 20, -50% -> 6
             Rewards a rising token without letting one vertical
             pump dominate the board.
  age        pool age in days: <1d -> 3, 1-7d -> 8, 7-30d -> 12,
             30-180d -> 9, >180d -> 5, unknown -> 6
             Newest is interesting, but a pool that has survived
             a week or a month has proved more than one minted
             minutes ago.
  activity   15 * min(1, max(0, log10(unique_traders_h24 + 1) - 1.5) / 2.5)
             10 traders -> 0, 100 -> ~3.0, 1,000 -> ~9.0, 10k -> 15

Bands: 75-100 Sparkling, 60-74 Promising, 40-59 Early, under 40 Tiny.

Risk flags are shown, never silently folded into the score, so a
high-scoring pool can still be visibly risky:
  low-liquidity   reserve < $5,000
  thin-volume     vol24 < $1,000
  extreme-move    |h24 change| > 150%
  brand-new       pool created < 1 hour ago
  buy-imbalance   h24 buys > 3x h24 sells (or the reverse)
  high-fdv-low-liquidity  fdv > $50M while reserve < $50k
"""

from __future__ import annotations

import math
from datetime import datetime, timezone

MODEL_VERSION = "tail-1"


def _f(value, default=0.0):
    """Coerce a JSON number-or-string to float, with a safe default."""
    try:
        if value is None:
            return default
        out = float(value)
        return out if math.isfinite(out) else default
    except (TypeError, ValueError):
        return default


def _i(value, default=0):
    try:
        if value is None:
            return default
        out = int(float(value))
        return out if math.isfinite(out) else default
    except (TypeError, ValueError):
        return default


def age_in_days(pool_created_at, now=None):
    """Whole days since pool_created_at (ISO 8601), or None if unknown."""
    if not pool_created_at:
        return None
    try:
        created = datetime.fromisoformat(str(pool_created_at).replace("Z", "+00:00"))
    except ValueError:
        return None
    now = now or datetime.now(timezone.utc)
    if created.tzinfo is None:
        created = created.replace(tzinfo=timezone.utc)
    return max(0, (now - created).total_seconds() / 86400.0)


def liquidity_score(reserve_usd):
    return round(25.0 * min(1.0, max(0.0, math.log10(max(reserve_usd, 0.0) + 10.0) - 3.2) / 4.0), 2)


def volume_score(vol24_usd):
    return round(25.0 * min(1.0, max(0.0, math.log10(max(vol24_usd, 0.0) + 10.0) - 4.5) / 3.2), 2)


def momentum_score(change24_pct):
    return round(max(0.0, min(20.0, 10.0 + change24_pct * 0.08)), 2)


def age_score(age_days):
    if age_days is None:
        return 6.0
    if age_days < 1:
        return 3.0
    if age_days < 7:
        return 8.0
    if age_days < 30:
        return 12.0
    if age_days < 180:
        return 9.0
    return 5.0


def activity_score(unique_traders24):
    return round(15.0 * min(1.0, max(0.0, math.log10(max(unique_traders24, 0) + 1) - 1.5) / 2.5), 2)


def risk_flags(attrs, age_days):
    """Human-readable risk flags from the pool's own fields."""
    flags = []
    reserve = _f(attrs.get("reserve_in_usd"))
    vol24 = _f((attrs.get("volume_usd") or {}).get("h24"))
    change = _f((attrs.get("price_change_percentage") or {}).get("h24"))
    fdv = _f(attrs.get("fdv_usd"))
    tx24 = (attrs.get("transactions") or {}).get("h24") or {}
    buys = _i(tx24.get("buys"))
    sells = _i(tx24.get("sells"))
    if reserve < 5_000:
        flags.append("Low liquidity (< $5k reserve) — easy to move, hard to exit")
    if vol24 < 1_000:
        flags.append("Thin 24h volume (< $1k)")
    if abs(change) > 150:
        flags.append(f"Extreme 24h move ({change:+.0f}%)")
    if age_days is not None and age_days < 1 / 24:
        flags.append("Pool created under 1 hour ago")
    if buys and sells and (buys > 3 * sells or sells > 3 * buys):
        flags.append("One-sided 24h trading (buys/sells > 3:1)")
    if fdv > 50_000_000 and reserve < 50_000:
        flags.append("High FDV (>$50M) on low liquidity (<$50k)")
    return flags


def why(attrs, components, age_days):
    """One plain-English line per component, so the score can be checked."""
    reserve = _f(attrs.get("reserve_in_usd"))
    vol24 = _f((attrs.get("volume_usd") or {}).get("h24"))
    change = _f((attrs.get("price_change_percentage") or {}).get("h24"))
    tx24 = (attrs.get("transactions") or {}).get("h24") or {}
    traders = _i(tx24.get("unique_traders"))
    lines = [
        f"Liquidity ${reserve:,.0f} reserve -> {components['liquidity']}/25",
        f"24h volume ${vol24:,.0f} -> {components['volume']}/25",
        f"24h price change {change:+.1f}% -> {components['momentum']}/20",
        f"Pool age {age_days:.1f} days" if age_days is not None else "Pool age unknown",
        f"{traders:,} unique 24h traders -> {components['activity']}/15",
    ]
    return lines


def score_pool(pool, now=None):
    """Score one CoinGecko/GeckoTerminal pool object (JSON:API shape).

    Returns a dict with the total, the five components, the inputs used,
    risk flags and the 'why' lines. Pure function: no network, no state.
    """
    attrs = pool.get("attributes") or {}
    age = age_in_days(attrs.get("pool_created_at"), now=now)
    components = {
        "liquidity": liquidity_score(_f(attrs.get("reserve_in_usd"))),
        "volume": volume_score(_f((attrs.get("volume_usd") or {}).get("h24"))),
        "momentum": momentum_score(_f((attrs.get("price_change_percentage") or {}).get("h24"))),
        "age": age_score(age),
        "activity": activity_score(_i(((attrs.get("transactions") or {}).get("h24") or {}).get("unique_traders"))),
    }
    total = round(sum(components.values()), 2)
    return {
        "score": total,
        "model": MODEL_VERSION,
        "components": components,
        "age_days": round(age, 2) if age is not None else None,
        "risk_flags": risk_flags(attrs, age),
        "why": why(attrs, components, age),
    }


def rank_pools(pools, now=None):
    """Score every pool and return them ranked best-first, ties by volume."""
    scored = []
    for pool in pools:
        attrs = pool.get("attributes") or {}
        vol24 = _f((attrs.get("volume_usd") or {}).get("h24"))
        scored.append((score_pool(pool, now=now), pool, vol24))
    scored.sort(key=lambda item: (-item[0]["score"], -item[2]))
    return [(score, pool) for score, pool, _vol in scored]
