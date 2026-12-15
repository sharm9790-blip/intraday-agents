# Strategy Spec — Nifty Hybrid + Quiet-Day Breakout v1 Options
## METADATA
| Field | Value |
|---|---|
| Strategy name | Nifty Hybrid + Quiet-Day Breakout v1 Options |
| Description | OPTIONS version of the Nifty Hybrid + Quiet-Day Breakout v1: identical signals, stops and targets measured on the Nifty current-month FUTURES price, but each trade BUYS 2 lots of the weekly ATM option instead of futures - a long signal buys the ATM CE, a short signal buys the ATM PE. Hybrid sets 1-2 book 1 lot at 1.5R (on the futures move) and exit the rest on an EMA 21 close, at 3R or back at the entry level; quiet-day sets 3-6 (NR7 or inside day, 15-min opening-range breakout 09:35-12:00) exit at the other side of the range or 2R. One Hybrid and one breakout trade a day at most; everything squared off at 15:10. Loss per trade is capped at the premium paid. For backtest and paper only. |
| Price execution | Market Price |
| Exit shorts first | Yes |
| Reactivation minutes | 2 |

## INIT VARS
| Name | Type | Default expression | Notes |
|---|---|---|---|
| H_flag | number | `Number(1)` | 1 = no Hybrid trade yet today |
| Q_flag | number | `Number(1)` | 1 = no quiet-day breakout trade yet today |

## UNIVERSAL EXIT
- `Time(NSE)` `>=` `Number(1510)`
## SETS
### Set 1: EMA VWAP long
#### Identity
| Field | Value |
|---|---|
| Set name | EMA VWAP long |
| Underlying | NIFTY 50 |
#### Entry condition (AND-joined)
- `Time(NSE)` `>=` `Number(945)`
- `Time(NSE)` `<=` `Number(1400)`
- `Get Runtime Number("H_flag")` `==` `Number(1)`
- `Position(Volume series(Instrument Name("NFO,NIFTY 50,Current Month,,,,"),'5m','All'),-1)` `>=` `Math Operation(Position(SMA(Volume series(Instrument Name("NFO,NIFTY 50,Current Month,,,,"),'5m','All'),20),-1), Number(1.2), '*')`
- `Position(EMA(CLOSE(Symbol(Instrument Name("NFO,NIFTY 50,Current Month,,,,"),'5m','All')),9),-1)` `>` `Position(EMA(CLOSE(Symbol(Instrument Name("NFO,NIFTY 50,Current Month,,,,"),'5m','All')),21),-1)`
- `Position(EMA(CLOSE(Symbol(Instrument Name("NFO,NIFTY 50,Current Month,,,,"),'5m','All')),9),-1)` `>` `Position(EMA(CLOSE(Symbol(Instrument Name("NFO,NIFTY 50,Current Month,,,,"),'5m','All')),9),-3)`
- `Position(EMA(CLOSE(Symbol(Instrument Name("NFO,NIFTY 50,Current Month,,,,"),'5m','All')),21),-1)` `>` `Position(EMA(CLOSE(Symbol(Instrument Name("NFO,NIFTY 50,Current Month,,,,"),'5m','All')),21),-3)`
- `Position(CLOSE(Symbol(Instrument Name("NFO,NIFTY 50,Current Month,,,,"),'5m','All')),-1)` `>` `Position(VWAP Series(Instrument Name("NFO,NIFTY 50,Current Month,,,,"),'5m'),-1)`
- `Position(LOW(Symbol(Instrument Name("NFO,NIFTY 50,Current Month,,,,"),'5m','All')),-1)` `<=` `Math Operation(Position(EMA(CLOSE(Symbol(Instrument Name("NFO,NIFTY 50,Current Month,,,,"),'5m','All')),9),-1), Number(1.0005), '*')`
- `Position(CLOSE(Symbol(Instrument Name("NFO,NIFTY 50,Current Month,,,,"),'5m','All')),-1)` `>` `Position(EMA(CLOSE(Symbol(Instrument Name("NFO,NIFTY 50,Current Month,,,,"),'5m','All')),9),-1)`
- `Position(CLOSE(Symbol(Instrument Name("NFO,NIFTY 50,Current Month,,,,"),'5m','All')),-1)` `>` `Position(OPEN(Symbol(Instrument Name("NFO,NIFTY 50,Current Month,,,,"),'5m','All')),-1)`
- `Math Operation(Position(CLOSE(Symbol(Instrument Name("NFO,NIFTY 50,Current Month,,,,"),'5m','All')),-1), Position(CLOSE(Symbol(Instrument Name("NFO,NIFTY 50,Current Month,,,,"),'day','All')),-1), '/')` `>=` `Number(1.004)`
- `Math Operation(Position(CLOSE(Symbol(Instrument Name("NFO,NIFTY 50,Current Month,,,,"),'5m','All')),-1), Position(CLOSE(Symbol(Instrument Name("NFO,NIFTY 50,Current Month,,,,"),'day','All')),-1), '/')` `<=` `Number(1.02)`
- `Math Operation(Position(CLOSE(Symbol(Instrument Name("NFO,NIFTY 50,Current Month,,,,"),'5m','All')),-1), Min(Position(LOW(Symbol(Instrument Name("NFO,NIFTY 50,Current Month,,,,"),'5m','All')),-1), Position(VWAP Series(Instrument Name("NFO,NIFTY 50,Current Month,,,,"),'5m'),-1)), '/')` `<=` `Number(1.0057)`
- `Position(CLOSE(Symbol(Instrument Name("NFO,NIFTY 50,Current Month,,,,"),'5m','All')),-1)` `<=` `Math Operation(Position(EMA(CLOSE(Symbol(Instrument Name("NFO,NIFTY 50,Current Month,,,,"),'5m','All')),21),-1), Number(1.003), '*')`
- `Position(EMA(CLOSE(Symbol(Instrument Name("NFO,NIFTY 50,Current Month,,,,"),'5m','All')),9),-1)` `>=` `Math Operation(Position(EMA(CLOSE(Symbol(Instrument Name("NFO,NIFTY 50,Current Month,,,,"),'5m','All')),21),-1), Number(1.0005), '*')`
- `Position(EMA(CLOSE(Symbol(Instrument Name("NFO,NIFTY 50,Current Month,,,,"),'15m','All')),9),-1)` `>` `Position(EMA(CLOSE(Symbol(Instrument Name("NFO,NIFTY 50,Current Month,,,,"),'15m','All')),21),-1)`
- `Position(CLOSE(Symbol(Instrument Name("NFO,NIFTY 50,Current Month,,,,"),'15m','All')),-1)` `>` `Position(EMA(CLOSE(Symbol(Instrument Name("NFO,NIFTY 50,Current Month,,,,"),'15m','All')),21),-1)`
#### Legs
| # | Buy/Sell | Underlying | Type | Expiry | Strike | Qty | Product |
|---|---|---|---|---|---|---|---|
| 1 | B | NIFTY 50 | CE | Current Week | `ATM SPOT("NIFTY 50", 0)` | 2 | MIS |
#### Set Runtime Vars written on entry
| Name | Type | Value expression |
|---|---|---|
| E1 | number | `LTP(Instrument Name("NFO,NIFTY 50,Current Month,,,,"))` |
| H_flag | number | `Number(2)` |
| L_t1 | number | `Number(0)` |
| L_sl | number | `Min(Math Operation(Min(Position(LOW(Symbol(Instrument Name("NFO,NIFTY 50,Current Month,,,,"),'5m','All')),-1), Position(VWAP Series(Instrument Name("NFO,NIFTY 50,Current Month,,,,"),'5m'),-1)), Number(0.9997), '*'), Math Operation(Position(CLOSE(Symbol(Instrument Name("NFO,NIFTY 50,Current Month,,,,"),'5m','All')),-1), Number(0.999), '*'))` |
#### Exit condition (OR-joined)
- (group, AND-joined)
  - `Get Runtime Number("L_t1")` `<` `Number(1)`
  - `LTP(Instrument Name("NFO,NIFTY 50,Current Month,,,,"))` `<=` `Get Runtime Number("L_sl")`
- (group, AND-joined)
  - `Get Runtime Number("L_t1")` `>=` `Number(1)`
  - `LTP(Instrument Name("NFO,NIFTY 50,Current Month,,,,"))` `<=` `Get Runtime Number("E1")`
- (group, AND-joined)
  - `Get Runtime Number("L_t1")` `>=` `Number(1)`
  - `LTP(Instrument Name("NFO,NIFTY 50,Current Month,,,,"))` `>=` `Math Operation(Get Runtime Number("E1"), Math Operation(Math Operation(Get Runtime Number("E1"), Get Runtime Number("L_sl"), '-'), Number(3), '*'), '+')`
- (group, AND-joined)
  - `Get Runtime Number("L_t1")` `>=` `Number(1)`
  - `Position(CLOSE(Symbol(Instrument Name("NFO,NIFTY 50,Current Month,,,,"),'5m','All')),-1)` `<` `Position(EMA(CLOSE(Symbol(Instrument Name("NFO,NIFTY 50,Current Month,,,,"),'5m','All')),21),-1)`
#### Repair conditions
##### Repair 1: Book half at T1 (1.5R)
| Field | Value |
|---|---|
| Type | Repair Once |
| Sub-type | None |
###### Condition
- `LTP(Instrument Name("NFO,NIFTY 50,Current Month,,,,"))` `>=` `Math Operation(Get Runtime Number("E1"), Math Operation(Math Operation(Get Runtime Number("E1"), Get Runtime Number("L_sl"), '-'), Number(1.5), '*'), '+')`
###### Positions
| # | Buy/Sell | Underlying | Type | Expiry | Strike | Qty | Product |
|---|---|---|---|---|---|---|---|
| 1 | S | NIFTY 50 | CE | `Traded Instrument Name('Entry','expiry','NIFTY 50',1,1,1)` | `Traded Instrument('Entry','strike','NIFTY 50',1,1,1)` | 1 | MIS |
###### Runtime Vars
| Name | Type | Value expression |
|---|---|---|
| L_t1 | number | `Number(1)` |
### Set 2: EMA VWAP short
#### Identity
| Field | Value |
|---|---|
| Set name | EMA VWAP short |
| Underlying | NIFTY 50 |
#### Entry condition (AND-joined)
- `Time(NSE)` `>=` `Number(945)`
- `Time(NSE)` `<=` `Number(1400)`
- `Get Runtime Number("H_flag")` `==` `Number(1)`
- `Position(Volume series(Instrument Name("NFO,NIFTY 50,Current Month,,,,"),'5m','All'),-1)` `>=` `Math Operation(Position(SMA(Volume series(Instrument Name("NFO,NIFTY 50,Current Month,,,,"),'5m','All'),20),-1), Number(1.2), '*')`
- `Position(EMA(CLOSE(Symbol(Instrument Name("NFO,NIFTY 50,Current Month,,,,"),'5m','All')),9),-1)` `<` `Position(EMA(CLOSE(Symbol(Instrument Name("NFO,NIFTY 50,Current Month,,,,"),'5m','All')),21),-1)`
- `Position(EMA(CLOSE(Symbol(Instrument Name("NFO,NIFTY 50,Current Month,,,,"),'5m','All')),9),-1)` `<` `Position(EMA(CLOSE(Symbol(Instrument Name("NFO,NIFTY 50,Current Month,,,,"),'5m','All')),9),-3)`
- `Position(EMA(CLOSE(Symbol(Instrument Name("NFO,NIFTY 50,Current Month,,,,"),'5m','All')),21),-1)` `<` `Position(EMA(CLOSE(Symbol(Instrument Name("NFO,NIFTY 50,Current Month,,,,"),'5m','All')),21),-3)`
- `Position(CLOSE(Symbol(Instrument Name("NFO,NIFTY 50,Current Month,,,,"),'5m','All')),-1)` `<` `Position(VWAP Series(Instrument Name("NFO,NIFTY 50,Current Month,,,,"),'5m'),-1)`
- `Position(HIGH(Symbol(Instrument Name("NFO,NIFTY 50,Current Month,,,,"),'5m','All')),-1)` `>=` `Math Operation(Position(EMA(CLOSE(Symbol(Instrument Name("NFO,NIFTY 50,Current Month,,,,"),'5m','All')),9),-1), Number(0.9995), '*')`
- `Position(CLOSE(Symbol(Instrument Name("NFO,NIFTY 50,Current Month,,,,"),'5m','All')),-1)` `<` `Position(EMA(CLOSE(Symbol(Instrument Name("NFO,NIFTY 50,Current Month,,,,"),'5m','All')),9),-1)`
- `Position(CLOSE(Symbol(Instrument Name("NFO,NIFTY 50,Current Month,,,,"),'5m','All')),-1)` `<` `Position(OPEN(Symbol(Instrument Name("NFO,NIFTY 50,Current Month,,,,"),'5m','All')),-1)`
- `Math Operation(Position(CLOSE(Symbol(Instrument Name("NFO,NIFTY 50,Current Month,,,,"),'5m','All')),-1), Position(CLOSE(Symbol(Instrument Name("NFO,NIFTY 50,Current Month,,,,"),'day','All')),-1), '/')` `<=` `Number(0.999)`
- `Math Operation(Position(CLOSE(Symbol(Instrument Name("NFO,NIFTY 50,Current Month,,,,"),'5m','All')),-1), Position(CLOSE(Symbol(Instrument Name("NFO,NIFTY 50,Current Month,,,,"),'day','All')),-1), '/')` `>=` `Number(0.98)`
- `Math Operation(Max(Position(HIGH(Symbol(Instrument Name("NFO,NIFTY 50,Current Month,,,,"),'5m','All')),-1), Position(VWAP Series(Instrument Name("NFO,NIFTY 50,Current Month,,,,"),'5m'),-1)), Position(CLOSE(Symbol(Instrument Name("NFO,NIFTY 50,Current Month,,,,"),'5m','All')),-1), '/')` `<=` `Number(1.0057)`
- `Position(CLOSE(Symbol(Instrument Name("NFO,NIFTY 50,Current Month,,,,"),'5m','All')),-1)` `>=` `Math Operation(Position(EMA(CLOSE(Symbol(Instrument Name("NFO,NIFTY 50,Current Month,,,,"),'5m','All')),21),-1), Number(0.997), '*')`
- `Position(EMA(CLOSE(Symbol(Instrument Name("NFO,NIFTY 50,Current Month,,,,"),'5m','All')),9),-1)` `<=` `Math Operation(Position(EMA(CLOSE(Symbol(Instrument Name("NFO,NIFTY 50,Current Month,,,,"),'5m','All')),21),-1), Number(0.9995), '*')`
- `Position(EMA(CLOSE(Symbol(Instrument Name("NFO,NIFTY 50,Current Month,,,,"),'15m','All')),9),-1)` `<` `Position(EMA(CLOSE(Symbol(Instrument Name("NFO,NIFTY 50,Current Month,,,,"),'15m','All')),21),-1)`
- `Position(CLOSE(Symbol(Instrument Name("NFO,NIFTY 50,Current Month,,,,"),'15m','All')),-1)` `<` `Position(EMA(CLOSE(Symbol(Instrument Name("NFO,NIFTY 50,Current Month,,,,"),'15m','All')),21),-1)`
#### Legs
| # | Buy/Sell | Underlying | Type | Expiry | Strike | Qty | Product |
|---|---|---|---|---|---|---|---|
| 1 | B | NIFTY 50 | PE | Current Week | `ATM SPOT("NIFTY 50", 0)` | 2 | MIS |
#### Set Runtime Vars written on entry
| Name | Type | Value expression |
|---|---|---|
| E2 | number | `LTP(Instrument Name("NFO,NIFTY 50,Current Month,,,,"))` |
| H_flag | number | `Number(2)` |
| S_t1 | number | `Number(0)` |
| S_sl | number | `Max(Math Operation(Max(Position(HIGH(Symbol(Instrument Name("NFO,NIFTY 50,Current Month,,,,"),'5m','All')),-1), Position(VWAP Series(Instrument Name("NFO,NIFTY 50,Current Month,,,,"),'5m'),-1)), Number(1.0003), '*'), Math Operation(Position(CLOSE(Symbol(Instrument Name("NFO,NIFTY 50,Current Month,,,,"),'5m','All')),-1), Number(1.001), '*'))` |
#### Exit condition (OR-joined)
- (group, AND-joined)
  - `Get Runtime Number("S_t1")` `<` `Number(1)`
  - `LTP(Instrument Name("NFO,NIFTY 50,Current Month,,,,"))` `>=` `Get Runtime Number("S_sl")`
- (group, AND-joined)
  - `Get Runtime Number("S_t1")` `>=` `Number(1)`
  - `LTP(Instrument Name("NFO,NIFTY 50,Current Month,,,,"))` `>=` `Get Runtime Number("E2")`
- (group, AND-joined)
  - `Get Runtime Number("S_t1")` `>=` `Number(1)`
  - `LTP(Instrument Name("NFO,NIFTY 50,Current Month,,,,"))` `<=` `Math Operation(Get Runtime Number("E2"), Math Operation(Math Operation(Get Runtime Number("E2"), Get Runtime Number("S_sl"), '-'), Number(3), '*'), '+')`
- (group, AND-joined)
  - `Get Runtime Number("S_t1")` `>=` `Number(1)`
  - `Position(CLOSE(Symbol(Instrument Name("NFO,NIFTY 50,Current Month,,,,"),'5m','All')),-1)` `>` `Position(EMA(CLOSE(Symbol(Instrument Name("NFO,NIFTY 50,Current Month,,,,"),'5m','All')),21),-1)`
#### Repair conditions
##### Repair 1: Book half at T1 (1.5R)
| Field | Value |
|---|---|
| Type | Repair Once |
| Sub-type | None |
###### Condition
- `LTP(Instrument Name("NFO,NIFTY 50,Current Month,,,,"))` `<=` `Math Operation(Get Runtime Number("E2"), Math Operation(Math Operation(Get Runtime Number("E2"), Get Runtime Number("S_sl"), '-'), Number(1.5), '*'), '+')`
###### Positions
| # | Buy/Sell | Underlying | Type | Expiry | Strike | Qty | Product |
|---|---|---|---|---|---|---|---|
| 1 | S | NIFTY 50 | PE | `Traded Instrument Name('Entry','expiry','NIFTY 50',2,1,1)` | `Traded Instrument('Entry','strike','NIFTY 50',2,1,1)` | 1 | MIS |
###### Runtime Vars
| Name | Type | Value expression |
|---|---|---|
| S_t1 | number | `Number(1)` |
### Set 3: Quiet NR7 long
#### Identity
| Field | Value |
|---|---|
| Set name | Quiet NR7 long |
| Underlying | NIFTY 50 |
#### Entry condition (AND-joined)
- `Time(NSE)` `>=` `Number(935)`
- `Time(NSE)` `<=` `Number(1200)`
- `Get Runtime Number("Q_flag")` `==` `Number(1)`
- `Position(CLOSE(Symbol(Instrument Name("NFO,NIFTY 50,Current Month,,,,"),'5m','All')),-1)` `>` `ORB(Instrument Name("NFO,NIFTY 50,Current Month,,,,"), 'High', '09:15', '09:29')`
- `Math Operation(Position(CLOSE(Symbol(Instrument Name("NFO,NIFTY 50,Current Month,,,,"),'5m','All')),-1), ORB(Instrument Name("NFO,NIFTY 50,Current Month,,,,"), 'Low', '09:15', '09:29'), '/')` `<=` `Number(1.008)`
- `Math Operation(Position(HIGH(Symbol(Instrument Name("NFO,NIFTY 50,Current Month,,,,"),'day','All')),-1), Position(LOW(Symbol(Instrument Name("NFO,NIFTY 50,Current Month,,,,"),'day','All')),-1), '-')` `<=` `Math Operation(Position(HIGH(Symbol(Instrument Name("NFO,NIFTY 50,Current Month,,,,"),'day','All')),-2), Position(LOW(Symbol(Instrument Name("NFO,NIFTY 50,Current Month,,,,"),'day','All')),-2), '-')`
- `Math Operation(Position(HIGH(Symbol(Instrument Name("NFO,NIFTY 50,Current Month,,,,"),'day','All')),-1), Position(LOW(Symbol(Instrument Name("NFO,NIFTY 50,Current Month,,,,"),'day','All')),-1), '-')` `<=` `Math Operation(Position(HIGH(Symbol(Instrument Name("NFO,NIFTY 50,Current Month,,,,"),'day','All')),-3), Position(LOW(Symbol(Instrument Name("NFO,NIFTY 50,Current Month,,,,"),'day','All')),-3), '-')`
- `Math Operation(Position(HIGH(Symbol(Instrument Name("NFO,NIFTY 50,Current Month,,,,"),'day','All')),-1), Position(LOW(Symbol(Instrument Name("NFO,NIFTY 50,Current Month,,,,"),'day','All')),-1), '-')` `<=` `Math Operation(Position(HIGH(Symbol(Instrument Name("NFO,NIFTY 50,Current Month,,,,"),'day','All')),-4), Position(LOW(Symbol(Instrument Name("NFO,NIFTY 50,Current Month,,,,"),'day','All')),-4), '-')`
- `Math Operation(Position(HIGH(Symbol(Instrument Name("NFO,NIFTY 50,Current Month,,,,"),'day','All')),-1), Position(LOW(Symbol(Instrument Name("NFO,NIFTY 50,Current Month,,,,"),'day','All')),-1), '-')` `<=` `Math Operation(Position(HIGH(Symbol(Instrument Name("NFO,NIFTY 50,Current Month,,,,"),'day','All')),-5), Position(LOW(Symbol(Instrument Name("NFO,NIFTY 50,Current Month,,,,"),'day','All')),-5), '-')`
- `Math Operation(Position(HIGH(Symbol(Instrument Name("NFO,NIFTY 50,Current Month,,,,"),'day','All')),-1), Position(LOW(Symbol(Instrument Name("NFO,NIFTY 50,Current Month,,,,"),'day','All')),-1), '-')` `<=` `Math Operation(Position(HIGH(Symbol(Instrument Name("NFO,NIFTY 50,Current Month,,,,"),'day','All')),-6), Position(LOW(Symbol(Instrument Name("NFO,NIFTY 50,Current Month,,,,"),'day','All')),-6), '-')`
- `Math Operation(Position(HIGH(Symbol(Instrument Name("NFO,NIFTY 50,Current Month,,,,"),'day','All')),-1), Position(LOW(Symbol(Instrument Name("NFO,NIFTY 50,Current Month,,,,"),'day','All')),-1), '-')` `<=` `Math Operation(Position(HIGH(Symbol(Instrument Name("NFO,NIFTY 50,Current Month,,,,"),'day','All')),-7), Position(LOW(Symbol(Instrument Name("NFO,NIFTY 50,Current Month,,,,"),'day','All')),-7), '-')`
#### Legs
| # | Buy/Sell | Underlying | Type | Expiry | Strike | Qty | Product |
|---|---|---|---|---|---|---|---|
| 1 | B | NIFTY 50 | CE | Current Week | `ATM SPOT("NIFTY 50", 0)` | 2 | MIS |
#### Set Runtime Vars written on entry
| Name | Type | Value expression |
|---|---|---|
| E3 | number | `LTP(Instrument Name("NFO,NIFTY 50,Current Month,,,,"))` |
| Q_flag | number | `Number(2)` |
| QL_sl | number | `ORB(Instrument Name("NFO,NIFTY 50,Current Month,,,,"), 'Low', '09:15', '09:29')` |
#### Exit condition (OR-joined)
- `LTP(Instrument Name("NFO,NIFTY 50,Current Month,,,,"))` `<=` `Get Runtime Number("QL_sl")`
- `LTP(Instrument Name("NFO,NIFTY 50,Current Month,,,,"))` `>=` `Math Operation(Get Runtime Number("E3"), Math Operation(Math Operation(Get Runtime Number("E3"), Get Runtime Number("QL_sl"), '-'), Number(2), '*'), '+')`
### Set 4: Quiet NR7 short
#### Identity
| Field | Value |
|---|---|
| Set name | Quiet NR7 short |
| Underlying | NIFTY 50 |
#### Entry condition (AND-joined)
- `Time(NSE)` `>=` `Number(935)`
- `Time(NSE)` `<=` `Number(1200)`
- `Get Runtime Number("Q_flag")` `==` `Number(1)`
- `Position(CLOSE(Symbol(Instrument Name("NFO,NIFTY 50,Current Month,,,,"),'5m','All')),-1)` `<` `ORB(Instrument Name("NFO,NIFTY 50,Current Month,,,,"), 'Low', '09:15', '09:29')`
- `Math Operation(ORB(Instrument Name("NFO,NIFTY 50,Current Month,,,,"), 'High', '09:15', '09:29'), Position(CLOSE(Symbol(Instrument Name("NFO,NIFTY 50,Current Month,,,,"),'5m','All')),-1), '/')` `<=` `Number(1.008)`
- `Math Operation(Position(HIGH(Symbol(Instrument Name("NFO,NIFTY 50,Current Month,,,,"),'day','All')),-1), Position(LOW(Symbol(Instrument Name("NFO,NIFTY 50,Current Month,,,,"),'day','All')),-1), '-')` `<=` `Math Operation(Position(HIGH(Symbol(Instrument Name("NFO,NIFTY 50,Current Month,,,,"),'day','All')),-2), Position(LOW(Symbol(Instrument Name("NFO,NIFTY 50,Current Month,,,,"),'day','All')),-2), '-')`
- `Math Operation(Position(HIGH(Symbol(Instrument Name("NFO,NIFTY 50,Current Month,,,,"),'day','All')),-1), Position(LOW(Symbol(Instrument Name("NFO,NIFTY 50,Current Month,,,,"),'day','All')),-1), '-')` `<=` `Math Operation(Position(HIGH(Symbol(Instrument Name("NFO,NIFTY 50,Current Month,,,,"),'day','All')),-3), Position(LOW(Symbol(Instrument Name("NFO,NIFTY 50,Current Month,,,,"),'day','All')),-3), '-')`
- `Math Operation(Position(HIGH(Symbol(Instrument Name("NFO,NIFTY 50,Current Month,,,,"),'day','All')),-1), Position(LOW(Symbol(Instrument Name("NFO,NIFTY 50,Current Month,,,,"),'day','All')),-1), '-')` `<=` `Math Operation(Position(HIGH(Symbol(Instrument Name("NFO,NIFTY 50,Current Month,,,,"),'day','All')),-4), Position(LOW(Symbol(Instrument Name("NFO,NIFTY 50,Current Month,,,,"),'day','All')),-4), '-')`
- `Math Operation(Position(HIGH(Symbol(Instrument Name("NFO,NIFTY 50,Current Month,,,,"),'day','All')),-1), Position(LOW(Symbol(Instrument Name("NFO,NIFTY 50,Current Month,,,,"),'day','All')),-1), '-')` `<=` `Math Operation(Position(HIGH(Symbol(Instrument Name("NFO,NIFTY 50,Current Month,,,,"),'day','All')),-5), Position(LOW(Symbol(Instrument Name("NFO,NIFTY 50,Current Month,,,,"),'day','All')),-5), '-')`
- `Math Operation(Position(HIGH(Symbol(Instrument Name("NFO,NIFTY 50,Current Month,,,,"),'day','All')),-1), Position(LOW(Symbol(Instrument Name("NFO,NIFTY 50,Current Month,,,,"),'day','All')),-1), '-')` `<=` `Math Operation(Position(HIGH(Symbol(Instrument Name("NFO,NIFTY 50,Current Month,,,,"),'day','All')),-6), Position(LOW(Symbol(Instrument Name("NFO,NIFTY 50,Current Month,,,,"),'day','All')),-6), '-')`
- `Math Operation(Position(HIGH(Symbol(Instrument Name("NFO,NIFTY 50,Current Month,,,,"),'day','All')),-1), Position(LOW(Symbol(Instrument Name("NFO,NIFTY 50,Current Month,,,,"),'day','All')),-1), '-')` `<=` `Math Operation(Position(HIGH(Symbol(Instrument Name("NFO,NIFTY 50,Current Month,,,,"),'day','All')),-7), Position(LOW(Symbol(Instrument Name("NFO,NIFTY 50,Current Month,,,,"),'day','All')),-7), '-')`
#### Legs
| # | Buy/Sell | Underlying | Type | Expiry | Strike | Qty | Product |
|---|---|---|---|---|---|---|---|
| 1 | B | NIFTY 50 | PE | Current Week | `ATM SPOT("NIFTY 50", 0)` | 2 | MIS |
#### Set Runtime Vars written on entry
| Name | Type | Value expression |
|---|---|---|
| E4 | number | `LTP(Instrument Name("NFO,NIFTY 50,Current Month,,,,"))` |
| Q_flag | number | `Number(2)` |
| QS_sl | number | `ORB(Instrument Name("NFO,NIFTY 50,Current Month,,,,"), 'High', '09:15', '09:29')` |
#### Exit condition (OR-joined)
- `LTP(Instrument Name("NFO,NIFTY 50,Current Month,,,,"))` `>=` `Get Runtime Number("QS_sl")`
- `LTP(Instrument Name("NFO,NIFTY 50,Current Month,,,,"))` `<=` `Math Operation(Get Runtime Number("E4"), Math Operation(Math Operation(Get Runtime Number("E4"), Get Runtime Number("QS_sl"), '-'), Number(2), '*'), '+')`
### Set 5: Quiet inside-day long
#### Identity
| Field | Value |
|---|---|
| Set name | Quiet inside-day long |
| Underlying | NIFTY 50 |
#### Entry condition (AND-joined)
- `Time(NSE)` `>=` `Number(935)`
- `Time(NSE)` `<=` `Number(1200)`
- `Get Runtime Number("Q_flag")` `==` `Number(1)`
- `Position(CLOSE(Symbol(Instrument Name("NFO,NIFTY 50,Current Month,,,,"),'5m','All')),-1)` `>` `ORB(Instrument Name("NFO,NIFTY 50,Current Month,,,,"), 'High', '09:15', '09:29')`
- `Math Operation(Position(CLOSE(Symbol(Instrument Name("NFO,NIFTY 50,Current Month,,,,"),'5m','All')),-1), ORB(Instrument Name("NFO,NIFTY 50,Current Month,,,,"), 'Low', '09:15', '09:29'), '/')` `<=` `Number(1.008)`
- `Position(HIGH(Symbol(Instrument Name("NFO,NIFTY 50,Current Month,,,,"),'day','All')),-1)` `<` `Position(HIGH(Symbol(Instrument Name("NFO,NIFTY 50,Current Month,,,,"),'day','All')),-2)`
- `Position(LOW(Symbol(Instrument Name("NFO,NIFTY 50,Current Month,,,,"),'day','All')),-1)` `>` `Position(LOW(Symbol(Instrument Name("NFO,NIFTY 50,Current Month,,,,"),'day','All')),-2)`
#### Legs
| # | Buy/Sell | Underlying | Type | Expiry | Strike | Qty | Product |
|---|---|---|---|---|---|---|---|
| 1 | B | NIFTY 50 | CE | Current Week | `ATM SPOT("NIFTY 50", 0)` | 2 | MIS |
#### Set Runtime Vars written on entry
| Name | Type | Value expression |
|---|---|---|
| E5 | number | `LTP(Instrument Name("NFO,NIFTY 50,Current Month,,,,"))` |
| Q_flag | number | `Number(2)` |
| QL_sl | number | `ORB(Instrument Name("NFO,NIFTY 50,Current Month,,,,"), 'Low', '09:15', '09:29')` |
#### Exit condition (OR-joined)
- `LTP(Instrument Name("NFO,NIFTY 50,Current Month,,,,"))` `<=` `Get Runtime Number("QL_sl")`
- `LTP(Instrument Name("NFO,NIFTY 50,Current Month,,,,"))` `>=` `Math Operation(Get Runtime Number("E5"), Math Operation(Math Operation(Get Runtime Number("E5"), Get Runtime Number("QL_sl"), '-'), Number(2), '*'), '+')`
### Set 6: Quiet inside-day short
#### Identity
| Field | Value |
|---|---|
| Set name | Quiet inside-day short |
| Underlying | NIFTY 50 |
#### Entry condition (AND-joined)
- `Time(NSE)` `>=` `Number(935)`
- `Time(NSE)` `<=` `Number(1200)`
- `Get Runtime Number("Q_flag")` `==` `Number(1)`
- `Position(CLOSE(Symbol(Instrument Name("NFO,NIFTY 50,Current Month,,,,"),'5m','All')),-1)` `<` `ORB(Instrument Name("NFO,NIFTY 50,Current Month,,,,"), 'Low', '09:15', '09:29')`
- `Math Operation(ORB(Instrument Name("NFO,NIFTY 50,Current Month,,,,"), 'High', '09:15', '09:29'), Position(CLOSE(Symbol(Instrument Name("NFO,NIFTY 50,Current Month,,,,"),'5m','All')),-1), '/')` `<=` `Number(1.008)`
- `Position(HIGH(Symbol(Instrument Name("NFO,NIFTY 50,Current Month,,,,"),'day','All')),-1)` `<` `Position(HIGH(Symbol(Instrument Name("NFO,NIFTY 50,Current Month,,,,"),'day','All')),-2)`
- `Position(LOW(Symbol(Instrument Name("NFO,NIFTY 50,Current Month,,,,"),'day','All')),-1)` `>` `Position(LOW(Symbol(Instrument Name("NFO,NIFTY 50,Current Month,,,,"),'day','All')),-2)`
#### Legs
| # | Buy/Sell | Underlying | Type | Expiry | Strike | Qty | Product |
|---|---|---|---|---|---|---|---|
| 1 | B | NIFTY 50 | PE | Current Week | `ATM SPOT("NIFTY 50", 0)` | 2 | MIS |
#### Set Runtime Vars written on entry
| Name | Type | Value expression |
|---|---|---|
| E6 | number | `LTP(Instrument Name("NFO,NIFTY 50,Current Month,,,,"))` |
| Q_flag | number | `Number(2)` |
| QS_sl | number | `ORB(Instrument Name("NFO,NIFTY 50,Current Month,,,,"), 'High', '09:15', '09:29')` |
#### Exit condition (OR-joined)
- `LTP(Instrument Name("NFO,NIFTY 50,Current Month,,,,"))` `>=` `Get Runtime Number("QS_sl")`
- `LTP(Instrument Name("NFO,NIFTY 50,Current Month,,,,"))` `<=` `Math Operation(Get Runtime Number("E6"), Math Operation(Math Operation(Get Runtime Number("E6"), Get Runtime Number("QS_sl"), '-'), Number(2), '*'), '+')`
