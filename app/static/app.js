/* Solana Hidden Gems Screener — frontend (vanilla JS, no build step).
   All data comes from this app's own /api/* proxy, never directly from
   CoinGecko in the browser, so no API key is ever exposed. */
/* BRAND — change the name in ONE place here to rebrand the whole site.
   Product name: "Hidden Gems" (full title "Solana Hidden Gems Screener").
   Plain-English tagline: "Tokens beyond the top 100 — the small, new and
   overlooked coins on Solana, ranked so you can spot the interesting ones early."
   The scoring model behind the "Gem score" is still internally called tail-1
   (MODEL_VERSION "tail-1" in scoring) — only the user-facing label changed. */
const BRAND = {
  name: "Hidden Gems",
  fullTitle: "Solana Hidden Gems Screener",
  tagline: "Tokens beyond the top 100 — the small, new and overlooked coins on Solana, ranked so you can spot the interesting ones early.",
  scoreName: "Gem score",
};
document.title = `${BRAND.fullTitle} — Data by CoinGecko API`;
const _bt = document.getElementById("brandTitle"); if (_bt) _bt.innerHTML = `Solana <span class="gem">${BRAND.name}</span> Screener`;
const _tg = document.getElementById("brandTagline"); if (_tg) _tg.textContent = `${BRAND.tagline} Data by CoinGecko API.`;
const _ft = document.getElementById("brandFooter"); if (_ft) _ft.innerHTML = `Data by CoinGecko API · <b>${BRAND.fullTitle}</b> v1 · Built for the CoinGecko × Superteam hackathon, Analytics track`;
const $ = (id) => document.getElementById(id);
const state = { feed: "trending", sort: "score", page: 1, rows: [] };

function updatePager(count) {
  $("pageLabel").textContent = `Page ${state.page}`;
  $("prevPage").disabled = state.page <= 1;
  $("nextPage").disabled = count < 20; // fewer than a full page: no more pages
}

// The Top filtered feed needs a CoinGecko API key (the keyless API
// returns 401 for megafilter). Ask the server; if there is no key, the
// button is disabled with the reason instead of being a dead button.
fetch("/api/health").then((r) => r.json()).then((h) => {
  const btn = $("megaBtn");
  if (btn && !h.key_configured) {
    btn.disabled = true;
    btn.title = "Top filtered needs a CoinGecko API key — run the server with COINGECKO_API_KEY set";
  }
}).catch(() => { /* health check is best-effort; the API error will explain */ });

const fmtUsd = (n) => {
  if (n == null || !isFinite(n)) return "—";
  if (Math.abs(n) >= 1e9) return "$" + (n / 1e9).toFixed(2) + "B";
  if (Math.abs(n) >= 1e6) return "$" + (n / 1e6).toFixed(2) + "M";
  if (Math.abs(n) >= 1e3) return "$" + (n / 1e3).toFixed(1) + "k";
  return "$" + n.toFixed(2);
};
const fmtPrice = (n) => {
  if (n == null || !isFinite(n) || n === 0) return "—";
  if (n < 0.01) return "$" + n.toFixed(6);
  if (n < 1) return "$" + n.toFixed(4);
  return "$" + n.toFixed(2);
};
const fmtPct = (n) => (n == null || !isFinite(n) ? "—" : (n >= 0 ? "+" : "") + n.toFixed(1) + "%");
const fmtAge = (d) => {
  if (d == null) return "—";
  if (d < 1) return Math.max(1, Math.round(d * 24)) + "h";
  if (d < 30) return d.toFixed(1) + "d";
  return Math.round(d) + "d";
};
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

async function loadBoard() {
  const err = $("error"); err.hidden = true;
  $("status").textContent = "Fetching live pools…";
  const params = new URLSearchParams({
    feed: state.feed,
    sort: state.sort,
    page: String(state.page),
    min_liquidity: $("minLiq").value || "0",
    min_volume: $("minVol").value || "0",
  });
  try {
    const res = await fetch("/api/pools?" + params);
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || ("HTTP " + res.status));
    state.rows = data.rows || [];
    $("meta").textContent = `Source: ${data.source} · ${data.count} pools · page ${data.page} · fetched ${data.fetched_at} · ${data.attribution}`;
    if (data.insight) {
      $("insightHeadline").textContent = data.insight.headline || "";
      $("insightList").innerHTML = (data.insight.lines || []).map((l) => `<li>${esc(l)}</li>`).join("");
    }
    $("status").textContent = data.count
      ? `${data.count} Solana pools — ${state.feed === "trending" ? "trending" : state.feed === "new" ? "newest" : "top filtered"} first, ranked by Gem score. Click a row for the detail view.`
      : "No pools match those filters — lower the minimums and try again.";
    updatePager(data.count);
    renderRows();
  } catch (e) {
    err.hidden = false;
    err.textContent = "Could not load live pools: " + e.message + ". Check the server is running and try Refresh.";
    $("status").textContent = "";
  }
}

function renderRows() {
  const tbody = $("rows");
  tbody.innerHTML = state.rows.map((r) => `
    <tr data-addr="${esc(r.token_address)}" data-pool="${esc(r.pool_address)}" style="cursor:pointer">
      <td>${r.rank}</td>
      <td><span class="token">${r.token_image ? `<img src="${esc(r.token_image)}" alt="">` : ""}
        <span><b>${esc(r.token_symbol || r.token_name || "—")}</b><small>${esc(r.token_name || "")} · ${esc(r.pool_name || "")}</small></span></span></td>
      <td class="num">${fmtPrice(r.price_usd)}</td>
      <td class="num ${r.change_24h_pct >= 0 ? "pos" : "neg"}">${fmtPct(r.change_24h_pct)}</td>
      <td class="num">${fmtUsd(r.volume_24h_usd)}</td>
      <td class="num">${fmtUsd(r.liquidity_usd)}</td>
      <td>${fmtAge(r.age_days)}</td>
      <td><span class="dex">${esc(r.dex || "—")}</span></td>
      <td><span class="score ${r.score >= 75 ? "gem-hot" : r.score >= 60 ? "gem-warm" : r.score >= 40 ? "gem-mild" : "gem-cool"}">${r.score.toFixed(1)}</span><span class="scorebar"><i style="width:${r.score}%"></i></span></td>
      <td>${(r.risk_flags || []).slice(0, 1).map((f) => `<span class="flag">⚠ ${esc(f.split(" — ")[0])}</span>`).join("")}</td>
    </tr>`).join("");
  tbody.querySelectorAll("tr").forEach((tr) => tr.addEventListener("click", () => openDetail(tr.dataset.addr, tr.dataset.pool)));
}

async function search(q) {
  const err = $("error"); err.hidden = true;
  $("status").textContent = `Searching Solana pools for “${q}”…`;
  try {
    const res = await fetch("/api/search?q=" + encodeURIComponent(q));
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || ("HTTP " + res.status));
    state.rows = data.rows || [];
    $("meta").textContent = `Source: ${data.source} · ${data.count} results · Data by CoinGecko API`;
    $("insightHeadline").textContent = `Search results for “${q}” — ranked by Gem score.`;
    $("insightList").innerHTML = `<li>${data.count} Solana pools matched. Open a row to see why it scored that way.</li>`;
    $("status").textContent = data.count ? `${data.count} pools matching “${q}”.` : `No Solana pools found for “${q}”.`;
    renderRows();
  } catch (e) {
    err.hidden = false;
    err.textContent = "Search failed: " + e.message;
  }
}

function drawChart(ohlcv) {
  const canvas = $("chart"); const ctx = canvas.getContext("2d");
  ctx.clearRect(0, 0, canvas.width, canvas.height);
  if (!ohlcv || !ohlcv.length) { $("chartNote").textContent = "No OHLCV history returned for this pool."; return; }
  const closes = ohlcv.map((c) => c[4]);
  const min = Math.min(...closes), max = Math.max(...closes);
  const range = max - min || 1;
  ctx.strokeStyle = "#7c3aed"; ctx.lineWidth = 2; ctx.beginPath();
  closes.forEach((v, i) => {
    const x = 20 + (i / (closes.length - 1)) * (canvas.width - 40);
    const y = canvas.height - 20 - ((v - min) / range) * (canvas.height - 40);
    i === 0 ? ctx.moveTo(x, y) : ctx.lineTo(x, y);
  });
  ctx.stroke();
  $("chartNote").textContent = `Daily closes, last ${closes.length} days — low ${fmtPrice(min)} · high ${fmtPrice(max)}. Data by CoinGecko API.`;
}

async function openDetail(tokenAddress, poolAddress) {
  const row = state.rows.find((r) => r.token_address === tokenAddress) || {};
  $("detailTitle").textContent = `${row.token_symbol || row.token_name || "Token"} — Gem score ${row.score != null ? row.score.toFixed(1) : "—"}/100`;
  $("detailSub").textContent = `${row.pool_name || ""} · ${row.dex || ""} · pool created ${row.pool_created_at || "—"}`;
  $("modal").hidden = false;
  const body = $("detailBody");
  const comps = row.components || {};
  const maxFor = { liquidity: 25, volume: 25, momentum: 20, age: 15, activity: 15 };
  body.innerHTML = `
    <div class="kv">
      <div><b>Price</b>${fmtPrice(row.price_usd)}</div>
      <div><b>24h change</b><span class="${row.change_24h_pct >= 0 ? "pos" : "neg"}">${fmtPct(row.change_24h_pct)}</span></div>
      <div><b>24h volume</b>${fmtUsd(row.volume_24h_usd)}</div>
      <div><b>Liquidity</b>${fmtUsd(row.liquidity_usd)}</div>
      <div><b>FDV</b>${fmtUsd(row.fdv_usd)}</div>
      <div><b>24h trades</b>${(row.trades_24h ?? 0).toLocaleString()} (${(row.unique_traders_24h ?? 0).toLocaleString()} traders)</div>
    </div>
    <h3>Why it scored ${row.score != null ? row.score.toFixed(1) : "—"}</h3>
    ${Object.entries(comps).map(([k, v]) => `<div class="comp"><span>${esc(k)}</span><span class="bar"><i style="width:${(v / maxFor[k]) * 100}%"></i></span><span>${v}/${maxFor[k]}</span></div>`).join("")}
    <ul>${(row.why || []).map((w) => `<li>${esc(w)}</li>`).join("")}</ul>
    ${(row.risk_flags || []).length ? `<h3>Risk flags</h3><p>${row.risk_flags.map((f) => `<span class="flag">⚠ ${esc(f)}</span>`).join("")}</p>` : "<p>No risk flags on the fields checked.</p>"}
    <p class="mono">Token: ${esc(tokenAddress || "")}<br>Pool: ${esc(poolAddress || "")}</p>
    <p><a href="https://www.geckoterminal.com/solana/pools/${esc(poolAddress || "")}" target="_blank" rel="noopener">Open this pool on GeckoTerminal ↗</a></p>
    <p id="tokenExtra">Loading token details…</p>`;
  drawChart([]);
  try {
    const [tokRes, ohlRes] = await Promise.all([
      fetch("/api/token/" + encodeURIComponent(tokenAddress)),
      fetch("/api/pool/" + encodeURIComponent(poolAddress) + "/ohlcv"),
    ]);
    const tok = await tokRes.json();
    const ohl = await ohlRes.json();
    const a = (tok.data && tok.data.attributes) || {};
    $("tokenExtra").innerHTML = tokRes.ok
      ? `Supply: ${a.normalized_total_supply || a.total_supply || "—"} · Market cap: ${fmtUsd(parseFloat(a.market_cap_usd || "0"))} · CoinGecko ID: ${esc(a.coingecko_coin_id || "—")}`
      : "Token details unavailable.";
    const list = ohl?.data?.attributes?.ohlcv_list || [];
    drawChart(list);
  } catch (e) {
    $("tokenExtra").textContent = "Token details unavailable: " + e.message;
  }
}

$("closeModal").addEventListener("click", () => { $("modal").hidden = true; });
$("modal").addEventListener("click", (e) => { if (e.target === $("modal")) $("modal").hidden = true; });
document.addEventListener("keydown", (e) => { if (e.key === "Escape") $("modal").hidden = true; });

$("feedSeg").querySelectorAll("button").forEach((b) => b.addEventListener("click", () => {
  if (b.disabled) return;
  $("feedSeg").querySelectorAll("button").forEach((x) => x.classList.remove("active"));
  b.classList.add("active"); state.feed = b.dataset.feed; state.page = 1; loadBoard();
}));
$("prevPage").addEventListener("click", () => { if (state.page > 1) { state.page -= 1; loadBoard(); } });
$("nextPage").addEventListener("click", () => { state.page += 1; loadBoard(); });
$("sort").addEventListener("change", (e) => { state.sort = e.target.value; loadBoard(); });
$("minLiq").addEventListener("change", loadBoard);
$("minVol").addEventListener("change", loadBoard);
$("refresh").addEventListener("click", loadBoard);
let searchTimer;
$("search").addEventListener("input", (e) => {
  clearTimeout(searchTimer);
  const q = e.target.value.trim();
  searchTimer = setTimeout(() => { q ? search(q) : loadBoard(); }, 500);
});

// Deep links: ?feed=trending|new|megafilter &page=N &pool=<pool address>
// opens that feed/page, and that pool's detail view, on load.
const _params = new URLSearchParams(location.search);
const _feed = _params.get("feed");
if (_feed && ["trending", "new", "megafilter"].includes(_feed)) {
  state.feed = _feed;
  $("feedSeg").querySelectorAll("button").forEach((x) => x.classList.toggle("active", x.dataset.feed === _feed));
}
const _page = parseInt(_params.get("page") || "1", 10);
if (_page >= 1 && _page <= 10) state.page = _page;
const _pool = _params.get("pool");
(async () => {
  await loadBoard();
  if (_pool) {
    const row = state.rows.find((r) => r.pool_address === _pool);
    if (row) openDetail(row.token_address, row.pool_address);
  }
})();
