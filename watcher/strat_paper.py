"""The two Tradetron option strategies in our own paper account. PAPER ONLY, no orders.

  straddle  "Nifty Short Straddle 0920 Combined SL 25": at 09:20 sell 1 lot ATM CE + 1 lot ATM
            PE of the current weekly expiry; buy both back when the two premiums together reach
            1.25 × the premium collected, else at 15:10.
  options   "Nifty Hybrid + Quiet-Day Breakout v1 Options": signals, stops and targets on the
            current-month Nifty FUTURE, each trade BUYS 4 lots (2 × multiplier 2) of the weekly
            ATM option (CE for a long, PE for a short).
              Hybrid  EMA 9/21 + VWAP pullback with 15-min trend, 09:45–14:00; half at 1.5R,
                      rest on an EMA 21 close, 3R or back at the entry level.
              Quiet   after an NR7 or inside day: 15-min opening-range breakout 09:35–12:00,
                      stop = other side of the range, target 2R.
            One Hybrid and one Quiet trade a day; everything out at 15:10.
Specs: tradetron/nifty_short_straddle_0920_combsl25.md, nifty_hybrid_quiet_v1_options.md.

The day is replayed after the close from real 5-min candles (futures and the option contracts,
INDmoney through the worker), so missed watcher runs don't matter. Limits of 5-min data:
  * the straddle's combined stop is checked on candle opens and closes (the highs of the two
    legs don't happen at the same moment), so it can trigger a few minutes off Tradetron;
  * when the future touches a stop or target inside a candle, the option's price at that moment
    is estimated from both candles, never outside the option's own high / low.
"""
import datetime as dt

import nifty_paper

LOTS_STRADDLE = 1
LOTS_OPTIONS = 4          # Tradetron: 2 lots × multiplier 2
SL_X = 1.25
EXIT = 910                # 15:10
SETTLE_FROM = "15:40"
KEEP_TRYING = 5           # calendar days an unsettled day is retried
NAMES = {"straddle": "Short straddle", "options": "Options merged"}


class NoData(Exception):
    """Candles missing: the day stays pending and is tried again."""


def _m(b):
    return b[0].hour * 60 + b[0].minute


def _hm(b):
    return f"{b[0]:%H:%M}"


def ema(xs, n):
    out, k, e = [], 2 / (n + 1), None
    for x in xs:
        e = x if e is None else x * k + e * (1 - k)
        out.append(e)
    return out


def atm(spot):
    return int(spot / 50 + 0.5) * 50


def opt_name(expiry, strike, cp):
    """Name of a contract in state/nse_ids.json, e.g. NO20270105C25400."""
    return f"NO{expiry.replace('-', '')}{cp[0]}{int(strike)}"


def expiry_for(expiries, day):
    return min((e for e in expiries if e >= day), default=None)


def by_day(bars):
    out = {}
    for b in bars:
        if 555 <= _m(b) < 930:
            out.setdefault(b[0].date().isoformat(), []).append(b)
    return out


def _at(bars, minute):
    """First candle at or after `minute`."""
    b = next((b for b in bars if _m(b) >= minute), None)
    if b is None:
        raise NoData(f"no candle from {minute // 60:02d}:{minute % 60:02d}")
    return b


def _pnl(buys, sells, orders):
    gross = sells - buys
    cost = nifty_paper.costs(buys, sells, orders)
    return {"gross": round(gross), "costs": round(cost), "pnl": round(gross - cost)}


# ---------- straddle ----------
def straddle(ce, pe, lot, strike):
    """ce, pe: the day's 5-min candles of the two contracts."""
    pm = {_m(b): b for b in pe}
    both = [(b, pm[_m(b)]) for b in ce if _m(b) in pm and _m(b) >= 560]
    if not both or _m(both[0][0]) > 565:
        raise NoData("straddle: no 09:20 candle for both legs")
    if _m(both[-1][0]) < EXIT and not any(
            max(c[1] + p[1], c[4] + p[4]) >= SL_X * (both[0][0][1] + both[0][1][1]) for c, p in both):
        raise NoData("straddle: candles stop before 15:10")
    c0, p0 = both[0]
    sold = c0[1] + p0[1]
    stop = sold * SL_X
    out = None
    for i, (c, p) in enumerate(both):
        if _m(c) >= EXIT:
            out = (c[1], p[1], _hm(c), "15:10")
        elif i and c[1] + p[1] >= stop:
            out = (c[1], p[1], _hm(c), "SL")
        elif c[4] + p[4] >= stop:
            out = (c[4], p[4], f"{c[0] + dt.timedelta(minutes=5):%H:%M}", "SL")
        if out:
            break
    q = lot * LOTS_STRADDLE
    return {"strike": strike, "qty": q, "at": _hm(c0), "ce": c0[1], "pe": p0[1],
            "ce_out": out[0], "pe_out": out[1], "out": out[2], "why": out[3],
            **_pnl(q * (out[0] + out[1]), q * sold, 4)}


# ---------- options merged: signals on the future ----------
def _series(bars):
    closes = [b[4] for b in bars]
    m15 = [(i, b[4]) for i, b in enumerate(bars) if b[0].minute % 15 == 10]
    h9, h21 = ema([x[1] for x in m15], 9), ema([x[1] for x in m15], 21)
    htf, j = [None] * len(bars), -1
    for i in range(len(bars)):
        while j + 1 < len(m15) and m15[j + 1][0] <= i:
            j += 1
        htf[i] = (h9[j], h21[j], m15[j][1]) if j >= 0 else None
    return ema(closes, 9), ema(closes, 21), htf


def _hybrid_signal(bars, i, vw, pdc, e9, e21, htf):
    """Sets 1–2 on the closed candle i. Returns (side, stop) or None."""
    _, o, h, l, c, v = bars[i][:6]
    vols = [b[5] for b in bars[max(0, i - 19):i + 1]]
    pct = c / pdc
    if i < 20 or v < 1.2 * sum(vols) / len(vols) or not htf[i]:
        return None
    f9, f21, fc = htf[i]
    if (e9[i] > e21[i] and e9[i] > e9[i - 2] and e21[i] > e21[i - 2] and c > vw
            and l <= e9[i] * 1.0005 and c > e9[i] and c > o and 1.004 <= pct <= 1.02
            and c / min(l, vw) <= 1.0057 and c <= e21[i] * 1.003 and e9[i] >= e21[i] * 1.0005
            and f9 > f21 and fc > f21):
        return 1, min(min(l, vw) * 0.9997, c * 0.999)
    if (e9[i] < e21[i] and e9[i] < e9[i - 2] and e21[i] < e21[i - 2] and c < vw
            and h >= e9[i] * 0.9995 and c < e9[i] and c < o and 0.98 <= pct <= 0.999
            and max(h, vw) / c <= 1.0057 and c >= e21[i] * 0.997 and e9[i] <= e21[i] * 0.9995
            and f9 < f21 and fc < f21):
        return -1, max(max(h, vw) * 1.0003, c * 1.001)
    return None


def quiet_day(days, day):
    """Yesterday was an NR7 (narrowest range of 7 days) or an inside day."""
    prev = [d for d in sorted(days) if d < day][-7:]
    if len(prev) < 7:
        raise NoData(f"only {len(prev)} earlier days of futures candles (need 7)")
    hl = [(max(b[2] for b in days[d]), min(b[3] for b in days[d])) for d in prev]
    rng = [h - l for h, l in hl]
    nr7 = all(rng[-1] <= r for r in rng[:-1])
    inside = hl[-1][0] < hl[-2][0] and hl[-1][1] > hl[-2][1]
    return "NR7" if nr7 else "inside" if inside else None


def fut_trades(fut, day):
    """Trades of the day on the future: list of
    {kind, side, i, entry, stop, exits: [(candle index, fraction, level or None, why)]}.
    level None = filled at that candle's open. Indexes are into the day's candles."""
    days = by_day(fut)
    tb = days.get(day)
    if not tb:
        raise NoData("no futures candles for the day")
    if _m(tb[0]) != 555 or _m(tb[-1]) < EXIT:
        raise NoData("futures candles of the day are incomplete")
    quiet = quiet_day(days, day)
    prev = [d for d in sorted(days) if d < day]
    warm = [b for d in prev for b in days[d]]
    bars, n0 = warm + tb, len(warm)
    pdc = warm[-1][4]
    e9, e21, htf = _series(bars)
    orb = [b for b in tb if _m(b) < 570]
    hi, lo = max(b[2] for b in orb), min(b[3] for b in orb)
    pv = vv = 0.0
    out, done = [], set()
    for k, b in enumerate(tb[:-1]):
        pv += (b[2] + b[3] + b[4]) / 3 * b[5]
        vv += b[5]
        vw = pv / vv if vv else b[4]
        t = _m(b) + 5
        if "hybrid" not in done and 585 <= t <= 840:
            s = _hybrid_signal(bars, n0 + k, vw, pdc, e9, e21, htf)
            if s:
                done.add("hybrid")
                out.append(_manage(tb, k + 1, "hybrid", *s, e21[n0:]))
        if quiet and "quiet" not in done and 575 <= t <= 720:
            s = ((1, lo) if b[4] > hi and b[4] / lo <= 1.008 else
                 (-1, hi) if b[4] < lo and hi / b[4] <= 1.008 else None)
            if s:
                done.add("quiet")
                out.append({**_manage(tb, k + 1, "quiet", *s, e21[n0:]), "setup": quiet})
    return out


def _manage(tb, i0, kind, side, stop, e21):
    e = tb[i0][1]
    r = (e - stop) * side
    t = {"kind": kind, "side": side, "i": i0, "at": _hm(tb[i0]), "entry": round(e, 2),
         "stop": round(stop, 2), "exits": []}
    if r <= 0:                       # opened beyond the stop: Tradetron exits at once
        t["exits"] = [(i0, 1.0, None, "SL")]
        return t
    half, left = False, 1.0
    tgt = e + side * (1.5 if kind == "hybrid" else 2) * r
    for i in range(i0, len(tb)):
        b = tb[i]
        against, fav = (b[3], b[2]) if side > 0 else (b[2], b[3])
        if _m(b) >= EXIT:
            t["exits"].append((i, left, None, "15:10"))
            break
        if half and i > i0 and (tb[i - 1][4] - e21[i - 1]) * side < 0:
            t["exits"].append((i, left, None, "EMA21"))
            break
        if (against - stop) * side <= 0:
            gap = i > i0 and (b[1] - stop) * side <= 0
            t["exits"].append((i, left, None if gap else stop, "cost" if half else "SL"))
            break
        if (fav - tgt) * side >= 0:
            gap = i > i0 and (b[1] - tgt) * side >= 0
            lvl = None if gap else tgt
            if kind == "quiet" or half:
                t["exits"].append((i, left, lvl, "T2"))
                break
            t["exits"].append((i, 0.5, lvl, "T1"))
            half, left, stop, tgt = True, 0.5, e, e + side * 3 * r
            if (fav - tgt) * side >= 0:
                t["exits"].append((i, left, tgt, "T2"))
                break
    return t


def option_price(fb, ob, level, cp):
    """Option price when the future is at `level` inside the candle (fb future, ob option)."""
    if level is None:
        return ob[1]
    span = fb[2] - fb[3]
    delta = min((ob[2] - ob[3]) / span, 1.0) if span > 0 else 0
    px = ob[1] + (1 if cp == "CE" else -1) * delta * (level - fb[1])
    return round(min(max(px, ob[3]), ob[2]), 2)


def price_trade(t, tb, opt, lot, strike):
    cp = "CE" if t["side"] > 0 else "PE"
    om = {_m(b): b for b in opt}
    q = lot * LOTS_OPTIONS

    def candle(i):
        b = om.get(_m(tb[i]))
        if b is None:
            raise NoData(f"no {strike} {cp} candle at {_hm(tb[i])}")
        return b
    buy = candle(t["i"])[1]
    exits = [{"qty": round(q * f), "price": option_price(tb[i], candle(i), lvl, cp),
              "at": _hm(tb[i]), "why": why} for i, f, lvl, why in t["exits"]]
    sold = sum(x["qty"] * x["price"] for x in exits)
    return {"kind": t["kind"], "setup": t.get("setup"), "side": t["side"], "strike": strike, "cp": cp,
            "qty": q, "at": t["at"], "buy": buy, "fut": t["entry"], "fut_sl": t["stop"],
            "exits": exits, **_pnl(q * buy, sold, 1 + len(exits))}


# ---------- one day ----------
def run_day(day, fut, spot, expiries, lot, get):
    """fut: ≥ 8 days of futures candles; spot: Nifty index candles; get(names) → {name: bars}."""
    exp = expiry_for(expiries, day)
    if not exp:
        raise NoData("no weekly expiry in the id map")
    sp = by_day(spot).get(day)
    if not sp:
        raise NoData("no Nifty index candles for the day")
    tb = by_day(fut).get(day) or []
    trades = fut_trades(fut, day)
    k0 = atm(_at(sp, 560)[1])
    ks = [atm(_at(sp, _m(tb[t["i"]]))[1]) for t in trades]
    names = {opt_name(exp, k0, "CE"), opt_name(exp, k0, "PE")}
    names |= {opt_name(exp, k, "CE" if t["side"] > 0 else "PE") for t, k in zip(trades, ks)}
    got = get(sorted(names))

    def leg(k, cp):
        rows = by_day(got.get(opt_name(exp, k, cp)) or []).get(day)
        if not rows:
            raise NoData(f"no candles for {exp} {k} {cp}")
        return rows
    return {"expiry": exp,
            "straddle": [straddle(leg(k0, "CE"), leg(k0, "PE"), lot, k0)],
            "options": [price_trade(t, tb, leg(k, "CE" if t["side"] > 0 else "PE"), lot, k)
                        for t, k in zip(trades, ks)]}


def settle(doc, now, fetch):
    """Settle every pending day that is over. fetch(day) → run_day's result; NoData keeps the
    day pending for KEEP_TRYING days. Returns the days settled now."""
    out = []
    today = now.date().isoformat()
    for day in list(doc.get("pending", [])):
        if day > today or (day == today and f"{now:%H:%M}" < SETTLE_FROM):
            continue
        try:
            doc.setdefault("days", {})[day] = fetch(day)
            doc["pending"].remove(day)
            doc.get("errors", {}).pop(day, None)
            out.append(day)
        except Exception as e:
            print("strat_paper", day, repr(e))
            doc.setdefault("errors", {})[day] = str(e)[:160]
            if (now.date() - dt.date.fromisoformat(day)).days > KEEP_TRYING:
                doc["pending"].remove(day)      # stays in errors: shown as a day without data
    return out


def total(doc, key, day=None):
    return sum(t["pnl"] for d, r in doc.get("days", {}).items() if day in (None, d) for t in r[key])


def lines(doc, today):
    """Telegram lines of one settled day, plus the running total."""
    import tables as T
    if not doc.get("days") and not doc.get("pending"):
        return []
    res = doc.get("days", {}).get(today)
    out = ["Paper test, not a signal."]
    out.append(T.table(["Strategy", "Today", "Total"],
                       [[n, T.num(total(doc, k, today)) if res else "wait", T.num(total(doc, k))]
                        for k, n in NAMES.items()],
                       total=["Both", T.num(sum(total(doc, k, today) for k in NAMES)) if res else "wait",
                              T.num(sum(total(doc, k) for k in NAMES))]))
    if res:
        for s in res["straddle"]:
            out.append(f"• Straddle {s['strike']}: sold {s['ce'] + s['pe']:.2f}, out "
                       f"{s['ce_out'] + s['pe_out']:.2f} at {s['out']} ({s['why']})")
        for t in res["options"]:
            ex = ", ".join(f"{x['price']:g} {x['why']}" for x in t["exits"])
            out.append(f"• {t['kind'].title()} {t['strike']} {t['cp']}: {t['buy']:g} at {t['at']} → {ex}")
        if not res["options"]:
            out.append("• Options merged: no signal today")
    waiting = [d for d in doc.get("pending", [])]
    if waiting:
        out.append(f"Waiting for option candles: {', '.join(waiting)} (tried again on the next run)")
    lost = [d for d in doc.get("errors", {}) if d not in waiting]
    if lost:
        out.append(f"No data, not counted: {', '.join(lost)}")
    out.append(f"<i>Straddle 1 lot, options {LOTS_OPTIONS} lots, after costs, since {doc.get('start', today)}.</i>")
    return out
