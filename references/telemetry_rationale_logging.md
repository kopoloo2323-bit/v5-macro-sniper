# Rationale JSON State Storage

When logging trades in the `v5-macro-sniper` pipeline, the `StateDB` (SQLite) must capture the entire mathematical rationale as a JSON blob. This ensures developers can debug the strategy's decision matrix precisely at the moment of Execution.

## Schema Implementation
1. The `trades` table uses an `ALTER TABLE` statement wrapped in a `try...except sqlite3.OperationalError` block to lazily inject the `rationale_json` column.
2. The column type is `TEXT`. Default value should safely omit passing parameters in historical runs.

## Expected Payload Structure Context
When crafting the JSON blob via `json.dumps()` in the `orchestrator.py` layer, it MUST capture the pure math strategy evaluations:
```json
{
  "macro_trend": "G7 Liquidity state (e.g. BULLISH)",
  "hmm_regime": "VWAP state object",
  "hmm_toxic": "Boolean OFI state",
  "cvd_z_score": "Float",
  "trap_ratio": "Float",
  "spoofing_detected": "Boolean",
  "volume_starvation_ratio": "Float",
  "atr_value": "Float (smoothed)",
  "vwap_deviation": "Float"
}
```

Whenever deploying or patching `orchestrator.py`, ensure these local variables are mapped and supplied to the `record_open_trade()` database method immediately before Bybit order execution.