# Post-Mortem Analysis: Manual vs Pipeline Trades

When a trade is closed with a loss (especially `CLOSED_RECONCILED` status), follow this verification sequence:

1. **Check Rationale:** Inspect `trades.rationale_json` in `macro_state.db`. If null, the trade was an "out-of-pipeline" manual entry.
2. **Reconstruct Intent:** Search session logs for the symbol to see if the trade was part of an approved strategy or a manual user-led decision.
3. **Market Context Analysis:** Compare the trade execution timestamp to the historical price chart. Look for "Trend Blindness" (e.g., shorting a +70% weekly gainer).
4. **Identify Failure:**
   - **Manual/Systemic Bypass:** Log the error as "Non-Systemic Trade Entry".
   - **Risk/Math Failure:** Log the error if the SL was too tight (Falling Knife) or if the strategy failed to trigger.
5. **Report to User:** Present:
   - Why the trade failed (SL hit, trend reversal, etc.). 
   - Acknowledge if the entry bypassed the `orchestrator.py` Risk Management layer (which explains the missing Rationale).
