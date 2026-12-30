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

## Round 2: new ideas (research/strats2.py, robustness in research/nr_robust.py)

| Strategy | Trades | Win% | Avg R | Total R | PF | Max DD | Yr1 | Yr2 |
|---|---|---|---|---|---|---|---|---|
| First-hour → last-hour momentum | 264 | 44 | −0.074 | −19.6 | 0.74 | −20.3 | −7.9 | −11.7 |
| Late-day trend (14:30, day ≥0.5%) | 179 | 39 | −0.143 | −25.6 | 0.69 | −26.2 | −19.7 | −5.9 |
| **NR7 day → 30-min ORB, 2R** | **47** | **64** | **+0.161** | **+7.6** | **1.58** | **−2.8** | **+3.5** | **+4.0** |
| Trend-day first VWAP touch | 16 | 44 | −0.207 | −3.3 | 0.71 | −5.5 | −5.5 | +2.2 |
| ORB 15 with daily trend | 193 | 47 | −0.093 | −18.0 | 0.79 | −26.3 | −17.0 | −0.9 |
| Yesterday close-strength continuation | 129 | 42 | −0.166 | −21.5 | 0.75 | −29.5 | +0.1 | −21.6 |

### NR7 robustness (does it survive changed settings?)

- **Narrow-day definition:**
  - NR4 −0.6R; NR5 +4.9R; NR6 +5.9R; NR7 +7.6R; NR8 +7.2R; NR10 +4.9R.
  - NR6 and narrower are positive in both years. The narrower the day, the better.
- **Opening-range length:**
  - 15-min +11.4R (both years +); 30-min +7.6R.
  - 45/60-min only +1.6/+1.8R.
- **Target:** every target is positive (1R +5.3R, 1.5R +8.6R, 2R +7.6R, 3R or none +6.0R).
- **The NR7 filter carries the edge:** the same 30-min ORB on non-NR7 days is −39.9R (296 trades).
- **Combined with the Hybrid:**
  - Hybrid alone: 248 trades, +19.3R, max drawdown −14.1R.
  - Hybrid + NR7: 295 trades, **+26.9R**, max drawdown **−11.0R**, Year 1 +5.6R, Year 2 +21.3R.
  - The two trade on the same day 27 times.

**Caveat:** only 47 trades in 2 years (about 2 a month), so the win rate and average are uncertain. It's a paper-test candidate.

## Round 3: Tradetron library "team idioms" that run on index prices (research/strats3.py)

| Strategy | Trades | Win% | Avg R | Total R | PF | Max DD | Yr1 | Yr2 | Longs | Shorts |
|---|---|---|---|---|---|---|---|---|---|---|
| Inside day → 15-min ORB | 44 | 52 | +0.099 | +4.3 | 1.25 | −4.4 | +2.9 | +1.4 | 0.0 | +4.3 |
| Narrow CPR (<0.25%) → ORB | 283 | 49 | −0.045 | −12.6 | 0.90 | −20.5 | −7.1 | −5.5 | −13.5 | +0.9 |
| Narrow CPR (<0.15%) → ORB | 180 | 52 | +0.009 | +1.7 | 1.02 | −12.7 | −2.8 | +4.5 | −6.5 | +8.2 |
| Donchian 20 breakout (15-min) | 236 | 50 | −0.004 | −1.0 | 0.98 | −7.5 | +0.2 | −1.2 | −15.1 | +14.1 |
| MACD cross + EMA50 (15-min) | 170 | 48 | −0.026 | −4.4 | 0.93 | −12.9 | −1.2 | −3.2 | −6.7 | +2.3 |
| Bollinger fade (15-min) | 186 | 37 | −0.282 | −52.4 | 0.59 | −56.9 | −23.2 | −29.2 | −25.6 | −26.8 |
| Heikin-Ashi + SMA20 (15-min) | 492 | 30 | −0.317 | −156.0 | 0.67 | −171.1 | −63.1 | −92.9 | −75.5 | −80.5 |

### Quiet-day family (research/compress.py): the most consistent finding so far

| Quiet day | Opening range | Trades | Win% | Avg R | Total R | PF | Max DD | Yr1 | Yr2 |
|---|---|---|---|---|---|---|---|---|---|
| NR7 | 15-min | 53 | 62 | +0.215 | +11.4 | 1.65 | −4.0 | +4.9 | +6.5 |
| NR7 | 30-min | 47 | 64 | +0.161 | +7.6 | 1.58 | −2.8 | +3.5 | +4.0 |
| Inside day | 15-min | 43 | 53 | +0.127 | +5.5 | 1.33 | −4.4 | +4.0 | +1.4 |
| **NR7 or inside day** | **15-min** | **81** | **58** | **+0.158** | **+12.8** | **1.45** | **−3.4** | **+6.5** | **+6.3** |
| NR7 and inside day | 15-min | 15 | 60 | +0.270 | +4.0 | 1.72 | −2.2 | +2.4 | +1.7 |

Options strategies from the Tradetron library (short straddle, strangle, iron condor and others) can't be tested on our data: they need options prices. Tradetron's own backtest costs ₹20 a run, and the wallet is ₹0.

## Merging Hybrid + quiet-day breakout (research/merge.py)

| Version | Trades | Win% | Avg R | Total R | PF | Max DD | Yr1 | Yr2 | ₹1L @1% |
|---|---|---|---|---|---|---|---|---|---|
| Hybrid alone | 248 | 54 | +0.078 | +19.3 | 1.18 | −14.1 | +2.1 | +17.2 | +19,341 |
| Quiet-day breakout alone | 81 | 58 | +0.158 | +12.8 | 1.45 | −3.4 | +6.5 | +6.3 | +12,808 |
| A: split days (quiet day → breakout only) | 282 | 54 | +0.078 | +22.1 | 1.19 | −9.3 | +6.7 | +15.4 | +22,090 |
| B: first signal wins (1 trade/day) | 287 | 55 | +0.089 | +25.6 | 1.22 | −11.8 | +8.3 | +17.3 | +25,622 |
| **C: both run (up to 2 trades on a quiet day)** | **329** | **55** | **+0.098** | **+32.1** | **1.24** | **−11.2** | **+8.6** | **+23.5** | **+32,150** |

- **The Hybrid on quiet days:** 47 trades, +10.1R. On other days: 201 trades, +9.3R. The two strategies add up rather than cancel.
- **Option C** risks up to 2R on quiet days.

## Robustness across 40 F&O stocks (research/stocks.py), 22 Oct 2024 – 14 Dec 2026

The cost used is 0.06% round trip, typical for stock intraday.

| Strategy | Trades | Win% | Avg R | Total R | PF | Yr1 | Yr2 | Stocks positive |
|---|---|---|---|---|---|---|---|---|
| Quiet day (NR7 or inside) → 15-min ORB | 3031 | 43 | −0.045 | −136.7 | 0.90 | −134.9 | −1.8 | 15/40 |
| NR7 only | 2023 | 44 | −0.032 | −64.4 | 0.93 | −78.9 | +14.5 | 16/40 |
| Inside day only | 1706 | 43 | −0.060 | −102.6 | 0.86 | −93.7 | −8.9 | 15/40 |
| Same ORB on non-quiet days | 9424 | 43 | −0.065 | −617.1 | 0.85 | −426.6 | −190.5 | 6/40 |
| Quiet day → 30-min ORB | 2454 | 43 | −0.062 | −152.0 | 0.84 | −122.2 | −29.8 | 14/40 |
| Relative-strength momentum (09:45, top/bottom 2) | 880 | 44 | −0.046 | −40.2 | 0.88 | −38.3 | −1.9 | 16/40 |
| Relative-strength momentum (10:15) | 673 | 45 | −0.071 | −47.6 | 0.79 | −37.4 | −10.1 | 13/40 |
| Stock gap and go (1–4%) | 1157 | 42 | −0.031 | −35.8 | 0.94 | +1.9 | −37.7 | 18/40 |

**The quiet-day effect at lower costs:**

| Cost | Quiet-day avg R | Non-quiet avg R |
|---|---|---|
| 0.06% | −0.045 | −0.065 |
| 0.04% | −0.021 | −0.042 |
| 0% (gross) | **+0.027** | +0.005 |

**Verdict:**
- On stocks the quiet-day filter is **real but small**: it adds about +0.02R a trade gross over normal days.
- Stock trading costs wipe that out.
- The Nifty result (+0.158R after costs, 81 trades) is **much stronger than the stock evidence**, so part of it is likely luck. Expect less in live paper trading.
- No stock-level strategy tested here is profitable after costs.

## Same Hybrid + Quiet-Day signals with weekly ATM OPTIONS (modelled; research/options_sim.py)

**How the options were modelled:**
- **Pricing:** Black-Scholes, using the previous day's India VIX as the implied volatility.
- **Contract:** the nearest weekly expiry (Thursday until Aug 2025, Tuesday after), at the ATM strike.
- **Direction:** a long signal buys a CE; a short signal buys a PE.
- **Timing:** the same entry and exit times as the futures trades.
- **Costs:** 1.5 points slippage per side, ₹40 brokerage and 0.1% STT on the sell premium.
- **Size:** 2 lots (130 qty).

| Part | Trades | Options net | Options max DD | Options Yr1 / Yr2 | Avg premium paid | Futures net | Futures max DD |
|---|---|---|---|---|---|---|---|
| **Combined** | 329 | **+₹2,65,874** | **−₹39,120** | +₹67,612 / +₹1,98,262 | ₹14,305 | +₹3,00,794 | −₹1,11,188 |
| Hybrid | 248 | +₹1,40,313 | −₹52,321 | +₹7,408 / +₹1,32,905 | ₹14,605 | +₹1,57,336 | −₹1,20,519 |
| Quiet day | 81 | +₹1,25,562 | −₹31,134 | +₹60,204 / +₹65,357 | ₹13,389 | +₹1,43,458 | −₹61,438 |

**By days to expiry:** 0 DTE: 71 trades, +₹57,101; 1 DTE: 63, +₹90,046; 2 DTE: 33, −₹24,346; 3 DTE: 26, +₹12,653; 4+ DTE: 136, +₹1,30,419.

**Caveats:**
- **The model is optimistic near expiry:** IV is held flat all day (no intraday IV crush), and real 0–1 DTE spreads and IV behave differently.
- About 55% of the options profit comes from 0–1 DTE trades, which is exactly where the model is least reliable.
- The model needs validating against real option prices: a Tradetron options backtest at ₹20 a run, or a paper test.

## Options version: profit-lock rules (research/options_lock.py, 2 lots, modelled premiums)

| Rule | Win% | Net | Avg win | Avg loss | PF | Max DD | Yr1 | Yr2 |
|---|---|---|---|---|---|---|---|---|
| **Base (normal exits)** | 48 | **+₹2,65,440** | ₹5,218 | −₹3,420 | **1.46** | −₹37,983 | +₹67,297 | +₹1,98,142 |
| Premium target +20% | 64 | +₹30,811 | ₹2,017 | −₹3,345 | 1.08 | −₹42,681 | −₹10,228 | +₹41,038 |
| Premium target +30% | 60 | +₹94,170 | ₹2,714 | −₹3,478 | 1.21 | −₹38,680 | +₹21,055 | +₹73,114 |
| Premium target +50% | 55 | +₹1,24,890 | ₹3,556 | −₹3,505 | 1.24 | −₹41,591 | −₹16,469 | +₹1,41,359 |
| Premium target +75% | 53 | +₹1,97,022 | ₹4,124 | −₹3,506 | 1.37 | −₹40,343 | +₹30,692 | +₹1,66,330 |
| Lock after +20%, keep 50% | 61 | +₹58,907 | ₹2,265 | −₹3,096 | 1.15 | −₹37,988 | −₹9,052 | +₹67,959 |
| Lock after +30%, keep 50% | 60 | +₹1,18,570 | ₹2,865 | −₹3,425 | 1.26 | −₹37,744 | +₹23,439 | +₹95,131 |
| Lock after +30%, keep 60% | 60 | +₹1,10,432 | ₹2,796 | −₹3,478 | 1.25 | −₹35,781 | +₹25,163 | +₹85,269 |
| Lock after +40%, keep 50% | 56 | +₹1,10,760 | ₹3,230 | −₹3,474 | 1.22 | −₹46,959 | +₹8 | +₹1,10,752 |
| Lock after +50%, keep 60% | 55 | +₹1,46,900 | ₹3,678 | −₹3,505 | 1.28 | −₹44,456 | +₹7,762 | +₹1,39,138 |
| Lock after +20%, keep 30% | 56 | +₹87,557 | ₹2,635 | −₹2,777 | 1.22 | −₹46,120 | −₹19,370 | +₹1,06,928 |

**Verdict:**
- Every profit lock **cuts net profit by 26–88%** and **does not reduce the drawdown**.
- They raise the win rate, but they also shrink the big winners that pay for the losers.
- Keep the normal exits.
