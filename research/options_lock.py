"""Profit-lock rules for the OPTIONS version of Hybrid + Quiet-Day (modelled option prices).

Every trade's option is re-priced on each 5-min candle between its entry and its normal exit
(Black-Scholes, India VIX as IV, same model as options_sim.py). A rule may exit EARLIER than the
normal exit; it can never hold longer. Checks use the candle's worst price for the position before
its best (no look-ahead within a candle).

Rules tested:
  base            normal exits only (stop / targets / EMA21 / 15:10 on the futures price)
  tgt X           sell the option when its premium is up X% from entry
  lock A/K        once the premium is up A%, exit if it falls back to keep only K of the best gain
  daylock P/L     whole-day lock: once the day's open+booked P&L reaches P (Rs, 2 lots), exit
                  everything if it falls back to L
Hybrid trades are modelled as one position (its T1 half-booking is approximated by the blended
exit price used in options_sim.py). Costs as options_sim.py. Results for 2 lots; x2 for the
deployed multiplier 2.
Usage: python3 options_lock.py <data dir> <vix.json>
"""
import sys, os
from collections import defaultdict
from datetime import timedelta
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import io, contextlib
with contextlib.redirect_stdout(io.StringIO()):
    import options_sim as O
M, S, H = O.M, O.S, O.H


def path_trades():
    """Each trade with its entry bar index, normal exit bar index and normal exit price (ETF units)."""
    out = []
    for t in H.run(M.ds, M.days):
        bars = M.days[t["day"]]
        ti = next(i for i, b in enumerate(bars) if b[0] == t["sig"]) + 1
        xi = next((i for i, b in enumerate(bars) if b[0] >= t["exit_time"]), len(bars) - 1)
        r = abs(t["entry"] - t["stop"])
        blended = t["entry"] + t["side"] * (t["R"] + S.COST * t["entry"] / r) * r
        out.append(dict(day=t["day"], side=t["side"], ei=ti, xi=xi, e=t["entry"], x=blended, src="hybrid"))
    for d in sorted(M.quiet_days):
        bars = M.days[d]; n = 3
        orh = max(b[2] for b in bars[:n]); orl = min(b[3] for b in bars[:n])
        for i in range(n, len(bars) - 1):
            b = bars[i]
            if S.mins(b) > 720: break
            side = 1 if b[4] > orh else -1 if b[4] < orl else 0
            if not side: continue
            e = bars[i + 1][1]; st = orl if side > 0 else orh; r = abs(e - st)
            if r <= 0 or r / e > 0.008 or (st - e) * side >= 0: break
            tgt = e + side * 2 * r; px = None; xi = len(bars) - 1
            for k in range(i + 1, len(bars)):
                bb = bars[k]
                if S.mins(bb) >= 910: px, xi = bb[1], k; break
                if (bb[3] if side > 0 else bb[2]) * side <= st * side:
                    px, xi = (st if (bb[1] - st) * side > 0 else bb[1]), k; break
                if (bb[2] if side > 0 else bb[3]) * side >= tgt * side:
                    px, xi = (tgt if (tgt - bb[1]) * side > 0 else bb[1]), k; break
            if px is None: px = bars[-1][4]
            out.append(dict(day=d, side=side, ei=i + 1, xi=xi, e=e, x=px, src="quiet"))
            break
    return sorted(out, key=lambda t: (t["day"], t["ei"]))


def premium(t, spot_etf, when):
    S0 = spot_etf * O.RATIO
    return O.bs(S0, t["K"], O.years_left(when), t["iv"], t["side"] > 0)


def cost(p_out):
    return 1.5 * 2 * O.QTY + 40 * 2 + 0.001 * p_out * O.QTY


def run(trs, rule=None, daylock=None):
    res = []
    for t in trs:
        bars = M.days[t["day"]]
        t["iv"] = O.iv_for(t["day"]); t["K"] = round(t["e"] * O.RATIO / 50) * 50
        p_in = premium(t, t["e"], bars[t["ei"]][0])
        p_exit = premium(t, t["x"], bars[t["xi"]][0] + timedelta(minutes=2)); x_k = t["xi"]
        best = p_in
        if rule:
            for k in range(t["ei"], t["xi"]):
                b = bars[k]; when = b[0] + timedelta(minutes=5)
                worst_spot = b[3] if t["side"] > 0 else b[2]
                best_spot = b[2] if t["side"] > 0 else b[3]
                pw, pb = premium(t, worst_spot, when), premium(t, best_spot, when)
                kind, a, kk = rule
                if kind == "lock" and best >= p_in * (1 + a):
                    floor = p_in + kk * (best - p_in)
                    if pw <= floor: p_exit, x_k = floor, k; break
                best = max(best, pb)
                if kind == "tgt" and pb >= p_in * (1 + a):
                    p_exit, x_k = p_in * (1 + a), k; break
                if kind == "lock" and best >= p_in * (1 + a):
                    floor = p_in + kk * (best - p_in)
                    if premium(t, b[4], when) <= floor: p_exit, x_k = floor, k; break
        res.append(dict(day=t["day"], src=t["src"], pnl=(p_exit - p_in) * O.QTY - cost(p_exit), p_in=p_in))
    if daylock:
        # whole-day lock on combined P&L, approximated with trade-level P&L order within the day
        P, L = daylock; out = []
        byd = defaultdict(list)
        for r in res: byd[r["day"]].append(r)
        for d, v in byd.items():
            run_pnl = 0; peak = 0; capped = False
            for r in v:
                if capped: continue
                run_pnl += r["pnl"]; peak = max(peak, run_pnl)
                out.append(r)
                if peak >= P and run_pnl < L:
                    capped = True
        res = out
    return res


def report(name, res, split):
    p = [r["pnl"] for r in sorted(res, key=lambda r: r["day"])]
    eq = pk = dd = 0
    for x in p: eq += x; pk = max(pk, eq); dd = min(dd, eq - pk)
    y1 = sum(r["pnl"] for r in res if r["day"] < split); y2 = sum(r["pnl"] for r in res if r["day"] >= split)
    W = [x for x in p if x > 0]; L = [x for x in p if x <= 0]
    print(f"{name:30s} n={len(p)} win={100*len(W)//len(p)}% net=Rs{sum(p):+10,.0f} avgwin={sum(W)/len(W):7,.0f} "
          f"avgloss={sum(L)/len(L):7,.0f} PF={sum(W)/-sum(L):.2f} maxDD=Rs{dd:+8,.0f} y1=Rs{y1:+9,.0f} y2=Rs{y2:+9,.0f}")


if __name__ == "__main__":
    trs = path_trades(); split = M.split
    report("base (normal exits)", run(trs), split)
    for a in (0.2, 0.3, 0.5, 0.75):
        report(f"premium target +{int(a*100)}%", run(trs, ("tgt", a, 0)), split)
    for a, k in ((0.2, 0.5), (0.3, 0.5), (0.3, 0.6), (0.4, 0.5), (0.5, 0.6), (0.2, 0.3)):
        report(f"lock: after +{int(a*100)}% keep {int(k*100)}%", run(trs, ("lock", a, k)), split)
