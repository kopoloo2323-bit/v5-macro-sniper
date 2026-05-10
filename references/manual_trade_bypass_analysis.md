# Manual Trade Bypass Analysis (Anti-Frankenstein Protocol)

When a trade is closed with a loss (unexplainable stop-out or falling knife logic), check if it was executed out-of-pipeline.

### Identification
If `trades.rationale_json` in `macro_state.db` evaluates to `None` or `NULL`, the trade bypassed the mathematical `v5_core` pipeline. 

### Why this fails
1. **Blind Stop-Losses (ATR Squeeze Explosion):** A pure manual script entry likely relies on un-clipped, raw ATR (Average True Range). Raw ATR on Bybit is heavily skewed by massive liquidation wicks. Standard mathematical additions (`current_price - atr`) calculate the Stop Loss far too close to the entry, causing standard market noise to instantly stop the position out.
2. **Missing Anti-Spoof Validations:** Bypassing `deploy_smart_grid_raw` circumvents `spoofing_detector.py`, allowing entries directly into fake orderbook liquidity traps.

### Protocol for Fixes
1. Never enter the market purely off "Top Volume" scripts.
2. If forced to intervene mathematically outside the background cron, execute EXCLUSIVELY via `deploy_smart_grid_raw` from `scripts/bybit_raw_execution.py`.
3. In raw scripts, enforce **Median/IQR clipping** on the ATR list *before* calculating the `atr` parameter for dynamic routing.

```python
# Safe dynamic ATR logic for scripts
import statistics

# Given a list of true ranges (tr_list) from Klines
median_tr = statistics.median(tr_list)
clipped_tr = [min(tr, median_tr * 3.0) for tr in tr_list]
safe_atr = sum(clipped_tr) / len(clipped_tr)
```