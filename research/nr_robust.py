import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import strats as S, strats2 as T, hybrid as H

def nr_orb(ds, days, nr=7, orm=30, rr=2.0, last=720, side_only=None):
    out = []; n = orm // 5
    rng = {d: max(b[2] for b in days[d]) - min(b[3] for b in days[d]) for d in ds}
    for k in range(nr, len(ds)):
        prev = [rng[ds[j]] for j in range(k - nr, k)]
        if rng[ds[k - 1]] > min(prev): continue
        d = ds[k]; bars = days[d]
        orh = max(b[2] for b in bars[:n]); orl = min(b[3] for b in bars[:n])
        for i in range(n, len(bars) - 1):
            b = bars[i]
            if S.mins(b) > last: break
            side = 1 if b[4] > orh else -1 if b[4] < orl else 0
            if not side: continue
            if side_only and side != side_only: break
            e = bars[i + 1][1]; st = orl if side > 0 else orh; r = abs(e - st)
            if r <= 0 or r / e > 0.008 or (st - e) * side >= 0: break
            px, why = T.manage_until(bars, i + 1, side, e, st, (e + side * rr * r) if rr else None)
            out.append(S.trade(d, side, e, st, px, why)); break
    return out

ds, days = S.load(sys.argv[1]); split = ds[len(ds) // 2]
def show(name, tr):
    st = S.stats(tr, split)
    print(f"{name:34s} n={st['n']:3d} win={st['win']:3d}% avg={st['avgR']:+.3f} tot={st['totR']:+6.1f} pf={st['pf']:.2f} dd={st['dd']:5.1f} y1={st['y1']:+5.1f} y2={st['y2']:+5.1f}")
print("-- narrow-day definition (30-min ORB, 2R)")
for nr in (4, 5, 6, 7, 8, 10): show(f"NR{nr}", nr_orb(ds, days, nr=nr))
print("-- opening range length (NR7, 2R)")
for orm in (15, 30, 45, 60): show(f"ORB {orm}m", nr_orb(ds, days, orm=orm))
print("-- target (NR7, 30m)")
for rr in (1.0, 1.5, 2.0, 3.0, None): show(f"target {rr}R" if rr else "no target (15:10)", nr_orb(ds, days, rr=rr))
print("-- comparison: same ORB on ALL days / NON-NR7 days")
alld = nr_orb(ds, days, nr=1)
nr7 = {t['day'] for t in nr_orb(ds, days)}
show("ORB30 2R all days", alld); show("ORB30 2R non-NR7 days", [t for t in alld if t['day'] not in nr7])
print("-- combined with Hybrid (both, per day)")
hy = H.run(ds, days); n7 = nr_orb(ds, days)
both = sorted(hy + n7, key=lambda t: t['day'])
show("Hybrid", hy); show("NR7 ORB", n7); show("Hybrid + NR7 ORB", both)
print("overlap days:", len({t['day'] for t in hy} & {t['day'] for t in n7}))
