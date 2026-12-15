# Nifty intraday strategy comparison (15 Dec 2026)

- **Data:** NIFTYBEES 5-min candles as a Nifty proxy, 22 Oct 2024 – 14 Dec 2026 (528 days). Year 1 runs to 19 Nov 2025.
- **Rules applied to every strategy:**
  - entry at the next candle's open;
  - stop checked first within each candle;
  - everything out at 15:10;
  - 0.04% round-trip cost;
  - at most 1 trade a day (Supertrend: 2).
- **Units:**
  - R = the distance from entry to the stop.
  - "1L @1%" = ₹1,000 risked per trade.
  - "2 lots ₹" = a fixed 130 qty at Nifty ≈ 26,000.
- **Scripts:** research/strats.py and research/hybrid.py. Run: `python3 strats.py <dir with NIFTYBEES.json>`.

| Strategy | Trades | Win% | Avg R | Total R | PF | Max DD (R) | Yr1 R | Yr2 R | 2 lots ₹ | ₹1L @1% |
|---|---|---|---|---|---|---|---|---|---|---|
| **Hybrid v1.1 (Tradetron 999653006)** | 248 | 54 | **+0.078** | **+19.3** | **1.18** | **−14.1** | +2.1 | +17.2 | **+1,72,471** | **+19,341** |
| Prev-day high/low breakout (2R) | 214 | 45 | −0.007 | −1.6 | 0.99 | −15.4 | −0.5 | −1.0 | −9,607 | −1,552 |
| Supertrend 10,3 (5-min) | 360 | 41 | −0.040 | −14.4 | 0.90 | −31.6 | −18.3 | +3.9 | −82,449 | −14,364 |
| Gap and go | 61 | 41 | −0.199 | −12.1 | 0.69 | −14.3 | −7.9 | −4.2 | −57,554 | −12,141 |
| ORB 15-min, 2R | 388 | 46 | −0.067 | −26.0 | 0.85 | −34.8 | −15.7 | −10.3 | −4,23,854 | −25,955 |
| First-hour trend (10:15) | 341 | 43 | −0.077 | −26.2 | 0.83 | −36.2 | −10.5 | −15.7 | −3,50,218 | −26,214 |
| ORB 30-min + VWAP, 2R | 328 | 46 | −0.095 | −31.1 | 0.76 | −35.6 | −21.7 | −9.4 | −4,70,870 | −31,150 |
| ORB 15-min + VWAP, stop mid | 428 | 43 | −0.101 | −43.0 | 0.84 | −63.3 | −19.1 | −23.9 | −3,78,009 | −43,018 |
| Gap fade to prev close | 152 | 38 | −0.318 | −48.3 | 0.57 | −55.2 | −21.9 | −26.4 | −1,65,199 | −48,325 |
| VWAP 2-sigma mean reversion | 384 | 28 | −0.649 | −249.4 | 0.41 | −249.7 | −107.7 | −141.7 | −6,96,823 | −2,49,390 |

Longs and shorts separately:

| Strategy | Longs total R | Shorts total R |
|---|---|---|
| Hybrid | +6.0 | +13.4 |
| Prev-day high/low | +4.1 | −5.6 |
| ORB 15-min | −24.1 | −1.8 |
| Supertrend | −8.1 | −6.3 |

## Hybrid: fixes tried for "wrong from the start" entries (research/hybrid_fix.py)

"bad%" is the share of trades that lost and never moved even 0.5R in our favour.

| Variant | Trades | Win% | Avg R | Total R | PF | Max DD | Yr1 | Yr2 | bad% |
|---|---|---|---|---|---|---|---|---|---|
| Hybrid now | 248 | 54 | +0.078 | +19.3 | 1.18 | −14.1 | +2.1 | +17.2 | 28.6 |
| Confirm: break the signal candle within 1 | 185 | 51 | +0.030 | +5.5 | 1.07 | −12.4 | −6.5 | +12.0 | 28.6 |
| Confirm: within 2 | 200 | 52 | +0.069 | +13.8 | 1.17 | −11.0 | −6.5 | +20.3 | 27.5 |
| Confirm: within 3 | 207 | 54 | +0.085 | +17.6 | 1.22 | **−8.3** | −1.3 | +18.9 | 26.1 |
| Strong close (top 30% of range) | 205 | 55 | +0.075 | +15.3 | 1.19 | −11.1 | +2.8 | +12.5 | **23.9** |
| Shallow pullback (stays beyond EMA21) | 246 | 53 | +0.074 | +18.2 | 1.17 | −14.5 | +1.2 | +17.0 | 28.9 |
| RSI agrees | 248 | — | same as the Hybrid (never filters anything) | | | | | | |
| Volume > previous candle | 236 | 53 | +0.060 | +14.1 | 1.14 | −14.3 | −1.7 | +15.8 | 29.7 |
| Early-fail exit (3 candles, <0.3R) | 248 | 34 | −0.021 | −5.2 | 0.93 | −14.3 | −12.0 | +6.8 | — |
| Early-fail exit (6 candles, <0.5R) | 248 | 36 | −0.059 | −14.6 | 0.83 | −23.3 | −6.0 | −8.6 | — |

**Verdict:**
- No entry filter predicts the losers. The share of bad trades barely moves (28.6% → 24–29%).
- Early-fail exits hurt badly: many slow starters end up winning at 15:10.
- The only mild improvement is "confirm within 3", which cuts drawdown and has similar total R, but Year 1 turns negative. It's a candidate for paper-testing only, not a fix.
