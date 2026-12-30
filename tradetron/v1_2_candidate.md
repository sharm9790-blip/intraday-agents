# Nifty EMA VWAP Pullback v1.2: candidate (NOT built, NOT deployed)

Status on 15 Dec 2026: **parked.** It's a candidate for a possible second paper test. The Tradetron Hybrid v1.1 (template 999653006, SID 1000181082) keeps running unchanged.

## The one change from v1.1: wait for confirmation

After a v1.1 signal candle, do **not** enter at the next open. Instead:
- **Long:** enter only if price breaks **above the signal candle's high** within the next **3** 5-min candles (a buy-stop at that high).
- **Short:** enter only if price breaks **below the signal candle's low** within the next 3 candles (a sell-stop at that low).
- If there's no break in 3 candles, or price reaches the stop area first: **skip the trade.**

Everything else is identical to v1.1:
- the 18 entry conditions;
- the stop beyond the pullback candle or VWAP;
- half booked at 1.5R with the stop moved to cost, then the runner exits on an EMA 21 close or at 3R;
- 15:10 square-off, 1 trade a day.

## Backtest (NIFTYBEES 5-min, 22 Oct 2024 – 14 Dec 2026, 0.04% costs per trade)

| | v1.1 Hybrid (live paper) | v1.2 candidate |
|---|---|---|
| Trades | 248 | 207 |
| Win rate | 54% | 54% |
| Avg per trade | +0.078R | +0.085R |
| Total | +19.3R | +17.6R |
| Profit factor | 1.18 | 1.22 |
| Max drawdown | −14.1R | **−8.3R** |
| Year 1 / Year 2 | +2.1R / +17.2R | −1.3R / +18.9R |
| Longs / shorts | +6.0R / +13.4R | +3.1R / +14.5R |
| "Bad entries" (lost, never +0.5R) | 28.6% | 26.1% |

**Read:** a smoother ride (drawdown −8.3R against −14.1R) with about the same profit. It does **not** fix the bad entries, and Year 1 is slightly negative. Treat it as a paper-test candidate only.

Code: `research/hybrid_fix.py` (option `confirm=3`). Full comparison: `research/strategy_comparison_2026-12-15.md`.
