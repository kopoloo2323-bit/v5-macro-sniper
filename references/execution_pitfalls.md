# Bybit V5 Execution & Rate Limit Pitfalls

This document tracks empirical findings and edge cases discovered during hostile audits of the V5 Macro Sniper execution pipeline. Future agents modifying orchestrator or execution layers MUST adhere to these checks.

## Bybit V5 API Float & Rounding Bugs
* **The Bug:** Naive python string formatting `f"{val:f}"` of small float numbers can sporadically yield scientific notation (e.g., `1e-05`) or retain trailing zeros depending on the python version and float magnitude. Bybit's V5 strict API validation rejects these formats, leading to failed orders on small-tick altcoins.
* **The Fix:** Always process step sizes through the `Decimal` module and normalize to strip scientific notation/trailing zeros:
  ```python
  d_val = Decimal(f"{value:.10f}") # catch 'e' formats
  rounded = (d_val / d_step).quantize(Decimal('1'), rounding=ROUND_DOWN) * d_step
  return str(rounded.normalize())
  ```

## Coinalyze API Rate Limiting (HTTP 429)
* **The Bug:** Coinalyze allows roughly 40 requests per minute. Firing an unthrottled `asyncio.gather` list of tasks across top 20-30 symbols will result in rate limit bans. 
* **The Fix:** Inject an explicit `await asyncio.sleep(1.5)` inside the fetch routine per symbol when doing concurrent batch processing.

## State Reconciliation & Partial Fills
* **The Bug:** A simple presence check (`if trade['symbol'] not in active_symbols: close_trade()`) allows state drift. If an order on Bybit is "active" but was *partially filled*, the orchestrator's assumed DB quantity will differ from the true exchange quantity, breaking risk management.
* **The Fix:** The DB sync routine must explicitly fetch the `cumExecQty` vs order qty and handle partial fill logic before declaring a trade complete or updating volume.

## Algorithmic Regression Checks
* When transitioning logic from older scripts (e.g., v4 to v5), specifically diff the logical conditions, not just the file imports. Dropped filter gates (like "Starvation Filter" median-volume checks) are a common source of live-trading failures.

## Stop-Loss "True Breakeven" & Flash-Crash Squeeze Rejections
* **The Bug:** Attempting to trail a stop loss to breakeven (`trading-stop`) via API without accounting for Maker/Taker fees AND negative accumulated funding (`cumRealisedPnl`) locks in a mathematical loss, negating the "Free Roll". Furthermore, if the `markPrice` has already spiked past the target breakeven price (a flash crash), Bybit will reject the `trading-stop` instruction entirely, leaving the position fully unhedged.
* **The Fix:** True BE = `Entry ± (Taker Fee Buffer ~0.15% + (abs(cumRealisedPnl) / size))`. Execution modules MUST check `markPrice` before placing trailing stops: if `mark >= BE` (for shorts) or `mark <= BE` (for longs), abort the stop placement and execute an immediate Emergency `Market` exit.

## Native Margin vs Manual Margin Calculation
* **The Bug:** Manually calculating margin requirements via `(entry * qty) / leverage` misaligns with Bybit's tier-rates and micro-rounding algorithms.
* **The Fix:** Always parse `positionIM` (Initial Margin) directly from the exchange API payload matrix to calculate exact ROIs.

## Hedge Mode Hardcoding (positionIdx)
* **The Bug:** Hardcoding `"positionIdx": 0` when updating trailing stops or positions breaks completely on Bybit accounts running Hedge Mode.
* **The Fix:** Dynamically read `positionIdx` from the `/position/list` payload loop and pass that exact associative integer back.