"""Tests for the tail-1 scoring model (no network, no key needed).

Run:  python3 -m pytest tests/ -q     (if pytest is installed)
  or:  python3 tests/test_scoring.py  (stdlib unittest fallback)
"""

import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from scoring import age_score, liquidity_score, momentum_score, rank_pools, score_pool


def _pool(reserve=100_000, vol24=50_000, change24=10.0, created="2026-11-20T00:00:00Z",
          traders=500, buys=100, sells=90, fdv=1_000_000):
    return {"attributes": {
        "reserve_in_usd": str(reserve),
        "volume_usd": {"h24": str(vol24)},
        "price_change_percentage": {"h24": str(change24)},
        "pool_created_at": created,
        "fdv_usd": str(fdv),
        "transactions": {"h24": {"buys": buys, "sells": sells, "unique_traders": traders}},
    }}


def test_components_are_bounded():
    s = score_pool(_pool())
    assert 0 <= s["score"] <= 100, s
    for name, value in s["components"].items():
        assert 0 <= value <= 25 if name in ("liquidity", "volume") else 0 <= value <= 20, (name, value)
    assert s["model"] == "tail-1"
    assert len(s["why"]) == 5


def test_more_liquidity_scores_higher():
    assert liquidity_score(1_000_000) > liquidity_score(1_000)


def test_momentum_is_capped():
    assert momentum_score(1000) == 20.0
    assert momentum_score(-1000) == 0.0
    assert momentum_score(0) == 10.0


def test_age_peaks_at_7_to_30_days():
    assert age_score(15) == 12.0
    assert age_score(0.1) < age_score(3) < age_score(15)
    assert age_score(400) < age_score(15)
    assert age_score(None) == 6.0


def test_small_pools_score_near_zero_on_size_components():
    # Recalibration (2026-12-02): a $1k-reserve / $10k-volume pool with
    # few traders should not sail through on log-scale saturation.
    from scoring import activity_score, liquidity_score, volume_score
    assert liquidity_score(1_000) == 0.0
    assert volume_score(10_000) == 0.0
    assert activity_score(10) == 0.0
    assert liquidity_score(1_000_000) > 15.0
    assert volume_score(10_000_000) > 15.0


def test_typical_trending_pool_scores_mid_range():
    # A pool with the live trending feed's typical fields (reserve ~$300k,
    # 24h volume ~$1.6M, ~3,000 traders, 15 days old, flat price) should
    # land in the 50-65 band — not 75+ — so Sparkling stays rare.
    s = score_pool(_pool(reserve=300_000, vol24=1_600_000, change24=0.0,
                         created="2026-11-17T00:00:00Z", traders=3000))
    assert 50.0 <= s["score"] <= 65.0, s


def test_low_liquidity_is_flagged_not_hidden():
    s = score_pool(_pool(reserve=100))
    assert any("Low liquidity" in f for f in s["risk_flags"])


def test_ranking_is_deterministic():
    pools = [_pool(reserve=10_000), _pool(reserve=1_000_000), _pool(reserve=100_000)]
    ranked = rank_pools(pools)
    scores = [s["score"] for s, _ in ranked]
    assert scores == sorted(scores, reverse=True)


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
