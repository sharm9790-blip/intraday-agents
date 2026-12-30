# Nifty EMA SMC Pullback v2 — FYERS FIA (automation + backtest)

One file with everything for FIA:
- Part 1 answers FIA's automation questions, in order.
- Part 2 is the full backtest prompt with variants A–D.

Run it in **paper or backtest mode first**. v1 ("Nifty EMA VWAP Pullback v1") stays unchanged.

---

## PART 1 — Automation answers

### 1. Which direction(s)?
```
Both LONG and SHORT. Max 1 trade per day, max 1 open position.
```

### 2. LONG entry condition
```
On NIFTY current-month futures, 5-min closed candles, between 09:45 and 14:00, in this order today:
1) Sweep: a candle's low goes below the lowest low of the previous 12 candles and that candle
   (or one of the next 2) closes back above it. Save SWING_HIGH = highest high of those 12 candles.
2) Displacement within 6 candles: green candle with body >= 1.5 x 20-candle average body
   and volume >= 1.2 x 20-candle average volume.
3) Break of structure within 12 candles of the sweep: a close above SWING_HIGH.
4) Order block = last red candle before the displacement candle (OB_HIGH, OB_LOW).
   Cancel the setup on any close below OB_LOW or if 24 candles pass after the BOS.
5) Entry candle: EMA9 > EMA21, candle low <= EMA9 x 1.0005 and low <= OB_HIGH,
   green candle closing above EMA9, close > VWAP, volume >= 20-candle average volume.
Filters: (EMA9 - EMA21)/close >= 0.0005; EMA21 > EMA21 6 candles ago x 1.0003;
15-min EMA9 > 15-min EMA21 and 15-min close > 15-min EMA21; close <= EMA21 x 1.005;
close / previous day close between 0.99 and 1.02.
Buy 2 lots at market.
```

### 3. SHORT entry condition
```
Mirror of LONG on NIFTY current-month futures, 5-min, 09:45-14:00:
1) Sweep: high goes above the highest high of the previous 12 candles, closes back below it
   (same or next 2 candles). Save SWING_LOW = lowest low of those 12 candles.
2) Red displacement candle within 6 candles (body >= 1.5 x avg body, volume >= 1.2 x avg volume).
3) BOS within 12 candles: a close below SWING_LOW.
4) OB = last green candle before displacement. Cancel on a close above OB_HIGH or after 24 candles.
5) Entry candle: EMA9 < EMA21, high >= EMA9 x 0.9995 and high >= OB_LOW, red candle closing
   below EMA9, close < VWAP, volume >= average volume.
Filters: (EMA21 - EMA9)/close >= 0.0005; EMA21 < EMA21 6 candles ago x 0.9997;
15-min EMA9 < EMA21 and 15-min close < EMA21; close >= EMA21 x 0.995;
close / previous day close between 0.98 and 1.01.
Sell 2 lots at market.
```

### 4. Candle timeframe for stop-loss candle low/high and VWAP
```
5-minute (VWAP = 5-min intraday VWAP). Stop fixed at entry:
LONG SL = min(OB_LOW, EMA21) x 0.9997; SHORT SL = max(OB_HIGH, EMA21) x 1.0003.
R = |entry - SL|; minimum 0.1% of entry; skip if R > 0.6%.
T1 = 1.5R: book 1 lot, move the stop to entry.
Remaining lot: target = day's high before entry (short: day's low), kept between 2R and 4R;
also exit on a 5-min close back across EMA21, or at entry.
Square off at 15:10.
```

### 5. Instrument to trade
```
NIFTY 50 index futures, current-month contract (NIFTY 29 Dec 2026 FUT now), NSE F&O,
roll after expiry. 2 lots (130 qty), intraday (MIS), market orders.
All indicators are calculated on this futures contract.
```

### 6. Trigger
```
On every 5-minute candle close.
Exits SL / T1 / cost stop / T2 are monitored on the live price; the EMA21 exit and all
entry checks are on 5-min candle close. 15:10 square off.
```

### 7. Schedule
```
Daily, Monday-Friday, NSE trading days only, 09:15 to 15:10, every 5 minutes.
(From 09:15 so the sweep and BOS can form early; entries are still allowed only 09:45-14:00.)
```

### If FIA can't handle the 5-step sequence
Use the simpler version, which matches backtest **variant C**:
- Drop steps 1–2 (sweep and displacement).
- Replace step 3 with: a close above the highest high of the last 12 candles within the past hour (shorts: a close below the lowest low).
- Keep step 5 and all the filters.

---

## PART 2 — Backtest prompt (paste into FIA)

```
BACKTEST ONLY. Do not place live or paper orders. Build and backtest this strategy.

NAME: Nifty EMA SMC Pullback v2

INSTRUMENT
- NIFTY 50 index futures, current (near) month, NSE F&O, continuous contract rolled at each expiry.
- All indicators are calculated on this futures contract (price, VWAP, volume).
- Main timeframe 5-minute. Higher timeframe 15-minute.

INDICATORS (5-min unless stated)
- EMA9, EMA21 of close
- VWAP (intraday, resets daily)
- VOLSMA20 = 20-candle SMA of volume
- BODY = |close - open|; BODYAVG20 = 20-candle average of BODY
- 15-min EMA9 and EMA21 of close
- Use at least 2 previous days of data to warm up indicators.

TIME RULES
- Setups can form from 09:15. New entries only between 09:45 and 14:00.
- Max 1 trade per day, max 1 open position.
- Square off everything at 15:10.

LONG SETUP (steps must happen in this order, all on the same day)
Step 1: LIQUIDITY SWEEP
  SWING_LOW = lowest low of the 12 closed candles before the current candle.
  A sweep happens when a candle's low goes BELOW SWING_LOW and that candle (or one of the
  next 2 candles) CLOSES back ABOVE SWING_LOW.
  Also record SWING_HIGH = highest high of those same 12 candles (the last lower high).
Step 2: DISPLACEMENT (within 6 candles after the sweep)
  A green candle with BODY >= 1.5 x BODYAVG20 and volume >= 1.2 x VOLSMA20.
Step 3: BREAK OF STRUCTURE (within 12 candles after the sweep)
  A candle CLOSES above SWING_HIGH.
Step 4: ORDER BLOCK
  OB = the last RED candle before the displacement candle.
  OB_HIGH = its high, OB_LOW = its low.
  The setup is cancelled if any later candle closes below OB_LOW, or 24 candles pass
  after the BOS without an entry.
Step 5: ENTRY TRIGGER (after the BOS), on a closed candle, all true:
  a) EMA9 > EMA21 (the crossover has happened)
  b) Pullback into the EMA zone + OB: candle low <= EMA9 x 1.0005 AND candle low <= OB_HIGH
  c) Candle closes GREEN and close > EMA9
  d) Close > VWAP
  e) Volume >= 1.0 x VOLSMA20
FILTERS (all must be true at entry, or skip):
  F1 Not flat: (EMA9 - EMA21) / close >= 0.0005 AND EMA21 now > EMA21 6 candles ago x 1.0003
  F2 Higher timeframe: 15-min EMA9 > 15-min EMA21 AND last 15-min close > 15-min EMA21
  F3 Not stretched: close <= EMA21 x 1.005
  F4 Day change: close / previous day close between 0.99 and 1.02
Enter LONG at market on the next candle's open, 2 lots.

SHORT SETUP = exact mirror:
  sweep ABOVE SWING_HIGH then close back below it; red displacement candle
  (BODY >= 1.5 x BODYAVG20, volume >= 1.2 x VOLSMA20) within 6 candles; BOS = close below
  SWING_LOW within 12 candles; OB = last GREEN candle before displacement (cancel on a close
  above OB_HIGH or after 24 candles); trigger: EMA9 < EMA21, candle high >= EMA9 x 0.9995
  AND high >= OB_LOW, red candle with close < EMA9, close < VWAP, volume >= 1.0 x VOLSMA20;
  filters: (EMA21 - EMA9)/close >= 0.0005 AND EMA21 now < EMA21 6 candles ago x 0.9997;
  15-min EMA9 < EMA21 and 15-min close < EMA21; close >= EMA21 x 0.995;
  close / previous day close between 0.98 and 1.01.
Enter SHORT at market on the next candle's open, 2 lots.

STOP LOSS (fixed at entry)
- LONG: SL = min(OB_LOW, EMA21) x 0.9997. Risk R = entry - SL.
- SHORT: SL = max(OB_HIGH, EMA21) x 1.0003. Risk R = SL - entry.
- If R < 0.1% of entry, set R = 0.1% of entry (move the SL out to that distance).
- If R > 0.6% of entry, SKIP the trade.

TARGETS AND EXITS
- Before T1: exit both lots at SL.
- T1 = 1.5R: book 1 lot, move SL of the remaining lot to entry.
- T2 (remaining lot) = buy-side liquidity = highest high of the day before entry
  (short: lowest low of the day). If it is less than 2R away, use 2R. If more than 4R away, use 4R.
- After T1, exit the remaining lot on the FIRST of: back at entry, T2, a 5-min close
  back across EMA21 (long: close < EMA21; short: close > EMA21).
- 15:10 square off.

BACKTEST SETTINGS
- Period: 01 Nov 2024 to 27 Nov 2026 (or the longest available).
- Quantity: 2 lots (lot size as on each date). Capital Rs 2,00,000, no compounding.
- Signals on candle close, fills at the next candle's open.
- SL / targets checked intrabar with candle high/low; if SL and a target are both
  touched in the same candle, assume SL first.
- Costs: Rs 20 per executed order + STT, exchange charges, GST, stamp duty (FYERS F&O).
- Slippage: 1 point per side.

RUN THESE VARIANTS (same settings) AND REPORT EACH SEPARATELY
- A: full v2 as above
- B: v2 without the order-block condition (drop "low <= OB_HIGH" / "high >= OB_LOW" and the OB cancel rule; SL = EMA21 x 0.9997 / x 1.0003)
- C: v2 without the liquidity sweep and displacement (only BOS + EMA pullback + filters)
- D: baseline v1 (EMA9/21 + VWAP pullback, no SMC steps, no F1/F2; SL = min(pullback low, VWAP) x 0.9997; T2 = 3R)

REPORT FOR EACH VARIANT
- Number of trades, trades per month, win rate
- Total net P&L (after costs), average net P&L per trade, average R per trade
- Profit factor, max drawdown (Rs and %), longest losing streak
- Longs and shorts separately (trades, win rate, avg R)
- Results for Year 1 (Nov 2024 - Oct 2025) and Year 2 (Nov 2025 - Nov 2026) separately
- How the trades ended: % SL, % T1 then cost, % T1 then EMA21 exit, % T2, % 15:10 exit
- Monthly P&L table
- The full trade list (date, time, side, entry, SL, R, exit time, exit reason, net P&L) as CSV if possible
```

---

## What to share back

For each variant A–D, share:
- the number of trades;
- average R per trade after costs;
- profit factor;
- max drawdown;
- longs vs shorts;
- **Year 1 vs Year 2**;
- the trade-list CSV, if FIA provides it.

**To beat:** the v1 backtest, which made −0.10R per trade with a profit factor of 0.82 over 406 trades in 2 years. A version only counts as better if it's positive in **both** years.
