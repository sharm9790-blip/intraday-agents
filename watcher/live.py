"""Live paper trades on real-time prices. PAPER ONLY: nothing here can place an order.

Runs next to the 5-min watcher (scripts/live_loop.sh) from 09:15 to 15:10 and looks at INDmoney's
live prices every POLL seconds (worker ?quotes= / ?chain=, read-only). The rules and version
names are strat_paper's; only the moment differs: a stop, target or the day limit acts on the
price seen now, not on a 5-min close. Signals of the options strategy still come from closed
5-min futures candles, as on Tradetron, and are bought a few seconds after the candle closes.

A version is only trusted while it was watched without a gap. If the job starts late or prices
stop for over MAX_GAP seconds with a position open, it is marked in "bad" and the candle replay
(strat_paper.run_day) gives that version's result for the day.

Usage: python3 live.py <live.json> <nse_ids.json> <flag file touched at each trade> [go file]
With a go file (handover between two jobs) everything is loaded first, <go file>.up is written,
and <live.json> is read and followed only once the go file exists.
"""
import json
import os
import sys
import time
from datetime import datetime, timedelta

import ind
import nse_ids
import strat_paper as sp
import watch as w

POLL = 3
MAX_GAP = 120
FUT = nse_ids.FUT
STRADDLES = {"straddle": (560, None), "straddle_new": (sp.START_NEW, sp.TO_COST)}
OPTIONS = sp.OPT_ITM
FIRST, LAST = 575, 840            # signal times: 09:35 … 14:00


def secs(t):
    return t.hour * 3600 + t.minute * 60 + t.second


class Engine:
    """chain() → (Nifty spot, {strike: (ce, pe)}); candles(minute) → earlier days' and today's
    closed 5-min futures candles, the last one ending at `minute`, or None if not there yet."""

    def __init__(self, st, chain, candles):
        self.st, self.chain, self.candles = st, chain, candles

    @staticmethod
    def new(day, expiry, lot):
        return {"date": day, "expiry": expiry, "lot": lot, "pos": {}, "fills": {}, "stats": {}, "bad": {},
                "last": {}, "ok_at": {}, "slot": None, "seen": [], "done": False}

    # ---- helpers
    def fail(self, key, why):
        if key not in self.st["bad"]:
            print("not trusted today:", key, why)
            self.st["bad"][key] = why

    def held(self, key):
        out = {}
        for f in self.st["fills"].get(key, []):
            out[f["name"]] = out.get(f["name"], 0) + f["qty"]
        return {n: q for n, q in out.items() if q}

    def names(self):
        """Contracts whose live price is needed now."""
        out = {n for k in sp.OURS if k not in self.st["bad"] for n in self.held(k)}
        return sorted(out | {FUT}) if not self.st["done"] else []

    def trade(self, key, t, name, qty, price, why, kind):
        f = sp.fill(t.hour * 60 + t.minute, name, qty, price, why, kind)
        f["t"] = f"{t:%H:%M:%S}"
        self.st["fills"].setdefault(key, []).append(f)
        self.st["last"][name] = price

    def close_all(self, key, t, why):
        kinds = {f["name"]: f["kind"] for f in self.st["fills"].get(key, [])}
        for n, q in self.held(key).items():
            self.trade(key, t, n, -q, self.st["last"][n], why, kinds[n])

    def pnl(self, key):
        return (-sum(f["qty"] * f["price"] for f in self.st["fills"].get(key, []))
                + sum(q * self.st["last"][n] for n, q in self.held(key).items()))

    def mark(self, t):
        for key in sp.OURS:
            if self.st["fills"].get(key) and key not in self.st["bad"]:
                p, s = self.pnl(key), self.st["stats"].setdefault(key, {})
                at = f"{t:%H:%M}"
                if p > s.get("max", 0) or "max_at" not in s:
                    s["max"], s["max_at"] = max(p, 0), at
                if p < s.get("min", 0) or "min_at" not in s:
                    s["min"], s["min_at"] = min(p, 0), at

    def spreads(self, t, quotes):
        """Notes the real bid and ask at each options fill, from the quotes of the same look (an
        entry's contract is first quoted at the next one). Only recorded: fills stay at the last price."""
        for key in OPTIONS:
            for f in self.st["fills"].get(key, []):
                q = quotes.get(f["name"]) or {}
                h, m, s = map(int, f["t"].split(":"))
                if "bid" not in f and q.get("bid") and q.get("ask") and 0 <= secs(t) - (h * 3600 + m * 60 + s) <= 30:
                    f["bid"], f["ask"] = q["bid"], q["ask"]

    # ---- one look at the market
    def tick(self, t, px):
        """px: {name: live price} for names()."""
        st, m = self.st, t.hour * 60 + t.minute
        if st["done"] or m < 555:
            return
        st["last"].update({n: p for n, p in px.items() if p})
        st["look"], st["look_s"] = m, secs(t)
        ready = {}
        for key in sp.OURS:
            held = self.held(key)
            ready[key] = all(px.get(n) for n in held)
            if key in st["bad"]:
                continue
            if held and not ready[key] and secs(t) - st["ok_at"].get(key, secs(t)) > MAX_GAP:
                self.fail(key, "live prices stopped")
            elif held and ready[key]:
                if secs(t) - st["ok_at"].get(key, secs(t)) > MAX_GAP:
                    self.fail(key, "live prices had a gap")
                st["ok_at"][key] = secs(t)
        self.mark(t)
        for key, (start, to_cost) in STRADDLES.items():
            if key not in st["bad"] and ready[key]:
                self.straddle(key, t, m, start, to_cost)
        self.signals(t, m, px.get(FUT))
        for key in OPTIONS:
            if key not in st["bad"] and ready[key] and px.get(FUT):
                self.options(key, t, m, px[FUT])
        self.mark(t)
        if m >= sp.EXIT and not any(self.held(k) for k in sp.OURS if k not in st["bad"]):
            st["done"] = True

    def straddle(self, key, t, m, start, to_cost):
        st, p = self.st, self.st["pos"].get(key)
        if p is None:
            if m < start:
                return
            if secs(t) - start * 60 > MAX_GAP:
                return self.fail(key, "started after the entry time")
            spot, strikes = self.chain()
            k = sp.atm(spot)
            ce, pe = strikes.get(k) or (None, None)
            if not ce or not pe:
                return
            q = st["lot"] * sp.LOTS_STRADDLE
            for cp, price in (("CE", ce), ("PE", pe)):
                self.trade(key, t, sp.opt_name(st["expiry"], k, cp), -q, price, "in", "straddle")
            st["pos"][key] = {"sold": ce + pe, "stop": (ce + pe) * sp.SL_X}
            st["ok_at"][key] = secs(t)
            return
        held = self.held(key)
        if not held:
            return
        now = sum(st["last"][n] for n in held)
        if m >= sp.EXIT:
            self.close_all(key, t, "15:10")
        elif now >= p["stop"]:
            self.close_all(key, t, "SL" if p["stop"] > p["sold"] else "cost")
        elif to_cost and now <= p["sold"] * to_cost:
            p["stop"] = min(p["stop"], p["sold"])

    def signals(self, t, m, fut):
        """At each closed 5-min candle: new entries, and the EMA 21 exit of the Tradetron copy."""
        st, slot = self.st, m // 5 * 5
        keys = [k for k in OPTIONS if k not in st["bad"]]
        if not keys or slot < FIRST or slot >= sp.EXIT or st["slot"] == slot or secs(t) - slot * 60 < 4:
            return
        late = secs(t) - slot * 60 > MAX_GAP
        due = (st["slot"] or FIRST - 5) + 5          # the signal time that should come next
        if due <= LAST and (slot > due or late):
            for k in keys:
                self.fail(k, "a signal time was missed")
            return
        bars = None if late else self.candles(slot)
        if bars is None or not fut:
            return                          # tried again at the next look
        st["slot"] = slot
        day = st["date"]
        closed = bars[-1]
        e21 = sp._series(bars)[1][-1]
        for p in st["pos"].get("options", {}).get("open", []) if "options" not in st["bad"] else []:
            if p["left"] and p["half"] and p["m"] < slot and (closed[4] - e21) * p["side"] < 0:
                self.sell("options", t, p, p["left"], "EMA21")
        if slot > LAST:
            return
        now_bar = (closed[0] + timedelta(minutes=5), fut, fut, fut, fut, 0)
        found = [x for x in sp.fut_trades(bars + [now_bar], day, live=True) if x["at"] == sp.hm(slot)]
        if not found:
            return
        spot, strikes = self.chain()
        for key in keys:
            book = st["pos"].setdefault(key, {"open": []})
            for x in found:
                if book.get("ended") or any(p["kind"] == x["kind"] for p in book["open"]):
                    continue
                k = sp.atm(spot) - x["side"] * OPTIONS[key]
                cp = "CE" if x["side"] > 0 else "PE"
                price = (strikes.get(k) or (None, None))[cp == "PE"]
                if not price:
                    self.fail(key, f"no price for {k} {cp}")
                    continue
                name, q, r = sp.opt_name(st["expiry"], k, cp), st["lot"] * sp.LOTS_OPTIONS, (fut - x["stop"]) * x["side"]
                book["open"].append({"kind": x["kind"], "side": x["side"], "name": name, "left": q, "m": slot,
                                     "entry": fut, "stop": x["stop"], "r": r, "half": False,
                                     "tgt": fut + x["side"] * r * (1.5 if x["kind"] == "hybrid" else 2)})
                self.trade(key, t, name, q, price, "in", x["kind"])
                st["ok_at"][key] = secs(t)

    def sell(self, key, t, p, qty, why):
        self.trade(key, t, p["name"], -qty, self.st["last"][p["name"]], why, p["kind"])
        p["left"] -= qty

    def options(self, key, t, m, fut):
        book = self.st["pos"].get(key)
        if not book:
            return
        if OPTIONS[key] and not book.get("ended") and self.pnl(key) <= -sp.DAY_LIMIT and m < sp.EXIT:
            book["ended"] = f"{t:%H:%M}"
            for p in book["open"]:
                if p["left"]:
                    self.sell(key, t, p, p["left"], "day limit")
        for p in book["open"]:
            if not p["left"]:
                continue
            if m >= sp.EXIT:
                self.sell(key, t, p, p["left"], "15:10")
            elif (fut - p["stop"]) * p["side"] <= 0:
                self.sell(key, t, p, p["left"], "cost" if p["half"] else "SL")
            elif (fut - p["tgt"]) * p["side"] >= 0:
                if p["half"] or p["kind"] == "quiet":
                    self.sell(key, t, p, p["left"], "T2")
                else:
                    self.sell(key, t, p, p["left"] // 2, "T1")
                    p.update(half=True, stop=p["entry"], tgt=p["entry"] + p["side"] * 3 * p["r"])


def results(st, final=False):
    """{version: result} like strat_paper.result, for the versions that were watched without a
    gap. final: only after everything was closed at 15:10."""
    out = {}
    if not st or (final and not st.get("done")):
        return out
    e = Engine(st, None, None)
    for key in sp.OURS:
        if key in st["bad"]:
            continue
        fills = st["fills"].get(key, [])
        if not fills:
            if key in OPTIONS and st["slot"]:
                out[key] = {**sp.result([], {}), "live": True}
            continue
        s, gross = st["stats"].get(key, {}), e.pnl(key)
        cost = sp.nifty_paper.costs(sum(f["qty"] * f["price"] for f in fills if f["qty"] > 0),
                                    -sum(f["qty"] * f["price"] for f in fills if f["qty"] < 0), len(fills))
        out[key] = {"fills": fills, "close": round(gross), "net": round(gross - cost), "open": bool(e.held(key)),
                    "max": round(s.get("max", 0)), "min": round(s.get("min", 0)),
                    "max_at": s.get("max_at"), "min_at": s.get("min_at"), "live": True}
        ended = st["pos"].get(key, {}).get("ended")
        if ended:
            out[key]["limit_at"] = ended
    return out


def refresh(st, now):
    """Open positions at the price of this moment, for the bot's /today. Changes no trade."""
    names = [n for k in sp.OURS if k not in st["bad"] for n in Engine(st, None, None).held(k)]
    if names:
        px = {n: q.get("ltp") for n, q in ind.quotes(sorted(set(names))).items()}
        st["last"].update({n: p for n, p in px.items() if p})
        Engine(st, None, None).mark(now)
    return st


def handover_card(st, before, now):
    """Told once by the new job after its first look at the prices. before: the old job's last look."""
    gap = secs(now) - before if before else None
    lines = ["Live price checks continue in the new job."]
    if gap is not None:
        lines.append(f"Gap between the two: <b>{gap} seconds</b>" + (" ⚠️ longer than planned" if gap > 30 else ""))
    e, names = Engine(st, None, None), {"straddle": "Straddle · Tradetron copy", "straddle_new": "Straddle · new rules",
                                        "options": "Options · Tradetron copy", "options_new": "Options · new rules",
                                        "options_deep": f"Options · {sp.DEEP} deep"}
    held = [k for k in sp.OURS if k not in st["bad"] and e.held(k)]
    lines += ["", "<b>Open paper trades carried over</b>"] + [
        f"• {names[k]}: " + " + ".join(sp.label(n) for n in e.held(k)) + f", P&amp;L now {round(e.pnl(k)):+,}" for k in held
    ] if held else ["", "No open paper trades."]
    return w.card("🔄", f"HANDOVER DONE · {now:%H:%M:%S}", lines, footer=False)


# ---------- live job ----------
class Market:
    def __init__(self, day, expiry):
        self.day, self.expiry, self.hist = day, expiry, None

    def chain(self):
        d = ind._worker(f"chain=NIFTY&expiry={self.expiry}&strikes=15", 15)
        c = d.get("chain") or {}
        if not d.get("ok") or c.get("expiry") != self.expiry or not c.get("underlying_ltp"):
            raise RuntimeError(f"option chain: {d.get('error') or c.get('expiry')}")
        return c["underlying_ltp"], {int(float(k)): ((v["ce"] or {}).get("last_price"), (v["pe"] or {}).get("last_price"))
                                     for k, v in c["strikes"].items()}

    def candles(self, minute):
        d = datetime.strptime(self.day, "%Y-%m-%d").date()
        if self.hist is None:
            h = []
            for back in (21, 14, 7):
                a = d - timedelta(days=back)
                h += w.ind_window([FUT], a, a + timedelta(days=6)).get(FUT) or []
            self.hist = h
        today = [b for b in w.ind_window([FUT], d, d).get(FUT) or [] if sp._m(b) + 5 <= minute]
        return self.hist + today if today and sp._m(today[-1]) + 5 == minute else None


def write(path, doc):
    with open(path + ".tmp", "w") as f:
        json.dump(doc, f, indent=1)
    os.replace(path + ".tmp", path)


def main(path, ids_path, flag, go=None):
    now = datetime.now(w.IST)
    day = f"{now:%Y-%m-%d}"
    ids = w.load(ids_path, {})
    expiry = sp.expiry_for(ids.get("opt_expiries") or [], day)
    if not expiry or day in w.NSE_HOLIDAYS or now.weekday() > 4:
        return print("nothing to do")
    mk = Market(day, expiry)
    try:
        mk.candles(0)            # load the earlier days now, not at the first signal
    except Exception as e:
        print("history", repr(e))
    if go:
        open(go + ".up", "w").close()
        while not os.path.exists(go):
            time.sleep(0.2)
    st = w.load(path, {})
    if st.get("date") != day:
        st = Engine.new(day, expiry, ids.get("opt_lot") or 65)
    eng, errors = Engine(st, mk.chain, mk.candles), 0
    before = st.get("look_s")
    while not st["done"]:
        now = datetime.now(w.IST)
        if secs(now) >= (sp.EXIT + 10) * 60:
            break
        if secs(now) >= 555 * 60:
            n = sum(map(len, st["fills"].values()))
            try:
                quotes = ind.quotes(eng.names())
                px = {k: q.get("ltp") for k, q in quotes.items()}
                t = datetime.now(w.IST)
                eng.tick(t, px)
                try:
                    eng.spreads(t, quotes)
                except Exception as e:          # extra information only: never stops the trades
                    print("bid/ask", repr(e))
                if go:
                    go = None
                    try:
                        w.telegram(handover_card(st, before, datetime.now(w.IST)))
                    except Exception as e:
                        print("telegram", repr(e))
            except Exception as e:
                errors += 1
                print(f"{now:%H:%M:%S}", repr(e))
            if sum(map(len, st["fills"].values())) > n:
                lines = sp.live_lines(results(st), st["seen"])
                write(path, st)
                try:
                    w.telegram(w.card("📄", f"PAPER TRADES · {datetime.now(w.IST):%H:%M:%S}",
                                      ["No real orders.", "", *lines], footer=False))
                except Exception as e:
                    print("telegram", repr(e))
                open(flag, "w").close()
            else:
                write(path, st)
        time.sleep(POLL - time.time() % POLL)
    write(path, st)
    print("live done:", st["done"], "errors:", errors, "bad:", st["bad"])


if __name__ == "__main__":
    main(*sys.argv[1:5])
