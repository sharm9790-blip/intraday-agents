# FIA prompt: Nifty EMA VWAP Pullback v1.1 Hybrid (automation, paper)

One prompt: paste the whole box into FYERS FIA. There's no backtest in it.
The **entry rules are identical** to the Tradetron "Nifty EMA VWAP Pullback v1.1 Hybrid" (template 999653006), with all 18 conditions on each side.
The **exits** are written in the forms FIA can build: a fixed stop %, a target %, a trailing stop in points, and a time exit. FIA refused the R-based, half-booking exits last time.

```
Create this automation in PAPER mode only (no live orders).

NAME: Nifty EMA VWAP Pullback v1.1 Hybrid

INSTRUMENT
- NIFTY 50 index futures, current-month contract (NIFTY 29 Dec 2026 FUT now), NSE F&O.
  Roll to the next month after expiry.
- Quantity: 1 lot (65). Product: intraday (MIS). Order type: market.
- All indicators are calculated on this futures contract.

INDICATORS
On 5-minute candles:
- EMA9 and EMA21 of close
- VWAP (intraday, resets every day)
- VOLSMA20 = 20-period simple moving average of volume
- PDC = previous trading day's close
On 15-minute candles:
- EMA9_15 and EMA21_15 of close, and CLOSE_15 = last closed 15-min candle close

ENTRY RULES
Check on every 5-minute candle close. "Candle" = the 5-min candle that just closed.
Only between 09:45 and 14:00. Maximum 1 trade per day; only when no position is open.

BUY (long) when ALL of these are true:
 1  EMA9 > EMA21
 2  EMA9 > EMA9 of 2 candles earlier
 3  EMA21 > EMA21 of 2 candles earlier
 4  Close > VWAP
 5  Low <= EMA9 x 1.0005                      (pullback touched EMA9)
 6  Close > EMA9
 7  Close > Open                              (green candle)
 8  Volume >= 1.2 x VOLSMA20 (of the previous 20 candles)
 9  Close >= PDC x 1.004                      (Nifty futures up at least 0.4% on the day)
10  Close <= PDC x 1.02                       (not more than 2% up)
11  Close / min(Low, VWAP) <= 1.0057          (pullback low / VWAP not too far)
12  Close <= EMA21 x 1.003                    (not stretched: within 0.3% of EMA21)
13  EMA9 >= EMA21 x 1.0005                    (EMAs not tangled: at least 0.05% apart)
14  EMA9_15 > EMA21_15                        (15-min trend up)
15  CLOSE_15 > EMA21_15

SELL (short) when ALL of these are true:
 1  EMA9 < EMA21
 2  EMA9 < EMA9 of 2 candles earlier
 3  EMA21 < EMA21 of 2 candles earlier
 4  Close < VWAP
 5  High >= EMA9 x 0.9995                     (bounce touched EMA9)
 6  Close < EMA9
 7  Close < Open                              (red candle)
 8  Volume >= 1.2 x VOLSMA20 (of the previous 20 candles)
 9  Close <= PDC x 0.999                      (Nifty futures down at least 0.1% on the day)
10  Close >= PDC x 0.98                       (not more than 2% down)
11  max(High, VWAP) / Close <= 1.0057
12  Close >= EMA21 x 0.997                    (not stretched: within 0.3% of EMA21)
13  EMA9 <= EMA21 x 0.9995                    (EMAs not tangled)
14  EMA9_15 < EMA21_15                        (15-min trend down)
15  CLOSE_15 < EMA21_15

EXITS - attach to every entry as soon as it is placed:
- Stop loss: 0.30% from entry (long: entry x 0.997; short: entry x 1.003).
- Target: 0.90% from entry (long: entry x 1.009; short: entry x 0.991).
- Trailing stop: once the trade is 0.45% in profit, trail the stop 80 points behind the
  best price reached (only moves in the profitable direction).
- Time exit: square off any open position at 15:10.

SCHEDULE: daily, Monday-Friday, NSE trading days only, 09:15 to 15:10
(entries only 09:45-14:00 as above).
Notify me on every entry and exit with the exit reason (stop / target / trailing / 15:10).
```

---

## If FIA rejects something, use these replacements in the same prompt

| FIA can't do | Replace with |
|---|---|
| 15-minute indicators (rules 14–15) | Use 5-min EMA50: long only if Close > EMA50 (5-min) and EMA21 > EMA50; short mirrored. Tell me, because it's an approximation |
| Volume SMA of the *previous* 20 candles | Volume >= 1.2 × 20-period SMA of volume (including the current candle) |
| Trailing stop that starts after 0.45% profit | Plain trailing stop of 80 points from entry |
| Percentage stop or target | Points: stop 78, target 233, trail 80 |
| "Max 1 trade per day" | "Stop the automation for the day after the first exit" |

## How it differs from Tradetron's v1.1 Hybrid

| | Tradetron v1.1 Hybrid | FIA version |
|---|---|---|
| Entry rules | 18 conditions per side | **Same rules**, listed as 15 numbered conditions per side plus 3 in the header (the two time limits, 09:45 and 14:00, and the one-position check) |
| Size | 2 lots, half booked at 1.5R | 1 lot, no partial booking |
| Stop | Below the pullback candle or VWAP (calculated) | Fixed 0.30% |
| Profit exit | 1.5R half, then EMA 21 close / 3R / cost | Target 0.90%, trail 80 points after +0.45% |
| Time exit | 15:10 | 15:10 |

Entry signals should appear at the same times on both platforms; P&L will differ because the exits differ.
