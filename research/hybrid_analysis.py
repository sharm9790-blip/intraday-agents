"""Date-wise Hybrid v1.1 trades + loss analysis. Usage: python3 hybrid_analysis.py <data dir> <out csv>"""
import sys, os, csv
from collections import defaultdict
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import strats as S, hybrid as H
ds, days = S.load(sys.argv[1]); tr = H.run(ds, days)
for t in tr:
    t["pts"] = t["pct"] / 100 * S.NIFTY; t["rs2"] = t["pts"] * S.LOT2; t["rs1L"] = t["R"] * 1000
eq = 0; pk = 0
with open(sys.argv[2], "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["#", "Date", "Day", "Side", "Signal time", "Exit time", "How it ended", "Reached T1",
                "Day change at signal %", "Gap at open %", "Move since open %", "Stop width %",
                "Best move before exit (R)", "Result R", "Nifty pts (approx)", "Rs 2 lots", "Rs at 1% of 1L",
                "Running total R", "Drawdown R"])
    for n, t in enumerate(tr, 1):
        eq += t["R"]; pk = max(pk, eq)
        w.writerow([n, t["day"].isoformat(), t["day"].strftime("%a"), "LONG" if t["side"] > 0 else "SHORT",
                    t["sig"].strftime("%H:%M"), t["exit_time"].strftime("%H:%M"), t["why"], "yes" if t["t1"] else "no",
                    f"{t['day_pct']:+.2f}", f"{t['gap_pct']:+.2f}", f"{t['open_pct']:+.2f}", f"{t['risk_pct']:.2f}",
                    f"{t['mfe']:.2f}", f"{t['R']:+.2f}", f"{t['pts']:+.0f}", f"{t['rs2']:+.0f}", f"{t['rs1L']:+.0f}",
                    f"{eq:+.2f}", f"{eq - pk:.2f}"])
def g(name, key, buckets=None):
    agg = defaultdict(list)
    for t in tr: agg[key(t)].append(t["R"])
    print(f"\n== {name}")
    for k in (buckets or sorted(agg)):
        if k in agg:
            v = agg[k]; print(f"  {str(k):22s} n={len(v):3d} win={100*sum(x>0 for x in v)//len(v):3d}% avg={sum(v)/len(v):+.3f}R total={sum(v):+6.1f}R")
W = [t for t in tr if t["R"] > 0]; L = [t for t in tr if t["R"] <= 0]
print(f"trades {len(tr)}  wins {len(W)}  losses {len(L)}  total {sum(t['R'] for t in tr):+.1f}R")
print(f"avg win {sum(t['R'] for t in W)/len(W):+.2f}R  avg loss {sum(t['R'] for t in L)/len(L):+.2f}R")
g("How it ended", lambda t: t["why"])
g("Side", lambda t: "LONG" if t["side"] > 0 else "SHORT")
g("Entry hour", lambda t: f"{t['sig'].hour:02d}:00")
g("Weekday", lambda t: t["day"].strftime("%a"), ["Mon","Tue","Wed","Thu","Fri"])
g("Stop width", lambda t: "<0.15%" if t["risk_pct"] < .15 else "0.15-0.25%" if t["risk_pct"] < .25 else "0.25-0.35%" if t["risk_pct"] < .35 else ">0.35%",
  ["<0.15%","0.15-0.25%","0.25-0.35%",">0.35%"])
g("Gap at open (abs)", lambda t: "<0.3%" if abs(t["gap_pct"]) < .3 else "0.3-0.6%" if abs(t["gap_pct"]) < .6 else ">0.6%", ["<0.3%","0.3-0.6%",">0.6%"])
g("Move since today's open agrees with trade", lambda t: "agrees" if t["open_pct"]*t["side"] > 0 else "against")
g("Best move before exit (losers' MFE)", lambda t: ("loser " if t["R"] <= 0 else "winner ") + ("<0.5R" if t["mfe"] < .5 else "0.5-1R" if t["mfe"] < 1 else "1-1.5R" if t["mfe"] < 1.5 else ">=1.5R"))
g("Month", lambda t: t["day"].strftime("%Y-%m"))
# streaks
s = w2 = 0; worst = []; cur = []
for t in tr:
    if t["R"] <= 0: cur.append(t)
    else:
        if len(cur) > len(worst): worst = cur
        cur = []
print("\nlongest losing streak:", len(worst), worst[0]["day"], "->", worst[-1]["day"], f"{sum(t['R'] for t in worst):+.1f}R")
