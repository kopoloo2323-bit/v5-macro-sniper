# Maker-Only Survival Protocol

When auditing, modifying, or executing operations within the `v5-macro-sniper` trading architecture, strictly enforce the following protocol constraints:

1. **Post-Only Execution (Maker)**: All orders (entries, exits, salvage operations) must be passive limit grids targeting liquidity wicks. Orders must explicitly set `'timeInForce': 'PostOnly'`.
2. **No Market Orders**: The legacy Black Swan Emergency Market Order mandate has been **REVOKED**. Execution vectors or routing logic that fallback to `'orderType': 'Market'` or `'timeInForce': 'IOC'` (such as legacy `emergency_exit_market` functions or `CHASER` router modes) are strict protocol violations.
3. **QA & Regression**: Do not modify core script logic (e.g., Markov regime thresholds, spoofing wait times) without testing. Changes must pass the `pytest` regression suite running in `v5_core/tests/`, ensuring live API interactions utilize strict "Read-Only" safeguards.