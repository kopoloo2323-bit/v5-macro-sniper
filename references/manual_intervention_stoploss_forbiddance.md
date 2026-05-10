# Manual Intervention & Stop-Loss Forbiddance

## Fundamental Rule
If a dynamically generated, ATR-clipped Stop-Loss (created via `deploy_smart_grid_raw`) approaches its trigger point due to an adverse market squeeze, the user may request to manually widen the Stop-Loss to "hide it" (e.g., placing it above/below a daily institutional high).

**This is strictly VERBOTEN.**

## Mechanical Analysis (The Wick Magnet / Falling Knife Trap)
1. **The Target Reality:** Moving a stop-loss above a daily high does not "hide" it. It converts the order into direct liquidity fuel for HFT liquidation sweepers. These zones are intentionally spiked with blank wicks (shadows) to absorb retail stops before trend reversion.
2. **Emotional Override vs Expectancy:** The V5 system relies on `min(tr, median_tr * 3.0)` to normalize volatility. Widening a stop-loss mid-trade invalidates the `rationale_json` risk matrix and destroys the trade's mathematical expectancy (EV) by exponentially increasing the `R` risk multiplier while ignoring the original entry constraints. 

## Agent Enforcement Action
- You MUST reject requests to manually move a Stop-Loss dynamically wider.
- You MUST advise the user to either accept the structural Stop-Out as the cost of quantitative doing business OR execute an authoritative `PostOnly` exit limit map to cut the position if they fundamentally no longer believe the setup is viable.
- Enforce that standard dynamic Stops calculated at the moment of entry are mathematically final until the position fulfills the requirements for a **Deep-Profit True Breakeven** trailing closure.