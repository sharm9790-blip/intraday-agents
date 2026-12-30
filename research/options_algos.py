"""Common Nifty OPTIONS algos, backtested on 2 years of NIFTYBEES 5-min (scaled to Nifty) with
every option re-priced on every 5-min candle by Black-Scholes (IV = previous day's India VIX,
weekly expiry Thu until Aug 2025 / Tue after, time to 15:30 on expiry day).

All figures are for 1 LOT (65 qty) per leg. Costs per leg: 1 point slippage each side,
Rs 20 brokerage per order, STT 0.1% on the sell-side premium.
Usage: python3 options_algos.py <data dir> <vix.json>
"""
import sys, os, json
from collections import defaultdict
from datetime import timedelta
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
VIXF = sys.argv[2]; sys.argv = sys.argv[:2] + [VIXF]
import io, contextlib
with contextlib.redirect_stdout(io.StringIO()):
    import options_sim as O
M, S = O.M, O.S
Q = 65


def px(bar_price):
    return bar_price * O.RATIO


def price(d, t, spot, K, call):
    return O.bs(spot, K, O.years_left(t), O.iv_for(d), call)


def leg_cost(p_in, p_out, sell):
    return 2 * 1 * Q + 40 + 0.001 * (p_in if sell else p_out) * Q


def short_straddle(d, offset=0, sl=0.30, entry_hhmm=(9, 20), only_expiry=False, combined_sl=None):
    """Sell ATM(+/-offset) CE and PE at entry; per-leg stop at +sl of that leg's premium
    (or a combined stop on the pair); everything out at 15:10."""
    bars = M.days[d]
    if only_expiry and O.expiry(d) != d: return None
    i0 = next((i for i, b in enumerate(bars) if (b[0].hour, b[0].minute) == entry_hhmm), None)
    if i0 is None: return None
    S0 = px(bars[i0][1]); atm = round(S0 / 50) * 50
    legs = [dict(K=atm + offset, call=True), dict(K=atm - offset, call=False)]
    t0 = bars[i0][0]
    for L in legs:
        L["p_in"] = price(d, t0, S0, L["K"], L["call"]); L["out"] = None
    total_in = sum(L["p_in"] for L in legs)
    for k in range(i0, len(bars)):
        b = bars[k]; t = b[0] + timedelta(minutes=5)
        if S.mins(b) >= 910:
            for L in legs:
                if L["out"] is None: L["out"] = price(d, b[0], px(b[1]), L["K"], L["call"])
            break
        # worst spot inside the candle for each leg
        hi, lo = px(b[2]), px(b[3])
        if combined_sl:
            worst = max(price(d, t, hi, L["K"], L["call"]) if L["call"] else price(d, t, lo, L["K"], L["call"]) for L in legs)
            now = [price(d, t, s, L["K"], L["call"]) for s in (hi, lo) for L in legs]
            pair_hi = price(d, t, hi, legs[0]["K"], True) + price(d, t, hi, legs[1]["K"], False)
            pair_lo = price(d, t, lo, legs[0]["K"], True) + price(d, t, lo, legs[1]["K"], False)
            if max(pair_hi, pair_lo) >= total_in * (1 + combined_sl):
                each = total_in * (1 + combined_sl)
                hi_side = pair_hi >= pair_lo; sp = hi if hi_side else lo
                vals = [price(d, t, sp, L["K"], L["call"]) for L in legs]
                scale = each / sum(vals)
                for L, v in zip(legs, vals): L["out"] = v * scale
                break
            continue
        for L in legs:
            if L["out"] is not None: continue
            wp = price(d, t, hi if L["call"] else lo, L["K"], L["call"])
            if wp >= L["p_in"] * (1 + sl):
                L["out"] = L["p_in"] * (1 + sl)
        if all(L["out"] is not None for L in legs): break
    for L in legs:
        if L["out"] is None: L["out"] = price(d, bars[-1][0], px(bars[-1][4]), L["K"], L["call"])
    pnl = sum((L["p_in"] - L["out"]) * Q - leg_cost(L["p_in"], L["out"], True) for L in legs)
    return dict(day=d, pnl=pnl, credit=total_in * Q)


def iron_condor(d, body=100, wing=300, sl_mult=2.0):
    """Sell CE at ATM+body and PE at ATM-body, buy CE ATM+wing and PE ATM-wing at 09:20;
    exit at 15:10 or when the position's loss reaches sl_mult x the credit."""
    bars = M.days[d]
    i0 = next((i for i, b in enumerate(bars) if (b[0].hour, b[0].minute) == (9, 20)), None)
    if i0 is None: return None
    S0 = px(bars[i0][1]); atm = round(S0 / 50) * 50; t0 = bars[i0][0]
    legs = [(atm + body, True, -1), (atm - body, False, -1), (atm + wing, True, 1), (atm - wing, False, 1)]
    val = lambda t, s: sum(sg * price(d, t, s, K, c) for K, c, sg in legs)
    v0 = val(t0, S0); credit = -v0
    out = None
    for k in range(i0, len(bars)):
        b = bars[k]; t = b[0] + timedelta(minutes=5)
        if S.mins(b) >= 910: out = val(b[0], px(b[1])); break
        worst = min(val(t, px(b[2])), val(t, px(b[3])))
        if (worst - v0) <= -sl_mult * credit:
            out = v0 - sl_mult * credit; break
    if out is None: out = val(bars[-1][0], px(bars[-1][4]))
    pnl = (out - v0) * Q - 4 * (2 * Q + 40) - 0.001 * credit * Q
    return dict(day=d, pnl=pnl, credit=credit * Q)


def long_straddle_quiet(d, tgt=0.3):
    """Volatility expansion: on a quiet day (NR7 or inside) BUY the ATM straddle at 09:30,
    exit at +tgt on the pair or 15:10."""
    if d not in M.quiet_days: return None
    bars = M.days[d]
    i0 = next((i for i, b in enumerate(bars) if (b[0].hour, b[0].minute) == (9, 30)), None)
    if i0 is None: return None
    S0 = px(bars[i0][1]); K = round(S0 / 50) * 50; t0 = bars[i0][0]
    pair = lambda t, s: price(d, t, s, K, True) + price(d, t, s, K, False)
    p0 = pair(t0, S0); out = None
    for k in range(i0, len(bars)):
        b = bars[k]; t = b[0] + timedelta(minutes=5)
        if S.mins(b) >= 910: out = pair(b[0], px(b[1])); break
        best = max(pair(t, px(b[2])), pair(t, px(b[3])))
        if tgt and best >= p0 * (1 + tgt): out = p0 * (1 + tgt); break
    if out is None: out = pair(bars[-1][0], px(bars[-1][4]))
    pnl = (out - p0) * Q - 2 * (2 * Q + 40) - 0.001 * out * Q
    return dict(day=d, pnl=pnl, credit=-p0 * Q)


def stats(name, tr, split):
    tr = [t for t in tr if t]
    if not tr: print(name, "no trades"); return {}
    tr.sort(key=lambda t: t["day"]); v = [t["pnl"] for t in tr]
    eq = pk = dd = 0
    for x in v: eq += x; pk = max(pk, eq); dd = min(dd, eq - pk)
    gw = sum(x for x in v if x > 0); gl = -sum(x for x in v if x < 0)
    y1 = sum(t["pnl"] for t in tr if t["day"] < split); y2 = sum(t["pnl"] for t in tr if t["day"] >= split)
    mon = defaultdict(float)
    for t in tr: mon[t["day"].strftime("%Y-%m")] += t["pnl"]
    r = dict(n=len(v), win=100 * sum(x > 0 for x in v) / len(v), net=sum(v), avg=sum(v) / len(v), pf=gw / gl if gl else 99,
             dd=dd, y1=y1, y2=y2, worst=min(v), best=max(v), mpos=sum(x > 0 for x in mon.values()), mn=len(mon))
    print(f"{name:44s} n={r['n']:3d} win={r['win']:4.0f}% net=Rs{r['net']:+9,.0f} avg=Rs{r['avg']:+6,.0f} pf={r['pf']:.2f} "
          f"maxDD=Rs{r['dd']:+8,.0f} y1=Rs{r['y1']:+8,.0f} y2=Rs{r['y2']:+8,.0f} worst=Rs{r['worst']:+7,.0f} months+={r['mpos']}/{r['mn']}")
    return r


if __name__ == "__main__":
    ds = M.ds; split = M.split
    res = {}
    print("Per 1 lot (65 qty) per leg. Modelled option prices (Black-Scholes + VIX).")
    res["ss30"] = [short_straddle(d) for d in ds]
    stats("1 Short straddle 09:20, 30% SL per leg", res["ss30"], split)
    res["ss50"] = [short_straddle(d, sl=0.5) for d in ds]
    stats("2 Short straddle 09:20, 50% SL per leg", res["ss50"], split)
    res["sscomb"] = [short_straddle(d, combined_sl=0.25) for d in ds]
    stats("3 Short straddle 09:20, 25% combined SL", res["sscomb"], split)
    res["sg"] = [short_straddle(d, offset=150, sl=0.5) for d in ds]
    stats("4 Short strangle +/-150, 50% SL per leg", res["sg"], split)
    res["exp"] = [short_straddle(d, only_expiry=True) for d in ds]
    stats("5 Expiry-day short straddle, 30% SL per leg", res["exp"], split)
    res["ic"] = [iron_condor(d) for d in ds]
    stats("6 Iron condor 100/300, SL 2x credit", res["ic"], split)
    res["lsq"] = [long_straddle_quiet(d) for d in ds]
    stats("7 Quiet-day LONG straddle 09:30, +30% target", res["lsq"], split)
    res["ss30_nonquiet"] = [t for t in res["ss30"] if t and t["day"] not in M.quiet_days]
    stats("1b Short straddle only on NON-quiet days", res["ss30_nonquiet"], split)
    res["sg_nonquiet"] = [t for t in res["sg"] if t and t["day"] not in M.quiet_days]
    stats("4b Short strangle only on NON-quiet days", res["sg_nonquiet"], split)
    res["ic_nonquiet"] = [t for t in res["ic"] if t and t["day"] not in M.quiet_days]
    stats("6b Iron condor only on NON-quiet days", res["ic_nonquiet"], split)

    # current options strategy (directional buys), scaled to per-lot terms (it trades 2 lots)
    with contextlib.redirect_stdout(io.StringIO()):
        cur = sorted(O.hybrid_trades() + O.quiet_trades(), key=lambda x: x["day"])
    curd = defaultdict(float)
    for t in cur: curd[t["day"]] += t["pnl"] / 2
    cur1 = [dict(day=d, pnl=v) for d, v in curd.items()]
    print()
    stats("CURRENT: Hybrid+Quiet option buying (per lot)", cur1, split)
    def merge(a, b):
        m = defaultdict(float)
        for t in a + b:
            if t: m[t["day"]] += t["pnl"]
        return [dict(day=d, pnl=v) for d, v in m.items()]
    stats("MERGE current + short straddle (all days)", merge(cur1, res["ss30"]), split)
    stats("MERGE current + short straddle (non-quiet)", merge(cur1, res["ss30_nonquiet"]), split)
    stats("MERGE current + strangle (non-quiet)", merge(cur1, res["sg_nonquiet"]), split)
    stats("MERGE current + iron condor (non-quiet)", merge(cur1, res["ic_nonquiet"]), split)
    json.dump({k: [dict(t, day=str(t["day"])) for t in v if t] for k, v in res.items()},
              open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "options_algos_trades.json"), "w"))
