/* Solana Hidden Gems Screener — static build.
   Same board as the Python server version (app/server.py), but the browser
   calls the CoinGecko keyless GeckoTerminal API directly:
   https://api.geckoterminal.com/api/v2 — verified 2026-12-02 to return
   `access-control-allow-origin: *`, so browser calls work with no key and
   no proxy. No mock data anywhere: every row comes from that API live.
   A 60-second in-memory cache per URL keeps us inside the keyless
   ~5 calls/min limit. No API key is used or present in this code. */
const API_BASE = "https://api.geckoterminal.com/api/v2";
const ATTRIBUTION = "Data by CoinGecko API";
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

const _cache = new Map(); // url -> {at, data}
async function gtGet(path, params = {}) {
  const url = API_BASE + path + "?" + new URLSearchParams(params).toString();
  const now = Date.now();
  const hit = _cache.get(url);
  if (hit && now - hit.at < 60000) return hit.data;
  const res = await fetch(url, { headers: { Accept: "application/json" } });
  if (!res.ok) throw new Error("GeckoTerminal HTTP " + res.status);
  const data = await res.json();
  _cache.set(url, { at: now, data });
  return data;
}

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

/* --- shaping: exact port of server.py pool_row() --- */
function poolRow(pool, score, included) {
  const attrs = pool.attributes || {};
  const rel = pool.relationships || {};
  const baseId = ((rel.base_token || {}).data || {}).id || "";
  const dexId = ((rel.dex || {}).data || {}).id || "";
  const token = included[baseId] || {};
  const tokenAttrs = token.attributes || {};
  const poolName = attrs.name || "";
  const nameParts = poolName.split("/").map((p) => p.trim()).filter(Boolean);
  const fallbackSymbol = nameParts[0] || "";
  const fallbackAddress = baseId.replace("solana_", "");
  const vol = attrs.volume_usd || {};
  const change = attrs.price_change_percentage || {};
  const tx24 = (attrs.transactions || {}).h24 || {};
  const f = (v) => { const n = parseFloat(v); return Number.isFinite(n) ? n : 0; };
  return {
    rank: 0,
    pool_address: attrs.address,
    pool_name: attrs.name,
    token_address: tokenAttrs.address || fallbackAddress,
    token_name: tokenAttrs.name || fallbackSymbol,
    token_symbol: tokenAttrs.symbol || fallbackSymbol,
    token_image: tokenAttrs.image_url,
    dex: dexId,
    price_usd: f(attrs.base_token_price_usd),
    change_24h_pct: f(change.h24),
    change_1h_pct: f(change.h1),
    volume_24h_usd: f(vol.h24),
    volume_1h_usd: f(vol.h1),
    liquidity_usd: f(attrs.reserve_in_usd),
    fdv_usd: f(attrs.fdv_usd),
    market_cap_usd: f(attrs.market_cap_usd),
    pool_created_at: attrs.pool_created_at,
    trades_24h: Math.trunc(f(tx24.buys) + f(tx24.sells)),
    unique_traders_24h: Math.trunc(f(tx24.unique_traders)),
    score: score.score, model: score.model, components: score.components,
    age_days: score.age_days, risk_flags: score.risk_flags, why: score.why,
  };
}

/* --- daily snapshots (day-over-day): exact port of server.py ---------
   One snapshot per feed per UTC date, kept in localStorage under
   "hg-snapshots-v1". A change is only ever reported against a snapshot
   from an earlier date — never invented, never a same-day "change". */
const SNAP_KEY = "hg-snapshots-v1";
function snapshotFor(feed, rows) {
  const totalVol = rows.reduce((a, r) => a + r.volume_24h_usd, 0);
  const top3Vol = [...rows].sort((a, b) => b.volume_24h_usd - a.volume_24h_usd).slice(0, 3)
    .reduce((a, r) => a + r.volume_24h_usd, 0);
  const concentration = totalVol ? Math.round(1000 * top3Vol / totalVol) / 10 : 0;
  const medianScore = [...rows].sort((a, b) => a.score - b.score)[Math.floor(rows.length / 2)].score;
  const survived = rows.filter((r) => r.liquidity_usd >= 5000 && r.volume_24h_usd >= 1000);
  const leaders = rows.filter((r) => r.volume_24h_usd >= 1000);
  const mover = leaders.length ? leaders.reduce((a, b) => (b.change_24h_pct > a.change_24h_pct ? b : a)) : null;
  const dexVol = {};
  rows.forEach((r) => { const d = (r.dex || "").trim(); if (d) dexVol[d] = (dexVol[d] || 0) + r.volume_24h_usd; });
  const dexShares = {};
  Object.entries(dexVol).forEach(([d, v]) => { dexShares[d] = totalVol ? Math.round(1000 * v / totalVol) / 10 : 0; });
  const dexTop = Object.keys(dexShares).sort((a, b) => dexShares[b] - dexShares[a])[0] || null;
  return {
    date: new Date().toISOString().slice(0, 10), feed, pool_count: rows.length,
    total_vol: Math.round(totalVol * 100) / 100, concentration,
    median_score: Math.round(medianScore * 10) / 10,
    survival_count: survived.length, survival_total: rows.length,
    dex_top: dexTop, dex_top_share: dexTop ? dexShares[dexTop] : null, dex_shares: dexShares,
    mover_symbol: mover ? (mover.token_symbol || mover.token_name) : null,
    mover_change: mover ? Math.round(mover.change_24h_pct * 10) / 10 : null,
    mover_vol: mover ? Math.round(mover.volume_24h_usd * 100) / 100 : null,
  };
}
function loadSnapshots() {
  try { const d = JSON.parse(localStorage.getItem(SNAP_KEY) || "{}"); return d && typeof d === "object" ? d : {}; }
  catch (e) { return {}; }
}
function previousSnapshot(feed, today) {
  let best = null;
  Object.values(loadSnapshots()).forEach((snap) => {
    if (snap.feed !== feed || !snap.date || snap.date >= today) return;
    if (!best || snap.date > best.date) best = snap;
  });
  return best;
}
function saveSnapshot(snap) {
  try {
    const data = loadSnapshots();
    data[`${snap.feed}:${snap.date}`] = snap;
    localStorage.setItem(SNAP_KEY, JSON.stringify(data));
  } catch (e) { /* snapshots must never break the board */ }
}
function changeLines(today, prev) {
  const lines = [];
  let d = Math.round((today.concentration - prev.concentration) * 10) / 10;
  if (Math.abs(d) >= 0.5) lines.push(`Volume concentration is ${d > 0 ? "up" : "down"} ${Math.abs(d).toFixed(1)} points vs ${prev.date} (${prev.concentration}% → ${today.concentration}% of 24h volume in the top 3).`);
  d = Math.round((today.median_score - prev.median_score) * 10) / 10;
  if (Math.abs(d) >= 0.5) lines.push(`Median Gem score is ${d > 0 ? "up" : "down"} ${Math.abs(d).toFixed(1)} points vs ${prev.date} (${prev.median_score} → ${today.median_score}).`);
  if (prev.total_vol && today.total_vol) {
    const pctChange = 100 * (today.total_vol - prev.total_vol) / prev.total_vol;
    if (Math.abs(pctChange) >= 1) lines.push(`Total 24h volume is ${pctChange > 0 ? "up" : "down"} ${Math.abs(pctChange).toFixed(0)}% vs ${prev.date} ($${prev.total_vol.toLocaleString("en-US", { maximumFractionDigits: 0 })} → $${today.total_vol.toLocaleString("en-US", { maximumFractionDigits: 0 })}).`);
  }
  if (today.feed === "new" && prev.survival_total) {
    if (today.survival_count !== prev.survival_count) lines.push(`New-pool survival is ${today.survival_count > prev.survival_count ? "up" : "down"}: ${today.survival_count} of ${today.survival_total} newest pools clear the bar today vs ${prev.survival_count} of ${prev.survival_total} on ${prev.date}.`);
  }
  if (today.dex_top && prev.dex_top) {
    if (today.dex_top === prev.dex_top) {
      d = Math.round(((today.dex_top_share || 0) - (prev.dex_top_share || 0)) * 10) / 10;
      if (Math.abs(d) >= 1) lines.push(`${today.dex_top} ${d > 0 ? "gained" : "lost"} share: ${today.dex_top_share}% of 24h volume today vs ${prev.dex_top_share}% on ${prev.date}.`);
    } else {
      lines.push(`${today.dex_top} leads today with ${today.dex_top_share}% of 24h volume, taking over from ${prev.dex_top} (${prev.dex_top_share}% on ${prev.date}).`);
    }
  }
  return lines;
}

/* --- insight layer: exact port of server.py build_insights() --- */
function buildInsights(feed, rows, previous = null) {
  if (!rows.length) return { headline: "No pools in this feed right now.", lines: [] };
  const snap = snapshotFor(feed, rows);
  const totalVol = snap.total_vol;
  const concentration = snap.concentration;
  const medianScore = snap.median_score;
  const leaders = rows.filter((r) => r.volume_24h_usd >= 1000);
  const mover = leaders.length ? leaders.reduce((a, b) => (b.change_24h_pct > a.change_24h_pct ? b : a)) : null;
  const lines = [];
  if (feed === "trending") {
    lines.push(`Volume is ${concentration >= 60 ? "concentrated" : "spread out"}: the top 3 trending pools take ${concentration}% of this feed's 24h volume ($${totalVol.toLocaleString("en-US", { maximumFractionDigits: 0 })} across ${rows.length} pools).`);
  } else {
    lines.push(`New-pool survival: ${snap.survival_count} of ${rows.length} newest pools already have at least $5k liquidity and $1k of 24h volume; the rest are still unproven — most new Solana pools never clear that bar.`);
  }
  if (snap.dex_top) lines.push(`${snap.dex_top} leads this feed: ${snap.dex_top_share}% of 24h volume runs through it.`);
  if (mover) {
    lines.push(`Biggest mover: ${mover.token_symbol || mover.token_name} ${mover.change_24h_pct >= 0 ? "+" : ""}${mover.change_24h_pct.toFixed(1)}% in 24h on $${mover.volume_24h_usd.toLocaleString("en-US", { maximumFractionDigits: 0 })} volume, Gem score ${mover.score.toFixed(1)}/100 — momentum, not just price.`);
  } else {
    lines.push("No pool in this feed moved on more than $1k of 24h volume, so there is no meaningful mover to call out today.");
  }
  const flagged = rows.filter((r) => r.risk_flags && r.risk_flags.length).length;
  lines.push(`Median Gem score is ${medianScore.toFixed(1)}/100, and ${flagged} of ${rows.length} pools carry at least one risk flag (low liquidity, extreme move, or one-sided trading).`);
  let comparedTo = null;
  if (previous && previous.date && previous.date !== snap.date) {
    const changes = changeLines(snap, previous);
    if (changes.length) { lines.push(...changes); comparedTo = previous.date; }
    else { lines.push("Versus yesterday, the tracked numbers are little changed."); comparedTo = previous.date; }
  } else if (!previous) {
    lines.push("First day tracked: this is today's baseline — check back tomorrow to see how these numbers moved.");
  }
  const headline = feed === "trending"
    ? `${concentration >= 60 ? "Trending is concentrated" : "Hidden gems are spread out today"} — top 3 take ${concentration}% of 24h volume; median score ${medianScore.toFixed(1)}/100.`
    : `${snap.survival_count} of ${rows.length} newest pools look alive so far; median score ${medianScore.toFixed(1)}/100.`;
  return { headline, lines, compared_to: comparedTo, snapshot: snap };
}

async function loadBoard() {
  const err = $("error"); err.hidden = true;
  $("status").textContent = "Fetching live pools…";
  const minLiq = parseFloat($("minLiq").value) || 0;
  const minVol = parseFloat($("minVol").value) || 0;
  try {
    const path = state.feed === "trending"
      ? "/networks/solana/trending_pools" : "/networks/solana/new_pools";
    const data = await gtGet(path, { include: "base_token,dex", page: String(state.page) });
    const pools = data.data || [];
    const included = {};
    (data.included || []).forEach((it) => { included[it.id] = it; });
    const allRows = rankPools(pools).map(([score, pool]) => poolRow(pool, score, included));
    // The takeaway and the daily snapshot always describe page 1 of the
    // feed, never a later page. On page 2+ the page-1 call is served from
    // the 60s in-memory cache, so it costs no extra keyless request.
    let insightRows = allRows;
    if (state.page !== 1) {
      try {
        const data1 = await gtGet(path, { include: "base_token,dex", page: "1" });
        const included1 = {};
        (data1.included || []).forEach((it) => { included1[it.id] = it; });
        insightRows = rankPools(data1.data || []).map(([score, pool]) => poolRow(pool, score, included1));
      } catch (e) { insightRows = allRows; }
    }
    const today = new Date().toISOString().slice(0, 10);
    const insight = buildInsights(state.feed, insightRows, previousSnapshot(state.feed, today));
    if (state.page === 1) saveSnapshot(insight.snapshot);
    let rows = allRows.filter((r) => r.liquidity_usd >= minLiq && r.volume_24h_usd >= minVol);
    if (state.sort === "volume") rows.sort((a, b) => b.volume_24h_usd - a.volume_24h_usd);
    else if (state.sort === "newest") rows.sort((a, b) => String(b.pool_created_at || "").localeCompare(String(a.pool_created_at || "")));
    else if (state.sort === "change") rows.sort((a, b) => b.change_24h_pct - a.change_24h_pct);
    else rows.sort((a, b) => b.score - a.score);
    rows.forEach((r, i) => { r.rank = i + 1; });
    state.rows = rows;
    const fetchedAt = new Date().toISOString().replace(/\.\d+Z$/, "Z");
    $("meta").textContent = `Source: geckoterminal-keyless · ${rows.length} pools · page ${state.page} · fetched ${fetchedAt} · ${ATTRIBUTION}`;
    $("insightHeadline").textContent = insight.headline || "";
    $("insightList").innerHTML = (insight.lines || []).map((l) => `<li>${esc(l)}</li>`).join("");
    $("status").textContent = rows.length
      ? `${rows.length} Solana pools — ${state.feed === "trending" ? "trending" : "newest"} first, ranked by Gem score. Click a row for the detail view.`
      : "No pools match those filters — lower the minimums and try again.";
    updatePager(rows.length);
    renderRows();
  } catch (e) {
    err.hidden = false;
    err.textContent = "Could not load live pools: " + e.message + ". GeckoTerminal allows about 5 calls/min without a key — wait a minute and try Refresh.";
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
    const data = await gtGet("/search/pools", { query: q, network: "solana" });
    const pools = data.data || [];
    const included = {};
    (data.included || []).forEach((it) => { included[it.id] = it; });
    const rows = rankPools(pools.slice(0, 20)).map(([score, pool], i) => {
      const r = poolRow(pool, score, included); r.rank = i + 1; return r;
    });
    state.rows = rows;
    $("meta").textContent = `Source: geckoterminal-keyless · ${rows.length} results · ${ATTRIBUTION}`;
    $("insightHeadline").textContent = `Search results for “${q}” — ranked by Gem score.`;
    $("insightList").innerHTML = `<li>${rows.length} Solana pools matched. Open a row to see why it scored that way.</li>`;
    $("status").textContent = rows.length ? `${rows.length} pools matching “${q}”.` : `No Solana pools found for “${q}”.`;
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
  $("chartNote").textContent = `Daily closes, last ${closes.length} days — low ${fmtPrice(min)} · high ${fmtPrice(max)}. ${ATTRIBUTION}.`;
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
    const [tok, ohl] = await Promise.all([
      gtGet(`/networks/solana/tokens/${encodeURIComponent(tokenAddress)}`, { include: "top_pools" }),
      gtGet(`/networks/solana/pools/${encodeURIComponent(poolAddress)}/ohlcv/day`, { aggregate: "1", limit: "30" }),
    ]);
    const a = (tok.data && tok.data.attributes) || {};
    $("tokenExtra").innerHTML = `Supply: ${a.normalized_total_supply || a.total_supply || "—"} · Market cap: ${fmtUsd(parseFloat(a.market_cap_usd || "0"))} · CoinGecko ID: ${esc(a.coingecko_coin_id || "—")}`;
    const list = (ohl && ohl.data && ohl.data.attributes && ohl.data.attributes.ohlcv_list) || [];
    drawChart(list);
  } catch (e) {
    $("tokenExtra").textContent = "Token details unavailable: " + e.message;
  }
}

$("closeModal").addEventListener("click", () => { $("modal").hidden = true; });
$("modal").addEventListener("click", (e) => { if (e.target === $("modal")) $("modal").hidden = true; });
document.addEventListener("keydown", (e) => { if (e.key === "Escape") $("modal").hidden = true; });

$("feedSeg").querySelectorAll("button").forEach((b) => b.addEventListener("click", () => {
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

// Deep links: ?feed=trending|new &page=N &pool=<pool address>
// opens that feed/page, and that pool's detail view, on load.
const _params = new URLSearchParams(location.search);
const _feed = _params.get("feed");
if (_feed && ["trending", "new"].includes(_feed)) {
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
