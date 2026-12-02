/* Gem score (model 'tail-1' internally) — exact client-side port of app/scoring.py (same model,
   same formulas, same risk flags). Written fresh for this hackathon entry.
   Score (0-100) = liquidity 25 + volume 25 + momentum 20 + age 15 + activity 15
   Calibrated 2026-12-02 on the live trending feed: the first version's log scales saturated
   (median 76.2, 60% scored 75+), so the scales below are anchored so a typical trending pool
   lands near the middle of each component (median ~58, ~10-15% reach 75+).
   liquidity  25 * min(1, max(0, log10(reserve_usd + 10) - 3.2) / 4)
   volume     25 * min(1, max(0, log10(vol24_usd + 10) - 4.5) / 3.2)
   momentum   clamp(10 + h24_change_pct * 0.08, 0, 20)
   age        <1d: 3, 1-7d: 8, 7-30d: 12, 30-180d: 9, >180d: 5, unknown: 6
   activity   15 * min(1, max(0, log10(unique_traders_24h + 1) - 1.5) / 2.5)
   Bands: 75-100 Sparkling, 60-74 Promising, 40-59 Early, under 40 Tiny.
   Risk flags are shown, never folded into the score. */
const MODEL_VERSION = "tail-1";

function _f(v, d = 0) {
  const n = parseFloat(v);
  return Number.isFinite(n) ? n : d;
}
function _i(v, d = 0) {
  const n = parseInt(v, 10);
  return Number.isFinite(n) ? n : d;
}
function ageInDays(poolCreatedAt, now = new Date()) {
  if (!poolCreatedAt) return null;
  const created = new Date(poolCreatedAt);
  if (isNaN(created)) return null;
  return Math.max(0, (now - created) / 86400000);
}
const liquidityScore = (r) => Math.round(25 * Math.min(1, Math.max(0, Math.log10(Math.max(r, 0) + 10) - 3.2) / 4) * 100) / 100;
const volumeScore = (v) => Math.round(25 * Math.min(1, Math.max(0, Math.log10(Math.max(v, 0) + 10) - 4.5) / 3.2) * 100) / 100;
const momentumScore = (c) => Math.round(Math.max(0, Math.min(20, 10 + c * 0.08)) * 100) / 100;
function ageScore(ageDays) {
  if (ageDays == null) return 6;
  if (ageDays < 1) return 3;
  if (ageDays < 7) return 8;
  if (ageDays < 30) return 12;
  if (ageDays < 180) return 9;
  return 5;
}
const activityScore = (t) => Math.round(15 * Math.min(1, Math.max(0, Math.log10(Math.max(t, 0) + 1) - 1.5) / 2.5) * 100) / 100;

function riskFlags(attrs, ageDays) {
  const flags = [];
  const reserve = _f(attrs.reserve_in_usd);
  const vol24 = _f((attrs.volume_usd || {}).h24);
  const change = _f((attrs.price_change_percentage || {}).h24);
  const fdv = _f(attrs.fdv_usd);
  const tx24 = (attrs.transactions || {}).h24 || {};
  const buys = _i(tx24.buys), sells = _i(tx24.sells);
  if (reserve < 5000) flags.push("Low liquidity (< $5k reserve) — easy to move, hard to exit");
  if (vol24 < 1000) flags.push("Thin 24h volume (< $1k)");
  if (Math.abs(change) > 150) flags.push(`Extreme 24h move (${change >= 0 ? "+" : ""}${change.toFixed(0)}%)`);
  if (ageDays != null && ageDays < 1 / 24) flags.push("Pool created under 1 hour ago");
  if (buys && sells && (buys > 3 * sells || sells > 3 * buys)) flags.push("One-sided 24h trading (buys/sells > 3:1)");
  if (fdv > 50000000 && reserve < 50000) flags.push("High FDV (>$50M) on low liquidity (<$50k)");
  return flags;
}

function why(attrs, components, ageDays) {
  const reserve = _f(attrs.reserve_in_usd);
  const vol24 = _f((attrs.volume_usd || {}).h24);
  const change = _f((attrs.price_change_percentage || {}).h24);
  const traders = _i(((attrs.transactions || {}).h24 || {}).unique_traders);
  return [
    `Liquidity $${reserve.toLocaleString("en-US", { maximumFractionDigits: 0 })} reserve -> ${components.liquidity}/25`,
    `24h volume $${vol24.toLocaleString("en-US", { maximumFractionDigits: 0 })} -> ${components.volume}/25`,
    `24h price change ${change >= 0 ? "+" : ""}${change.toFixed(1)}% -> ${components.momentum}/20`,
    ageDays != null ? `Pool age ${ageDays.toFixed(1)} days` : "Pool age unknown",
    `${traders.toLocaleString("en-US")} unique 24h traders -> ${components.activity}/15`,
  ];
}

function scorePool(pool, now) {
  const attrs = pool.attributes || {};
  const age = ageInDays(attrs.pool_created_at, now);
  const components = {
    liquidity: liquidityScore(_f(attrs.reserve_in_usd)),
    volume: volumeScore(_f((attrs.volume_usd || {}).h24)),
    momentum: momentumScore(_f((attrs.price_change_percentage || {}).h24)),
    age: ageScore(age),
    activity: activityScore(_i(((attrs.transactions || {}).h24 || {}).unique_traders)),
  };
  const total = Math.round(Object.values(components).reduce((a, b) => a + b, 0) * 100) / 100;
  return {
    score: total, model: MODEL_VERSION, components,
    age_days: age != null ? Math.round(age * 100) / 100 : null,
    risk_flags: riskFlags(attrs, age), why: why(attrs, components, age),
  };
}

function rankPools(pools, now) {
  const scored = pools.map((pool) => {
    const attrs = pool.attributes || {};
    return { score: scorePool(pool, now), pool, vol24: _f((attrs.volume_usd || {}).h24) };
  });
  scored.sort((a, b) => (b.score.score - a.score.score) || (b.vol24 - a.vol24));
  return scored.map(({ score, pool }) => [score, pool]);
}
