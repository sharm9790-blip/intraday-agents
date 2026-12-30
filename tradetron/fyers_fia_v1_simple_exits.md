# FIA prompt: Nifty EMA VWAP Pullback v1, with standard exits (automation)

FIA couldn't build v1's exits, which used a stop worked out from the signal candle, half booked at T1, and a trail in R. This version keeps the same entries and swaps in exits that automation tools support natively: a **fixed stop %, a target %, a trailing stop in points, and a time exit**. It trades **1 lot** with no partial booking.

How the numbers were chosen: on 27 and 30 Nov, v1's stop was about 0.25–0.31% away (65–80 points), so:
- stop = 0.30% (about 78 points);
- trail = 80 points once in profit;
- target = 0.90% (about 3R).

```
Create this automation in PAPER mode only (no live orders).

NAME: Nifty EMA VWAP Pullback v1 Simple

INSTRUMENT: NIFTY 50 index futures, current-month contract, NSE F&O (NIFTY 29 Dec 2026 FUT now).
Quantity: 1 lot (65). Product: intraday (MIS). Order type: market.
All indicators are calculated on this futures contract, 5-minute candles:
EMA(9), EMA(21), VWAP (intraday), 20-period SMA of volume, previous day close (PDC).

ENTRY - check on each 5-minute candle close, only between 09:45 and 14:00,
maximum 1 trade per day.

BUY when ALL are true on the last closed 5-min candle:
- EMA(9) > EMA(21)
- EMA(9) > EMA(9) 2 candles ago AND EMA(21) > EMA(21) 2 candles ago
- Close > VWAP
- Low <= EMA(9) x 1.0005
- Close > EMA(9) AND Close > Open
- Volume >= 1.2 x SMA(Volume, 20)
- Close >= PDC x 1.001 AND Close <= PDC x 1.02

SELL (short) when ALL are true on the last closed 5-min candle:
- EMA(9) < EMA(21)
- EMA(9) < EMA(9) 2 candles ago AND EMA(21) < EMA(21) 2 candles ago
- Close < VWAP
- High >= EMA(9) x 0.9995
- Close < EMA(9) AND Close < Open
- Volume >= 1.2 x SMA(Volume, 20)
- Close <= PDC x 0.999 AND Close >= PDC x 0.98

EXITS - attach to every entry as soon as it is placed:
- Stop loss: 0.30% from the entry price
  (long: entry x 0.997; short: entry x 1.003).
- Target: 0.90% from the entry price
  (long: entry x 1.009; short: entry x 0.991).
- Trailing stop loss: once the trade is 0.45% in profit, trail the stop 80 points behind
  the best price (it only moves in the profitable direction).
- Time exit: square off any open position at 15:10.

SCHEDULE: daily, Monday-Friday, NSE trading days only, 09:15 to 15:10.
Notify me on every entry and exit with the exit reason.
```

---

**If FIA still can't do one of the exits**, use these replacements in the same prompt:

| If FIA can't do | Use instead |
|---|---|
| Trailing stop that starts only after 0.45% profit | Plain trailing stop of 80 points from entry |
| Trailing stop in points | Trailing stop of 0.30% |
| Percentage stop or target | Points: stop 78, target 233 |
| SMA of volume | Drop the volume rule, but tell me, because it changes the strategy |

**How this differs from Tradetron's v1:**
- **1 lot, no half-booking at T1.**
- **The stop is a fixed 0.30%** instead of sitting just below the pullback candle or VWAP.
- **The second lot's exit** is a trailing stop of 80 points instead of the EMA 21 close.

So FIA's results won't match Tradetron's trade for trade. The entries should match, though: same signals at the same times.
