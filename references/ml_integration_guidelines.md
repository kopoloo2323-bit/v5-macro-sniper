# ML & RL Integration Guidelines for V5 SOLID Pipeline

When assessing or integrating Machine Learning (ML) or Reinforcement Learning (RL) into the v5-macro-sniper, strict adherence to the SOLID 5-Layer Pipeline is required. Empirical crypto trading typically invalidates academic Deep RL models due to out-of-sample regime shifts and execution friction (slippage, maker/taker fees).

## 1. End-to-End Deep RL is STRICTLY FORBIDDEN
Academic models (PPO, DDPG, LSTMs) that take raw LOB (Limit Order Book) data and output a direct `BUY/SELL` action bypass the `Risk Management` and `Execution` layers. They frequently blow up accounts during "black swan" regime shifts because they fuse prediction certainty with risk assumption.
**Policy:** All ML must be isolated to either the `Strategy` layer (improving the Alpha signal) or the `Orchestrator` layer (Regime detection mapping to risk bounds). The `Risk` layer remains a deterministic calculator.

## 2. Contextual Bandits & SQLite DB Locking
Implementing stateful RL (like Contextual Bandits for Position Sizing) that dynamically learns from historical Reward requires querying the `macro_state.db` SQLite database on every tick to evaluate PnL.
**Pitfall:** Calling synchronous `sqlite3` queries inside the high-frequency async orchestrator loop causes `database is locked` errors and Event Loop latency spikes, leading to missed stops and banned Bybit API requests.
**Solution:** Use deterministic Context-Aware scaling. Evaluate the market regime (e.g., via HMM) and pass a pre-scaled risk parameter (e.g., Fractional Kelly, $0.33x risk for Ranging markets) to a stateless `PositionSizer`.

## 3. Hidden Markov Models (HMM) and Tensor Shapes
HMMs (`hmmlearn.hmm.GaussianHMM`) are permitted for Market Regime detection, but have strict implementation rules:
*   **Thread Pool Starvation:** HMM model fitting (`model.fit`) is highly CPU-bound and must run in `asyncio.to_thread`. However, do **not** wrap network calls or `time.sleep` in the same thread. Use native `aiohttp` and `asyncio.sleep` to fetch data, then pass the final array to the thread pool, avoiding thread starvation on OS level.
*   **Tensor Contamination:** Do not combine metrics of vastly different magnitudes (e.g., raw OFI volume in thousands vs. VWAP deviation in fractions) into a single 2D feature matrix for `GaussianHMM(covariance_type="diag")`. The internal `.covars_[0][0][0]` extraction or generic `np.var()` fallbacks will produce corrupted, flattened variance metrics. Keep models isolated to 1D features (e.g., one HMM for OFI Toxicity, one HMM for VWAP Trend).

## 4. The Signal Starvation Paradox (Sliding Thresholds)
When replacing static thresholds (e.g., `Z-Score > 2.0`) with sliding decay thresholds based on volatility ratios (`current_vol / median_vol`), ensure upstream "Starvation Guards" do not logically conflict.
**Pitfall:** If a Starvation Guard drops any candle where `current_vol < 1.5 * median`, the decay ratio for surviving candles will *always* be `> 1.5`. If your dynamic scalar clamps at `max(0.5, min(ratio, 1.2))`, the scalar will lock permanently at `1.2`, completely disabling the intended "lowering the bar in quiet markets" behavior.
**Solution:** A Starvation Guard must be lowered (e.g., `< 0.5x median`) so that quiet-market candles actually survive to reach the decaying threshold logic.