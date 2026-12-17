# Options algo research (17 Dec 2026): the model is too sensitive to trust

Scripts: research/options_algos.py and research/options_sim.py.
- **Data:** NIFTYBEES 5-min scaled to Nifty, 22 Oct 2024 – 14 Dec 2026.
- **Pricing:** Black-Scholes, IV = the previous day's India VIX.
- **Expiry:** weekly (Thursday, then Tuesday from Sep 2025).
- **Size and costs:** 1 lot per leg; 1 point slippage per side, ₹20 a order, 0.1% STT.

## The decay clock decides the answer

| Model clock | Current options strategy (Hybrid + Quiet, buying ATM, 2 lots) | 09:20 short straddle (30% SL per leg, 1 lot) |
|---|---|---|
| Calendar clock (decay spread over nights and weekends) | **+₹2,65,874**, max DD −₹39k | −₹4,12,144, max DD −₹4.2 lakh |
| Trading clock (decay only in market hours) | **−₹2,93,454**, max DD −₹3.6 lakh | +₹7,36,314, max DD −₹40k |

Real Nifty weekly options sit somewhere in between: part of each day's decay happens overnight and at the open gap.
**Neither number can be trusted.** Option results from this model swing by ₹5–10 lakh on one assumption.

## Trading-clock results (shown only for completeness; optimistic for selling)

| Strategy (1 lot per leg) | Trades | Win% | Net | Max DD |
|---|---|---|---|---|
| Short straddle 09:20, 30% SL per leg | 528 | 77 | +₹7.36 lakh | −₹39.6k |
| Short straddle 09:20, 50% SL per leg | 528 | 85 | +₹9.19 lakh | −₹34.2k |
| Short straddle 09:20, 25% combined SL | 528 | 83 | +₹10.06 lakh | −₹24.5k |
| Short strangle ±150, 50% SL per leg | 528 | 82 | +₹5.86 lakh | −₹17.0k |
| Expiry-day short straddle, 30% SL | 103 | 79 | +₹2.51 lakh | −₹7.6k |
| Iron condor 100/300 | 528 | 43 | +₹0.95 lakh | −₹25.3k |
| Quiet-day long straddle | 104 | 17 | −₹2.67 lakh | −₹2.67 lakh |
| Current option-buying strategy (per lot) | 287 | 39 | −₹1.47 lakh | −₹1.78 lakh |

The calendar-clock run gives the opposite ranking: every selling strategy loses and the option buying makes money.

## Conclusion

- Option strategies can't be ranked or merged reliably with modelled prices.
- **The only trustworthy test is real historical option prices:**
  - Tradetron's backtest, at ₹20 a run;
  - or the live paper deployment, SID 1000292286.
- **The futures results don't depend on this model.** Futures P&L follows the Nifty price directly.
