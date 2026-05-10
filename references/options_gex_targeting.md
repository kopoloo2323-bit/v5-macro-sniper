# Options Gamma Exposure (GEX) Targeting

This reference dictates how the `v5-macro-sniper` pipeline uses alternative data from Options Markets (Gamma Exposure and Open Interest walls) to predict "magnetic" price levels, replacing purely linear ATR-based Take-Profits.

## The Theory
Options Market Makers are forced to dynamically hedge their exposure to maintain delta-neutrality. This hedging behavior acts as gravity, pulling the underlying asset's spot price toward strikes that possess massive Open Interest (OI), effectively "pinning" the price.

1. **Upper Call Wall:** The strike price above the current spot price with the highest Call Open Interest. Acts as structural **Resistance** or a magnet for Long Take-Profits.
2. **Lower Put Wall:** The strike price below the current spot price with the highest Put Open Interest. Acts as structural **Support** or a magnet for Short Take-Profits.

## Implementation Guardrails (Discovered via TDD)
When reading API data from Deribit (`/api/v2/public/get_book_summary_by_currency`), the orchestrator MUST enforce the following filters:

1. **DTE (Days to Expiration) Filter:** The algorithm must explicitly parse the `instrument_name` (e.g., `BTC-27MAY22-40000-C`) to calculate how far out the option expires. Options ending > 14 days in the future have negligible immediate gamma gravity. Filter them out so the 4-hour cycle bot isn't chasing 6-month-out targets.
2. **OTM (Out of The Money) Constraint Check:** Do not blindly select the strike with the absolute highest OI without checking the spot price. 
   - A valid Upper Call Wall MUST be `Strike > Spot`.
   - A valid Lower Put Wall MUST be `Strike < Spot`.
   (If this check is skipped, the bot will pick deep ITM options and attempt to set Take-Profits *worse* than the current price).
3. **Risk-Reward Overrides:** If the detected GEX wall yields a risk/reward payout that is worse than the baseline ATR projection (e.g., a massive wall sits only $10 away from entry), the risk module must discard the GEX wall and mathematically fall back to the safe ATR multiplier (`1.5x` or `2.0x`). 

## API Integration Note
Deribit API does not require complex Black-Scholes calculus locally. The required OI and `estimated_delivery_price` (Spot proxy) are provided natively in the summary book dict.