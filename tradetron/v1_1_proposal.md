# Nifty EMA VWAP Pullback v1.1: proposal (not applied)

Written 8 Dec 2026, after a week of Tradetron paper losses (7 trades, 3 wins and 4 full stop-losses, about −₹15,800 before costs).
It was tested on 2 years of NIFTYBEES 5-min candles (29 Oct 2024 – 7 Dec 2026) with v1's exact rules plus each change, after 0.04% costs.
The test script is `bt_v11.py`, kept in the session's temporary scratchpad folder, which can be cleared.

## What the 2-year test says

| Variant | Trades | Win % | Avg R | Total R | PF | Max DD (R) | Year 1 | Year 2 |
|---|---|---|---|---|---|---|---|---|
| **V0 v1 as now** | 429 | 48 | −0.034 | −14.8 | 0.94 | −40.7 | −1.6 | −13.1 |
| A: max stop 0.35% | 402 | 48 | −0.039 | −15.5 | 0.93 | −34.9 | −5.1 | −10.4 |
| **B: not stretched (≤0.3% from EMA21)** | 417 | 49 | −0.011 | −4.8 | 0.98 | −31.1 | −1.0 | −3.8 |
| C: EMAs not tangled (gap ≥0.05%) | 310 | 48 | −0.058 | −17.9 | 0.89 | −33.0 | −5.8 | −12.1 |
| D: 15-min trend agrees | 401 | 48 | −0.053 | −21.1 | 0.90 | −43.4 | −8.1 | −13.1 |
| E: no entries after 13:00 | 390 | 48 | −0.035 | −13.6 | 0.94 | −38.5 | +1.5 | −15.0 |
| F: SL to cost at +1R | 429 | 44 | −0.032 | −13.6 | 0.94 | −41.5 | +0.2 | −13.8 |
| G: runner trail 1R | 429 | 48 | −0.040 | −17.2 | 0.93 | −43.1 | −0.2 | −17.0 |
| I: T1 at 1R | 429 | 51 | −0.079 | −33.9 | 0.84 | −51.2 | −7.5 | −26.4 |
| **J: B + C + D** | 278 | 51 | +0.013 | +3.6 | 1.03 | −18.7 | −3.1 | +6.7 |
| **L: J + runner trail 1R** | 278 | 51 | +0.019 | +5.2 | 1.04 | −16.9 | −3.5 | +8.7 |

**Shorts vs longs:** in every variant, shorts made money and longs lost.

| Shorts only | Trades | Win % | Avg R | Total R | PF | Max DD | Year 1 | Year 2 |
|---|---|---|---|---|---|---|---|---|
| B: not stretched | 208 | 53 | +0.071 | +14.8 | 1.15 | −12.3 | +4.2 | +10.7 |
| J: B + C + D | 141 | 57 | +0.090 | +12.7 | 1.20 | −12.9 | +3.1 | +9.7 |
| **L: J + trail 1R** | 141 | 57 | **+0.117** | +16.5 | **1.26** | −12.9 | +4.4 | +12.1 |

## Proposed v1.1 rules (changes from v1)

1. **Not stretched (entry):** long only if close ≤ EMA21 × 1.003; short only if close ≥ EMA21 × 0.997. This stops late entries after a big run, like the 8 Dec long at 26,295.
2. **EMAs not tangled (entry):** |EMA9 − EMA21| / close ≥ 0.0005. This skips flat, sideways sessions.
3. **15-min trend agrees (entry):** long only if 15-min EMA9 > EMA21 and the 15-min close > EMA21; short mirrored.
4. **Runner exit:** after T1, trail the stop 1R behind the best price, instead of the 5-min close across EMA21. T2 (3R), the cost stop and 15:10 stay as they are.
5. **Optional, the strongest finding:** shorts only. This is a separate decision, because it may reflect the last 2 years' market and not hold in a strong uptrend.

Everything else stays as in v1: stop placement, the 0.57% maximum stop, T1 at 1.5R with half booked, 1 trade a day, entries 09:45–14:00, and the 15:10 exit.

## Caveats

- **Thin edge for both sides.** J and L are only about +0.01 to +0.02R per trade, and Year 1 was still negative.
- **Shorts only** looks better, but with 141 trades over 2 years it could be luck or a market phase.
- **Data:** the test uses NIFTYBEES data, not futures, so the times and prices of individual trades differ from Tradetron's.
- **Next step:** paper-test before any live money.
