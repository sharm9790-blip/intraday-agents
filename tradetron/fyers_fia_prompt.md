# Nifty EMA VWAP Pullback v1 — for FYERS FIA

Plain-English copy of the Tradetron strategy "Nifty EMA VWAP Pullback v1"
(template 999548966, deployed Live Offline as SID 999998922), so it can be rebuilt in
FYERS with FIA. Every number below is the one Tradetron uses.

Build it for **backtest / paper first**. Our 2-year backtest (NIFTYBEES data) was
−0.10R a trade after costs, so treat it as a test.

---

## Paste this into FIA

```
Create an intraday strategy on NIFTY current-month FUTURES (NSE F&O), 5-minute candles.
All indicators use the futures contract itself (price, VWAP and volume).
Signals are checked only on CLOSED 5-minute candles ("last candle" = the candle that just closed).
Trading window for new entries: 09:45 to 14:00. Maximum ONE trade per day
(no new entry once a trade has been taken today). Product: intraday (MIS).
Quantity: 2 lots. Order type: market.

Indicators (5-min, on Nifty futures):
- EMA9 and EMA21 of close
- VWAP (intraday, resets each day)
- Volume SMA20 = 20-candle simple average of volume
- Prev day close = previous session's close of the futures
- Day change % = last close / prev day close - 1

LONG entry (all must be true on the last closed candle):
1. EMA9 > EMA21
2. EMA9 now > EMA9 two candles ago, and EMA21 now > EMA21 two candles ago (both rising)
3. Close > VWAP
4. Pullback: candle low <= EMA9 x 1.0005 (it touched or dipped below EMA9)
5. Close > EMA9 and close > open (green candle closing back above EMA9)
6. Volume >= 1.2 x Volume SMA20
7. Day change between +0.1% and +2.0%
8. Stop not too wide: close / min(candle low, VWAP) <= 1.0057

SHORT entry (mirror image):
1. EMA9 < EMA21
2. EMA9 now < EMA9 two candles ago, and EMA21 now < EMA21 two candles ago (both falling)
3. Close < VWAP
4. Bounce: candle high >= EMA9 x 0.9995
5. Close < EMA9 and close < open (red candle closing back below EMA9)
6. Volume >= 1.2 x Volume SMA20
7. Day change between -0.1% and -2.0%
8. Stop not too wide: max(candle high, VWAP) / close <= 1.0057

Stop loss, fixed at entry:
- LONG:  SL = lower of [min(candle low, VWAP) x 0.9997] and [close x 0.999]
- SHORT: SL = higher of [max(candle high, VWAP) x 1.0003] and [close x 1.001]
  (so the stop is always at least 0.1% away)
- R (risk) = |entry price - SL|

Targets and exits:
- Before T1: exit both lots if price hits SL.
- T1 = entry + 1.5R (long) / entry - 1.5R (short): book 1 lot, keep 1 lot, move stop to entry (cost).
- After T1, exit the remaining lot on the FIRST of:
  a) price back at entry (cost stop)
  b) T2 = entry + 3R (long) / entry - 3R (short)
  c) a 5-minute candle CLOSES back across EMA21 (long: close < EMA21; short: close > EMA21)
- Square off everything at 15:10, whatever happens.

Please show me the backtest for the last 1-2 years with trade list, win rate,
average R per trade and max drawdown, including brokerage and slippage.
Do not place live orders; paper / backtest only.
```

---

## Notes for building it in FYERS

| Point | Tradetron behaviour | If FIA can't do it |
|---|---|---|
| Instrument | NIFTY current-month futures (Dec 2026 now), rolls on expiry | Pick the near-month NIFTY FUT; roll manually after expiry |
| Price checks | SL / T1 / T2 / cost stop on live price (LTP), EMA21 exit on a 5-min close | Use candle high/low for SL/targets if only candle-close checks are allowed |
| Half booking at T1 | Repair: sell 1 of 2 lots, set flag, stop → cost | If partial exit isn't supported: 1 lot, exit fully at 2R (simpler, results differ) |
| One trade a day | Entry blocked while any Nifty position exists and after one trade | Set "max trades per day = 1" |
| Volume | 20-candle SMA of futures volume | Keep 20 candles; don't use day-average |
| Prev day close | Futures previous-session close | Same; using Nifty spot close shifts the % filter slightly |

**Size:** 2 lots × 65 = 130 qty, so 1 Nifty point ≈ ₹130 on the full position.
A typical stop of 60–120 points is ₹7,800–₹15,600 at risk per trade.

**Compare with:** the Tradetron Live Offline run (SID 999998922) and our Telegram
📈 paper cards (watcher, Nifty futures data). Same rules on the same data, so the three
should mostly agree; differences come from fill timing.
