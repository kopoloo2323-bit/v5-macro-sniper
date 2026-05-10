---
name: v5-macro-sniper
description: Use when deploying Bybit quantitative trading via the refined 5-Layer Pipeline. Handles G7 Macro logic, VWAP Mean Reversion, and position sizing and isolated micro-structure spoofing detection.
version: 5.1.0
author: Hermes Agent
license: MIT
metadata:
  hermes:
    tags: [trading, bybit, macro, liquidity, vwap, crypto, pipeline]
    related_skills: [actor-critic-reflection]
---

# V5 Macro-Sniper Workflow (5-Layer Pipeline Architecture)

**WARNING / PITFALL (Refactor vs Execution Trap):** During previous phases, the real HTTP/HMAC execution engine for Bybit was entirely lost and replaced with pure-JSON placeholders in SQLite, completely severing the bot from actual trading. Always ensure that `bybit_raw_execution.py` (or the equivalent HTTP request mechanism) remains intact and is actually called within the orchestrator. Orders MUST hit Bybit, not just a local sqlite mock.

## Overview
This skill acts as the singular source of truth for the V5 Macro-Sniper quantitative trading bot. It replaces the deprecated, conflicting legacy skills (`ai-crypto-trading`, `crypto-trading-qa`, and the old `bybit-macro-sniper`). It now successfully merges V5 SOLID execution with V4 quantum micro-structure alpha.

The V5 architecture operates on a **5-Layer Pipeline (SOLID)** that strictly isolates Data, Strategy, Risk, Execution, and State Management. This modularity enforces mathematical immutability and isolates API execution, protecting the core strategy from AI-induced "Frankenstein" code or emotional hardcoding.

## When to Use
- **Cronjob Execution:** Use `python3 ~/.hermes/skills/macro-trading/v5-macro-sniper/v5_core/orchestrator.py` to trigger the actual bot cycle (usually on a 4-hour cadence).
- **Refactoring & Patching:** Use when requested to refine the bot logic. Modifications *must* go into their designated, isolated layers (e.g., math goes into `strategy/`, API fetches into `data_providers/`).

**Do NOT use for:**
- Writing unstructured `.md` files to track opened positions (Use the SQLite `macro_state.db`).
- Stripping out micro-timeframe/HFT spoofing detection feeds. The V5 architecture *does* support sub-15m analysis via the isolated `data_providers` layer using `unittest.mock` driven quant logics.
- Adding micro-timeframe/HFT spoofing detection feeds. (The strategy is strictly forbidden from parsing <15m arrays).
- **Manual/Ad-hoc API Execution without the Risk Layer (`position_sizing.py`)**: Opening trades directly (e.g. `Manual SHORT`) bypassing the Median-ATR grid execution and without populating `rationale_json` will lead to immediate stop-outs via Bybit liquidation wicks. Standard ATR arrays must be strictly bounded via `min(tr, median_tr * 3.0)` to survive Bybit's API structure.

### Key Protocol References
- **[Execution Pitfalls](./references/execution_pitfalls.md)**: Empirical findings, float-rounding fixes, API 429 rate-limit guardrails, and partial-fill handling requirements for Bybit V5 execution.
- **[Maker-Only Survival Protocol](./references/maker_only_survival_protocol.md)**: Strict execution guidelines enforcing `PostOnly` limit gridding and explicitly forbidding `Market` or `IOC` order fallbacks in the execution layers.
- **[Manual Bypass Analysis](./references/manual_trade_bypass_analysis.md)**: Details on why out-of-pipeline manual trades (`rationale_json = None`) result in heavy Stop-Loss failure due to un-clipped ATR values, and how to safely execute CLI script entries.
- **[Stop-Loss Forbiddance](./references/manual_intervention_stoploss_forbiddance.md)**: Directives and mathematical reasoning on why moving/widening a Stop-Loss mid-trade to "hide behind daily highs" acts as a Liquidation Wick Magnet and is strictly forbidden.
- **[ML & RL Integration Guidelines](./references/ml_integration_guidelines.md)**: Rules for integrating machine learning (HMMs, sliding thresholds, contextual sizing) without violating the stateless SOLID boundaries or blocking the SQLite event-loop.
- **[Bitcoin Alternative Data Research](./references/bitcoin_alternative_data_research.md)**: Verified insights on Global M2, Google Trends (and why retail search is lagging noise), and social sentiment for integration evaluation.
- **Post-Mortem Toolkit:** Use the manual in `references/post_mortem_analysis.md` when reviewing trades closed with losses to trace errors to either pipeline omissions or market context failures.
- **[Macro Scanner Structure Test](./scripts/macro_scanner_structure_test.py)**: Standalone script reproducing Bybit V5 15m VWAP deviation + CVD logic for cleanly validating the math prior to proposing setups. **Note:** Ensure it extracts cleanly or run it isolated without markdown backticks wrapping in execution wrappers.
- **[Macro StateDB Schema](./references/macro_state_db_schema.md)**: Column definitions for `trades` table to avoid query errors.
- **[Revenge Trading & Position Sizing](./references/revenge_trading_rejection.md)**: Mandate for the agent to categorically reject user requests to increase position sizes post-loss.

## Anti-Regression Rules (V4 to V5 Parity)
- **Math Decay:** Never assume Python `f"{float:f}"` formatting is safe for small-tick coins (e.g., `1e-05`). Always use `Decimal` with `.normalize()`.
- **Logic Loss:** When modernizing files (e.g., porting V4 `alpha_signals`), physically diff code paths. Do not accidentally drop sub-routines like "Starvation Volume filters" or Macro `ffill` logic logic under the hood of asynchronous wrappers.
- **Ratelimits:** Do not spam external APIs (e.g. Coinalyze) with pure `asyncio.gather`. Always enforce hard request pacing `await asyncio.sleep(X)`.

## Architectural Layers (v5_core/)

### 1. Data Providers (`data_providers/`)
*The API Shield.* Network calls happen *only* here.
- **`deribit_options.py`:** Fetches live Options Gamma Exposure (GEX) / Max Pain walls to find structural liquidity magnets for Take-Profit targeting.
- **`macro_apify.py`:** Fetches Apify FRED US Net Liquidity. Acts as the global macro killswitch. Caution: Apify data wrappers can trigger `KeyError: 0` if server timeouts return dict error payloads. Always enforce `isinstance(data, list)` before `data[0]`.
- **`market_scanner.py`:** Asynchronously sorts Bybit tickers and evaluates against internal Klines or Coinalyze.
- **`spoofing_detector.py`:** Runs localized orderbook analyses (LOB snapshots) to ensure large liquidity walls are genuine and not pulled when price approaches.
- **`lead_lag_scanner.py`:** Uses BTC as a seismograph to detect macroscopic `BULLISH_BREAKOUT` or `BEARISH_DUMP` signals, which are used to veto counter-trend altcoin entries.

### 2. Strategy Engine (`strategy/`)
*The Pure Math Brain.* No API or Network imports allowed (Protected by AST tests).
- **`macro_filters.py`:** Handles VWAP baseline calculations and Over-Deviation filters. Also contains `enforce_time_decay_rule` to force expiration of positions stagnant for >16 hours.
- **`alpha_signals.py`:** Returns `LONG`, `SHORT`, or `NEUTRAL`. Integrates Z-Score, Trap Ratios, Spoofing protections, and overarching BTC Lead-Lag logic into a single deterministic output.

### 3. Risk Management (`risk_management/`)
*The Capital Shield.*
- **`position_sizing.py`:** Replaces leverage percentage math. Bounds the Max Drawdown directly to fixed USD sums. Handles Bybit tickSize rounding. Intelligently resolves Take-Profits dynamically using Deribit Gamma/Option walls if Risk-Reward beats the standard ATR multiplier. **CRITICAL: Stop Losses (SL) MUST remain dynamic (ATR-based).**
- **`portfolio_exposure.py`:** Enforces the Total Open Position Limit (e.g., locking at 10 concurrent positions).
- **`breakeven_daemon.py` (`scripts/breakeven_daemon.py`):** Runs asynchronously via a 1-minute cronjob. Monitors open positions and automatically moves Stop-Loss to a "True Breakeven" (Entry ± 0.15% taker fee buffer) *only* if the trade achieves >= +50% ROI. Secures "Free Rolls" locally without burning AI tokens.

### 6. External Predictive Integration (GEX & Alternative Data)
*Advanced Target Resolution mapping against institutional positioning.*
- The Risk layer dictates TP/SL ranges relying on ATR to scale volatility. However, ATR is a lagging metric of speed, oblivious to market positioning. 
- The pipeline natively supports augmenting take-profits toward external **Gamma Exposure (GEX) Walls** (see `references/options_gex_targeting.md`).
- Predictive execution should rely *exclusively* on LOB micro-structure and Macro Liquidity (M2) rather than lagging social behavior data or Google Trends (see `references/predictive_alt_data_evaluation.md`).

### 4. Execution (`execution/`)
*The Smart Router.*
- **`order_router.py`:** Dispatches JSON limits to Bybit V5 using accurate Decimal string casting to prevent scientific-notation API rejections. Handles `PostOnly` (MAKER) and `IOC` fallbacks. **MUST execute physical HTTP/HMAC API requests to Bybit. Do not mock or silently drop execution during refactors.** (*See `scripts/bybit_raw_execution.py` for a validated zero-dependency HMAC implementation.*)

### 5. State Management (`portfolio/`)
*The Truth Reconciler.*
- **`state_db.py`:** Local SQLite for fast order state tracking. **CRITICAL:** Demands bidirectional sync. The bot cycle MUST poll the exchange API (`get_positions` / `get_open_orders`) to verify if DB `OPEN` states hit TP/SL in reality. Every entry MUST map a `rationale_json` payload for pipeline traceability.

### 6. Infrastructure (`infrastructure/`)
*The Telemetry Layer.*
- **`telemetry.py`:** Wrapper decorators (`@track_performance`) that track and JSON-log async and sync pipeline layers without mutating state. Ensure `FileHandler` does not leave open handles (`mode='a'`) during testing to avoid `FileNotFoundError`.

## Common Pitfalls (Hostile Engineering Requirements)

1. **The Data Provider Mock Trap (Silent Death):** Refactoring often stubs external execution APIs out with dictionaries (`cvd: -1000`) or hardcoded timeout sleepers (`asyncio.sleep`) to appease unit tests. If this makes its way into actual pipeline execution code (e.g., `market_scanner` substituting dummy arrays), the orchestration loop becomes permanently brain-dead because mathematical inputs are uniformly neutral. You MUST proactively execute `grep -ri "dummy\|mock\|sleep"` within the `v5_core/` logic paths. Never declare success until LIVE values are extracted cleanly.
2. **ATR Squeeze Explosion (Falling Knife Trap):** Standard Average True Range (ATR) calculations are heavily skewed by Bybit's massive liquidation wicks. Using raw ATR to calculate dynamic `safe_entry` offsets causes the bot to set buffers absurdly low, catching falling knives right near peaks. **Fix:** Always enforce Median/IQR clipping (e.g., `min(tr, median_tr * 3.0)`) on arrays before taking the average inside `calculate_atr`. **Never execute "Manual" or ad-hoc AI-initiated trades bypassing this pipeline layer, as they lack median clipping and will fail rapidly to stop-out wipes.** If a poorly placed stop is currently under pressure, **NEVER manually widen the Stop-Loss mid-trade to "avoid a sweep."** Widenings act as direct Liquidation Wick Magnets for Bybit HFT sweepers (e.g., placing stops just above daily highs). Accept the structural loss or cleanly exit via PostOnly limits; zero emotional hardcoding overrides are permitted.
3. **Black-Box Execution (Telemetry Loss):** Finding out *why* a quant model took a bad trade is impossible without knowing the internal state matrices. **Fix:** Always populate a `rationale_json` SQLite field containing the real-time matrix values (`cvd_z`, `vwap_deviation`, `hmm_toxic`, `vol_scalar`, `atr`) at the precise moment of order routing.
4. **Portfolio Exposure Cap vs Available Margin:** `orchestrator.py` halts entering positions if `len(open_trades) >= 10`. This is an institutional limitation built explicitly to withstand Flash Crashes and correlation. Do NOT bypass/remove this hardcap simply because "the wallet shows plenty of USDT margin left."
5. **Ghost Variables in Orchestrator Integration:** Adding new evaluation filters directly into `get_alpha_signal` (like spoofing shields), but forgetting to bind them into the execution loop logic inside `orchestrator.py`. **Fix:** If you add parameters to a macro function, you MUST strictly bridge the actual HTTP/API hook `asyncio` logic into the orchestrator pipeline. **Do NOT sequentially duplicate function calls** with partial parameters just to avoid evaluating heavy features. 

- **Zombie "Manual" Trades:** When user asks to scan for coins outside of the core 4hr orchestrator loop, NEVER enter the market natively via a short script bypassing risk management (resulting in `rationale_json=None` trades). Ad-hoc trading leads to blind Stop Losses. All trades MUST parse the exact `deploy_smart_grid_raw` logic, enforcing median ATR clipping, and populate `rationale_json` in StateDB so the background orchestrator can ingest and manage the trade later.
- **The "Free Roll" True Breakeven Protocol:** Under no circumstances implement early breakevens (+1 or +2 ATR) as they act as wick magnets and strangle positive EV on natural retests. Breakevens are only approved as Contextual Exits upon reaching `ROI >= 50%`. You MUST calculate a `True Breakeven` by factoring in taker fees (~0.15% bi-directional buffer) and dynamic `cumRealisedPnl` (accumulated funding metrics) to ensure zero sum loss upon sweep.
- **Micro-Exit Orchestration Decoupling:** Contextual exits (like 3-Sigma VWAP overextensions) and Breakeven daemons must NOT be baked into the heavy 4-hour macro `orchestrator.py` lifecycle to run sequentially. Heavy synchronous fetching (FRED Apify actors / Deribit GEX) must remain insulated at macro cycles. Exit validations belong inside a decoupled lightweight `breakeven_daemon.py` utilizing locally cached Shared Bybit State (1m Cron polling `publicTrades` or `orderbook.50`), entirely insulated from API 429 limits using caching and bulk symbol processing.
6. **Thread Pool Starvation:** Iteratively wrapping sequential API/Sleep functions into `asyncio.to_thread` guarantees thread pool exhaustion within the `asyncio` execution cycle. **Fix:** Decouple native `aiohttp` IO loops and strictly isolate only heavy internal math (`hmm.fit()`) over the thread-pool API.
7. **Frankenstein Tickers:** Writing `if symbol == 'BTCUSDT'` in the Strategy layer instantly fails AST constraints as it damages asset-agnostic capability.
8. **Micro-cap qtyStep Injections & Precision Errors:** Passing un-normalized standard `float` calculations to micro-cap coins throws instant API `1e-5` scientific-notation errors, crashing executions. Always encapsulate execution sizes exactly inside `.normalize()` `Decimal` strings. And always query Bybit's active `/v5/market/instruments-info` to identify dynamic `qtyStep` increments natively.
9. **AST Layer Violations during TDD:** Blindly copying `requests`-based scripts into the `strategy/` directory instantly invalidates the execution tree because pure-math cannot contain network sub-routines. Keep `data_providers` logically quarantined.
10. **Bybit V5 False Success (`retCode: 0` trap):** Batch deployments may yield a top-level `retCode: 0` even when individual sub-orders misfire due to lot-size misalignments. The `orderId` returns empty (`""`). NEVER append order states into SQLite purely off a 0 retcode check without validating the target `orderId` is populated, to prevent local UUID primary key collisions.
11. **Partial Fills Ghosting:** Reconciling DB status by simply checking if an `exchange_order_id` is visibly processing masks edge cases where it was *partially completed* and then aborted by the exchange. Read `cumExecQty` dynamically off exchange API payloads and sync it closely to localized DB column representations (`filled_qty`) to avoid stranding split equities.
- **Zombie Record Lock-up:** If `orchestrator.py` hangs during "Synchronizing StateDB", it is often due to manual database entries lacking a valid `exchange_order_id`. See `references/zombie_db_records.md` for detection and cleanup steps.
    
13. **HMM Dimensionality Traps:** Splicing distinct numerical spectrums (e.g. integer Orderbook Imbalances scaling in thousands alongside floating-point percentage VWAP deviations) into a singular `hmmlearn` Gaussian HMM distorts the variances natively. Maintain SOLID micro/macro dimension separation with wholly isolated instance models.
14. **SQLite CLI Environment Constraints:** The host terminal lacks the `sqlite3` bash command. When querying `macro_state.db` (or any trading database like `datalake.db`) to check active portfolio holdings or debug state, do NOT use `sqlite3` in the terminal. Fall back to a Python script using the built-in `sqlite3` module via `execute_code`. **IMPORTANT:** Before querying tables, always run a `SELECT name FROM sqlite_master WHERE type='table';` to verify the schema (e.g., legacy `trades` vs `historical_trades` vs `ohlcv_4h`). The table schema uses `symbol` (not `ticker`) and `status` (not `state`). Reference `references/macro_state_db_schema.md` to avoid `OperationalError`.
15. **Contextual Exits & Breakeven Daemons:** Do not implement real-time CVD tracking or continuous LOB depth scanning inside 1-minute REST chronjobs (this triggers 429 timeouts). Reserve those purely for WebSocket handlers. Do implement strict "True Breakeven" SL trailing (`trading-stop`) calculated dynamically as `Entry +/- (0.15% fee + negative funding)` triggered upon safe mathematical distance (+50% ROI), ensuring you explicitly bypass Hedge Mode API crashes via dynamic `positionIdx` mapping.
16. **Squeeze/Garbage Filtering (Context Rejection):** Strictly mathematical filters (like VWAP Deviation + positive CVD) may falsely flag a volatile token simply because it experienced a massive liquidation "squeeze", trapping traders. Before finalizing long candidates, cross-reference the user's past feedback on the asset (via `session_search`). If the user previously deemed the position "garbage" or caught on a "squeeze", reject it from the pipeline even if the math looks optimal.
16. **Options ITM/OTM & Expiration Trap:** When implementing Gamma Exposure (GEX) or Options tracking, blind OI (Open Interest) maxing will fail. You MUST filter by Days-To-Expiry (DTE, e.g., < 14 days) to ensure immediate gravity. You MUST strictly enforce Out-Of-The-Money (OTM) bounds (Resistance Call walls must be > Spot, Support Put walls must be < Spot). Otherwise, the bot will target deep-ITM past prices or irrelevant multi-year contracts.
17. **Float Math Normalization Unraveling:** Generating dynamic stops via basic math additions (e.g. `current_price + atr`) reintroduces standard python floats. You MUST strictly wrap the final output variables in `float(Decimal(str(val)).normalize())` immediately before returning them to the orchestrator to prevent scientific notation (`1.3e-5`) from crashing Bybit execution.
18. **Timeframe/Alpha Mismatch:** Do not integrate high-frequency signals (e.g., LOB Shannon Entropy, millisecond spoofing) as overarching directional triggers for a 4-hour cronjob orchestrator. Match the signal lead-time (e.g., Deribit GEX, target liquidations) to the execution window to prevent "sleeping through" the alpha.
16. **Gamma Exposure (GEX) & Liquidation Heatmaps:** GEX and Liquidation clusters MUST be used exclusively as Target/Exit markers (Take Profit), NEVER as required Entry Filters, to avoid over-constraining the pipeline. When calculating Deribit GEX/Max Pain walls, strictly filter for near-term expirations (DTE <= 14 days) and enforce Out-Of-The-Money (OTM) constraints (Call Wall > Spot, Put Wall < Spot). Blindly selecting max Open Interest across all dates will pull walls below the spot price and instantly stop-out trades.
16. **Alternative Data / Google Trends Trap:** Never integrate raw Google Trends or daily social media volume as a leading directional indicator. Research shows retail search volumes spike *after* price rallies, rendering them statistically toxic lagging indicators that degrade model RMSE. Alternative data must focus on macro-liquidity (M2) or orderbook micro-structures (spoofing).
20. **Take-Profit & Trailing Pitfalls:** Do NOT propose dynamic VWAP-tracking TPs (which break 4h cron executions) or "early" breakeven trailing (+2 ATR) which acts as a wick-magnet. Instead, rely on deep-profit Breakeven rules (e.g. at +1.5R or a 5% underlying move, accounting for maker/taker fees). See `references/take_profit_and_trailing_logic.md`.
20. **Revenge Trading & Position Sizing Overrides:** If the user requests to increase position size to "win back losses" or "average down", the agent MUST categorically reject the request. Enforce a strict 2% Max Equity Risk boundary (`max_usd_loss = account_equity * 0.02`). Deliver a clinical, senior-quant rebuke explaining that martingale sizing mathematically guarantees mechanical ruin (absorbing state). Position sizing must strictly follow the `max_usd_loss / (atr * multiplier)` pipeline formula, regardless of the user's emotional reaction to a recent stop-out.

## Verification Checklist
- [ ] Have all `pytest` unit tests been successfully run inside the `v5_core/tests` directory with Zero Dummy Overrides?
- [ ] Did the AST Architecture test pass confirming no network IO cross-contamination into the Strategy layer?
- [ ] Is `rationale_json` correctly outputting accurate, non-zero values into `StateDB` during a local dry execution sequence before declaring code deployable?