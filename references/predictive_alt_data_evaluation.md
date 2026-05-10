# Alternative Predictive Market Data for Bitcoin

A quantitative research evaluation of heavily publicized alternative data sources and their real-world applicability for algorithmic trading (mid-frequency, e.g., 4h/12h sweeps).

## Evaluated Data Sources

### The "Garbage" Sources (Do Not Use)
- **Google Trends / Consumer Sentiment:** Proved to be a lagging indicator. Retail investors search for Bitcoin *after* the price has already surged. Incorporating this into short-term deep-learning predictions decreases Root Mean Square Error (RMSE) accuracy. It tracks "noise traders."
- **Energy Consumption / Hashrate (CBECI):** Proved via Toda-Yamamoto causality tests to be unidirectional: Price dictates mining expansion. Mining expansion does not dictate price. Treating network hashrate as a leading alpha indicator is mathematically flawed.
- **ASIC Customs Flow / Logistics:** In theory, tracking massive hardware relocations predicts cycle bottoms. In practice, the data (Bills of Lading) is delayed by months, obfuscated, and functionally impossible to use programmatically in real-time execution environments.
- **UTXO Gravitational Models:** Often marketed heavily, but amounts to over-engineered jargon for standard Coin Days Destroyed (CDD) flows.

### Viable (But Flawed) Sources
- **US Broad Money (M2) Global Liquidity:** Has a very powerful correlation (up to 83%) on a 6-12 month rolling horizon. Used successfully as a `Macro Killswitch` in algorithmic pipelines (e.g., blocking Longs during QT), but is too slow to provide direct "Entry/Exit" coordinates.
- **NLP Sentiment via Social Media (Twitter Volumes):** Predictive solely on extreme micro-timeframes (1-hour lags). Due to the massive influx of spoofing bots and pump-and-dump engagement farming, using raw social volume guarantees adversarial hijacking in live trading environments unless filtered via complex follower/credibility weights.

### The "Alpha" Sources (Implementable)
- **Options Gamma Exposure (GEX) & Max Pain:** Uses live Deribit Call/Put walls to construct magnetic targets for take-profits. (See `references/options_gex_targeting.md`).
- **Liquidation Heatmaps:** Tracking where institutional market makers will "hunt" overleveraged retail stop losses. Utilizes Open Interest binning (via Coinalyze or Bybit V5).
- **Limit Order Book (LOB) Shannon Entropy:** Calculating the fractal dimension/chaos of order modifications. High entropy = retail noise. Complete absence of entropy (perfect synchronization) = algorithmic market makers stacking the book immediately prior to a volatility breakout. Extremely viable for HFT (microsecond) time-frames, but unusable for 4h-cronjob execution layers.