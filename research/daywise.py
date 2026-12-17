"""One row per trading day, one column per strategy (Rs P&L), so every strategy can be compared
day by day. Usage: python3 daywise.py <data dir> <vix.json> <out.csv>

Futures columns (2 lots = 130 qty, no modelling: P&L follows the Nifty price):
  Hybrid futures, Quiet-day futures, Merged futures (both).
Options columns are MODELLED (Black-Scholes + VIX) under both time-decay clocks,
because the two clocks disagree strongly (see strategy_comparison_2026-12-17.md):
  current option buying (2 lots), 09:20 short straddle 25% combined SL (1 lot),
  short straddle 30% SL per leg (1 lot), short strangle +/-150 (1 lot), iron condor (1 lot).
"""
import sys, os, csv, importlib
from collections import defaultdict
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
DATA, VIXF, OUT = sys.argv[1], sys.argv[2], sys.argv[3]
sys.argv = [sys.argv[0], DATA, VIXF]
import io, contextlib


def run_clock(clock):
    os.environ["OPT_CLOCK"] = clock
    with contextlib.redirect_stdout(io.StringIO()):
        sys.argv = [sys.argv[0], DATA, VIXF]
        import options_sim as O
        sys.argv = [sys.argv[0], DATA, VIXF]
        importlib.reload(O)
        sys.argv = [sys.argv[0], DATA, VIXF]
        import options_algos as A
        sys.argv = [sys.argv[0], DATA, VIXF]
        importlib.reload(A)
        cur = O.hybrid_trades() + O.quiet_trades()
    col = defaultdict(lambda: defaultdict(float))
    for t in cur:
        col[f"Options buy current 2 lots ({clock})"][t["day"]] += t["pnl"]
    for d in A.M.ds:
        for name, f in ((f"Short straddle comb SL 1 lot ({clock})", lambda d: A.short_straddle(d, combined_sl=0.25)),
                        (f"Short straddle 30% leg SL 1 lot ({clock})", lambda d: A.short_straddle(d)),
                        (f"Short strangle 150 1 lot ({clock})", lambda d: A.short_straddle(d, offset=150, sl=0.5)),
                        (f"Iron condor 1 lot ({clock})", lambda d: A.iron_condor(d))):
            r = f(d)
            if r: col[name][d] += r["pnl"]
    return O, A, col


O, A, colT = run_clock("trading")
_, _, colC = run_clock("calendar")
M, S = O.M, O.S

fut = defaultdict(lambda: defaultdict(float)); side = defaultdict(str)
for t in M.Hy.values():
    fut["Hybrid futures 2 lots"][t["day"]] += t["pct"] / 100 * S.NIFTY * S.LOT2
    side[(t["day"], "H")] = "L" if t["side"] > 0 else "S"
for t in M.Q.values():
    fut["Quiet-day futures 2 lots"][t["day"]] += t["pct"] / 100 * S.NIFTY * S.LOT2
    side[(t["day"], "Q")] = "L" if t["side"] > 0 else "S"
for name in ("Hybrid futures 2 lots", "Quiet-day futures 2 lots"):
    for d, v in fut[name].items():
        fut["Merged futures (deployed earlier)"][d] += v

cols = list(fut) + list(colC) + list(colT)
allc = {**fut, **colC, **colT}
rng = M.rng
with open(OUT, "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["Date", "Day", "Nifty day change %", "Day range %", "Quiet day (NR7/inside)", "Hybrid side", "Quiet side"] + cols)
    prev = None
    for d in M.ds:
        bars = M.days[d]
        chg = (bars[-1][4] / prev - 1) * 100 if prev else 0
        prev = bars[-1][4]
        w.writerow([d.isoformat(), d.strftime("%a"), f"{chg:+.2f}", f"{rng[d] / bars[0][1] * 100:.2f}",
                    "yes" if d in M.quiet_days else "", side.get((d, "H"), ""), side.get((d, "Q"), "")]
                   + [f"{allc[c].get(d, 0):+.0f}" if d in allc[c] else "" for c in cols])
    w.writerow([])
    w.writerow(["TOTAL", "", "", "", "", "", ""] + [f"{sum(allc[c].values()):+.0f}" for c in cols])
    w.writerow(["Days traded", "", "", "", "", "", ""] + [str(len(allc[c])) for c in cols])
    w.writerow(["Winning days", "", "", "", "", "", ""] + [str(sum(1 for v in allc[c].values() if v > 0)) for c in cols])
for c in cols:
    v = list(allc[c].values())
    print(f"{c:48s} days={len(v):3d} win={100*sum(x>0 for x in v)/max(len(v),1):4.0f}% total=Rs{sum(v):+11,.0f}")
