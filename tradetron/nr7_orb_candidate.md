# Nifty NR7 Opening-Range Breakout: candidate (NOT built, NOT deployed)

Found on 15 Dec 2026 (research/strats2.py, research/nr_robust.py). A paper-test candidate.

## Rules
1. **Setup day:** yesterday's Nifty range (high − low) was the **smallest of the last 7 days** (NR7). Otherwise no trade today.
2. **Opening range:** the high and low of the first 30 minutes (09:15–09:45, six 5-min candles).
3. **Entry:** the first 5-min candle that **closes above the range high → BUY**, or **below the range low → SELL**, between 09:45 and 12:00. Fill at the next candle's open. One trade a day.
4. **Stop:** the other side of the opening range. Skip the trade if that's more than 0.8% away.
5. **Target:** 2R. Otherwise exit at **15:10**.

## Backtest (NIFTYBEES 5-min, 22 Oct 2024 – 14 Dec 2026, 0.04% costs)
- **Results:** 47 trades, 64% win, +0.161R a trade, **+7.6R**, profit factor 1.58, max drawdown **−2.8R**.
- **Both years:** Year 1 +3.5R, Year 2 +4.0R.
- **Both sides:** longs +3.0R, shorts +4.6R.
- **Rupees:** about +₹7,600 at ₹1,000 risk per trade.
- **Robustness:**
  - NR6–NR10 all positive; the 15-min opening range is even better (+11.4R).
  - Every target from 1R to 3R is positive.
  - The same breakout on non-NR7 days loses −39.9R, so the narrow-day filter is the edge.
- **With the Hybrid:** +26.9R combined, max drawdown −11.0R, both years positive.

## Caveats
- **Few trades:** about 2 a month. The uncertainty is large, and a few unlucky trades can erase the edge.
- **Data:** tested on Nifty ETF data, not futures.

## Update 15 Dec: broader version, "Quiet-day breakout"
- **Quiet day:** NR7 **or** inside day (yesterday's high and low both inside the day before's).
- **Opening range:** **15 minutes** (09:15–09:30).
- **Exits:** stop at the other side of the range, 2R target, 15:10 exit.
- **Backtest:** 81 trades, 58% win, +0.158R a trade, **+12.8R**, profit factor 1.45, max drawdown **−3.4R**, Year 1 +6.5R / Year 2 +6.3R.
- **Why it's preferred:** the most even split between the two years of anything tested so far, and about 3 trades a month instead of 2.
