# Alternative Data & Quants Research (Actor-Critic Verified)

This reference outlines the viability of various alternative data sources tested for cryptocurrency quantitative trading platforms, strictly verified against academic literature and HFT practical capabilities.

## 🔴 Debunked / Lagging Indicators (Avoid)
- **Google Trends / Retail Social Sentiment (Daily):** Proved to be a lagging indicator. Search interest spikes *after* positive price action (noise-trader reaction). Incorporating daily Google/X sentiment into trading models degrades RMSE (increases error rate). 
- **Mining Energy/Hardware Metrics:** Studies using Toda-Yamamoto causality prove that *Price predicts Energy Consumption*, not the reverse. Mining expansion is a lagging consequence of ROI realization.
- **Tether Velocity / OTC Kinematics:** While theoretically solid (tracking smart contract flows before they hit exchanges), this is practically dead for independent quants. Granular, reliably labeled stablecoin flows require $1K+/month enterprise subscriptions (Nansen/Glassnode Advanced) to be actionable.

## 🟡 Valid but Context-Specific (Use Carefully)
- **High-Frequency NLP Twitter (1 Hour):** BERT sentiment on X (Twitter) has leading predictive power, but ONLY on 1-hour lags. In live-trading, this exposes the bot to massive spoofing risk via crypto bot-farms executing "pump and dump" signaling. Must only be used with strict volume/account weighting.
- **Global M2 Liquidity (FRED):** Superb 6-12 month directional predictor (correlation up to 0.83). However, it is too slow for active trade entries. It must strictly be used as a **Macro Killswitch** (e.g. banning long positions when liquidity is draining), not an entry trigger itself.
- **LOB Shannon Entropy (Information Theory):** Highly verified. Measuring the fractal dimension/entropy of the limit order book distances detects algorithmic synchronization (spoofing without the volume spoofing). Superb for breakout prediction (1-5 minute lead time) but **utterly useless for macroscopic (4-hour) cronjob trading**.

## 🟢 Validated Alpha for Low/Medium Frequency (4h-12h)
- **Gamma Exposure (GEX / Max Pain Options):** **(Implemented)** Market Makers actively hedge their Delta, providing a structural gravity or "magnet" to spot prices. Extracting Call and Put Open Interest walls from Deribit (Filtered strictly for OTM strikes and near-term DTE) provides EV-positive **Take Profit targets**.
- **Liquidation Heatmaps:** Tracking aggregate Open Interest and leverage bands via Coinalyze/Bybit allows the bot to identify multi-million dollar pools of clustered stop-losses. The spot price actively hunts these pools to absorb liquidity, making it an excellent directional confirmation and exit target metric.