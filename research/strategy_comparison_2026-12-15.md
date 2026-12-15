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
