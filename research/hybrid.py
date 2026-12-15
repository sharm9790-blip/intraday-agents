"""Hybrid v1.1 baseline (same rules as Tradetron template 999653006), on NIFTYBEES 5-min."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import strats as S
from datetime import timedelta

def run(ds, days):
    allb = [b for d in ds for b in days[d]]
    c = [b[4] for b in allb]; e9 = S.ema(c, 9); e21 = S.ema(c, 21)
    vol = [b[5] for b in allb]
    sma = []; s = 0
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
    out = []; base = 0; pdc = None
    for d in ds:
        bars = days[d]; pv = vv = 0
        for k, b in enumerate(bars):
            i = base + k
            pv += (b[2] + b[3] + b[4]) / 3 * b[5]; vv += b[5]; vw = pv / vv if vv else b[4]
            m = S.mins(b) + 5
            if pdc is None or not (585 <= m <= 840) or k + 1 >= len(bars) or i < 3: continue
            cl, o, h, l, v = b[4], b[1], b[2], b[3], b[5]; pct = cl / pdc
            side = 0
            if (e9[i] > e21[i] and e9[i] > e9[i-2] and e21[i] > e21[i-2] and cl > vw and l <= e9[i]*1.0005
                    and cl > e9[i] and cl > o and v >= 1.2*sma[i-1] and 1.004 <= pct <= 1.02
                    and cl / min(l, vw) <= 1.0057 and cl <= e21[i]*1.003 and e9[i] >= e21[i]*1.0005):
                side = 1
            elif (e9[i] < e21[i] and e9[i] < e9[i-2] and e21[i] < e21[i-2] and cl < vw and h >= e9[i]*0.9995
                    and cl < e9[i] and cl < o and v >= 1.2*sma[i-1] and 0.98 <= pct <= 0.999
                    and max(h, vw) / cl <= 1.0057 and cl >= e21[i]*0.997 and e9[i] <= e21[i]*0.9995):
                side = -1
            hh = htf[i]
            if side and (not hh or (hh[0]-hh[1])*side <= 0 or (hh[2]-hh[1])*side <= 0): side = 0
            if not side: continue
            st = min(min(l, vw)*0.9997, cl*0.999) if side > 0 else max(max(h, vw)*1.0003, cl*1.001)
            e = bars[k+1][1]; r = abs(e - st)
            if r <= 0 or (st - e)*side >= 0: continue
            # half at 1.5R (stop to cost), rest: EMA21 close / 3R / cost / 15:10
            t1, t2 = e + side*1.5*r, e + side*3*r; half = False; got = 0.0; stop = st; res = None
            for q in range(k+1, len(bars)):
                bb = bars[q]; gi = base + q
                if S.mins(bb) >= 910: res = (bb[1], "time"); break
                if (bb[3] if side > 0 else bb[2])*side <= stop*side:
                    fill = stop if (bb[1]-stop)*side > 0 else bb[1]; res = (fill, "cost" if half else "stop"); break
                fav = bb[2] if side > 0 else bb[3]
                if not half and (fav - t1)*side >= 0: half, got, stop = True, 0.75, e
                if half and (fav - t2)*side >= 0: res = (t2, "T2"); break
                if half and (bb[4] - e21[gi])*side < 0: res = (bb[4], "EMA21"); break
            if res is None: res = (bars[-1][4], "eod")
            px, why = res
            Rv = got + side*(px - e)/r*(0.5 if half else 1) - S.COST*e/r
            pcts = Rv * r / e * 100
            xt = bars[q][0] if res and q < len(bars) else bars[-1][0]
            mfe = 0.0
            for qq in range(k+1, min(q+1, len(bars))):
                bq = bars[qq]; mfe = max(mfe, side*((bq[2] if side > 0 else bq[3]) - e)/r)
            out.append(dict(day=d, side=side, R=Rv, pct=pcts, why=why, risk_pct=r/e*100,
                            sig=b[0], entry=e, stop=st, exit=px, exit_time=xt, t1=half,
                            day_pct=(pct-1)*100, gap_pct=(bars[0][1]/pdc-1)*100,
                            open_pct=(cl/bars[0][1]-1)*100, mfe=mfe, vwap_dist=(cl/vw-1)*100,
                            e21_dist=(cl/e21[i]-1)*100))
            break
        base += len(bars); pdc = bars[-1][4]
    return out

if __name__ == "__main__":
    ds, days = S.load(sys.argv[1]); split = ds[len(ds)//2]
    st = S.stats(run(ds, days), split)
    print("Hybrid v1.1 (Tradetron)", st)
