"""Merge the two best Nifty strategies: Hybrid v1.1 and the quiet-day breakout
(NR7 or inside day -> 15-min ORB, 2R, 15:10). Usage: python3 merge.py <data dir>

Ways to merge:
  A  "Split days"   : on a quiet day trade ONLY the breakout; on other days ONLY the Hybrid.
  B  "First signal" : both watch every day; whichever signals first takes the day's single trade.
  C  "Both"         : both run independently (up to 2 trades on a quiet day).
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import strats as S, strats2 as T, hybrid as H

ds, days = S.load(sys.argv[1]); split = ds[len(ds) // 2]
rng = {d: max(b[2] for b in days[d]) - min(b[3] for b in days[d]) for d in ds}


def is_quiet(k):
    if k < 7: return False
    nr7 = rng[ds[k - 1]] <= min(rng[ds[j]] for j in range(k - 7, k))
    a, b = days[ds[k - 2]], days[ds[k - 1]]
    ins = max(x[2] for x in b) < max(x[2] for x in a) and min(x[3] for x in b) > min(x[3] for x in a)
    return nr7 or ins


def orb(d):
    bars = days[d]; n = 3
    orh = max(b[2] for b in bars[:n]); orl = min(b[3] for b in bars[:n])
    for i in range(n, len(bars) - 1):
        b = bars[i]
        if S.mins(b) > 720: return None
        side = 1 if b[4] > orh else -1 if b[4] < orl else 0
        if not side: continue
        e = bars[i + 1][1]; st = orl if side > 0 else orh; r = abs(e - st)
        if r <= 0 or r / e > 0.008 or (st - e) * side >= 0: return None
        px, why = T.manage_until(bars, i + 1, side, e, st, e + side * 2 * r)
        t = S.trade(d, side, e, st, px, why); t["sig"] = b[0]; t["src"] = "quiet"
        return t
    return None


quiet_days = {ds[k] for k in range(len(ds)) if is_quiet(k)}
Q = {t["day"]: t for t in (orb(d) for d in quiet_days) if t}
Hy = {t["day"]: dict(t, src="hybrid") for t in H.run(ds, days)}

A = [Q[d] if d in quiet_days else Hy[d] for d in ds if (d in quiet_days and d in Q) or (d not in quiet_days and d in Hy)]
B = []
for d in ds:
    c = [t for t in (Q.get(d), Hy.get(d)) if t]
    if c: B.append(min(c, key=lambda t: t["sig"]))
C = sorted(list(Q.values()) + list(Hy.values()), key=lambda t: (t["day"], t["sig"]))


def show(name, tr):
    st = S.stats(sorted(tr, key=lambda t: t["day"]), split)
    q = sum(1 for t in tr if t.get("src") == "quiet")
    print(f"{name:38s} n={st['n']:3d} (breakout {q:2d}) win={st['win']}% avg={st['avgR']:+.3f} tot={st['totR']:+6.1f} "
          f"pf={st['pf']:.2f} dd={st['dd']:+6.1f} lose={st['streak']} y1={st['y1']:+5.1f} y2={st['y2']:+5.1f} Rs1L={st['rs1L']:+,}")


show("Hybrid alone", list(Hy.values()))
show("Quiet-day breakout alone", list(Q.values()))
show("A  split days (quiet->breakout)", A)
show("B  first signal wins (1/day)", B)
show("C  both run (up to 2/day)", C)
print(f"quiet days {len(quiet_days)}, Hybrid trades on quiet days {sum(1 for d in Hy if d in quiet_days)} "
      f"({sum(Hy[d]['R'] for d in Hy if d in quiet_days):+.1f}R), on other days {sum(1 for d in Hy if d not in quiet_days)} "
      f"({sum(Hy[d]['R'] for d in Hy if d not in quiet_days):+.1f}R)")
