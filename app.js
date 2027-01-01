"use strict";
const $ = id => document.getElementById(id);
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => `&#${c.charCodeAt(0)};`);
const VERS = { tt: "Tradetron", base: "Our copy", new: "New rules", deep: "300 deep" }, VK = Object.keys(VERS);
const SUF = { base: "", new: "_new", deep: "_deep" };      // how the log names each version: options, options_new, options_deep
const WHY = { in: "Entry", SL: "Stop loss hit", cost: "Stop at cost hit", "15:10": "Time exit", EMA21: "Closed past EMA 21", T1: "Target 1, half sold", T2: "Target 2", "day limit": "Day loss limit" };
const CACHE = "nifty-desk-v1";
let doc = null, live = null, readAt = null, failed = false, open = {};

/* ---------- formatting ---------- */
const money = n => (n < 0 ? "−" : n > 0 ? "+" : "") + "\u2060₹" + Math.abs(Math.round(n)).toLocaleString("en-IN");
const pnl = n => n == null ? `<span class="sub">–</span>` : `<span class="${n > 0 ? "up" : n < 0 ? "dn" : ""}">${money(n)}</span>`;
const num = n => Number(n).toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const hm = m => `${String(Math.floor(m / 60)).padStart(2, "0")}:${String(m % 60).padStart(2, "0")}`;
const MON = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split(" ");
const date = (d, y = true) => { const [a, b, c] = d.split("-"); return `${+c} ${MON[b - 1]}${y ? " " + a : ""}`; };
const contract = n => { const x = /^NO(\d{4})(\d\d)(\d\d)([CP])(\d+)$/.exec(n); return x ? `NIFTY ${+x[3]} ${MON[x[2] - 1]} ${x[5]} ${x[4]}E` : n; };
const key = v => `<span class="key" style="--c:var(--${v})">${VERS[v]}</span>`;
const ist = () => { const p = Object.fromEntries(new Intl.DateTimeFormat("en-GB", { timeZone: "Asia/Kolkata", year: "numeric", month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit", hourCycle: "h23", weekday: "short" }).formatToParts(new Date()).map(x => [x.type, x.value])); return { day: `${p.year}-${p.month}-${p.day}`, m: p.hour * 60 + +p.minute, wd: p.weekday }; };

/* ---------- data ---------- */
const isRes = r => r && typeof r === "object" && Array.isArray(r.fills);
/* All days, with the running day's live results filled in until the day is settled. */
function days() {
  const out = {};
  for (const [d, r] of Object.entries(doc?.days || {})) out[d] = { ...r };
  const l = doc?.live;
  if (l?.date && l.res && !out[l.date]?.straddle) out[l.date] = { ...l.res, ...out[l.date], running: true };
  return out;
}
const get = (day, s, v) => { const r = v === "tt" ? day?.tradetron?.[s] : day?.[s + SUF[v]]; return isRes(r) ? r : null; };
function strategies(all) {
  const list = [...STRATEGIES], known = new Set(list.map(s => s.key));
  for (const d of Object.values(all)) for (const k of [...Object.keys(d).filter(k => isRes(d[k])), ...Object.keys(d.tradetron || {})]) {
    const b = k.replace(/_(new|deep)$/, "");
    if (!known.has(b)) { known.add(b); list.push({ key: b, name: b.replace(/_/g, " "), size: "", about: "", noTrade: "No order." }); }
  }
  return list;
}
/* First day each strategy version has a result: earlier days are not "missing". */
function firsts(all, ss) {
  const f = {};
  for (const d of Object.keys(all).sort()) for (const s of ss) for (const v of VK) if (get(all[d], s.key, v)) f[s.key + v] ??= d;
  return f;
}
/* Run numbers, as {strategy: {day: n}}. One run = one day on which any version of it traded. */
function runs(all, ss) {
  const out = {};
  for (const s of ss) { let n = 0; out[s.key] = {}; for (const d of Object.keys(all).sort()) if (VK.some(v => get(all[d], s.key, v)?.fills.length)) out[s.key][d] = ++n; }
  return out;
}
/* Versions that every one of these strategies has: only those can be added up into one total. */
const common = (ss, f) => VK.filter(v => v !== "deep" || ss.every(s => f[s.key + v]));
/* Average real buy-sell gap in points, where the bot saw both prices. */
const gapOf = rs => { const g = rs.flatMap(r => r.fills).filter(f => f.ask && f.bid).map(f => f.ask - f.bid); return g.length ? g.reduce((a, b) => a + b, 0) / g.length : null; };
function cutoff() {
  const r = $("f-range").value;
  if (r === "all") return "";
  const t = new Date(ist().day + "T00:00:00Z"); t.setUTCDate(t.getUTCDate() - r + 1);
  return t.toISOString().slice(0, 10);
}
function scope() {
  const all = days(), every = strategies(all), pick = $("f-strat").value, from = cutoff();
  return { all, ss: every.filter(s => !pick || s.key === pick), list: Object.keys(all).filter(d => d >= from).sort() };
}
function orders(all, ss, list, vs) {
  const out = [], run = runs(all, ss);
  for (const d of list) for (const s of ss) for (const v of vs) {
    const r = get(all[d], s.key, v), held = {};
    for (const f of [...(r?.fills || [])].sort((a, b) => a.m - b.m)) {
      const h = held[f.name] ??= { q: 0, avg: 0 }, closing = h.q && Math.sign(h.q) !== Math.sign(f.qty);
      let p = null;
      if (closing) { const q = Math.min(Math.abs(f.qty), Math.abs(h.q)); p = (f.price - h.avg) * q * Math.sign(h.q); h.q += f.qty; }
      else { h.avg = (h.avg * Math.abs(h.q) + f.price * Math.abs(f.qty)) / (Math.abs(h.q) + Math.abs(f.qty)); h.q += f.qty; }
      out.push({ d, run: run[s.key][d], s, v, f, p, closing, why: WHY[f.why] || f.why || (closing ? "Exit" : "Entry") });
    }
  }
  return out;
}

/* ---------- shared pieces ---------- */
function orderTable(rows, full) {
  if (!rows.length) return `<p class="empty">No orders ${full ? "match these filters" : "on this day"}.</p>`;
  return `<div class="scroll"><table><thead><tr>${full ? `<th class="l">Date</th><th>Run</th>` : ""}<th class="l">Time</th><th class="l">Contract</th><th class="l">Order</th><th>Qty</th><th>Price</th><th>P&L</th><th class="l">Reason</th><th class="l">Version</th>${full ? `<th class="l">Strategy</th>` : ""}</tr></thead><tbody>${rows.map(o => `<tr>${full ? `<td class="l">${date(o.d)}</td><td>${o.run}</td>` : ""}<td class="l">${esc(o.f.t || hm(o.f.m))}</td><td class="l">${esc(contract(o.f.name))}</td><td class="l b">${o.f.qty > 0 ? "Buy" : "Sell"}</td><td>${Math.abs(o.f.qty)}</td><td>${num(o.f.price)}</td><td>${o.p == null ? "" : pnl(o.p)}</td><td class="l">${esc(o.why)}</td><td class="l">${key(o.v)}</td>${full ? `<td class="l">${esc(o.s.name)}</td>` : ""}</tr>`).join("")}</tbody></table></div>`;
}
function idea(s, r, v) {
  if (!r) return "Waiting for data.";
  if (!r.fills.length) return s.noTrade;
  const ins = r.fills.filter(f => f.why === "in" || (!f.why && f.m === r.fills[0].m)), out = r.fills.filter(f => !ins.includes(f));
  let t = ins.map(f => `${f.qty > 0 ? "Buy" : "Sell"} ${Math.abs(f.qty)} × ${contract(f.name)} at ${num(f.price)} (${hm(f.m)})`).join(". ") + ".";
  if (s.stopAt && ins.length === 2) {
    const c = ins[0].price + ins[1].price, now = live?.date && v !== "tt" && r.open ? live.pos?.[s.key + SUF[v]]?.stop : null;
    t += ` Collected ${num(c)}; ${now && now < c * s.stopAt - .01 ? `stop now ${num(now)}` : `stop at ${num(c * s.stopAt)}`} combined.`;
  }
  if (out.length) { const l = out[out.length - 1]; t += ` Out at ${hm(l.m)}${WHY[l.why] ? ": " + WHY[l.why].toLowerCase() : ""}.`; }
  return t;
}
function positions(s, day) {
  const rows = [];
  for (const v of VK) {
    const by = {};
    for (const f of get(day, s.key, v)?.fills || []) { const p = by[f.name] ??= { q: 0, cash: 0, in: null }; p.in ??= f; p.q += f.qty; p.cash -= f.qty * f.price; p.last = f.price; }
    for (const [n, p] of Object.entries(by)) { const ltp = p.q ? live?.last?.[n] : p.last; rows.push({ v, n, p, ltp, pl: p.q && ltp == null ? null : p.cash + p.q * ltp }); }
  }
  if (!rows.length) return `<p class="empty">No positions. ${esc(s.noTrade)}</p>`;
  return `<div class="scroll"><table><thead><tr><th class="l">Contract</th><th class="l">Version</th><th>Open qty</th><th>Entry</th><th>LTP / exit</th><th>P&L</th></tr></thead><tbody>${rows.map(r => `<tr><td class="l">${esc(contract(r.n))}</td><td class="l">${key(r.v)}</td><td>${r.p.q || "Closed"}</td><td>${num(r.p.in.price)}</td><td>${r.ltp == null ? "–" : num(r.ltp)}</td><td>${pnl(r.pl)}</td></tr>`).join("")}</tbody></table></div>`;
}
function daily(s, all, ran, run, shown) {
  const vs = VK.filter(v => ran[s.key + v]), list = Object.keys(all).filter(d => vs.some(v => get(all[d], s.key, v))).sort().reverse(), net = (d, v) => get(all[d], s.key, v)?.net ?? null;
  return `<div class="scroll tall"><table><thead><tr><th class="l">Run</th><th class="l">Date</th>${vs.map(v => `<th>${key(v)}</th>`).join("")}<th></th></tr></thead><tbody><tr class="day"><td class="l" colspan="2">Total, ${list.length} day${list.length === 1 ? "" : "s"}</td>${vs.map(v => `<td>${pnl(list.reduce((a, d) => a + (net(d, v) || 0), 0))}</td>`).join("")}<td></td></tr>${list.map(d => `<tr${d === shown ? ` class="sel"` : ""}><td class="l b">${run[s.key][d] ? "Run " + run[s.key][d] : `<span class="sub">No trade</span>`}</td><td class="l">${date(d)}${all[d].running ? " (running)" : ""}</td>${vs.map(v => `<td>${pnl(net(d, v))}</td>`).join("")}<td>${d === shown ? `<span class="sub">Showing</span>` : `<button data-show="${esc(d)}">Show</button>`}</td></tr>`).join("")}</tbody></table></div><p class="sub pad">P&L after costs. A run is one day on which this strategy traded, counted from the start of the paper log.</p>`;
}
function rules(s) {
  if (!s.rules) return `<p class="empty">Rules not written yet. Add them in strategies.js.</p>`;
  const li = a => `<ul>${a.map(x => `<li>${esc(x)}</li>`).join("")}</ul>`;
  return `<div class="pad"><p style="margin-bottom:14px">${esc(s.about)}</p><div class="two"><div><h3>Tradetron and our copy</h3>${li(s.rules.base)}</div><div><h3>New rules</h3>${li(s.rules.new)}</div>${s.rules.deep ? `<div><h3>300 deep</h3>${li(s.rules.deep)}</div>` : ""}</div></div>`;
}

/* ---------- views ---------- */
const VIEW = {
  deployed() {
    const all = days(), pick = $("f-strat").value, ss = strategies(all).filter(s => !pick || s.key === pick), last = Object.keys(all).sort().pop(), d = all[$("f-day").value] ? $("f-day").value : last, ran = firsts(all, ss), run = runs(all, ss);
    if (!d) return `<p class="empty">No results yet. The first ones arrive on the next market day after 09:25.</p>`;
    const day = all[d], now = ist().day === d;
    const tot = v => { const r = ss.map(s => get(day, s.key, v)).filter(Boolean); return r.length ? r.reduce((a, x) => a + x.net, 0) : null; };
    const res = ss.flatMap(s => VK.map(v => get(day, s.key, v))).filter(Boolean);
    const lo = Math.min(0, ...res.map(r => r.min ?? r.close)), hi = Math.max(0, ...res.map(r => r.max ?? r.close)), at = x => 4 + (x - lo) / (hi - lo || 1) * 92;
    const bar = (r, v) => { const a = r.min ?? Math.min(0, r.close), b = r.max ?? Math.max(0, r.close);
      return `<div class="range" style="--c:var(--${v})" tabindex="0" data-tip="${esc(`${VERS[v]}\nHigh ${money(b)}${r.max_at ? " at " + r.max_at : ""}\nLow ${money(a)}${r.min_at ? " at " + r.min_at : ""}\n${r.open ? "Now" : "Close"} ${money(r.close)}`)}"><i class="z" style="left:${at(0)}%"></i><i class="t" style="left:${at(a)}%;width:${at(b) - at(a)}%"></i><i class="p" style="left:${at(r.close)}%"></i></div>`; };
    return `<h1>${day.running ? "Today so far" : now ? "Today's result" : d === last ? "Last result" : "Result"}, ${date(d)}</h1>
      <p class="sub">${pick ? esc(ss[0].name) : "All strategies together"}, after costs. The versions run side by side on the same signals, so don't add them up.</p>
      <div class="totals">${VK.filter(v => v !== "deep" || (common(ss, ran).includes(v) && ss.length)).map(v => `<div>${key(v)}<b>${tot(v) == null ? `<span class="sub">Waiting</span>` : pnl(tot(v))}</b></div>`).join("")}</div>` +
      ss.map(s => {
        const rs = VK.map(v => get(day, s.key, v)), some = rs.filter(Boolean), isOpen = some.some(r => r.open), traded = some.some(r => r.fills.length);
        const badge = !some.length ? "Waiting" : isOpen ? "Position open" : traded ? "Exited" : "No trade";
        const tab = open[s.key], T = { daily: "Daily P&L", idea: now ? "Today's idea" : "Idea", positions: "Positions", orders: "Orders", rules: "Rules" };
        const pane = tab === "daily" ? daily(s, all, ran, run, d) : tab === "idea" ? `<div class="pad two">${VK.filter(v => ran[s.key + v]).map(v => `<div><h3>${key(v)}</h3>${esc(idea(s, get(day, s.key, v), v))}</div>`).join("")}</div>` : tab === "positions" ? positions(s, day) : tab === "orders" ? orderTable(orders(all, [s], [d], VK)) : tab === "rules" ? rules(s) : "";
        return `<section class="card"><div class="head"><div><h2>${esc(s.name)}</h2><p class="sub">${esc([run[s.key][d] && "Run " + run[s.key][d], date(d), s.size, day.expiry && "expiry " + date(day.expiry)].filter(Boolean).join(", "))}</p></div><span class="badge ${isOpen ? "open" : ""}">${badge}</span></div>
        <div class="scroll"><table><thead><tr><th class="l">Version</th><th>${isOpen ? "P&L now" : "P&L"}</th><th>After costs</th><th>Day high</th><th>Day low</th><th class="l rcol" style="width:32%">Low to high, dot = ${isOpen ? "now" : "close"}</th></tr></thead><tbody>${VK.map((v, i) => { const r = rs[i];
          if (!ran[s.key + v]) return s.starts?.[v] ? `<tr><td class="l">${key(v)}</td><td colspan="5" class="l sub">${ist().day < s.starts[v] ? "Starts " + date(s.starts[v]) : "Waiting for its first result"}</td></tr>` : "";
          return `<tr><td class="l">${key(v)}</td>${r ? `<td>${pnl(r.close)}</td><td class="b">${pnl(r.net)}</td><td>${pnl(r.max)}</td><td>${pnl(r.min)}</td><td class="rcol">${r.fills.length ? bar(r, v) : `<span class="sub">No trade</span>`}</td>` : `<td colspan="5" class="l sub">Waiting for data</td>`}</tr>`; }).join("")}</tbody></table></div>
        <div class="tabs">${Object.entries(T).map(([k, t]) => `<button data-s="${esc(s.key)}" data-t="${k}" aria-expanded="${tab === k}">${t}</button>`).join("")}</div>${pane ? `<div class="pane">${pane}</div>` : ""}</section>`;
      }).join("");
  },
  orders() {
    const { all, ss, list } = scope(), v = $("f-ver").value, rows = orders(all, ss, list, v ? [v] : VK).sort((a, b) => b.d.localeCompare(a.d) || b.f.m - a.f.m);
    return `<h1>Orders</h1><p class="sub" style="margin-bottom:16px">${rows.length} paper order${rows.length === 1 ? "" : "s"}, newest first. P&L is shown on the order that closes a position, before costs.</p><section class="card">${orderTable(rows.slice(0, 500), true)}</section>${rows.length > 500 ? `<p class="sub">Showing the newest 500. Narrow the filters, or download the CSV for all of them.</p>` : ""}`;
  },
  history() {
    const { all, ss, list } = scope();
    if (!list.length) return `<h1>History</h1><p class="empty">No days in this period.</p>`;
    const run = runs(all, ss), ran = firsts(all, ss), add = common(ss, ran), vs = VK.filter(v => v !== "deep" || ss.some(s => ran[s.key + v])), cells = rs => vs.map((v, i) => `<td>${pnl(rs[i])}</td>`).join("");
    return `<h1>History</h1><p class="sub" style="margin-bottom:16px">P&L of every day after costs. Open a day to see its orders.</p><section class="card"><div class="scroll"><table><thead><tr><th class="l">Day</th>${vs.map(v => `<th>${key(v)}</th>`).join("")}<th></th></tr></thead><tbody>${[...list].reverse().map(d => {
      const net = (s, v) => get(all[d], s.key, v)?.net ?? null, sum = v => { const a = ss.map(s => net(s, v)).filter(x => x != null); return a.length ? a.reduce((x, y) => x + y, 0) : null; };
      return `<tr class="day"><td class="l">${date(d)}${all[d].running ? " (running)" : ""}</td>${cells(vs.map(v => add.includes(v) ? sum(v) : null))}<td><button data-day="${esc(d)}" aria-expanded="${open.day === d}">${open.day === d ? "Hide" : "Orders"}</button></td></tr>` + ss.map(s => `<tr><td class="l wrapc">${esc(s.name)} <span class="sub">${run[s.key][d] ? "Run " + run[s.key][d] : "No trade"}</span></td>${cells(vs.map(v => net(s, v)))}<td></td></tr>`).join("") + (open.day === d ? `<tr><td colspan="${vs.length + 2}" class="l" style="padding:0">${orderTable(orders(all, ss, [d], VK))}</td></tr>` : "");
    }).join("")}</tbody></table></div></section>`;
  },
  reports() {
    const r = report();
    if (!r.used.length) return `<h1>Reports</h1><p class="empty">No complete days in this period yet.</p>`;
    const vs = VK.filter(v => v !== "deep" || r.st[v]), row = (t, f) => `<tr><td class="l">${t}</td>${vs.map(v => `<td>${r.st[v] ? f(r.st[v]) : "–"}</td>`).join("")}</tr>`, n = r.used.length;
    const best = VK.filter(v => r.st[v]).sort((a, b) => r.st[b].net - r.st[a].net)[0];
    return `<h1>${r.st[best].net < 0 ? "Smallest loss so far" : "Ahead so far"}: ${VERS[best]}, ${money(r.st[best].net)} over ${n} day${n > 1 ? "s" : ""}</h1>
      <p class="sub" style="margin-bottom:16px">After costs, ${date(r.used[0])} to ${date(r.used[n - 1])}.${n < 30 ? ` ${n} day${n > 1 ? "s are" : " is"} far too few to choose a winner; wait for at least 30.` : ""}${r.since ? ` Counted from ${date(r.since)}, when the 300 deep version started, so every version has the same days.` : ""}${r.hint ? " Choose Options merged above to compare 200 and 300 points deep." : ""}${r.skipped ? ` ${r.skipped} day${r.skipped > 1 ? "s" : ""} left out because a result is missing or still running.` : ""}</p>
      <section class="card"><div class="legend">${VK.filter(v => r.st[v]).map(v => `<span>${key(v)}</span>`).join("")}</div><div class="chart"><svg id="curve" role="img" aria-label="Running total P&L after costs. The daily figures are on the History page."></svg></div></section>
      <section class="card"><div class="scroll"><table><thead><tr><th class="l">Report</th>${vs.map(v => `<th>${key(v)}</th>`).join("")}</tr></thead><tbody>
      ${row("Total after costs", s => `<b>${pnl(s.net)}</b>`)}${row("Costs", s => "₹" + Math.round(s.cost).toLocaleString("en-IN"))}${row("Days with a trade", s => s.t)}${row("Winning days", s => s.t ? `${s.w} of ${s.t} (${Math.round(s.w / s.t * 100)}%)` : "–")}${row("Average winning day", s => s.w ? pnl(s.up / s.w) : "–")}${row("Average losing day", s => s.l ? pnl(-s.down / s.l) : "–")}${row("Profit factor", s => s.down ? (s.up / s.down).toFixed(2) : "–")}${row("Largest drawdown", s => pnl(-s.dd))}${row("Best day", s => pnl(s.best))}${row("Worst day", s => pnl(s.worst))}${vs.some(v => r.st[v]?.gap != null) ? row("Average buy-sell gap", s => s.gap == null ? "–" : s.gap.toFixed(2) + " points") : ""}
      </tbody></table></div></section>`;
  },
};
function report() {
  const { all, ss, list: every } = scope(), f = firsts(all, ss), st = {}, add = common(ss, f);
  const since = add.includes("deep") ? ss.map(s => f[s.key + "deep"]).sort().pop() : "", list = every.filter(d => d >= since);
  const due = (d, s) => add.filter(v => f[s.key + v] && f[s.key + v] <= d);
  const used = list.filter(d => !all[d].running && ss.some(s => due(d, s).length) && ss.every(s => due(d, s).every(v => { const r = get(all[d], s.key, v); return r && !r.open; })));
  for (const v of add) {
    if (!ss.some(s => f[s.key + v])) continue;
    const x = st[v] = { net: 0, cost: 0, t: 0, w: 0, l: 0, up: 0, down: 0, dd: 0, best: -Infinity, worst: Infinity, pts: [0], gap: gapOf(used.flatMap(d => ss.map(s => get(all[d], s.key, v)).filter(Boolean))) }; let peak = 0;
    for (const d of used) {
      const rs = ss.map(s => get(all[d], s.key, v)).filter(Boolean), n = rs.reduce((a, r) => a + r.net, 0);
      x.net += n; x.cost += rs.reduce((a, r) => a + r.close - r.net, 0); x.pts.push(x.net); peak = Math.max(peak, x.net); x.dd = Math.max(x.dd, peak - x.net); x.best = Math.max(x.best, n); x.worst = Math.min(x.worst, n);
      if (rs.some(r => r.fills.length)) { x.t++; if (n > 0) { x.w++; x.up += n; } else { x.l++; x.down -= n; } }
    }
  }
  return { used, st, since, hint: !since && ss.some(s => f[s.key + "deep"]), skipped: list.length - used.length };
}
function drawCurve() {
  const svg = $("curve"); if (!svg) return;
  const r = report(), W = svg.clientWidth, H = 260, L = 64, R = 14, T = 12, B = 28, n = r.used.length, vs = VK.filter(v => r.st[v]);
  const vals = vs.flatMap(v => r.st[v].pts), span = Math.max(...vals) - Math.min(...vals) || 1, raw = span / 4, p = 10 ** Math.floor(Math.log10(raw)), step = [1, 2, 5, 10].map(k => k * p).find(k => k >= raw);
  const lo = Math.floor(Math.min(...vals) / step) * step, hi = Math.ceil(Math.max(...vals) / step) * step || step, x = i => L + i / n * (W - L - R), y = z => T + (hi - z) / (hi - lo) * (H - T - B);
  let g = "";
  for (let z = lo; z <= hi + step / 2; z += step) g += `<line x1="${L}" x2="${W - R}" y1="${y(z)}" y2="${y(z)}" stroke="var(--${Math.abs(z) < 1 ? "mute" : "line"})"/><text x="${L - 8}" y="${y(z) + 4}" text-anchor="end" font-size="13" fill="var(--mute)">${z < 0 ? "−" : ""}${Math.abs(z) >= 1e5 ? +(Math.abs(z) / 1e5).toFixed(1) + "L" : Math.abs(z) >= 1000 ? +(Math.abs(z) / 1000).toFixed(1) + "k" : Math.abs(Math.round(z))}</text>`;
  const every = Math.ceil(n / Math.max(1, Math.floor((W - L) / 80)));
  for (let i = n; i >= 1; i -= every) g += `<text x="${x(i)}" y="${H - 6}" text-anchor="${i === n ? "end" : "middle"}" font-size="13" fill="var(--mute)">${date(r.used[i - 1], false)}</text>`;
  g += `<line id="cross" y1="${T}" y2="${H - B}" stroke="var(--mute)" visibility="hidden"/>`;
  for (const v of vs) { const q = r.st[v].pts; g += `<polyline fill="none" stroke="var(--${v})" stroke-width="2" stroke-linejoin="round" points="${q.map((z, i) => x(i) + "," + y(z)).join(" ")}"/><circle cx="${x(n)}" cy="${y(q[n])}" r="4" fill="var(--${v})" stroke="var(--card)" stroke-width="2"/>`; }
  svg.innerHTML = g;
  svg.onpointermove = e => { const i = Math.max(1, Math.min(n, Math.round((e.clientX - svg.getBoundingClientRect().left - L) / (W - L - R) * n))), c = $("cross"); c.setAttribute("x1", x(i)); c.setAttribute("x2", x(i)); c.setAttribute("visibility", "visible"); tip(date(r.used[i - 1]) + "\n" + vs.map(v => `${money(r.st[v].pts[i])}  ${VERS[v]}`).join("\n"), e.clientX, e.clientY); };
  svg.onpointerleave = () => { $("cross")?.setAttribute("visibility", "hidden"); tip(); };
}
function tip(t, x, y) { const e = $("tip"); e.hidden = !t; if (!t) return; e.textContent = t; e.style.left = Math.max(8, Math.min(x + 14, innerWidth - e.offsetWidth - 8)) + "px"; e.style.top = Math.max(8, y - e.offsetHeight - 12) + "px"; }

/* ---------- page ---------- */
const page = () => VIEW[location.hash.slice(1)] ? location.hash.slice(1) : "deployed";
function render() {
  const p = page();
  document.querySelectorAll("#nav a").forEach(a => a.hash === "#" + p ? a.setAttribute("aria-current", "page") : a.removeAttribute("aria-current"));
  $("filters").hidden = !doc; $("l-ver").hidden = p !== "orders"; $("l-range").hidden = $("csv").hidden = p === "deployed"; $("l-day").hidden = p !== "deployed";
  $("problem").hidden = !failed;
  $("problem").textContent = doc ? "Couldn't reach the paper log, so this is the last saved copy. It will try again by itself." : "Couldn't reach the paper log. Check the internet connection, then press Refresh.";
  if (!doc) { $("view").innerHTML = failed ? "" : `<p class="empty">Loading the paper log…</p>`; return; }
  const sel = $("f-strat"), want = sel.value || sel.dataset.want || "", ss = strategies(days());
  if (sel.options.length !== ss.length + 1) { sel.innerHTML = `<option value="">All strategies</option>` + ss.map(s => `<option value="${esc(s.key)}">${esc(s.name)}</option>`).join(""); sel.value = want; if (sel.selectedIndex < 0) sel.value = ""; }
  /* The first choice follows the newest day; the list is only rebuilt when a day is added. */
  const ds = Object.keys(days()).sort().reverse(), dl = $("f-day"), sig = ds.join();
  if (dl.dataset.sig !== sig) { const w = dl.value; dl.dataset.sig = sig; dl.innerHTML = ds.map((d, i) => `<option value="${i ? esc(d) : ""}">${date(d)}${i ? "" : " (latest)"}</option>`).join(""); dl.value = w; if (dl.selectedIndex < 0) dl.value = ""; }
  const pos = [...$("view").querySelectorAll(".scroll")].map(x => [x.scrollLeft, x.scrollTop]), same = $("view").dataset.p === p;   // a refresh keeps the place in long lists
  $("view").innerHTML = VIEW[p](); $("view").dataset.p = p;
  if (same) { const now = $("view").querySelectorAll(".scroll"); if (now.length === pos.length) now.forEach((x, i) => { [x.scrollLeft, x.scrollTop] = pos[i]; }); }
  tip(); drawCurve();
  $("sync").textContent = readAt ? `Read ${new Date(readAt).toLocaleString("en-IN", { timeZone: "Asia/Kolkata", day: "numeric", month: "short", hour: "2-digit", minute: "2-digit", hour12: false })} IST` : "";
}
let busy = false;
async function load() {
  if (busy) return; busy = true;
  try {
    const read = async f => { const r = await fetch(SOURCE + f, { cache: "no-cache", signal: AbortSignal.timeout(15000) }); if (!r.ok) throw Error(f + " " + r.status); return r.json(); };
    const d = await read("strat_paper.json");
    if (!d.days) throw Error("unexpected log format");
    doc = d; live = await read("live.json").catch(() => null); readAt = Date.now(); failed = false;
    try { localStorage.setItem(CACHE, JSON.stringify({ doc, live, readAt })); } catch {}
  } catch (e) { console.warn("paper log", e); failed = true; }
  busy = false; render();
}
function tick() { const t = ist(), mkt = !["Sat", "Sun"].includes(t.wd) && t.m >= 555 && t.m <= 960; setTimeout(() => { (document.hidden ? Promise.resolve() : load()).then(tick); }, mkt ? 60000 : 600000); }
$("view").addEventListener("click", e => {
  const b = e.target.closest("button"); if (!b) return;
  if (b.dataset.show) { const l = $("f-day"); l.value = b.dataset.show; if (l.selectedIndex < 0) l.value = ""; render(); $("f-day").focus({ preventScroll: true }); scrollTo(0, 0); return; }
  if (b.dataset.t) open[b.dataset.s] = open[b.dataset.s] === b.dataset.t ? null : b.dataset.t; else if (b.dataset.day) open.day = open.day === b.dataset.day ? null : b.dataset.day;
  const q = b.dataset.t ? `[data-s="${CSS.escape(b.dataset.s)}"][data-t="${b.dataset.t}"]` : `[data-day="${b.dataset.day}"]`;
  render(); document.querySelector(q)?.focus({ preventScroll: true });
});
for (const ev of ["pointerover", "focusin"]) $("view").addEventListener(ev, e => { const r = e.target.closest("[data-tip]"); if (r) { const b = r.getBoundingClientRect(); tip(r.dataset.tip, b.left, b.top); } });
for (const ev of ["pointerout", "focusout"]) $("view").addEventListener(ev, e => { if (e.target.closest("[data-tip]")) tip(); });
$("filters").addEventListener("change", () => { try { localStorage.setItem(CACHE + "-f", JSON.stringify([$("f-range").value, $("f-strat").value, $("f-ver").value])); } catch {} render(); });
$("refresh").onclick = load;
$("csv").onclick = () => {
  const { all, ss, list } = scope(), run = runs(all, ss), v = $("f-ver").value, vs = page() === "orders" && v ? [v] : VK;
  const rows = page() === "orders" ? [["Date", "Run", "Time", "Strategy", "Version", "Contract", "Order", "Qty", "Price", "Bid", "Ask", "P&L before costs", "Reason"], ...orders(all, ss, list, vs).map(o => [o.d, o.run, o.f.t || hm(o.f.m), o.s.name, VERS[o.v], contract(o.f.name), o.f.qty > 0 ? "Buy" : "Sell", Math.abs(o.f.qty), o.f.price, o.f.bid ?? "", o.f.ask ?? "", o.p == null ? "" : o.p.toFixed(2), o.why])]
    : [["Date", "Run", "Strategy", "Version", "P&L before costs", "P&L after costs", "Day high", "Day low", "Orders"], ...list.flatMap(d => ss.flatMap(s => VK.flatMap(k => { const r = get(all[d], s.key, k); return r ? [[d, run[s.key][d] ?? "", s.name, VERS[k], r.close, r.net, r.max ?? "", r.min ?? "", r.fills.length]] : []; })))];
  const a = document.createElement("a"); a.href = URL.createObjectURL(new Blob(["\ufeff" + rows.map(r => r.map(c => `"${String(c).replace(/"/g, '""')}"`).join(",")).join("\r\n")], { type: "text/csv" })); a.download = `nifty-paper-${page()}-${ist().day}.csv`; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 5000);
};
addEventListener("hashchange", () => { render(); scrollTo(0, 0); });
new ResizeObserver(() => drawCurve()).observe($("view"));
document.addEventListener("visibilitychange", () => { if (!document.hidden && Date.now() - readAt > 60000) load(); });
try { const c = JSON.parse(localStorage.getItem(CACHE)); if (c?.doc?.days) ({ doc, live, readAt } = c); const f = JSON.parse(localStorage.getItem(CACHE + "-f")); if (f) { $("f-range").value = f[0]; $("f-strat").dataset.want = f[1]; $("f-ver").value = f[2]; } } catch {}
render(); load().then(tick);
