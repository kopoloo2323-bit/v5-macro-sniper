# StateDB Schema (`macro_state.db`)

When querying the local SQLite database for the macro-sniper using Python scripts, use the exact schema below to prevent `sqlite3.OperationalError` (e.g., guessing `ticker` or `state` incorrectly).

## Table: `trades`
- `id` (INTEGER, Primary Key)
- `exchange_order_id` (TEXT): The exact Bybit Order ID.
- `symbol` (TEXT, NOT NULL): The trading pair (e.g., `INXUSDT`). *(Do not use `ticker`)*.
- `side` (TEXT, NOT NULL): `Buy` or `Sell`.
- `qty` (REAL): Quantity of the asset.
- `entry_price` (REAL): Executed entry price.
- `sl` (REAL): Strict ATR-calculated Stop Loss.
- `tp` (REAL): Take Profit target.
- `status` (TEXT): Enum of states (`'OPEN'`, `'CLOSED_RECONCILED'`, `'OPEN_POSITION'`). *(Do not use `state`)*.
- `open_time` (INTEGER): Unix opening timestamp (seconds).
- `close_time` (INTEGER): Unix closing timestamp (seconds).
- `thesis` (TEXT): High-level reason for the trade.
- `filled_qty` (REAL): Quantity actually filled on Bybit (default: 0.0).
- `rationale_json` (TEXT): JSON dump of the pipeline's decision matrix (VWAP deviation, CVD, spoofing flags). **If this is `NULL`, the trade bypassed the risk pipeline (manual entry)** and is likely highly susceptible to falling knife/squeeze losses.