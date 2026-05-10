# Contextual Exits & Breakeven Daemon Architecture

When architecting exit automation (`breakeven_daemon.py` or similar micro-execution agents), adhere strictly to the decoupled micro/macro boundaries. Constant 1-minute `orchestrator` polls fail Bybit's API rate limits and financially exhaust Apify/FRED actor credits.

## The Breakeven Daemon Requirements
1. **Target:** Exclusively manages assets already entered into `~/.hermes/trading/macro_state.db` via `orchestrator.py` or `deploy_smart_grid_raw`.
2. **Frequency:** Runs via a 60-second local cronjob (`python3 daemon.py` > exit `0`). No long-running `while True` IO-bound block loops that hemorrhage memory.
3. **Threshold Protocol (`ROI >= 50%`):** Trades strictly remain untouched until `unrealisedPnl` / `positionIM` (Initial Native Engine Margin) exceeds `50.0%`.
4. **True Breakeven Math:** Stop Losses are not mathematically valid if set purely to `avgPrice`. A `True Breakeven` offset MUST be calculated to counteract structural Bybit bleed.
   - Offset Formula: `total_offset = (entry * Bybit_Taker_Fee) + funding_drain`
   - *Taker Fee Assumption:* Default `0.0015` (15bps) bidirectional buffer.
   - *Funding Drain:* Evaluated natively via `abs(cumRealisedPnl) / size`. (Ensure only negative funding draws are deducted).
5. **Flash Crash Validation:** Before deploying an API `trading-stop` instruction via REST, the daemon must execute an immediate `markPrice` validation against the newly calculated True BE line. If `markPrice` has already blitzed past the True BE threshold via a flash wick, the API hook will reject the hook as "Invalid Stop Price." The daemon MUST intercept this state and fallback natively to an `Emergency IOC Market Close`.
6. **Hedge-Mode Awareness:** Do not hardcode `"positionIdx": 0` inside Bybit `/position/trading-stop` REST calls. Extract the native integer directly off the position payload structure to prevent invalid endpoint rejections.

## VWAP 3-Sigma Extremum Trailing
For assets already secured in True BE state (Free Roll), a secondary context-exit triggers against hyper-volatility:
- Calculate 15m Klines `vwap` and `std_dev` via volume-weighted variance `sum(v * ((tp - vwap) ** 2))`.
- If the current `markPrice` pushes cleanly beyond the `upper_3/lower_3` standard deviation bands (The 'Rubber Band' snap trap), execute an immediate Market Close exit.
- **Cache Strategy:** Klines MUST be aggregated utilizing a single API pull grouped via a `unique_symbols` pre-evaluation filter. Synchronously pulling klines individually inside the main positional loop will lag SL deployment responses. All volume metrics must check `if sum_volume <= 0: return None` to prevent cascading division-by-zero panics on illiquid micro-caps.