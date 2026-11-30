# Nifty EMA SMC Pullback v2 — strategy for FYERS FIA

Paste the block below into FIA so it builds the strategy. The backtest is done later, as a separate step.

```
Build this intraday strategy (do not place live orders).

NAME: Nifty EMA SMC Pullback v2

DIRECTION: Both LONG and SHORT. Max 1 trade per day, max 1 open position.

INSTRUMENT
- NIFTY 50 index futures, current-month contract (NIFTY 29 Dec 2026 FUT now), NSE F&O.
  Roll to the next month after expiry.
- Quantity 2 lots (130 qty), product intraday (MIS), market orders.
- All indicators are calculated on this futures contract (price, VWAP, volume).

TIMEFRAMES AND INDICATORS
- Main timeframe 5-minute; higher timeframe 15-minute.
- EMA9 and EMA21 of close (5-min)
- VWAP, 5-min intraday, resets daily
- VOLAVG = 20-candle simple average of volume (5-min)
- BODY = |close - open|; BODYAVG = 20-candle average of BODY (5-min)
- 15-min EMA9 and EMA21 of close

TIME RULES
- Setups can form from 09:15. New entries only between 09:45 and 14:00.
- Square off everything at 15:10.

LONG ENTRY (these steps must happen in this order on the same day, on closed 5-min candles)
1) Liquidity sweep: a candle's low goes below the lowest low of the previous 12 candles,
   and that candle (or one of the next 2) closes back above that low.
   Save SWING_HIGH = highest high of those same 12 candles.
2) Displacement within 6 candles after the sweep: a green candle with
   BODY >= 1.5 x BODYAVG and volume >= 1.2 x VOLAVG.
3) Break of structure within 12 candles after the sweep: a candle closes above SWING_HIGH.
4) Order block: OB = the last red candle before the displacement candle (OB_HIGH, OB_LOW).
   Cancel the setup if any later candle closes below OB_LOW, or 24 candles pass after the
   break of structure without an entry.
5) Entry candle (after the break of structure), all true:
   - EMA9 > EMA21
   - candle low <= EMA9 x 1.0005 AND candle low <= OB_HIGH (pullback into EMA zone + OB)
   - green candle (close > open) and close > EMA9
   - close > VWAP
   - volume >= VOLAVG
6) Filters, all true at entry:
   - (EMA9 - EMA21) / close >= 0.0005 (EMAs not flat/tangled)
   - EMA21 now > EMA21 6 candles ago x 1.0003 (EMA21 rising)
   - 15-min EMA9 > 15-min EMA21 AND last 15-min close > 15-min EMA21
   - close <= EMA21 x 1.005 (not stretched)
   - close / previous day close between 0.99 and 1.02
Then BUY 2 lots at market (next candle open).

SHORT ENTRY (mirror image)
1) Liquidity sweep: a candle's high goes above the highest high of the previous 12 candles,
   and that candle (or one of the next 2) closes back below that high.
   Save SWING_LOW = lowest low of those same 12 candles.
2) Displacement within 6 candles: a red candle with BODY >= 1.5 x BODYAVG and
   volume >= 1.2 x VOLAVG.
3) Break of structure within 12 candles after the sweep: a candle closes below SWING_LOW.
4) Order block: OB = the last green candle before the displacement candle.
   Cancel on any close above OB_HIGH, or after 24 candles without an entry.
5) Entry candle, all true:
   - EMA9 < EMA21
   - candle high >= EMA9 x 0.9995 AND candle high >= OB_LOW
   - red candle (close < open) and close < EMA9
   - close < VWAP
   - volume >= VOLAVG
6) Filters, all true at entry:
   - (EMA21 - EMA9) / close >= 0.0005
   - EMA21 now < EMA21 6 candles ago x 0.9997 (EMA21 falling)
   - 15-min EMA9 < 15-min EMA21 AND last 15-min close < 15-min EMA21
   - close >= EMA21 x 0.995
   - close / previous day close between 0.98 and 1.01
Then SELL 2 lots at market (next candle open).

STOP LOSS (5-min levels, fixed at entry)
- LONG:  SL = min(OB_LOW, EMA21) x 0.9997
- SHORT: SL = max(OB_HIGH, EMA21) x 1.0003
- R = |entry - SL|. If R < 0.1% of entry, widen SL to 0.1%. If R > 0.6% of entry, skip the trade.

TARGETS AND EXITS
- Before T1: exit both lots if price hits SL.
- T1 = entry + 1.5R (short: entry - 1.5R): book 1 lot, move the stop on the remaining lot to entry.
- T2 for the remaining lot = the day's high before entry (short: the day's low before entry),
  but at least 2R and at most 4R from entry.
- After T1, exit the remaining lot on the FIRST of: price back at entry, T2, or a 5-min candle
  closing back across EMA21 (long: close < EMA21; short: close > EMA21).
- Square off everything at 15:10.

TRIGGER AND SCHEDULE
- Check entries on every 5-minute candle close.
- Monitor SL / T1 / cost stop / T2 on the live price; check the EMA21 exit on 5-min candle close.
- Run daily, Monday-Friday, NSE trading days only, 09:15 to 15:10.
```

**If FIA can't handle the 5-step sequence:**
- Drop steps 1–2, the sweep and the displacement.
- Change step 3 to: a 5-min close above the highest high of the last 12 candles within the past hour. For shorts, a close below the lowest low.
- Keep the order block, the entry candle rules, the filters and the exits exactly as written.
