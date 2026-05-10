# Breakeven Daemon & Micro-Execution Architecture

The `v5-macro-sniper` separates slow, macroscopic data gathering (4-Hour Cron) from fast, defensive position management (1-Minute Cron). The `breakeven_daemon.py` fulfills the latter role.

## Contextual Exits & True Breakeven
Arbitrary trailing stops (e.g., moving to break even at +2 ATR) choke off mathematical expectancy in crypto by acting as wick magnets during healthy structural retests. Instead, the micro-execution daemon employs:

1.  **+50% ROI True Breakeven (Free Roll):**
    At 10x leverage, +50% ROI equals a 5% underlying asset move. If an asset retraces 5% to the entry price, the original structural thesis is invalidated. The Stop Loss is moved to a "True Breakeven" that accounts for execution logic and holding drain:
    `True BE Offset = (Entry * 0.0015 Taker Fee Buffer) + (Abs(cumRealisedPnl) / Position Size)`

2.  **VWAP 3-Sigma Extremum Exits:**
    A massive spike (e.g., >3 standard deviations from a 50-period 15m VWAP) indicates a "rubber band" overextension. Instead of waiting for a trailing SL or an algorithmic TP to hit, the daemon triggers an immediate Emergency Market Close before the inevitable mean-reversion snapback occurs.

## Daemon Guardrails (Anti-429 & Anti-Crash)
-   **Shared Symbol Cache:** When checking VWAP for multiple positions, the daemon aggregates unique symbols and fetches Klines *once* per symbol. It never loops blocking HTTP I/O per position, avoiding Bybit API 429 limits.
-   **Zero-Volume Collapse:** Kline fetches occasionally return `0` volume due to exchange glitches. The daemon strictly evaluates `if cum_vol <= 0: return None` to prevent `ZeroDivisionError` from falsely triggering VWAP exits.
-   **Flash-Crash SL Override:** If the Mark Price has *already* surpassed the calculated Breakeven price by the time the loop executes, Bybit will reject the `trading-stop` API call. The daemon detects this and escalates to an immediate `reduceOnly=true` Market Close.