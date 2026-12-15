"""Quiet-day ('compression') family: NR7 OR inside day -> opening-range breakout."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import strats as S, strats2 as T
ds, days = S.load(sys.argv[1]); split = ds[len(ds)//2]
rng = {d: max(b[2] for b in days[d]) - min(b[3] for b in days[d]) for d in ds}
def quiet(k, mode):
    nr7 = k >= 7 and rng[ds[k-1]] <= min(rng[ds[j]] for j in range(k-7, k))
    a, b = days[ds[k-2]], days[ds[k-1]]
    inside = k >= 2 and max(x[2] for x in b) < max(x[2] for x in a) and min(x[3] for x in b) > min(x[3] for x in a)
    return {"nr7": nr7, "inside": inside, "either": nr7 or inside, "both": nr7 and inside}[mode]
def orb(d, minutes, rr):
    bars = days[d]; n = minutes // 5
    orh = max(b[2] for b in bars[:n]); orl = min(b[3] for b in bars[:n])
    for i in range(n, len(bars)-1):
        b = bars[i]
        if S.mins(b) > 720: return None
        side = 1 if b[4] > orh else -1 if b[4] < orl else 0
        if not side: continue
        e = bars[i+1][1]; st = orl if side > 0 else orh; r = abs(e-st)
        if r <= 0 or r/e > 0.008 or (st-e)*side >= 0: return None
        px, why = T.manage_until(bars, i+1, side, e, st, e + side*rr*r)
        return S.trade(d, side, e, st, px, why)
for mode in ("nr7", "inside", "either", "both"):
    for m in (15, 30):
        tr = [t for k in range(7, len(ds)) if quiet(k, mode) for t in [orb(ds[k], m, 2.0)] if t]
        st = S.stats(tr, split)
        print(f"{mode:7s} ORB{m:2d} n={st['n']:3d} win={st['win']}% avg={st['avgR']:+.3f} tot={st['totR']:+5.1f} pf={st['pf']} dd={st['dd']} y1={st['y1']:+.1f} y2={st['y2']:+.1f}")
