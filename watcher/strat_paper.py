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

Each one also runs with our own changes (chosen on 2 years of modelled prices, so a paper
test, not a proven fix):
  straddle_new  starts at 09:45; the stop moves to cost once the premium has fallen 15%.
  options_new   buys 200 points in the money, no EMA 21 exit on the Hybrid's second half, and
                everything is sold for the day once the day's loss reaches ₹15,000.
  options_deep  the same as options_new, but 300 points in the money (from Jan 2027; backtest in
                research/fusion). Its real buy-sell gap decides whether it beats options_new.

LIVE: live.py follows real-time prices every few seconds and gives the day's result. This file
replays the day's closed 5-min candles (futures and the option contracts, INDmoney through the
worker); its result is used for a version that live.py could not watch without a gap.
Tradetron's own fills come from state/tradetron.json (scripts/tradetron_push.py). Limits:
  * the straddle's combined stop is checked on candle opens and closes (the highs of the two
    legs don't happen at the same moment), so it can trigger a few minutes off Tradetron;
  * when the future touches a stop or target inside a candle, the option's price at that moment
    is estimated from both candles, never outside the option's own high / low;
  * a day's highest and lowest P&L are read at 5-min closes and at the fills.
"""
import datetime as dt

import nifty_paper

LOTS_STRADDLE = 1
LOTS_OPTIONS = 4          # Tradetron: 2 lots × multiplier 2
SL_X = 1.25
EXIT = 910                # 15:10
SETTLE_FROM = "15:20"     # the 15:10 candle has closed; everything exits at its open
CARD_AT = "15:50"         # latest time the day's card goes out, even if a result is missing
KEEP_TRYING = 5           # calendar days an unsettled day is retried
ITM = 200                 # options_new: points in the money
DEEP = 300                # options_deep: points in the money
DAY_LIMIT = 15000         # options_new and options_deep: ₹ loss of the day that ends it
START_NEW = 585           # straddle_new: 09:45
TO_COST = 0.85            # straddle_new: premium at 85% → stop at cost
GROUPS = {"straddle": f"Short straddle · {LOTS_STRADDLE} lot", "options": f"Options merged · {LOTS_OPTIONS} lots"}
OURS = ("straddle", "straddle_new", "options", "options_new", "options_deep")
OPT_ITM = {"options": 0, "options_new": ITM, "options_deep": DEEP}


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


def fill(m, name, qty, price, why="", kind=""):
    """One paper fill: minute of the day, contract, +bought / −sold quantity, price."""
    return {"m": m, "name": name, "qty": qty, "price": round(price, 2), "why": why, "kind": kind}


def hm(m):
    return f"{m // 60:02d}:{m % 60:02d}"


# ---------- straddle ----------
def straddle(ce, pe, lot, strike, names, start=560, to_cost=None, live=False):
    """ce, pe: the day's 5-min candles of the two contracts, names: their two names.
    Returns fills; in live mode the exit may still be missing."""
    pm = {_m(b): b for b in pe}
    both = [(b, pm[_m(b)]) for b in ce if _m(b) in pm and _m(b) >= start]
    if not both or _m(both[0][0]) > start + 5:
        raise NoData(f"straddle: no {start // 60:02d}:{start % 60:02d} candle for both legs")
    c0, p0 = both[0]
    sold = c0[1] + p0[1]
    stop = sold * SL_X
    q = lot * LOTS_STRADDLE
    fills = [fill(_m(c0), names[0], -q, c0[1], "in", "straddle"), fill(_m(c0), names[1], -q, p0[1], "in", "straddle")]
    for i, (c, p) in enumerate(both):
        why = "SL" if stop > sold else "cost"
        if _m(c) >= EXIT:
            out = (c[1], p[1], _m(c), "15:10")
        elif i and c[1] + p[1] >= stop:
            out = (c[1], p[1], _m(c), why)
        elif c[4] + p[4] >= stop:
            out = (c[4], p[4], _m(c) + 5, why)
        else:
            if to_cost and c[4] + p[4] <= sold * to_cost:
                stop = min(stop, sold)
            continue
        return fills + [fill(out[2], n, q, px, out[3], "straddle") for n, px in zip(names, out)]
    if not live:
        raise NoData("straddle: candles stop before 15:10")
    return fills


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


def fut_trades(fut, day, ema_exit=True, live=False):
    """Trades of the day on the future: list of
    {kind, side, i, entry, stop, exits: [(candle index, fraction, level or None, why)]}.
    level None = filled at that candle's open. Indexes are into the day's candles."""
    days = by_day(fut)
    tb = days.get(day)
    if not tb:
        raise NoData("no futures candles for the day")
    if _m(tb[0]) != 555 or (_m(tb[-1]) < EXIT and not live):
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
                out.append(_manage(tb, k + 1, "hybrid", *s, e21[n0:] if ema_exit else None))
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
        if e21 and half and i > i0 and (tb[i - 1][4] - e21[i - 1]) * side < 0:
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


def price_trade(t, tb, opt, lot, name):
    """Fills of one trade in the option contract `name`."""
    cp = "CE" if t["side"] > 0 else "PE"
    om = {_m(b): b for b in opt}
    q = lot * LOTS_OPTIONS

    def candle(i):
        b = om.get(_m(tb[i]))
        if b is None:
            raise NoData(f"no {label(name)} candle at {_hm(tb[i])}")
        return b
    return [fill(_m(tb[t["i"]]), name, q, candle(t["i"])[1], "in", t["kind"])] + [
        fill(_m(tb[i]), name, -round(q * f), option_price(tb[i], candle(i), lvl, cp), why, t["kind"])
        for i, f, lvl, why in t["exits"]]


# ---------- P&L of a list of fills ----------
def _groups(fills):
    out = {}
    for f in sorted(fills, key=lambda f: f["m"]):
        out.setdefault(f["m"], []).append(f)
    return sorted(out.items())


def curve(fills, bars):
    """[(minute, P&L before costs, open positions, last prices)] at every 5-min close and
    right after every fill. bars: {name: the day's candles}."""
    closes = {}
    for n in {f["name"] for f in fills}:
        for b in bars.get(n) or []:
            closes.setdefault(_m(b) + 5, {})[n] = b[4]
    events = [(m, 1, g) for m, g in _groups(fills)] + [(m, 0, c) for m, c in closes.items()]
    cash, pos, last, out = 0.0, {}, {}, []
    for m, is_fill, x in sorted(events, key=lambda e: e[:2]):
        if is_fill:
            for f in x:
                last[f["name"]] = f["price"]
                cash -= f["qty"] * f["price"]
                pos[f["name"]] = pos.get(f["name"], 0) + f["qty"]
        else:
            last.update(x)
        if pos:
            out.append((m, cash + sum(q * last[n] for n, q in pos.items() if q),
                        {n: q for n, q in pos.items() if q}, dict(last)))
    return out


def cap_loss(fills, bars, limit):
    """The day ends once its P&L is down `limit` at a 5-min close or a fill: open positions are
    sold at that price and later trades don't happen. Returns (fills, minute or None)."""
    for m, pnl, pos, last in curve(fills, bars):
        if pnl <= -limit and m < EXIT:
            kind = {f["name"]: f["kind"] for f in fills if f["m"] <= m}
            keep, held = [], {}
            for f in fills:            # what happened up to this point
                if f["m"] < m or (f["m"] == m and f["why"] != "in"):
                    keep.append(f)
                    held[f["name"]] = held.get(f["name"], 0) + f["qty"]
            return keep + [fill(m, n, -q, last[n], "day limit", kind[n]) for n, q in held.items() if q], m
    return fills, None


def result(fills, bars, limit_at=None):
    """Close, highest and lowest P&L of the day (before costs, as Tradetron shows them) and the
    P&L after costs. Without candles the close is still right, max and min are None."""
    pts = curve(fills, bars)
    buys = sum(f["qty"] * f["price"] for f in fills if f["qty"] > 0)
    sells = -sum(f["qty"] * f["price"] for f in fills if f["qty"] < 0)
    gross = pts[-1][1] if pts else 0
    priced = all(bars.get(f["name"]) for f in fills)
    hi, lo = max(pts, key=lambda p: p[1], default=None), min(pts, key=lambda p: p[1], default=None)
    out = {"fills": fills, "close": round(gross), "open": bool(pts and pts[-1][2]),
           "net": round(gross - (nifty_paper.costs(buys, sells, len(fills)) if fills else 0)),
           "max": round(max(hi[1], 0)) if hi and priced else None if fills else 0,
           "min": round(min(lo[1], 0)) if lo and priced else None if fills else 0}
    if fills and priced:
        out["max_at"], out["min_at"] = hm(hi[0]), hm(lo[0])
    if limit_at:
        out["limit_at"] = hm(limit_at)
    return out


# ---------- one day ----------
def label(name):
    """NO20270105C25400 → 25400 CE."""
    return f"{name[11:]} {name[10]}E"


def run_day(day, fut, spot, expiries, lot, get, upto=None):
    """All of our versions: {expiry, one result per name in OURS, errors}.
    fut: ≥ 8 days of futures candles; spot: Nifty index candles; get(names) → {name: bars}.
    upto None: the whole day, anything missing raises NoData. upto = minute of the day: live,
    only candles closed by then; a version without data is left out and named in errors."""
    live = upto is not None
    exp = expiry_for(expiries, day)
    if not exp:
        raise NoData("no weekly expiry in the id map")

    def closed(rows):
        return [b for b in rows or [] if not live or _m(b) + 5 <= upto]
    sp = closed(by_day(spot).get(day))
    if not sp:
        raise NoData("no Nifty index candles for the day")
    fut = [b for b in fut if b[0].date().isoformat() != day or not live or _m(b) + 5 <= upto]
    tb = by_day(fut).get(day) or []
    out, plan, errors = {}, {}, {}

    def attempt(key, fn):
        try:
            return fn()
        except NoData as e:
            if not live:
                raise
            errors[key] = str(e)

    for key, start in (("straddle", 560), ("straddle_new", START_NEW)):
        if live and upto < start + 5:
            continue
        k = attempt(key, lambda: atm(_at(sp, start)[1]))
        if k:
            plan[key] = (k, [opt_name(exp, k, "CE"), opt_name(exp, k, "PE")])
    for key, itm in OPT_ITM.items():
        def legs():
            res = []
            for t in fut_trades(fut, day, ema_exit=not itm, live=live):
                k = atm(_at(sp, _m(tb[t["i"]]))[1]) - t["side"] * itm
                res.append((t, opt_name(exp, k, "CE" if t["side"] > 0 else "PE")))
            return res
        if live and upto < 575:
            continue
        r = attempt(key, legs)
        if r is not None:
            plan[key] = r
    names = {n for k in ("straddle", "straddle_new") if k in plan for n in plan[k][1]}
    names |= {n for k in OPT_ITM for _, n in plan.get(k, [])}
    bars = {n: closed(by_day(b).get(day)) for n, b in (get(sorted(names)) if names else {}).items()}

    def leg(n):
        if not bars.get(n):
            raise NoData(f"no candles for {exp} {label(n)}")
        return bars[n]

    def do(key):
        if key.startswith("straddle"):
            k, (c, p) = plan[key]
            new = key.endswith("_new")
            return result(straddle(leg(c), leg(p), lot, k, (c, p), START_NEW if new else 560,
                                   TO_COST if new else None, live), bars)
        fills = [f for t, n in plan[key] for f in price_trade(t, tb, leg(n), lot, n)]
        at = None
        if OPT_ITM[key]:
            fills, at = cap_loss(fills, bars, DAY_LIMIT)
        return result(fills, bars, at)
    for key in OURS:
        if key in plan:
            r = attempt(key, lambda: do(key))
            if r is not None:
                out[key] = r
    return {"expiry": exp, **out, "errors": errors}


def tradetron_day(raw, get):
    """Tradetron's own fills of one day ({"straddle": [...], "options": [...]} from
    state/tradetron.json) as results. Its max and min need our candles of its contracts."""
    fills = {k: [fill(f["m"], f["name"], f["qty"], f["price"]) for f in raw[k]] for k in GROUPS if k in raw}
    names = sorted({f["name"] for fs in fills.values() for f in fs})
    try:
        bars = {n: b for n, b in (get(names) if names else {}).items()}
    except Exception as e:
        print("no candles for Tradetron's contracts", repr(e))
        bars = {}
    return {k: result(fs, bars) for k, fs in fills.items()}


def settle(doc, now, fetch):
    """Settle every pending day that is over. fetch(day) → run_day's result; NoData keeps the
    day pending for KEEP_TRYING days. Returns the days settled now."""
    out = []
    today = now.date().isoformat()
    for day in list(doc.get("pending", [])):
        if day > today or (day == today and f"{now:%H:%M}" < SETTLE_FROM):
            continue
        try:
            doc.setdefault("days", {}).setdefault(day, {}).update(fetch(day))
            doc["pending"].remove(day)
            doc.get("errors", {}).pop(day, None)
            out.append(day)
        except Exception as e:
            print("strat_paper", day, repr(e))
            doc.setdefault("errors", {})[day] = str(e)[:160]
            if (now.date() - dt.date.fromisoformat(day)).days > KEEP_TRYING:
                doc["pending"].remove(day)      # stays in errors: shown as a day without data
    return out


# ---------- messages ----------
def deals(fills):
    """Fills as short lines, one per position: '25400 CE + PE sold 305.95 at 09:20 → 382.70 at 13:14 (SL)'."""
    out, groups = [], {}
    short = [f for f in fills if f["qty"] < 0]
    if fills and fills[0]["qty"] < 0 and len({f["name"] for f in fills}) == 2:      # a straddle
        q = max(-f["qty"] for f in short)
        sold = sum(-f["qty"] * f["price"] for f in short) / q
        ks = " / ".join(dict.fromkeys(f["name"][11:] for f in short))
        s = f"{ks} CE + PE sold {sold:.2f} at {hm(fills[0]['m'])}"
        back = [f for f in fills if f["qty"] > 0]
        if back:
            why = f" ({back[-1]['why']})" if back[-1]["why"] else ""
            s += f" → {sum(f['qty'] * f['price'] for f in back) / q:.2f} at {hm(back[-1]['m'])}{why}"
        return [s]
    for f in fills:
        groups.setdefault((f["kind"], f["name"]), []).append(f)
    for (_, n), fs in groups.items():
        ins, outs = [f for f in fs if f["qty"] > 0], [f for f in fs if f["qty"] < 0]
        s = f"{label(n)} " + ", ".join(f"{f['price']:g} at {hm(f['m'])}" for f in ins)
        if outs:
            s += " → " + ", ".join(f"{f['price']:g} at {hm(f['m'])}" + (f" ({f['why']})" if f["why"] else "")
                                   for f in outs)
        out.append(s)
    return out


ROWS = (("Tradetron", "tt"), ("Our copy", ""), ("New rules", "_new"))
DEEP_ROW = ("300 deep", "_deep")


def rows_for(key):
    """The versions of one strategy, as on its card."""
    return ROWS + (DEEP_ROW,) if key == "options" else ROWS


def ours(day):
    """Our versions that this day should have: days before options_deep started don't have it."""
    return [k for k in OURS if k != "options_deep" or k in day]


def gap(fills):
    """Average real buy-sell gap (ask − bid, points) at the fills where live.py saw both; or None."""
    g = [f["ask"] - f["bid"] for f in fills if f.get("ask") and f.get("bid")]
    return sum(g) / len(g) if g else None


def _res(day, key, suffix):
    return (day.get("tradetron") or {}).get(key) if suffix == "tt" else day.get(key + suffix)


def full(day):
    """All six results are there. (options_deep is settled together with our other versions.)"""
    return all(_res(day, k, x) for k in GROUPS for _, x in ROWS)


def lines(doc, today, live=False):
    """The day's card: every P&L with close, highest and lowest, then the totals so far.
    live: asked for during the day (/today), so the first column is the P&L now."""
    import tables as T
    day = doc.get("days", {}).get(today, {})
    out = ["Paper test, not a signal. No real orders.", ""]
    for key, title in GROUPS.items():
        rows, notes = [], []
        for name, x in rows_for(key):
            r = _res(day, key, x)
            if x == DEEP_ROW[1] and not r:
                continue
            rows.append([name] + ([T.num(r["close"]), T.num(r["max"]), T.num(r["min"])] if r else ["wait", "–", "–"]))
            if r:
                notes += [f"• {name}: {d}" for d in deals(r["fills"])] or [f"• {name}: no trade"]
                if r.get("limit_at"):
                    notes.append(f"• {name}: ₹{DAY_LIMIT:,} day limit hit at {r['limit_at']}")
                if gap(r["fills"]) is not None:
                    notes.append(f"• {name}: real buy-sell gap {gap(r['fills']):.2f} points")
        out += [f"<b>{title}</b>", T.table(["", "Now" if live else "Close", "Max", "Min"], rows), *notes, ""]
    days = [d for d in sorted(doc.get("days", {})) if d <= today and full(doc["days"][d])]
    if days:
        out += total_lines(doc, days)
    if live:
        if not all(_res(day, k, "tt") for k in GROUPS):
            out.append("⏳ Tradetron's results are read at about 15:25.")
        bad = (doc.get("live") or {}).get("errors")
        if bad and not all(day.get(k) for k in OURS):
            out.append("⚠️ Some option prices could not be read, so our results are missing or late.")
    elif not full(day):
        miss = [w for w, bad in (("Tradetron's results", not all(_res(day, k, "tt") for k in GROUPS)),
                                 ("our option prices", not all(day.get(k) for k in OURS))) if bad]
        out.append(f"⏳ Waiting for {' and '.join(miss)}. This card is sent again when they arrive.")
    out.append("<i>Close, max and min are before costs, as on Tradetron's screen. "
               + ("Our prices are live, checked every few seconds. " if all((day.get(k) or {}).get("live") for k in ours(day))
                  else "Some of our results come from 5-minute prices. ")
               + "Totals count only days with all six results.</i>")
    return out


def total_lines(doc, days):
    import tables as T
    tot = lambda k, x: T.num(sum(_res(doc["days"][d], k, x)["net"] for d in days))
    return [f"<b>Total after costs</b> · {len(days)} day{'s' if len(days) > 1 else ''}",
            T.table(["", "Straddle", "Options"], [[n, tot("straddle", x), tot("options", x)] for n, x in ROWS]),
            *deep_lines(doc, days)]


def deep_lines(doc, days):
    """300 against 200 points in the money, on the days that have both."""
    import tables as T
    both = [d for d in days if doc["days"][d].get("options_deep") and doc["days"][d].get("options_new")]
    if not both:
        return []
    out = []
    for name, key in ((f"{ITM} deep", "options_new"), (f"{DEEP} deep", "options_deep")):
        rs = [doc["days"][d][key] for d in both]
        g = gap([f for r in rs for f in r["fills"]])
        out.append([name, T.num(sum(r["net"] for r in rs)), sum(f["why"] == "in" for r in rs for f in r["fills"]),
                    "–" if g is None else f"{g:.1f}"])
    return [f"<b>{ITM} or {DEEP} points deep?</b> · same {len(both)} day{'s' if len(both) > 1 else ''}",
            T.table(["", "Net", "Trades", "Gap"], out)]


# ---------- the bot's menu (mytrade.py answers messages with these) ----------
def snapshot(doc, today):
    """(doc with today's live results filled in, day to show, live?). Before the first live
    result of a day the last finished day is shown."""
    days = {d: dict(r) for d, r in doc.get("days", {}).items()}
    live = doc.get("live") or {}
    if live.get("date") == today and "straddle" not in days.get(today, {}):
        days[today] = {**live.get("res", {}), **days.get(today, {})}
        return {**doc, "days": days}, today, True
    return {**doc, "days": days}, max(days, default=None), False


def trade_lines(doc, day):
    out = []
    for key, title in GROUPS.items():
        out.append(f"<b>{title}</b>")
        for name, x in rows_for(key):
            r = _res(doc["days"].get(day, {}), key, x)
            if x == DEEP_ROW[1] and not r:
                continue
            d = deals(r["fills"]) if r else ["waiting for data"]
            out += [f"• {name}: {s}" for s in d or ["no trade"]]
        out.append("")
    return out[:-1]


def day_lines(doc, n=10):
    """Close of the last n days, day by day, per strategy (before costs)."""
    import tables as T
    days = [d for d in sorted(doc.get("days", {})) if any(_res(doc["days"][d], k, x) for k in GROUPS for _, x in ROWS)][-n:]
    out = []

    def cell(key, d, x):
        r = _res(doc["days"][d], key, x)
        return T.num(r["close"]) if r else "wait"
    for key, title in GROUPS.items():
        out += [f"<b>{title}</b>", T.table(["Day", "Tradet.", "Copy", "New"],
                                           [[f"{d[8:]}/{d[5:7]}"] + [cell(key, d, x) for _, x in ROWS] for d in days]), ""]
    deep = [d for d in days if _res(doc["days"][d], "options", "_deep")]
    if deep:
        out += [f"<b>Options: {ITM} or {DEEP} points deep</b>",
                T.table(["Day", str(ITM), str(DEEP)], [[f"{d[8:]}/{d[5:7]}", cell("options", d, "_new"), cell("options", d, "_deep")]
                                                       for d in deep]), ""]
    return out + ["<i>P&amp;L at the close, before costs.</i>"] if days else ["No finished day yet."]


def rule_lines():
    return ["<b>Short straddle</b> · 1 lot, weekly Nifty",
            "• Tradetron / our copy: sell the CE and PE nearest the price at 09:20. Out when the two "
            "together cost 25% more, or at 15:10.",
            f"• New rules: start at {hm(START_NEW)}; once the premium has fallen {round((1 - TO_COST) * 100)}%, the stop moves to cost.",
            "", f"<b>Options merged</b> · {LOTS_OPTIONS} lots, buys only",
            "• Tradetron / our copy: buy a CE or PE on the trend-pullback or quiet-day breakout signal. "
            "At most 2 trades a day, out by 15:10.",
            f"• New rules: same signals, strike {ITM} points in the money, no EMA exit, everything sold "
            f"when the day is down ₹{DAY_LIMIT:,}.",
            f"• {DEEP} deep: the new rules with a strike {DEEP} points in the money.",
            "", "The new rules are a test on paper, not a proven improvement."]


def live_lines(res, seen):
    """Messages for fills not reported yet. seen: list of ids, extended here."""
    import tables as T
    titles = {"straddle": "Straddle", "options": "Options"}
    out = []
    for key in OURS:
        r = res.get(key)
        if not r:
            continue
        count, fresh = {}, []
        for f in r["fills"]:
            base = f"{key}:{f['kind']}:{f['name']}:{f['qty'] > 0}"
            count[base] = count.get(base, 0) + 1
            if f"{base}:{count[base]}" not in seen:
                seen.append(f"{base}:{count[base]}")
                fresh.append(f)
        who = titles[key.split("_")[0]] + {"new": " · new rules", "deep": f" · {DEEP} deep"}.get(key.partition("_")[2], " · Tradetron copy")
        for f in fresh:
            act = "🟢 BUY" if f["qty"] > 0 else "🔴 SELL"
            what = "entry" if f["why"] == "in" else f"exit, {f['why']}"
            out.append(f"{act} {abs(f['qty'])} × {label(f['name'])} at {f['price']:g} · {f.get('t') or hm(f['m'])} ({what})\n   {who}")
    if out:
        out += ["", T.table(["P&L now", "Now", "Max", "Min"],
                            [[titles[k.split("_")[0]][:8] + (" " + k.partition("_")[2] if "_" in k else ""),
                              T.num(res[k]["close"]), T.num(res[k]["max"]), T.num(res[k]["min"])]
                             for k in OURS if res.get(k)])]
    return out
