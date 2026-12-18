# Strategy Spec — Nifty Short Straddle 0920 Combined SL 25
## METADATA
| Field | Value |
|---|---|
| Strategy name | Nifty Short Straddle 0920 Combined SL 25 |
| Default underlying | NIFTY 50 |
| Description | At 09:20 sell 1 lot Nifty ATM CE and 1 lot ATM PE of the current weekly expiry (same strike, intraday MIS). Combined stop loss: if the live premium of the two sold options together rises to 1.25 times the premium collected, both are bought back. Otherwise both are squared off at 15:10. One straddle a day. Naked short options - backtest and paper first; live needs roughly 1-1.5 lakh margin per lot. |
| Price execution | Market Price |
| Exit shorts first | Yes |
| Reactivation minutes | 2 |
## INIT VARS
| Name | Type | Default expression | Notes |
|---|---|---|---|
| entered | number | `Number(1)` | 1 = straddle not sold yet today |
## UNIVERSAL EXIT (OR-joined)
- (group, AND-joined)
  - `Get Runtime Number("entered")` `>=` `Number(2)`
  - `Math Operation(LTP(Traded Instrument Name('Entry','instrument','NIFTY 50',1,1,1)), LTP(Traded Instrument Name('Entry','instrument','NIFTY 50',1,1,2)), '+')` `>=` `Math Operation(Math Operation(Traded Instrument('Entry','price','NIFTY 50',1,1,1), Traded Instrument('Entry','price','NIFTY 50',1,1,2), '+'), Number(1.25), '*')`
- `Time(NSE)` `>=` `Number(1510)`
## SETS
### Set 1: Straddle
#### Identity
| Field | Value |
|---|---|
| Set name | Straddle |
| Underlying | NIFTY 50 |
#### Entry condition (AND-joined)
- `Time(NSE)` `>=` `Number(920)`
- `Time(NSE)` `<=` `Number(925)`
- `Get Runtime Number("entered")` `==` `Number(1)`
#### Legs
| # | Buy/Sell | Underlying | Type | Expiry | Strike | Qty | Product |
|---|---|---|---|---|---|---|---|
| 1 | S | NIFTY 50 | CE | Current Week | `ATM SPOT("NIFTY 50", 0)` | 1 | MIS |
| 2 | S | NIFTY 50 | PE | Current Week | `ATM SPOT("NIFTY 50", 0)` | 1 | MIS |
#### Set Runtime Vars written on entry
| Name | Type | Value expression |
|---|---|---|
| entered | number | `Number(2)` |
