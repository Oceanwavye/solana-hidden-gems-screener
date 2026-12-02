"""Tests for pagination + megafilter in server.build_board (no network).

The upstream is stubbed, and snapshots are redirected to a temp file, so
these tests never touch the live API or the real app/data/snapshots.json.

Run:  python3 tests/test_board.py
"""

import json
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import server


def _pool(symbol, address, reserve=300_000, vol=1_600_000, change=5.0,
          dex="pumpswap", created="2026-11-20T00:00:00Z", traders=3000):
    return {
        "attributes": {
            "address": "POOL_" + address,
            "name": symbol + " / SOL",
            "base_token_price_usd": "0.01",
            "volume_usd": {"h24": str(vol)},
            "price_change_percentage": {"h24": str(change)},
            "reserve_in_usd": str(reserve),
            "pool_created_at": created,
            "fdv_usd": "1000000",
            "market_cap_usd": "500000",
            "transactions": {"h24": {"buys": 100, "sells": 90, "unique_traders": traders}},
        },
        "relationships": {
            "base_token": {"data": {"id": "solana_TOK_" + address}},
            "dex": {"data": {"id": dex}},
        },
    }


def _payload(pools):
    included = [
        {"id": "solana_TOK_" + p["attributes"]["address"][5:],
         "attributes": {"address": "TOK_" + p["attributes"]["address"][5:],
                        "name": p["attributes"]["name"].split(" / ")[0],
                        "symbol": p["attributes"]["name"].split(" / ")[0]}}
        for p in pools
    ]
    return {"data": pools, "included": included}


_PAGES = {
    ("trending", 1): _payload([_pool("AAA", "A1"), _pool("BBB", "B1")]),
    ("trending", 2): _payload([_pool("CCC", "C1"), _pool("DDD", "D1")]),
    ("megafilter", 1): _payload([_pool("MEGA", "M1", reserve=5_000_000, vol=9_000_000)]),
}


def _fake_upstream(path, params=None):
    params = params or {}
    page = int(params.get("page", 1))
    if "megafilter" in path:
        return 200, _PAGES[("megafilter", 1)]
    if "trending_pools" in path:
        return 200, _PAGES[("trending", page)]
    if "new_pools" in path:
        return 200, _PAGES[("trending", page)]
    return 404, {"error": "not stubbed"}


def _setup(tmpdir):
    server.upstream_get = _fake_upstream
    server.SNAPSHOT_FILE = os.path.join(tmpdir, "snapshots.json")
    server.DATA_DIR = tmpdir


def test_page_2_returns_different_pools():
    with tempfile.TemporaryDirectory() as tmp:
        _setup(tmp)
        _, b1 = server.build_board("trending", 0, 0, "score", page=1)
        _, b2 = server.build_board("trending", 0, 0, "score", page=2)
        assert b1["page"] == 1 and b2["page"] == 2, (b1["page"], b2["page"])
        assert b1["rows"][0]["pool_address"] != b2["rows"][0]["pool_address"]
        assert b1["rows"][0]["token_symbol"] == "AAA"
        assert b2["rows"][0]["token_symbol"] == "CCC"


def test_megafilter_without_key_returns_400():
    with tempfile.TemporaryDirectory() as tmp:
        _setup(tmp)
        server.API_KEY = ""
        status, payload = server.build_board("megafilter", 0, 0, "score", page=1)
        assert status == 400, payload
        assert "API key" in payload["error"], payload


def test_megafilter_with_key_returns_filtered_pools():
    with tempfile.TemporaryDirectory() as tmp:
        _setup(tmp)
        server.API_KEY = "test-key-not-real"
        try:
            status, payload = server.build_board("megafilter", 0, 0, "score", page=1)
        finally:
            server.API_KEY = ""
        assert status == 200, payload
        assert payload["feed"] == "megafilter"
        assert payload["rows"][0]["token_symbol"] == "MEGA"
        assert "Megafilter set" in payload["insight"]["lines"][0], payload["insight"]


def test_snapshot_saved_only_on_page_1():
    with tempfile.TemporaryDirectory() as tmp:
        _setup(tmp)
        server.build_board("trending", 0, 0, "score", page=2)
        assert not os.path.exists(server.SNAPSHOT_FILE), "page 2 must not write a snapshot"
        server.build_board("trending", 0, 0, "score", page=1)
        assert os.path.exists(server.SNAPSHOT_FILE)
        saved = json.load(open(server.SNAPSHOT_FILE))
        assert "trending:2026-12-02" in saved or any(
            k.startswith("trending:") for k in saved), saved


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
