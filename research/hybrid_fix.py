"""Hybrid v1.1 with optional entry-confirmation fixes for 'wrong from the start' trades.
Usage: python3 hybrid_fix.py <data dir>

Options (all off = the Tradetron Hybrid exactly as hybrid.py):
  confirm=N     enter only if one of the next N candles breaks the signal candle's high (long) /
                low (short); fill at that level (a stop-entry order). Otherwise skip.
  strong=x      signal candle closes in the top x of its range (long) / bottom x (short)
  above21       long: pullback low stays above EMA21 (short: high stays below EMA21)
  rsi           long: RSI(14) > 50; short: RSI(14) < 50
  volup         signal candle volume > previous candle volume
  fail=(n, r)   after n candles, exit at the close if the best move is still below r R
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import strats as S


def rsi(cl, n=14):
    out, ag, al = [], None, None
    for i, c in enumerate(cl):
        if i == 0:
            out.append(50); continue
        ch = c - cl[i - 1]; g, l = max(ch, 0), max(-ch, 0)
        ag = g if ag is None else (ag * (n - 1) + g) / n
        al = l if al is None else (al * (n - 1) + l) / n
        out.append(100 if al == 0 else 100 - 100 / (1 + ag / al))
    return out


def prep(ds, days):
    allb = [b for d in ds for b in days[d]]
    c = [b[4] for b in allb]
    e9, e21, rs = S.ema(c, 9), S.ema(c, 21), rsi(c)
    vol = [b[5] for b in allb]; sma = []; s = 0
    for i, v in enumerate(vol):
        s += v
        if i >= 20: s -= vol[i - 20]
        sma.append(s / min(i + 1, 20))
    m15 = [(i, b[4]) for i, b in enumerate(allb) if b[0].minute % 15 == 10]
    h9 = S.ema([x[1] for x in m15], 9); h21 = S.ema([x[1] for x in m15], 21)
    htf = [None] * len(allb); j = -1
    for i in range(len(allb)):
        while j + 1 < len(m15) and m15[j + 1][0] <= i: j += 1
        htf[i] = (h9[j], h21[j], m15[j][1]) if j >= 0 else None
    return dict(e9=e9, e21=e21, rsi=rs, sma=sma, htf=htf, vol=vol)


def run(ds, days, P, o=None):
    o = o or {}
    e9, e21, sma, htf, rs, vol = P["e9"], P["e21"], P["sma"], P["htf"], P["rsi"], P["vol"]
    out = []; base = 0; pdc = None
    for d in ds:
        bars = days[d]; pv = vv = 0; done = False; cnt = 0; free_k = 0
        for k, b in enumerate(bars):
            i = base + k
            pv += (b[2] + b[3] + b[4]) / 3 * b[5]; vv += b[5]; vw = pv / vv if vv else b[4]
            m = S.mins(b) + 5
            if done or k < free_k or pdc is None or not (585 <= m <= 840) or k + 1 >= len(bars) or i < 3:
                continue
            cl, op, h, l, v = b[4], b[1], b[2], b[3], b[5]; pct = cl / pdc
            side = 0
            if (e9[i] > e21[i] and e9[i] > e9[i-2] and e21[i] > e21[i-2] and cl > vw and l <= e9[i]*1.0005
                    and cl > e9[i] and cl > op and v >= 1.2*sma[i-1] and 1.004 <= pct <= 1.02
                    and cl / min(l, vw) <= 1.0057 and cl <= e21[i]*1.003 and e9[i] >= e21[i]*1.0005):
                side = 1
            elif (e9[i] < e21[i] and e9[i] < e9[i-2] and e21[i] < e21[i-2] and cl < vw and h >= e9[i]*0.9995
                    and cl < e9[i] and cl < op and v >= 1.2*sma[i-1] and 0.98 <= pct <= 0.999
                    and max(h, vw) / cl <= 1.0057 and cl >= e21[i]*0.997 and e9[i] <= e21[i]*0.9995):
                side = -1
            hh = htf[i]
            if side and (not hh or (hh[0]-hh[1])*side <= 0 or (hh[2]-hh[1])*side <= 0): side = 0
            if not side: continue
            rng = h - l
            if o.get("strong") and rng > 0:
                pos = (cl - l) / rng if side > 0 else (h - cl) / rng
                if pos < 1 - o["strong"]: continue
            if o.get("above21") and ((l <= e21[i]) if side > 0 else (h >= e21[i])): continue
            if o.get("rsi") and (rs[i] - 50) * side <= 0: continue
            if o.get("volup") and v <= vol[i-1]: continue
            st = min(min(l, vw)*0.9997, cl*0.999) if side > 0 else max(max(h, vw)*1.0003, cl*1.001)
            # entry
            q0, e = k + 1, bars[k+1][1]
            if o.get("confirm"):
                trig = h if side > 0 else l; q0 = None
                for q in range(k + 1, min(k + 1 + o["confirm"], len(bars))):
                    bq = bars[q]
                    if S.mins(bq) >= 900: break
                    if (bq[3] if side > 0 else bq[2]) * side <= st * side and (bq[1] - trig) * side < 0:
                        break                              # stop area hit before any breakout
                    if (bq[2] if side > 0 else bq[3]) * side > trig * side:
                        q0 = q; e = max(bq[1], trig) if side > 0 else min(bq[1], trig); break
                if q0 is None: continue
            r = abs(e - st)
            if r <= 0 or (st - e)*side >= 0: continue
            t1, t2 = e + side*1.5*r, e + side*3*r; half = False; got = 0.0; stop = st; res = None; mfe = 0.0
            for q in range(q0, len(bars)):
                bb = bars[q]; gi = base + q
                if S.mins(bb) >= 910: res = (bb[1], "time"); break
                first = (q == q0 and o.get("confirm"))
                lo_hit = (bb[3] if side > 0 else bb[2]) * side <= stop * side
                if lo_hit and not (first and (bb[4] - stop) * side > 0):
                    if first:      # entered mid-candle and closed through the stop: out at the close
                        fill = bb[4]
                    else:          # normal stop, or a gap through it (fill at the open)
                        fill = stop if (bb[1] - stop) * side > 0 else bb[1]
                    res = (fill, "cost" if half else "stop"); break
                fav = bb[2] if side > 0 else bb[3]
                mfe = max(mfe, side * (fav - e) / r)
                if not half and (fav - t1)*side >= 0: half, got, stop = True, 0.75, e
                if half and (fav - t2)*side >= 0: res = (t2, "T2"); break
                if half and (bb[4] - e21[gi])*side < 0: res = (bb[4], "EMA21"); break
                if o.get("fail") and not half and q - q0 + 1 == o["fail"][0] and mfe < o["fail"][1]:
                    res = (bb[4], "fail"); break
            if res is None: res = (bars[-1][4], "eod")
            px, why = res
            Rv = got + side*(px - e)/r*(0.5 if half else 1) - S.COST*e/r
            out.append(dict(day=d, side=side, R=Rv, pct=Rv*r/e*100, why=why, risk_pct=r/e*100, mfe=mfe,
                            sig=b[0], n_in_day=cnt + 1))
            cnt += 1; free_k = (q + 1) if res and res[1] != "eod" else len(bars)
            done = cnt >= o.get("per_day", 1)
        base += len(bars); pdc = bars[-1][4]
    return out


if __name__ == "__main__":
    ds, days = S.load(sys.argv[1]); split = ds[len(ds)//2]; P = prep(ds, days)
    V = {
        "Hybrid now": {},
        "A confirm: break signal candle in next 1": {"confirm": 1},
        "A confirm: break signal candle in next 2": {"confirm": 2},
        "A confirm: break signal candle in next 3": {"confirm": 3},
        "B strong close (top 30% of range)": {"strong": 0.3},
        "C shallow pullback (stays beyond EMA21)": {"above21": 1},
        "D RSI agrees (>50 long, <50 short)": {"rsi": 1},
        "E signal volume > previous candle": {"volup": 1},
        "F early-fail exit: 3 candles, <0.3R": {"fail": (3, 0.3)},
        "F early-fail exit: 6 candles, <0.5R": {"fail": (6, 0.5)},
        "A2 + F(6,0.5)": {"confirm": 2, "fail": (6, 0.5)},
        "A2 + B": {"confirm": 2, "strong": 0.3},
        "A2 + C": {"confirm": 2, "above21": 1},
    }
    print(f"{'variant':42s} {'n':>4} {'win':>4} {'avgR':>7} {'totR':>6} {'PF':>5} {'DD':>6} {'yr1':>6} {'yr2':>6} {'L':>6} {'S':>6} {'bad%':>5}")
    for name, o in V.items():
        tr = run(ds, days, P, o); st = S.stats(tr, split)
        L = sum(t["R"] for t in tr if t["side"] > 0); Sh = sum(t["R"] for t in tr if t["side"] < 0)
        bad = 100 * sum(1 for t in tr if t["R"] <= 0 and t["mfe"] < 0.5) / len(tr)
        print(f"{name:42s} {st['n']:4d} {st['win']:4d} {st['avgR']:7.3f} {st['totR']:6.1f} {st['pf']:5.2f} {st['dd']:6.1f} {st['y1']:6.1f} {st['y2']:6.1f} {L:6.1f} {Sh:6.1f} {bad:5.1f}")
