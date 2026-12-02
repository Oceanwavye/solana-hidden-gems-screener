"""Tests for the insight layer and the search fallback (no network).

Run:  python3 tests/test_insights.py
"""

import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from server import build_insights, pool_row


def _row(symbol, score=50.0, vol=10_000, liq=20_000, change=5.0, flags=None):
    return {
        "token_symbol": symbol, "token_name": symbol,
        "volume_24h_usd": vol, "liquidity_usd": liq,
        "change_24h_pct": change, "score": score, "risk_flags": flags or [],
    }


def test_trending_insight_reports_concentration():
    rows = [_row("AAA", vol=90_000), _row("BBB", vol=5_000), _row("CCC", vol=5_000),
            _row("DDD", vol=1_000)]
    out = build_insights("trending", rows)
    # top 3 of 101k = 100k -> 99.0%
    assert "99.0%" in out["lines"][0], out
    assert out["headline"]


def test_new_insight_reports_survival():
    rows = [_row("AAA", vol=5_000, liq=10_000), _row("BBB", vol=10, liq=100)]
    out = build_insights("new", rows)
    assert "1 of 2 newest pools" in out["lines"][0], out


def test_insight_never_gives_buy_watch_avoid_verdict():
    out = build_insights("trending", [_row("AAA")])
    text = " ".join([out["headline"]] + out["lines"]).lower()
    assert "buy" not in text and "avoid" not in text


def test_search_pool_row_falls_back_to_pool_name():
    pool = {"attributes": {
        "address": "POOL1", "name": "CLAUDIA / SOL",
        "base_token_price_usd": "0.01", "volume_usd": {"h24": "1000"},
        "price_change_percentage": {"h24": "1.0"},
        "reserve_in_usd": "5000", "pool_created_at": "2026-12-01T00:00:00Z",
        "transactions": {"h24": {"buys": 1, "sells": 1, "unique_traders": 2}},
    }, "relationships": {
        "base_token": {"data": {"id": "solana_2j5SaS7xy776qCBpyPQbZjyQSAtKiFgrwjfErthnW2ZM"}},
        "dex": {"data": {"id": "pumpswap"}},
    }}
    score = {"score": 42.0, "model": "tail-1",
             "components": {}, "age_days": 1.0, "risk_flags": [], "why": []}
    row = pool_row(pool, score, included={})
    assert row["token_symbol"] == "CLAUDIA", row
    assert row["token_address"] == "2j5SaS7xy776qCBpyPQbZjyQSAtKiFgrwjfErthnW2ZM", row


if __name__ == "__main__":
    import traceback
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    failed = 0
    for test in tests:
        try:
            test()
            print(f"PASS {test.__name__}")
        except Exception:
            failed += 1
            print(f"FAIL {test.__name__}")
            traceback.print_exc()
    raise SystemExit(1 if failed else 0)
