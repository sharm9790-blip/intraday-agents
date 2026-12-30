"""Backtest report for the Tradetron 'Nifty Hybrid + Quiet-Day Breakout v1' (version C: both run).
Usage: python3 merged_report.py <data dir> <out csv>"""
import sys, os, csv
from collections import defaultdict
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.argv, out_csv = sys.argv[:2], sys.argv[2]
import merge as M, strats as S
tr = sorted(M.C, key=lambda t: (t["day"], t["sig"]))
for t in tr: t["src"] = t.get("src", "hybrid")
split = M.split
def stats(x):
    return S.stats(sorted(x, key=lambda t: t["day"]), split)
print("== Overall (2 lots fixed = Rs at Nifty 26,000; Rs1L = Rs1,000 risk per trade)")
for name, sel in (("Combined", tr), ("  Hybrid part", [t for t in tr if t["src"] == "hybrid"]),
                  ("  Quiet-day part", [t for t in tr if t["src"] == "quiet"])):
    st = stats(sel)
    print(f"{name:18s} n={st['n']} win={st['win']}% avg={st['avgR']:+.3f}R tot={st['totR']:+.1f}R pf={st['pf']} "
          f"dd={st['dd']}R lose={st['streak']} y1={st['y1']:+.1f} y2={st['y2']:+.1f} Rs1L={st['rs1L']:+,} 2lots={st['rs2lots']:+,}")
L = [t for t in tr if t["side"] > 0]; Sh = [t for t in tr if t["side"] < 0]
print(f"longs {len(L)} {sum(t['R'] for t in L):+.1f}R | shorts {len(Sh)} {sum(t['R'] for t in Sh):+.1f}R")
byday = defaultdict(float)
for t in tr: byday[t["day"]] += t["R"]
print(f"trading days {len(M.ds)}, days with a trade {len(byday)}, days with 2 trades {sum(1 for d in byday if sum(1 for t in tr if t['day']==d)>1)}")
print(f"worst day {min(byday.values()):+.2f}R, best day {max(byday.values()):+.2f}R")
ends = defaultdict(lambda: [0, 0.0])
for t in tr: ends[t["why"]][0] += 1; ends[t["why"]][1] += t["R"]
print("exits:", ", ".join(f"{k} {v[0]} ({v[1]:+.1f}R)" for k, v in sorted(ends.items())))
mon = defaultdict(lambda: [0, 0.0])
for t in tr: m = t["day"].strftime("%Y-%m"); mon[m][0] += 1; mon[m][1] += t["R"]
print("months:", " ".join(f"{m}:{v[1]:+.1f}" for m, v in sorted(mon.items())))
print(f"positive months {sum(1 for v in mon.values() if v[1] > 0)}/{len(mon)}")
eq = pk = 0
with open(out_csv, "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["#", "Date", "Day", "Strategy", "Side", "Signal time", "How it ended", "Result R",
                "Rs at 1% of 1L", "Nifty pts approx", "Rs 2 lots approx", "Running total R", "Drawdown R"])
    for n, t in enumerate(tr, 1):
        eq += t["R"]; pk = max(pk, eq); pts = t["pct"] / 100 * S.NIFTY
        w.writerow([n, t["day"].isoformat(), t["day"].strftime("%a"), "Hybrid" if t["src"] == "hybrid" else "Quiet-day breakout",
                    "LONG" if t["side"] > 0 else "SHORT", t["sig"].strftime("%H:%M"), t["why"], f"{t['R']:+.2f}",
                    f"{t['R']*1000:+.0f}", f"{pts:+.0f}", f"{pts*S.LOT2:+.0f}", f"{eq:+.2f}", f"{eq-pk:.2f}"])
