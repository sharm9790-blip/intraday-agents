# FIA prompt: Nifty EMA VWAP Pullback v1, with a trailing stop (automation)

One prompt. Paste the whole block into FIA to build the automation. There's no backtest in it.
It's v1 exactly as it runs in Tradetron, including the 30 Nov stop-loss fix. The only change is how the second lot exits: **a trailing stop 1R behind the best price** replaces the EMA 21 close exit.

```
Create this automation. Run it in PAPER mode only (no live orders).

NAME: Nifty EMA VWAP Pullback v1 Trail

DIRECTION: Both LONG and SHORT. Max 1 trade per day, max 1 open position.

INSTRUMENT
- NIFTY 50 index futures, current-month contract (NIFTY 29 Dec 2026 FUT now), NSE F&O.
  Roll to the next month after expiry.
- 2 lots (130 qty), intraday (MIS), market orders.
- All indicators are calculated on this futures contract (price, VWAP, volume).

INDICATORS (5-minute candles)
- EMA9 and EMA21 of close
- VWAP: intraday, resets every day
- VOLSMA20: 20-candle simple average of volume
- PDC: previous trading day's close of the futures

ENTRY (check on every closed 5-min candle; "candle" = the candle that just closed)
New entries only between 09:45 and 14:00, and only if no trade has been taken today.

LONG when ALL are true:
  1 EMA9 > EMA21
  2 EMA9 > EMA9 of 2 candles earlier AND EMA21 > EMA21 of 2 candles earlier
  3 close > VWAP
  4 low <= EMA9 x 1.0005
  5 close > EMA9 AND close > open
  6 volume >= 1.2 x VOLSMA20
  7 close / PDC between 1.001 and 1.02
  8 close / min(low, VWAP) <= 1.0057
  -> BUY 2 lots at market.

SHORT when ALL are true:
  1 EMA9 < EMA21
  2 EMA9 < EMA9 of 2 candles earlier AND EMA21 < EMA21 of 2 candles earlier
  3 close < VWAP
  4 high >= EMA9 x 0.9995
  5 close < EMA9 AND close < open
  6 volume >= 1.2 x VOLSMA20
  7 close / PDC between 0.98 and 0.999
  8 max(high, VWAP) / close <= 1.0057
  -> SELL 2 lots at market.

STOP LOSS (calculated once at entry from the signal candle, active immediately)
- LONG  SL = min( min(low, VWAP) x 0.9997 , close x 0.999 )
- SHORT SL = max( max(high, VWAP) x 1.0003 , close x 1.001 )
- R = |entry price - SL| in points.

EXITS (monitor on live price)
1) Before T1: if price hits SL, exit BOTH lots.
2) T1 = entry + 1.5R (short: entry - 1.5R): exit 1 lot. Move the stop of the 2nd lot to entry.
3) 2nd lot after T1 — TRAILING STOP:
   - Track the best price since entry (long: highest price; short: lowest price).
   - Trailing stop = best price - 1R (long) / best price + 1R (short).
   - The trailing stop never goes below entry (long) / above entry (short), and only moves
     in the profitable direction.
   - Exit the 2nd lot when price hits the trailing stop.
4) T2 = entry + 3R (short: entry - 3R): exit the 2nd lot.
5) 15:10: square off everything that is still open.

TRIGGER
- Entry checks on every 5-minute candle close.
- SL, T1, trailing stop and T2 checked continuously on the live price.

SCHEDULE
- Daily, Monday-Friday, NSE trading days only, 09:15 to 15:10.

NOTIFY me on every entry, T1, exit and the exit reason (SL / trailing stop / T2 / 15:10).
```

---

**To keep the current exit instead** (exactly like Tradetron), replace step 3 with:
```
3) 2nd lot after T1: exit when a 5-minute candle CLOSES back across EMA21
   (long: close < EMA21; short: close > EMA21). The stop stays at entry.
```

**If FIA asks follow-up questions:**

| FIA asks | Answer |
|---|---|
| Direction | Both long and short; max 1 trade per day |
| Timeframe for stop / VWAP | 5-minute, signal candle; VWAP is 5-min intraday |
| Instrument | NIFTY 50 futures, near month, rolled at expiry; 2 lots |
| Trigger | Every 5-min candle close for entries; live price for exits |
| Schedule | Daily, Mon–Fri trading days, 09:15–15:10 |
