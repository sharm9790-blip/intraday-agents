"""Day-wise sheet: 09:20 Nifty weekly ATM short straddle, 25% combined stop loss, 1 lot (65 qty),
trading-clock option model (Black-Scholes, IV = previous day's India VIX).
Rules: at 09:20 sell 1 lot ATM CE + 1 lot ATM PE (nearest weekly expiry). If the combined
premium rises to 1.25x the premium collected, buy both back. Otherwise buy both back at 15:10.
Costs: 1 point slippage per side per leg, Rs 20 per order, STT 0.1% on the sell premium.
Usage: python3 straddle_daywise.py <data dir> <vix.json> <out.csv>
"""
import sys, os, csv
from datetime import timedelta
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
DATA, VIXF, OUT = sys.argv[1], sys.argv[2], sys.argv[3]
sys.argv = [sys.argv[0], DATA, VIXF]
os.environ["OPT_CLOCK"] = "trading"
import io, contextlib
with contextlib.redirect_stdout(io.StringIO()):
    import options_algos as A
O, M, S, Q = A.O, A.M, A.S, A.Q
SL = 0.25


def day(d):
    bars = M.days[d]
    i0 = next((i for i, b in enumerate(bars) if (b[0].hour, b[0].minute) == (9, 20)), None)
    if i0 is None: return None
    t0 = bars[i0][0]; S0 = A.px(bars[i0][1]); K = round(S0 / 50) * 50
    ce0 = A.price(d, t0, S0, K, True); pe0 = A.price(d, t0, S0, K, False); tot0 = ce0 + pe0
    stop = tot0 * (1 + SL)
    out = None
    for k in range(i0, len(bars)):
        b = bars[k]; t = b[0] + timedelta(minutes=5)
        if S.mins(b) >= 910:
            sp = A.px(b[1]); ce1 = A.price(d, b[0], sp, K, True); pe1 = A.price(d, b[0], sp, K, False)
            out = ("15:10 time exit", b[0].strftime("%H:%M"), sp, ce1, pe1); break
        hi, lo = A.px(b[2]), A.px(b[3])
        pair = {s: A.price(d, t, s, K, True) + A.price(d, t, s, K, False) for s in (hi, lo)}
        sp = max(pair, key=pair.get)
        if pair[sp] >= stop:
            ce1 = A.price(d, t, sp, K, True); pe1 = A.price(d, t, sp, K, False)
            sc = stop / (ce1 + pe1)
            out = ("Combined SL hit", t.strftime("%H:%M"), sp, ce1 * sc, pe1 * sc); break
    if out is None:
        b = bars[-1]; sp = A.px(b[4])
        out = ("End of day", b[0].strftime("%H:%M"), sp, A.price(d, b[0], sp, K, True), A.price(d, b[0], sp, K, False))
    why, xt, sx, ce1, pe1 = out
    gross = (tot0 - (ce1 + pe1)) * Q
    costs = A.leg_cost(ce0, ce1, True) + A.leg_cost(pe0, pe1, True)
    return dict(date=d, day=d.strftime("%a"), expiry=O.expiry(d), dte=(O.expiry(d) - d).days,
                vix=O.iv_for(d) * 100, spot_in=S0, strike=K, ce_in=ce0, pe_in=pe0, credit=tot0,
                sl_level=stop, exit_reason=why, exit_time=xt, spot_out=sx, ce_out=ce1, pe_out=pe1,
                move_pts=sx - S0, gross=gross, costs=costs, net=gross - costs)


rows = [r for r in (day(d) for d in M.ds) if r]
eq = pk = 0
with open(OUT, "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["#", "Date", "Day", "Expiry", "Days to expiry", "India VIX (prev close)", "Nifty at 09:20",
                "Strike (ATM)", "CE sold @", "PE sold @", "Total premium collected (pts)", "Combined SL level (pts)",
                "Credit Rs (1 lot)", "Exit reason", "Exit time", "Nifty at exit", "Nifty move (pts)",
                "CE bought back @", "PE bought back @", "Gross P&L Rs", "Costs Rs", "Net P&L Rs",
                "Running total Rs", "Drawdown Rs"])
    for n, r in enumerate(rows, 1):
        eq += r["net"]; pk = max(pk, eq)
        w.writerow([n, r["date"].isoformat(), r["day"], r["expiry"].isoformat(), r["dte"], f"{r['vix']:.2f}",
                    f"{r['spot_in']:.0f}", r["strike"], f"{r['ce_in']:.1f}", f"{r['pe_in']:.1f}", f"{r['credit']:.1f}",
                    f"{r['sl_level']:.1f}", f"{r['credit']*Q:.0f}", r["exit_reason"], r["exit_time"], f"{r['spot_out']:.0f}",
                    f"{r['move_pts']:+.0f}", f"{r['ce_out']:.1f}", f"{r['pe_out']:.1f}", f"{r['gross']:+.0f}",
                    f"{r['costs']:.0f}", f"{r['net']:+.0f}", f"{eq:+.0f}", f"{eq - pk:.0f}"])
    nets = [r["net"] for r in rows]
    w.writerow([])
    w.writerow(["TOTAL", f"{len(rows)} days", f"wins {sum(x > 0 for x in nets)}", f"losses {sum(x <= 0 for x in nets)}",
                "", "", "", "", "", "", "", "", "", f"SL hits {sum(r['exit_reason'] == 'Combined SL hit' for r in rows)}",
                "", "", "", "", "", f"{sum(r['gross'] for r in rows):+.0f}", f"{sum(r['costs'] for r in rows):.0f}",
                f"{sum(nets):+.0f}"])
nets = [r["net"] for r in rows]
sl = [r for r in rows if r["exit_reason"] == "Combined SL hit"]
print(f"days {len(rows)} | win {100*sum(x>0 for x in nets)/len(nets):.0f}% | net Rs{sum(nets):+,.0f} | "
      f"SL hits {len(sl)} ({sum(r['net'] for r in sl):+,.0f}) | time exits {len(rows)-len(sl)} "
      f"({sum(r['net'] for r in rows if r['exit_reason']!='Combined SL hit'):+,.0f}) | avg credit Rs{sum(r['credit'] for r in rows)/len(rows)*Q:,.0f}")
