"""Same Hybrid + Quiet-Day signals, traded with weekly ATM OPTIONS instead of futures (modelled).

No historical option prices are available, so each option is priced with Black-Scholes:
  - spot = NIFTYBEES 5-min price scaled to Nifty (Nifty ~ ETF x ratio)
  - implied vol = India VIX previous close (ATM IV tracks VIX closely)
  - expiry = nearest weekly Nifty expiry (Thursday until Aug 2025, Tuesday from Sep 2025),
    time to expiry counted to 15:30 on expiry day (holidays ignored)
  - LONG signal -> BUY ATM CE; SHORT signal -> BUY ATM PE (option buying only, loss capped at premium)
  - entry/exit at the SAME times as the futures trade (same stop / target / 15:10 logic on Nifty)
  - costs: 1.5 Nifty points of slippage+spread per side per unit + Rs 40 brokerage per order pair
    + STT 0.1% of sell premium, per lot
Compares Rs P&L for 2 lots (130 qty) futures vs 2 lots ATM options.
Usage: python3 options_sim.py <data dir> <vix.json>
"""
import sys, os, json, math
from collections import defaultdict
from datetime import datetime, timedelta, date
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.argv, VIXF = sys.argv[:2], sys.argv[2]
import io, contextlib
with contextlib.redirect_stdout(io.StringIO()):
    import merge as M
import strats as S, strats2 as T, hybrid as H

QTY = 130
RATIO = 26000 / M.days[M.ds[-1]][-1][4]          # Nifty points per ETF rupee
vix = {datetime.fromtimestamp(t, S.IST).date(): v for t, v in json.load(open(VIXF))}
vdays = sorted(vix)


def iv_for(d):
    prev = [x for x in vdays if x < d]
    return vix[prev[-1]] / 100 if prev else 0.14


def expiry(d):
    wd = 3 if d < date(2025, 9, 1) else 1            # Thu before Sep 2025, Tue after
    k = (wd - d.weekday()) % 7
    return d + timedelta(days=k)


def N(x):
    return 0.5 * (1 + math.erf(x / math.sqrt(2)))


def bs(S0, K, Ty, sig, call):
    if Ty <= 0:
        return max(S0 - K, 0) if call else max(K - S0, 0)
    d1 = (math.log(S0 / K) + 0.5 * sig * sig * Ty) / (sig * math.sqrt(Ty)); d2 = d1 - sig * math.sqrt(Ty)
    return S0 * N(d1) - K * N(d2) if call else K * N(-d2) - S0 * N(-d1)


CLOCK = os.environ.get("OPT_CLOCK", "trading")   # "trading" (default) or "calendar"


def years_left(t):
    """Time to expiry. 'trading' clock: only market minutes count (375 a day, 252 days a year),
    so a day's decay happens during the session, as it does in real option prices.
    'calendar' clock (the first, optimistic version): wall-clock time incl. nights/weekends."""
    ex = expiry(t.date())
    end = datetime(ex.year, ex.month, ex.day, 15, 30, tzinfo=t.tzinfo)
    if CLOCK == "calendar":
        return max((end - t).total_seconds(), 60) / (365 * 24 * 3600)
    today_left = max(0, (15 * 60 + 30) - (t.hour * 60 + t.minute))
    d, full = t.date() + timedelta(days=1), 0
    while d <= ex:
        if d.weekday() < 5: full += 1
        d += timedelta(days=1)
    return max(today_left + full * 375, 1) / (252 * 375)


def opt_trade(d, side, t_in, s_in, t_out, s_out):
    S_in, S_out = s_in * RATIO, s_out * RATIO
    K = round(S_in / 50) * 50                       # ATM strike
    sig = iv_for(d); call = side > 0
    p_in = bs(S_in, K, years_left(t_in), sig, call)
    p_out = bs(S_out, K, years_left(t_out), sig, call)
    cost_pts = 1.5 * 2
    pnl = (p_out - p_in - cost_pts) * QTY - 40 * 2 - 0.001 * p_out * QTY
    return dict(day=d, side=side, p_in=p_in, p_out=p_out, pnl=pnl, capital=p_in * QTY,
                fut=(side * (S_out - S_in) - 0.0004 * S_in) * QTY, dte=(expiry(d) - d).days)


def quiet_trades():
    out = []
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
            tgt = e + side * 2 * r; px = None
            for k in range(i + 1, len(bars)):
                bb = bars[k]
                if S.mins(bb) >= 910: px, tk = bb[1], bb[0]; break
                if (bb[3] if side > 0 else bb[2]) * side <= st * side:
                    px, tk = (st if (bb[1] - st) * side > 0 else bb[1]), bb[0] + timedelta(minutes=2); break
                if (bb[2] if side > 0 else bb[3]) * side >= tgt * side:
                    px, tk = (tgt if (tgt - bb[1]) * side > 0 else bb[1]), bb[0] + timedelta(minutes=2); break
            if px is None: px, tk = bars[-1][4], bars[-1][0]
            out.append(opt_trade(d, side, bars[i + 1][0], e, tk, px) | {"src": "quiet"})
            break
    return out


def hybrid_trades():
    out = []
    for t in H.run(M.ds, M.days):
        # Hybrid books half at T1; model the option the same way: half the qty at T1 is
        # approximated by using the blended futures exit price over the whole position.
        bars = M.days[t["day"]]
        ti = next(i for i, b in enumerate(bars) if b[0] == t["sig"]) + 1
        r = abs(t["entry"] - t["stop"])
        blended = t["entry"] + t["side"] * (t["R"] + S.COST * t["entry"] / r) * r   # price giving the same R
        out.append(opt_trade(t["day"], t["side"], bars[ti][0], t["entry"], t["exit_time"] + timedelta(minutes=2), blended) | {"src": "hybrid"})
    return out


if __name__ == "__main__":
    tr = sorted(hybrid_trades() + quiet_trades(), key=lambda x: x["day"])
    split = M.split
    def rep(name, x):
        o = [t["pnl"] for t in x]; f = [t["fut"] for t in x]
        def dd(v):
            eq = pk = m = 0
            for a in v: eq += a; pk = max(pk, eq); m = min(m, eq - pk)
            return m
        y1 = sum(t["pnl"] for t in x if t["day"] < split); y2 = sum(t["pnl"] for t in x if t["day"] >= split)
        print(f"{name:16s} n={len(x):3d} | OPTIONS: net Rs{sum(o):+,.0f} win {100*sum(v>0 for v in o)//len(o)}% "
              f"maxDD Rs{dd(o):+,.0f} y1 Rs{y1:+,.0f} y2 Rs{y2:+,.0f} avg premium paid Rs{sum(t['capital'] for t in x)/len(x):,.0f} "
              f"| FUTURES: net Rs{sum(f):+,.0f} maxDD Rs{dd(f):+,.0f}")
    rep("Combined", tr)
    rep("  Hybrid part", [t for t in tr if t["src"] == "hybrid"])
    rep("  Quiet part", [t for t in tr if t["src"] == "quiet"])
    by = defaultdict(list)
    for t in tr: by[min(t["dte"], 4)].append(t["pnl"])
    print("by days to expiry (4 = 4+):", {k: (len(v), round(sum(v))) for k, v in sorted(by.items())})
    worst = min(tr, key=lambda t: t["pnl"]); best = max(tr, key=lambda t: t["pnl"])
    print(f"best option trade {best['day']} Rs{best['pnl']:+,.0f}; worst {worst['day']} Rs{worst['pnl']:+,.0f}")
