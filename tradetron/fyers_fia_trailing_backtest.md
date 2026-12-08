# FIA prompt: v1 trailing-stop backtest (one prompt)

FIA allows only 5 prompts a day, so this one prompt does everything. It builds v1, exactly as it runs in Tradetron after the 30 Nov stop-loss fix, and backtests 6 exit rules for the second lot in a single run.
Paste the whole block. If FIA asks a follow-up question, use the answers at the bottom.

```
BACKTEST ONLY — do not place live or paper orders. Build the strategy below and run ONE
backtest with 6 exit variants (V0-V5). Everything except the exit of the 2nd lot is identical
across variants.

NAME: Nifty EMA VWAP Pullback v1 - trailing test

INSTRUMENT AND DATA
- NIFTY 50 index futures, current (near) month, NSE F&O, continuous contract rolled at expiry.
- 5-minute candles. All indicators use this futures contract (price, VWAP, volume).
- Warm up indicators with at least 2 previous days of 5-min data.
- Period: 01 Nov 2024 to 27 Nov 2026 (or the longest available).

INDICATORS (5-min)
- EMA9, EMA21 of close
- VWAP: intraday, resets every day
- VOLSMA20: 20-candle simple average of volume
- PDC: previous trading day's close of the futures

ENTRY (checked on each closed 5-min candle; "candle" = the candle that just closed)
- Only between 09:45 and 14:00. Max 1 trade per day; no new entry once a trade was taken today.
LONG if ALL true:
  1 EMA9 > EMA21
  2 EMA9 > EMA9 of 2 candles earlier AND EMA21 > EMA21 of 2 candles earlier
  3 close > VWAP
  4 low <= EMA9 x 1.0005
  5 close > EMA9 AND close > open
  6 volume >= 1.2 x VOLSMA20
  7 close / PDC between 1.001 and 1.02
  8 close / min(low, VWAP) <= 1.0057
SHORT if ALL true:
  1 EMA9 < EMA21
  2 EMA9 < EMA9 of 2 candles earlier AND EMA21 < EMA21 of 2 candles earlier
  3 close < VWAP
  4 high >= EMA9 x 0.9995
  5 close < EMA9 AND close < open
  6 volume >= 1.2 x VOLSMA20
  7 close / PDC between 0.98 and 0.999
  8 max(high, VWAP) / close <= 1.0057
Fill: market order at the NEXT candle's open. Quantity 2 lots.

STOP AND R (fixed at entry, from the signal candle)
- LONG  SL = min( min(low, VWAP) x 0.9997 , close x 0.999 )
- SHORT SL = max( max(high, VWAP) x 1.0003 , close x 1.001 )
- R = |entry - SL| (in points)
- The stop is active from the moment of entry.

FIRST LOT AND T1 (same in all variants)
- Before T1: if price hits SL, exit BOTH lots at SL.
- T1 = entry + 1.5R (short: entry - 1.5R): exit 1 lot at T1, move the stop of the 2nd lot to entry.

SECOND LOT EXIT — run these 6 variants separately. In every variant the 2nd lot also exits
at the stop at entry (cost), at T2 = entry + 3R (short: entry - 3R) except where stated,
and at 15:10 at the latest.
- V0 (current): exit when a 5-min candle CLOSES back across EMA21 (long: close < EMA21;
  short: close > EMA21).
- V1: trailing stop 0.5R behind the best price reached after T1 (long: highest high - 0.5R;
  short: lowest low + 0.5R). No EMA21 exit.
- V2: trailing stop 1R behind the best price reached after T1. No EMA21 exit.
- V3: no trailing and no EMA21 exit — only cost stop, T2 (3R) or 15:10.
- V4: keep the stop at entry until price reaches 2R; from then trail 1R behind the best
  price. No EMA21 exit.
- V5: exit when a 5-min candle CLOSES back across EMA9 (long: close < EMA9;
  short: close > EMA9).
Trailing stops only move in the profitable direction and never below entry (long) /
above entry (short).

SQUARE OFF: everything at 15:10.

BACKTEST RULES
- Signals on candle close, entries at the next candle's open.
- Stops, targets and trailing stops are checked intrabar with candle high/low. The trailing
  stop uses the best price up to the PREVIOUS candle (no look-ahead within a candle).
  If a stop and a target are both touched in the same candle, assume the stop first.
- Lot size as on each date (65 now). Capital Rs 2,00,000, no compounding.
- Costs: Rs 20 per executed order + STT, exchange charges, GST, stamp duty (FYERS F&O).
- Slippage: 1 point per side on every fill.

REPORT — one table with one row per variant (V0-V5):
- trades, win rate, total net P&L, average net P&L per trade, average R per trade (net),
  profit factor, max drawdown (Rs), longest losing streak
- for trades that reached T1: average MFE of the 2nd lot in R (best move after entry),
  average R actually captured by the 2nd lot, and average R given back (MFE - captured)
- Year 1 (Nov 2024 - Oct 2025) and Year 2 (Nov 2025 - Nov 2026) net P&L separately
- longs vs shorts net P&L
Also give for V0 only: % of trades ending at SL, at T1-then-cost, at T1-then-exit rule,
at T2, at 15:10. And the full V0 trade list as CSV if possible.
```

---

## If FIA asks follow-up questions

| FIA asks | Answer |
|---|---|
| Direction | Both long and short; max 1 trade per day |
| Timeframe | 5-minute, on NIFTY current-month futures |
| Instrument | NIFTY 50 futures, near month, rolled at expiry; 2 lots |
| Trigger | On every 5-min candle close, 09:45–14:00 for entries; exits on live price / candle high-low; 15:10 square off |
| Schedule | Daily, Mon–Fri trading days, 09:15–15:10 |
| Can't run 6 variants in one go | Run V0, V2 and V4 first (the three that matter most); V1, V3 and V5 another day |

## What to share back

Share the one-table report. The main comparison is **average R per trade (net)** and **max drawdown**, for V0 against V1–V5, plus whether the winning variant is positive in **both** years.
