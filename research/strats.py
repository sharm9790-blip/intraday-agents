"""Compare Nifty intraday strategies on 2 years of NIFTYBEES 5-min candles (Nifty proxy).
Every strategy: at most 1 trade a day (Supertrend: 2), entry at the NEXT candle's open,
stop/target checked intrabar with the stop first, everything out at 15:10,
0.04% round-trip cost. R = entry-to-stop distance.
Usage: python3 strats.py <dir with NIFTYBEES.json>
"""
import json, os, sys, math
from collections import defaultdict
from datetime import datetime, timezone, timedelta

IST = timezone(timedelta(hours=5, minutes=30))
COST = 0.0004
NIFTY = 26000          # Nifty level used to turn % into points
LOT2 = 130             # 2 lots


def load(d):
    rows = json.load(open(os.path.join(d, "NIFTYBEES.json")))
    out = []
    for ts, o, h, l, c, v in rows:
        t = datetime.fromtimestamp(ts, IST)
        m = t.hour * 60 + t.minute
        if 555 <= m <= 925:
            out.append((t, o, h, l, c, v or 0))
    out.sort(key=lambda x: x[0])
    days = defaultdict(list)
    for b in out:
        days[b[0].date()].append(b)
    ds = [d for d in sorted(days) if len(days[d]) >= 60]
    return ds, days


def ema(xs, n):
    k, e, o = 2 / (n + 1), None, []
    for x in xs:
        e = x if e is None else x * k + e * (1 - k)
        o.append(e)
    return o


def mins(b):
    return b[0].hour * 60 + b[0].minute


def manage(bars, j, side, entry, stop, target=None, trail=None, exit_fn=None):
    """Walk bars from j (entry at bars[j].open). Returns (exit_price, reason, k)."""
    best = entry
    for k in range(j, len(bars)):
        b = bars[k]
        if mins(b) >= 910:
            return b[1], "time", k
        lo, hi = b[3], b[2]
        if (lo if side > 0 else hi) * side <= stop * side:
            fill = stop if (b[1] - stop) * side > 0 else b[1]
            return fill, "stop", k
        if target is not None and (hi if side > 0 else lo) * side >= target * side:
            fill = target if (target - b[1]) * side > 0 else b[1]
            return fill, "target", k
        if exit_fn and exit_fn(k):
            return b[4], "signal", k
        best = max(best, hi) if side > 0 else min(best, lo)
        if trail:
            cand = best - side * trail
            if (cand - stop) * side > 0:
                stop = cand
    b = bars[-1]
    return b[4], "eod", len(bars) - 1


def trade(day, side, entry, stop0, exit_px, why):
    r = abs(entry - stop0)
    pct = side * (exit_px - entry) / entry - COST
    return dict(day=day, side=side, R=pct * entry / r if r else 0, pct=pct * 100, why=why,
                risk_pct=r / entry * 100)


# ---------------- strategies ----------------

def s_orb(ds, days, minutes=15, vwap_filter=False, stop_mid=False, rr=2.0, last=690):
    out = []
    for d in ds:
        bars = days[d]
        n = minutes // 5
        orh = max(b[2] for b in bars[:n]); orl = min(b[3] for b in bars[:n])
        pv = vv = 0
        for i, b in enumerate(bars):
            pv += (b[2] + b[3] + b[4]) / 3 * b[5]; vv += b[5]
            vw = pv / vv if vv else b[4]
            if i < n or mins(b) + 5 > last or i + 1 >= len(bars):
                continue
            side = 1 if b[4] > orh else -1 if b[4] < orl else 0
            if not side or (vwap_filter and (b[4] - vw) * side <= 0):
                continue
            e = bars[i + 1][1]
            st = (orh + orl) / 2 if stop_mid else (orl if side > 0 else orh)
            r = abs(e - st)
            if r <= 0 or r / e > 0.008 or (st - e) * side >= 0:
                break
            px, why, _ = manage(bars, i + 1, side, e, st, e + side * rr * r)
            out.append(trade(d, side, e, st, px, why))
            break
    return out


def s_first_hour(ds, days):
    out = []
    for d in ds:
        bars = days[d]
        i = next((k for k, b in enumerate(bars) if mins(b) == 610), None)   # 10:10 bar closes 10:15
        if i is None or i + 1 >= len(bars):
            continue
        seg = bars[:i + 1]
        pv = sum((b[2] + b[3] + b[4]) / 3 * b[5] for b in seg); vv = sum(b[5] for b in seg)
        vw = pv / vv if vv else seg[-1][4]
        c, o = seg[-1][4], seg[0][1]
        side = 1 if c > o and c > vw else -1 if c < o and c < vw else 0
        if not side:
            continue
        e = bars[i + 1][1]
        st = min(b[3] for b in seg) if side > 0 else max(b[2] for b in seg)
        if abs(e - st) / e > 0.008:
            continue
        px, why, _ = manage(bars, i + 1, side, e, st)
        out.append(trade(d, side, e, st, px, why))
    return out


def s_gap_fade(ds, days):
    out = []
    for k, d in enumerate(ds[1:], 1):
        bars = days[d]; pdc = days[ds[k - 1]][-1][4]
        gap = bars[0][1] / pdc - 1
        if not (0.003 <= abs(gap) <= 0.01):
            continue
        side = -1 if gap > 0 else 1
        e = bars[1][1]
        st = e - side * abs(e - pdc) * 0.6
        px, why, _ = manage(bars, 1, side, e, st, pdc)
        out.append(trade(d, side, e, st, px, why))
    return out


def s_gap_go(ds, days):
    """Gap and go: gap 0.3–1%, first 15 min closes in gap direction -> follow it."""
    out = []
    for k, d in enumerate(ds[1:], 1):
        bars = days[d]; pdc = days[ds[k - 1]][-1][4]
        gap = bars[0][1] / pdc - 1
        if not (0.003 <= abs(gap) <= 0.01) or len(bars) < 5:
            continue
        side = 1 if gap > 0 else -1
        if (bars[2][4] - bars[0][1]) * side <= 0:
            continue
        e = bars[3][1]
        st = min(b[3] for b in bars[:3]) if side > 0 else max(b[2] for b in bars[:3])
        if abs(e - st) / e > 0.008 or (st - e) * side >= 0:
            continue
        r = abs(e - st)
        px, why, _ = manage(bars, 3, side, e, st, e + side * 2 * r)
        out.append(trade(d, side, e, st, px, why))
    return out


def s_vwap_revert(ds, days, k_std=2.0):
    out = []
    for d in ds:
        bars = days[d]
        pv = vv = pv2 = 0
        for i, b in enumerate(bars):
            tp = (b[2] + b[3] + b[4]) / 3
            pv += tp * b[5]; vv += b[5]; pv2 += tp * tp * b[5]
            if not vv or mins(b) < 600 or mins(b) > 840 or i + 1 >= len(bars):
                continue
            vw = pv / vv; sd = math.sqrt(max(pv2 / vv - vw * vw, 0))
            if sd <= 0:
                continue
            side = -1 if b[4] > vw + k_std * sd else 1 if b[4] < vw - k_std * sd else 0
            if not side:
                continue
            e = bars[i + 1][1]
            st = e - side * sd
            px, why, _ = manage(bars, i + 1, side, e, st, vw)
            out.append(trade(d, side, e, st, px, why))
            break
    return out


def s_pdh_pdl(ds, days, rr=2.0):
    out = []
    for k, d in enumerate(ds[1:], 1):
        prev = days[ds[k - 1]]; pdh = max(b[2] for b in prev); pdl = min(b[3] for b in prev)
        bars = days[d]
        if not (pdl < bars[0][1] < pdh):
            continue                     # only real breakouts from inside yesterday's range
        for i, b in enumerate(bars):
            if mins(b) < 570 or mins(b) > 780 or i + 1 >= len(bars):
                continue
            side = 1 if b[4] > pdh else -1 if b[4] < pdl else 0
            if not side:
                continue
            e = bars[i + 1][1]
            st = min(b[3], pdh) * 0.999 if side > 0 else max(b[2], pdl) * 1.001
            r = abs(e - st)
            if r <= 0 or r / e > 0.006 or (st - e) * side >= 0:
                break
            px, why, _ = manage(bars, i + 1, side, e, st, e + side * rr * r)
            out.append(trade(d, side, e, st, px, why))
            break
    return out


def s_supertrend(ds, days, n=10, mult=3.0, per_day=2):
    out = []
    allb = [b for d in ds for b in days[d]]
    tr = [allb[0][2] - allb[0][3]] + [max(b[2] - b[3], abs(b[2] - p[4]), abs(b[3] - p[4]))
                                      for p, b in zip(allb, allb[1:])]
    atr, a = [], None
    for x in tr:
        a = x if a is None else (a * (n - 1) + x) / n
        atr.append(a)
    st_dir, fu, fl, dirs, lines = 1, None, None, [], []
    for i, b in enumerate(allb):
        hl2 = (b[2] + b[3]) / 2
        ub, lb = hl2 + mult * atr[i], hl2 - mult * atr[i]
        if fu is None:
            fu, fl = ub, lb
        else:
            pc = allb[i - 1][4]
            fu = ub if (ub < fu or pc > fu) else fu
            fl = lb if (lb > fl or pc < fl) else fl
        if st_dir == 1 and b[4] < fl:
            st_dir = -1
        elif st_dir == -1 and b[4] > fu:
            st_dir = 1
        dirs.append(st_dir); lines.append(fl if st_dir == 1 else fu)
    idx = 0
    for d in ds:
        bars = days[d]; base = idx; idx += len(bars); taken = 0; i = 0
        while i < len(bars) - 1 and taken < per_day:
            g = base + i
            if g > 0 and dirs[g] != dirs[g - 1] and 570 <= mins(bars[i]) <= 840:
                side = dirs[g]; e = bars[i + 1][1]; st = lines[g]
                if (st - e) * side >= 0 or abs(e - st) / e > 0.008:
                    i += 1; continue
                px, why, k = manage(bars, i + 1, side, e, st,
                                    exit_fn=lambda kk, s=side, b0=base: dirs[b0 + kk] != s)
                out.append(trade(d, side, e, st, px, why)); taken += 1
                i = k + 1
                continue
            i += 1
    return out


def stats(tr, split):
    if not tr:
        return None
    rs = [t["R"] for t in tr]; ps = [t["pct"] for t in tr]
    eq = pk = dd = 0; streak = worst = 0
    for x in rs:
        eq += x; pk = max(pk, eq); dd = min(dd, eq - pk)
        streak = streak + 1 if x < 0 else 0; worst = max(worst, streak)
    gw = sum(x for x in rs if x > 0); gl = -sum(x for x in rs if x < 0)
    pts = sum(ps) / 100 * NIFTY
    return dict(n=len(tr), win=round(100 * sum(1 for x in rs if x > 0) / len(rs)),
                avgR=round(sum(rs) / len(rs), 3), totR=round(sum(rs), 1),
                pf=round(gw / gl, 2) if gl else 99, dd=round(dd, 1), streak=worst,
                y1=round(sum(t["R"] for t in tr if t["day"] < split), 1),
                y2=round(sum(t["R"] for t in tr if t["day"] >= split), 1),
                pts=round(pts), rs2lots=round(pts * LOT2), rs1L=round(sum(rs) * 1000),
                risk=round(sum(t["risk_pct"] for t in tr) / len(tr), 2))


if __name__ == "__main__":
    ds, days = load(sys.argv[1])
    split = ds[len(ds) // 2]
    S = {
        "ORB 15-min, stop other side, 2R": s_orb(ds, days),
        "ORB 15-min + VWAP side, stop mid": s_orb(ds, days, vwap_filter=True, stop_mid=True),
        "ORB 30-min + VWAP side, 2R": s_orb(ds, days, minutes=30, vwap_filter=True),
        "First-hour trend (10:15 entry)": s_first_hour(ds, days),
        "Gap fade to prev close": s_gap_fade(ds, days),
        "Gap and go": s_gap_go(ds, days),
        "VWAP 2-sigma mean reversion": s_vwap_revert(ds, days),
        "Prev-day high/low breakout": s_pdh_pdl(ds, days),
        "Supertrend 10,3 (5-min)": s_supertrend(ds, days),
    }
    print(f"data {ds[0]} .. {ds[-1]}  ({len(ds)} days), split {split}")
    hdr = f"{'strategy':36s} {'n':>4} {'win':>4} {'avgR':>7} {'totR':>7} {'PF':>5} {'DD':>6} {'lose':>4} {'yr1':>6} {'yr2':>6} {'NiftyPts':>8} {'2lots Rs':>10} {'1L@1%':>8} {'risk%':>5}"
    print(hdr)
    res = {}
    for name, tr in S.items():
        st = stats(tr, split)
        res[name] = st
        print(f"{name:36s} {st['n']:4d} {st['win']:4d} {st['avgR']:7.3f} {st['totR']:7.1f} {st['pf']:5.2f} {st['dd']:6.1f} {st['streak']:4d} {st['y1']:6.1f} {st['y2']:6.1f} {st['pts']:8d} {st['rs2lots']:10d} {st['rs1L']:8d} {st['risk']:5.2f}")
    json.dump(res, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "strats_result.json"), "w"), indent=1)
