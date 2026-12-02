"""Tests for the insight layer and the search fallback (no network).

Run:  python3 tests/test_insights.py
"""

import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from server import build_insights, pool_row


def _row(symbol, score=50.0, vol=10_000, liq=20_000, change=5.0, flags=None, dex="raydium"):
    return {
        "token_symbol": symbol, "token_name": symbol,
        "volume_24h_usd": vol, "liquidity_usd": liq,
        "change_24h_pct": change, "score": score, "risk_flags": flags or [],
        "dex": dex,
    }


def _prev(**overrides):
    snap = {
        "date": "2026-12-01", "feed": "trending", "pool_count": 4,
        "total_vol": 100_000, "concentration": 50.0, "median_score": 50.0,
        "survival_count": 1, "survival_total": 4,
        "dex_top": "raydium", "dex_top_share": 60.0, "dex_shares": {"raydium": 60.0},
        "mover_symbol": "AAA", "mover_change": 5.0, "mover_vol": 10_000,
    }
    snap.update(overrides)
    return snap


def test_day_over_day_reports_changes():
    rows = [_row("AAA", vol=90_000, score=60.0), _row("BBB", vol=5_000, score=55.0),
            _row("CCC", vol=5_000, score=50.0), _row("DDD", vol=1_000, score=45.0)]
    out = build_insights("trending", rows, previous=_prev())
    text = " ".join(out["lines"])
    assert "vs 2026-12-01" in text, out
    assert "concentration" in text.lower() or "Median Gem score" in text, out
    assert out["compared_to"] == "2026-12-01", out


def test_first_day_says_so_plainly():
    out = build_insights("trending", [_row("AAA")])
    text = " ".join(out["lines"])
    assert "First day tracked" in text, out
    assert "vs yesterday" not in text, out
    assert out["compared_to"] is None, out


def test_same_day_snapshot_is_never_a_change():
    # A snapshot from today must not produce "vs yesterday" lines: a
    # same-day re-read is not a new day of data.
    prev = _prev(date="2026-12-02")
    out = build_insights("trending", [_row("AAA")], previous=prev)
    assert "vs 2026-12-02" not in " ".join(out["lines"]), out
    assert "First day tracked" not in " ".join(out["lines"]), out
    assert out["compared_to"] is None, out


def test_trivial_changes_are_not_reported():
    rows = [_row("AAA", vol=90_000, score=50.0), _row("BBB", vol=5_000, score=50.0),
            _row("CCC", vol=5_000, score=50.0), _row("DDD", vol=1_000, score=50.0)]
    prev = _prev(total_vol=101_000, concentration=99.0, median_score=50.0,
                 dex_top_share=100.0)
    out = build_insights("trending", rows, previous=prev)
    text = " ".join(out["lines"])
    assert "little changed" in text, out
    assert "is up" not in text and "is down" not in text, out


def test_dex_share_line_names_the_leading_dex():
    rows = [_row("AAA", vol=80_000, dex="raydium"), _row("BBB", vol=20_000, dex="orca")]
    out = build_insights("trending", rows, previous=None)
    text = " ".join(out["lines"])
    assert "raydium leads" in text.lower(), out
    assert "80.0%" in text, out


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
