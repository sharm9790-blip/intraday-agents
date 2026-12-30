"""Round 2: different intraday ideas on 2 years of NIFTYBEES 5-min (Nifty proxy).
Same rules as strats.py: entry at the next candle's open, stop first, out by 15:10
(or 15:15 for the late-day ideas), 0.04% round-trip cost, max 1 trade a day.
Usage: python3 strats2.py <data dir>
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import strats as S


def vwap_path(bars):
    pv = vv = 0; out = []
    for b in bars:
        pv += (b[2] + b[3] + b[4]) / 3 * b[5]; vv += b[5]
        out.append(pv / vv if vv else b[4])
    return out


def at(bars, hhmm):
    m = int(hhmm[:2]) * 60 + int(hhmm[2:])
    return next((i for i, b in enumerate(bars) if S.mins(b) == m), None)


def manage_until(bars, j, side, e, st, target=None, end=910):
    for k in range(j, len(bars)):
        b = bars[k]
        if S.mins(b) >= end:
            return b[1], "time"
        if (b[3] if side > 0 else b[2]) * side <= st * side:
            return (st if (b[1] - st) * side > 0 else b[1]), "stop"
        if target is not None and (b[2] if side > 0 else b[3]) * side >= target * side:
            return (target if (target - b[1]) * side > 0 else b[1]), "target"
    return bars[-1][4], "eod"


def m1_first_hour_late(ds, days, stop_pct=0.003):
    """Intraday momentum: first-hour move (09:15->10:15) predicts the last hour.
    At the 14:15 close, if the day still moves the same way as the first hour, trade it to 15:15."""
    out = []
    for d in ds:
        bars = days[d]; i1 = at(bars, "1010"); i2 = at(bars, "1410")
        if i1 is None or i2 is None or i2 + 1 >= len(bars): continue
        fh = bars[i1][4] / bars[0][1] - 1
        nowr = bars[i2][4] / bars[0][1] - 1
        if abs(fh) < 0.002 or fh * nowr <= 0: continue
        side = 1 if fh > 0 else -1
        e = bars[i2 + 1][1]; st = e * (1 - side * stop_pct)
        px, why = manage_until(bars, i2 + 1, side, e, st, end=915)
        out.append(S.trade(d, side, e, st, px, why))
    return out


def m2_late_trend(ds, days, need=0.005):
    """Late-day trend: at the 14:30 close, day >= +0.5% vs prev close and price above VWAP -> long to 15:15
    (stop at VWAP). Mirror for shorts."""
    out = []
    for k, d in enumerate(ds[1:], 1):
        bars = days[d]; pdc = days[ds[k - 1]][-1][4]; vw = vwap_path(bars)
        i = at(bars, "1425")
        if i is None or i + 1 >= len(bars): continue
        c = bars[i][4]; r = c / pdc - 1
        side = 1 if r >= need and c > vw[i] else -1 if r <= -need and c < vw[i] else 0
        if not side: continue
        e = bars[i + 1][1]; st = vw[i]
        if (st - e) * side >= 0 or abs(e - st) / e > 0.006: continue
        px, why = manage_until(bars, i + 1, side, e, st, end=915)
        out.append(S.trade(d, side, e, st, px, why))
    return out


def m3_nr7_orb(ds, days):
    """Volatility expansion: only on days after an NR7 day (smallest daily range of the last 7),
    trade the 30-min opening-range breakout, stop at the other side, target 2R."""
    out = []
    rng = {d: max(b[2] for b in days[d]) - min(b[3] for b in days[d]) for d in ds}
    for k in range(7, len(ds)):
        prev7 = [rng[ds[j]] for j in range(k - 7, k)]
        if rng[ds[k - 1]] > min(prev7): continue
        d = ds[k]; bars = days[d]
        orh = max(b[2] for b in bars[:6]); orl = min(b[3] for b in bars[:6])
        for i in range(6, len(bars) - 1):
            b = bars[i]
            if S.mins(b) > 720: break
            side = 1 if b[4] > orh else -1 if b[4] < orl else 0
            if not side: continue
            e = bars[i + 1][1]; st = orl if side > 0 else orh; r = abs(e - st)
            if r <= 0 or r / e > 0.008 or (st - e) * side >= 0: break
            px, why = manage_until(bars, i + 1, side, e, st, e + side * 2 * r)
            out.append(S.trade(d, side, e, st, px, why)); break
    return out


def m4_vwap_first_touch(ds, days):
    """Trend-day VWAP pullback: after 10:30, on a day >= 0.3% up and above VWAP for the whole
    session since 09:45, the first candle that touches VWAP and closes back above it -> long.
    Stop below that candle's low, target 2R, else 15:10. Mirror for shorts."""
    out = []
    for k, d in enumerate(ds[1:], 1):
        bars = days[d]; pdc = days[ds[k - 1]][-1][4]; vw = vwap_path(bars)
        above = below = True
        for i, b in enumerate(bars):
            m = S.mins(b)
            if m < 570: continue
            if m < 630:
                above &= b[3] > vw[i]; below &= b[2] < vw[i]; continue
            if m > 810 or i + 1 >= len(bars): break
            r = b[4] / pdc - 1
            side = 0
            if above and r >= 0.003 and b[3] <= vw[i] and b[4] > vw[i]: side = 1
            elif below and r <= -0.003 and b[2] >= vw[i] and b[4] < vw[i]: side = -1
            if side:
                e = bars[i + 1][1]; st = b[3] * 0.9997 if side > 0 else b[2] * 1.0003; rr = abs(e - st)
                if rr > 0 and (st - e) * side < 0 and rr / e <= 0.006:
                    px, why = manage_until(bars, i + 1, side, e, st, e + side * 2 * rr)
                    out.append(S.trade(d, side, e, st, px, why))
                break
            above &= b[3] > vw[i]; below &= b[2] < vw[i]
            if not above and not below: break
    return out


def m5_trend_orb(ds, days):
    """ORB 15-min, but only in the direction of the daily trend (prev close vs 20-day EMA of closes)."""
    closes = [days[d][-1][4] for d in ds]; e20 = S.ema(closes, 20)
    trend = {ds[k]: (1 if closes[k - 1] > e20[k - 1] else -1) for k in range(20, len(ds))}
    return [t for t in S.s_orb([d for d in ds if d in trend], days) if t["side"] == trend[t["day"]]]


def m6_prev_close_pos(ds, days):
    """Close-strength continuation: if yesterday closed in the top 20% of its range, buy the 09:30 close
    if today's first 15 min also closed above yesterday's close; stop = today's low so far; exit 15:10.
    Mirror for a close in the bottom 20%."""
    out = []
    for k, d in enumerate(ds[1:], 1):
        pb = days[ds[k - 1]]; h = max(b[2] for b in pb); l = min(b[3] for b in pb); c = pb[-1][4]
        if h <= l: continue
        pos = (c - l) / (h - l); bars = days[d]
        if len(bars) < 4: continue
        side = 1 if pos >= 0.8 and bars[2][4] > c else -1 if pos <= 0.2 and bars[2][4] < c else 0
        if not side: continue
        e = bars[3][1]
        st = min(b[3] for b in bars[:3]) if side > 0 else max(b[2] for b in bars[:3])
        if (st - e) * side >= 0 or abs(e - st) / e > 0.008: continue
        px, why = manage_until(bars, 3, side, e, st)
        out.append(S.trade(d, side, e, st, px, why))
    return out


if __name__ == "__main__":
    ds, days = S.load(sys.argv[1]); split = ds[len(ds) // 2]
    V = {
        "M1 first-hour -> last-hour momentum": m1_first_hour_late(ds, days),
        "M2 late-day trend (14:30, day>=0.5%)": m2_late_trend(ds, days),
        "M3 NR7 day -> 30-min ORB": m3_nr7_orb(ds, days),
        "M4 trend day first VWAP touch": m4_vwap_first_touch(ds, days),
        "M5 ORB 15 with daily trend": m5_trend_orb(ds, days),
        "M6 yesterday close-strength continuation": m6_prev_close_pos(ds, days),
    }
    print(f"{'strategy':42s} {'n':>4} {'win':>4} {'avgR':>7} {'totR':>6} {'PF':>5} {'DD':>6} {'yr1':>6} {'yr2':>6} {'L':>6} {'S':>6} {'1L@1%':>8}")
    for name, tr in V.items():
        st = S.stats(tr, split)
        if not st: print(name, "no trades"); continue
        L = sum(t["R"] for t in tr if t["side"] > 0); Sh = sum(t["R"] for t in tr if t["side"] < 0)
        print(f"{name:42s} {st['n']:4d} {st['win']:4d} {st['avgR']:7.3f} {st['totR']:6.1f} {st['pf']:5.2f} {st['dd']:6.1f} {st['y1']:6.1f} {st['y2']:6.1f} {L:6.1f} {Sh:6.1f} {st['rs1L']:8d}")
