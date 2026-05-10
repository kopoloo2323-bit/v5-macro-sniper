# Take-Profit and Trailing Stop Logic (V5 Constraints)

## 1. VWAP Mean-Reversion TP (Rejected)
**Proposal:** Move a limit Take-Profit dynamically to follow the rolling VWAP.
**Verdict:** **REJECTED (Critical Execution Flaw)**
**Why:** The `v5-macro-sniper` is a stateless 4-hour cronjob, not a WebSocket daemon. Tracking a moving VWAP requires continuous limit order cancellations and re-submissions. Doing this via ad-hoc scripts causes API HTTP 429 bans (Rate Limits). TPs must remain static (ATR-based or fixed GEX Options walls).

## 2. Early Breakeven Trailing (Rejected)
**Proposal:** Move Stop-Loss to entry price (Breakeven) as soon as the trade reaches +2 ATR (e.g., +1.5% move).
**Verdict:** **REJECTED (Profit Factor Strangulation)**
**Why:** Early breakeven trailing acts as a "Wick Magnet". Deep retracements to the entry zone (-0.5 ATR) are normal structural retests before macro breakouts. A tight early trail guarantees you are forced out right before the fat-tail momentum move, resulting in zeroed trades minus fee bleed.

## 3. Deep-Profit True Breakeven (Approved)
**Proposal:** Implement "Free Rolls" only when ROI reaches +50% on 10x leverage (a clean 5% directional move of the underlying asset). If the trade later fully retraces that 5%, the core macro thesis is invalid (V-Shape Reversal).
**Verdict:** **APPROVED (Structural "True" Breakeven)**
**Implementation Rules:**
- Do not run via LLM tokens. Handled entirely via the offline `breakeven_daemon.py` background cronjob.
- Do NOT set the SL exactly to `entry_price`.
- It MUST be a "True Breakeven", mathematically offsetting Maker/Taker exchange fees (approx $\pm 0.15\%$ buffer).
- For Long: `True BE = Entry * (1 + 0.0015)`
- For Short: `True BE = Entry * (1 - 0.0015)`