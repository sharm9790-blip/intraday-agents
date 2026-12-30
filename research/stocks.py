"""Robustness round: test intraday ideas across ~40 liquid F&O stocks (2 years of 5-min data).
A real edge should work on many instruments, not just one.
Rules: entry at the next candle's open, stop first within a candle, out by 15:10,
0.06% round-trip cost (stock intraday: brokerage + STT + charges + slippage).
Usage: python3 stocks.py <dir with SYMBOL.json files>
"""
import json, os, sys
from collections import defaultdict
from datetime import datetime
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import strats as S, strats2 as T

COST = 0.0006


def load_all(d):
    data = {}
    for f in sorted(os.listdir(d)):
        if not f.endswith(".json") or f == "meta.json":
            continue
        rows = json.load(open(os.path.join(d, f)))
        days = defaultdict(list)
        for ts, o, h, l, c, v in rows:
            t = datetime.fromtimestamp(ts, S.IST); m = t.hour * 60 + t.minute
            if 555 <= m <= 925 and None not in (o, h, l, c):
                days[t.date()].append((t, o, h, l, c, v or 0))
        ds = [x for x in sorted(days) if len(days[x]) >= 60]
        for x in ds: days[x].sort(key=lambda b: b[0])
        if len(ds) > 300:
            data[f[:-5]] = (ds, days)
    return data


def tr(sym, d, side, e, st, px, why):
    r = abs(e - st); pct = side * (px - e) / e - COST
    return dict(sym=sym, day=d, side=side, R=pct * e / r if r else 0, pct=pct * 100, why=why)


def orb(sym, d, bars, minutes=15, rr=2.0, last=720, maxw=0.015):
    n = minutes // 5
    orh = max(b[2] for b in bars[:n]); orl = min(b[3] for b in bars[:n])
    for i in range(n, len(bars) - 1):
        b = bars[i]
        if S.mins(b) > last: return None
        side = 1 if b[4] > orh else -1 if b[4] < orl else 0
        if not side: continue
        e = bars[i + 1][1]; st = orl if side > 0 else orh; r = abs(e - st)
        if r <= 0 or r / e > maxw or (st - e) * side >= 0: return None
        px, why = T.manage_until(bars, i + 1, side, e, st, e + side * rr * r)
        return tr(sym, d, side, e, st, px, why)
    return None


def quiet_breakout(data, mode="either", minutes=15):
    out = []
    for sym, (ds, days) in data.items():
        rng = {d: max(b[2] for b in days[d]) - min(b[3] for b in days[d]) for d in ds}
        for k in range(7, len(ds)):
            nr7 = rng[ds[k - 1]] <= min(rng[ds[j]] for j in range(k - 7, k))
            a, b = days[ds[k - 2]], days[ds[k - 1]]
            ins = max(x[2] for x in b) < max(x[2] for x in a) and min(x[3] for x in b) > min(x[3] for x in a)
            ok = {"nr7": nr7, "inside": ins, "either": nr7 or ins, "none": not (nr7 or ins), "all": True}[mode]
            if ok:
                t = orb(sym, ds[k], days[ds[k]], minutes)
                if t: out.append(t)
    return out


def rs_momentum(data, nifty, at_hhmm="0940", top=2):
    """Cross-sectional intraday momentum: at 09:45, rank stocks by return since the open minus
    Nifty's. Buy the top `top` if above VWAP; short the bottom `top` if below VWAP.
    Stop: the 09:15-09:45 low (long) / high (short). Exit 15:10."""
    nds, ndays = nifty
    out = []
    m = int(at_hhmm[:2]) * 60 + int(at_hhmm[2:])
    for d in nds:
        nb = ndays[d]; ni = next((i for i, b in enumerate(nb) if S.mins(b) == m), None)
        if ni is None: continue
        nret = nb[ni][4] / nb[0][1] - 1
        rows = []
        for sym, (ds, days) in data.items():
            if sym == "NIFTYBEES" or d not in days: continue
            bars = days[d]; i = next((j for j, b in enumerate(bars) if S.mins(b) == m), None)
            if i is None or i + 1 >= len(bars): continue
            seg = bars[:i + 1]
            vw = sum((b[2] + b[3] + b[4]) / 3 * b[5] for b in seg) / max(sum(b[5] for b in seg), 1)
            rows.append((bars[i][4] / bars[0][1] - 1 - nret, sym, bars, i, vw))
        if len(rows) < 10: continue
        rows.sort()
        for side, pick in ((1, rows[-top:]), (-1, rows[:top])):
            for rel, sym, bars, i, vw in pick:
                if (bars[i][4] - vw) * side <= 0: continue
                e = bars[i + 1][1]
                st = min(b[3] for b in bars[:i + 1]) if side > 0 else max(b[2] for b in bars[:i + 1])
                if (st - e) * side >= 0 or abs(e - st) / e > 0.02: continue
                px, why = T.manage_until(bars, i + 1, side, e, st)
                out.append(tr(sym, d, side, e, st, px, why))
    return out


def gap_go(data, gmin=0.01, gmax=0.04):
    """Stock gap and go: gap of 1-4%, first 15 min closes in the gap direction -> follow it,
    stop at the 15-min extreme, 2R target, else 15:10."""
    out = []
    for sym, (ds, days) in data.items():
        if sym == "NIFTYBEES": continue
        for k in range(1, len(ds)):
            bars = days[ds[k]]; pdc = days[ds[k - 1]][-1][4]; g = bars[0][1] / pdc - 1
            if not (gmin <= abs(g) <= gmax) or len(bars) < 5: continue
            side = 1 if g > 0 else -1
            if (bars[2][4] - bars[0][1]) * side <= 0: continue
            e = bars[3][1]
            st = min(b[3] for b in bars[:3]) if side > 0 else max(b[2] for b in bars[:3])
            if (st - e) * side >= 0 or abs(e - st) / e > 0.02: continue
            r = abs(e - st)
            px, why = T.manage_until(bars, 3, side, e, st, e + side * 2 * r)
            out.append(tr(sym, ds[k], side, e, st, px, why))
    return out


def summary(name, trades, split):
    if not trades:
        print(f"{name:44s} no trades"); return
    trades.sort(key=lambda t: (t["day"], t["sym"]))
    rs = [t["R"] for t in trades]
    eq = pk = dd = 0
    for x in rs:
        eq += x; pk = max(pk, eq); dd = min(dd, eq - pk)
    gw = sum(x for x in rs if x > 0); gl = -sum(x for x in rs if x < 0)
    y1 = sum(t["R"] for t in trades if t["day"] < split); y2 = sum(t["R"] for t in trades if t["day"] >= split)
    per = defaultdict(float)
    for t in trades: per[t["sym"]] += t["R"]
    pos = sum(1 for v in per.values() if v > 0)
    L = sum(t["R"] for t in trades if t["side"] > 0); Sh = sum(t["R"] for t in trades if t["side"] < 0)
    print(f"{name:44s} n={len(rs):5d} win={100*sum(x>0 for x in rs)//len(rs):3d}% avg={sum(rs)/len(rs):+.3f} "
          f"tot={sum(rs):+7.1f} pf={gw/gl if gl else 99:.2f} dd={dd:+6.1f} y1={y1:+6.1f} y2={y2:+6.1f} "
          f"L={L:+6.1f} S={Sh:+6.1f} stocks+={pos}/{len(per)}")


if __name__ == "__main__":
    data = load_all(sys.argv[1])
    nifty = data.get("NIFTYBEES")
    stocks = {k: v for k, v in data.items() if k != "NIFTYBEES"}
    alld = sorted({d for ds, _ in data.values() for d in ds}); split = alld[len(alld) // 2]
    print(f"{len(stocks)} stocks, {alld[0]} .. {alld[-1]}, split {split}, cost {COST*100:.2f}% round trip")
    summary("Quiet day (NR7 or inside) -> 15-min ORB", quiet_breakout(stocks, "either"), split)
    summary("  NR7 only", quiet_breakout(stocks, "nr7"), split)
    summary("  inside day only", quiet_breakout(stocks, "inside"), split)
    summary("  same ORB on NON-quiet days", quiet_breakout(stocks, "none"), split)
    summary("Quiet day -> 30-min ORB", quiet_breakout(stocks, "either", 30), split)
    if nifty:
        summary("Relative-strength momentum (09:45, top/bottom 2)", rs_momentum(stocks, nifty), split)
        summary("Relative-strength momentum (10:15, top/bottom 2)", rs_momentum(stocks, nifty, "1010"), split)
        summary("Relative-strength momentum (09:45, top/bottom 1)", rs_momentum(stocks, nifty, "0940", 1), split)
    summary("Stock gap and go (1-4% gap)", gap_go(stocks), split)
