# Database Synchronization Pitfall: Zombie Records
When `orchestrator.py` stalls during `Synchronizing StateDB with live Bybit positions`, the root cause is frequently "Zombie Records" (manual entries in `macro_state.db` lacking an `exchange_order_id`).

The current pipeline loop attempts to reconcile every DB entry with live API calls. If `exchange_order_id` is empty, the logic enters an infinite loop or triggers a timeout.

## Protocol for Resolution
1. **Identify:** Query the database for records with empty `exchange_order_id`.
   ```sql
   SELECT id, symbol, side, exchange_order_id FROM trades WHERE exchange_order_id IS NULL OR exchange_order_id = '';
   ```
2. **Audit:** Confirm these positions are indeed inactive on the exchange to prevent unintended liquidation of actual live orders.
3. **Clean:** Remove the zombie entries to restore pipeline flux.
   ```sql
   DELETE FROM trades WHERE id = <ID>;
   ```
4. **Mandatory Fix (For Devs):** Update `orchestrator.py` to skip synchronization for records where `exchange_order_id` is empty/null.
