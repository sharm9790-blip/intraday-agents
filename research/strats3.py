"""Round 3: Tradetron library 'team idioms' that run on index/futures prices, on 2 years of
NIFTYBEES 5-min (Nifty proxy). Same rules as strats.py (next-open entry, stop first, out by 15:10,
0.04% cost, max 1 trade a day unless stated).
Usage: python3 strats3.py <data dir>
"""
import sys, os, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import strats as S, strats2 as T


def to15(bars):
    """Group a day's 5-min bars into 15-min bars (index of the last 5-min bar kept)."""
    out = []
    for i in range(0, len(bars) - 2, 3):
        g = bars[i:i + 3]
        out.append((g[-1][0], g[0][1], max(b[2] for b in g), min(b[3] for b in g), g[-1][4], sum(b[5] for b in g), i + 2))
    return out


def inside_day_orb(ds, days):
    """Inside day (yesterday's range inside the day before's) -> 15-min ORB, stop other side, 2R."""
    out = []
    for k in range(2, len(ds)):
        a, b = days[ds[k - 2]], days[ds[k - 1]]
        if not (max(x[2] for x in b) < max(x[2] for x in a) and min(x[3] for x in b) > min(x[3] for x in a)):
            continue
        out += [t for t in S.s_orb([ds[k]], days)]
    return out


def cpr_narrow_orb(ds, days, width=0.0025):
    """Central Pivot Range (from yesterday's H/L/C). Narrow CPR -> expected trend day:
    trade the 15-min ORB in the breakout direction, stop other side, 2R."""
    out = []
    for k in range(1, len(ds)):
        p = days[ds[k - 1]]; H = max(x[2] for x in p); L = min(x[3] for x in p); C = p[-1][4]
        piv = (H + L + C) / 3; bc = (H + L) / 2; tc = 2 * piv - bc
        if abs(tc - bc) / piv > width: continue
        out += S.s_orb([ds[k]], days)
    return out


def donchian_15m(ds, days, n=20):
    """15-min close above the highest high of the previous n 15-min bars -> long (mirror short);
    exit on a close beyond the n/2-bar opposite channel or 15:10."""
    out = []; hist = []
    for d in ds:
        bars = days[d]; b15 = to15(bars); taken = False
        for j, x in enumerate(b15):
            if not taken and len(hist) >= n and 600 <= S.mins(bars[x[6]]) <= 840 and x[6] + 1 < len(bars):
                hh = max(y[2] for y in hist[-n:]); ll = min(y[3] for y in hist[-n:])
                side = 1 if x[4] > hh else -1 if x[4] < ll else 0
                if side:
                    e = bars[x[6] + 1][1]; m = n // 2
                    st = min(y[3] for y in hist[-m:]) if side > 0 else max(y[2] for y in hist[-m:])
                    if (st - e) * side < 0 and abs(e - st) / e <= 0.008:
                        px, why = T.manage_until(bars, x[6] + 1, side, e, st)
                        out.append(S.trade(d, side, e, st, px, why)); taken = True
            hist.append(x)
    return out


def macd_15m(ds, days):
    """MACD(12,26,9) on 15-min: signal-line cross in the direction of the 15-min EMA50 -> trade,
    stop 0.4%, exit on the opposite cross or 15:10."""
    allx = []; dayidx = []
    for d in ds:
        for x in to15(days[d]): allx.append(x); dayidx.append(d)
    c = [x[4] for x in allx]; e12 = S.ema(c, 12); e26 = S.ema(c, 26)
    macd = [a - b for a, b in zip(e12, e26)]; sig = S.ema(macd, 9); e50 = S.ema(c, 50)
    out = []; done = set()
    for i in range(51, len(allx)):
        d = dayidx[i]
        if d in done or dayidx[i - 1] != d: continue
        bars = days[d]; bi = allx[i][6]
        if not (600 <= S.mins(bars[bi]) <= 840) or bi + 1 >= len(bars): continue
        up = macd[i - 1] <= sig[i - 1] and macd[i] > sig[i] and c[i] > e50[i]
        dn = macd[i - 1] >= sig[i - 1] and macd[i] < sig[i] and c[i] < e50[i]
        side = 1 if up else -1 if dn else 0
        if not side: continue
        e = bars[bi + 1][1]; st = e * (1 - side * 0.004)
        px, why = T.manage_until(bars, bi + 1, side, e, st)
        out.append(S.trade(d, side, e, st, px, why)); done.add(d)
    return out


def bollinger_revert_15m(ds, days):
    """15-min close outside Bollinger(20,2) then back inside -> fade toward the middle band;
    stop beyond the extreme, target middle band, 15:10."""
    allx = []; dayidx = []
    for d in ds:
        for x in to15(days[d]): allx.append(x); dayidx.append(d)
    c = [x[4] for x in allx]; out = []; done = set()
    for i in range(21, len(allx)):
        d = dayidx[i]
        if d in done or dayidx[i - 1] != d: continue
        w = c[i - 20:i]; mid = sum(w) / 20; sd = math.sqrt(sum((v - mid) ** 2 for v in w) / 20)
        up, lo = mid + 2 * sd, mid - 2 * sd
        bars = days[d]; bi = allx[i][6]
        if not (600 <= S.mins(bars[bi]) <= 840) or bi + 1 >= len(bars): continue
        side = -1 if c[i - 1] > up and c[i] < up else 1 if c[i - 1] < lo and c[i] > lo else 0
        if not side: continue
        e = bars[bi + 1][1]
        st = max(allx[i - 1][2], allx[i][2]) * 1.0003 if side < 0 else min(allx[i - 1][3], allx[i][3]) * 0.9997
        if (st - e) * side >= 0: continue
        px, why = T.manage_until(bars, bi + 1, side, e, st, mid)
        out.append(S.trade(d, side, e, st, px, why)); done.add(d)
    return out


def heikin_ashi_sma(ds, days):
    """15-min Heikin-Ashi: 2 strong HA candles (no lower wick, long) above SMA20 -> long; mirror short.
    Stop: the low of those 2 HA candles; exit on the first opposite-colour HA candle or 15:10."""
    allx = []; dayidx = []
    for d in ds:
        for x in to15(days[d]): allx.append(x); dayidx.append(d)
    ha = []; po = pc = None
    for x in allx:
        hc = (x[1] + x[2] + x[3] + x[4]) / 4; ho = (x[1] + x[4]) / 2 if po is None else (po + pc) / 2
        ha.append((ho, max(x[2], ho, hc), min(x[3], ho, hc), hc)); po, pc = ho, hc
    c = [x[4] for x in allx]; out = []; done = set()
    for i in range(21, len(allx)):
        d = dayidx[i]
        if d in done or dayidx[i - 2] != d: continue
        bars = days[d]; bi = allx[i][6]
        if not (600 <= S.mins(bars[bi]) <= 840) or bi + 1 >= len(bars): continue
        sma = sum(c[i - 20:i]) / 20
        g = all(ha[j][3] > ha[j][0] and abs(ha[j][2] - min(ha[j][0], ha[j][3])) < 1e-9 for j in (i - 1, i))
        r = all(ha[j][3] < ha[j][0] and abs(ha[j][1] - max(ha[j][0], ha[j][3])) < 1e-9 for j in (i - 1, i))
        side = 1 if g and c[i] > sma else -1 if r and c[i] < sma else 0
        if not side: continue
        e = bars[bi + 1][1]
        st = min(allx[i - 1][3], allx[i][3]) if side > 0 else max(allx[i - 1][2], allx[i][2])
        if (st - e) * side >= 0 or abs(e - st) / e > 0.008: continue
        px, why = T.manage_until(bars, bi + 1, side, e, st)
        out.append(S.trade(d, side, e, st, px, why)); done.add(d)
    return out


if __name__ == "__main__":
    ds, days = S.load(sys.argv[1]); split = ds[len(ds) // 2]
    V = {
        "Inside day -> 15-min ORB": inside_day_orb(ds, days),
        "Narrow CPR (<0.25%) -> 15-min ORB": cpr_narrow_orb(ds, days),
        "Narrow CPR (<0.15%) -> 15-min ORB": cpr_narrow_orb(ds, days, 0.0015),
        "Donchian 20 breakout (15-min)": donchian_15m(ds, days),
        "MACD cross with EMA50 (15-min)": macd_15m(ds, days),
        "Bollinger fade (15-min)": bollinger_revert_15m(ds, days),
        "Heikin-Ashi + SMA20 (15-min)": heikin_ashi_sma(ds, days),
    }
    print(f"{'strategy':36s} {'n':>4} {'win':>4} {'avgR':>7} {'totR':>6} {'PF':>5} {'DD':>6} {'yr1':>6} {'yr2':>6} {'L':>6} {'S':>6} {'1L@1%':>8}")
    for name, tr in V.items():
        st = S.stats(tr, split)
        if not st: print(name, "no trades"); continue
        L = sum(t["R"] for t in tr if t["side"] > 0); Sh = sum(t["R"] for t in tr if t["side"] < 0)
        print(f"{name:36s} {st['n']:4d} {st['win']:4d} {st['avgR']:7.3f} {st['totR']:6.1f} {st['pf']:5.2f} {st['dd']:6.1f} {st['y1']:6.1f} {st['y2']:6.1f} {L:6.1f} {Sh:6.1f} {st['rs1L']:8d}")
