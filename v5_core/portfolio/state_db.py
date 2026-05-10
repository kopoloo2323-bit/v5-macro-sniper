import sqlite3
import time
import os
from typing import List, Dict

class StateDB:
    def __init__(self, db_path: str = None):
        if db_path is None:
            self.db_path = os.path.join(os.path.expanduser("~/.hermes/skills/macro-trading/v5-macro-sniper/v5_core/portfolio"), "macro_state.db")
        else: self.db_path = db_path
        self.conn = sqlite3.connect(self.db_path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute('PRAGMA journal_mode=WAL;')
        with self.conn:
            # Adding 'filled_qty' to support partial fill tracking
            self.conn.execute('CREATE TABLE IF NOT EXISTS trades (id INTEGER PRIMARY KEY AUTOINCREMENT, exchange_order_id TEXT UNIQUE, symbol TEXT NOT NULL, side TEXT NOT NULL, qty REAL, filled_qty REAL DEFAULT 0.0, entry_price REAL, sl REAL, tp REAL, status TEXT DEFAULT "OPEN", open_time INTEGER, close_time INTEGER, thesis TEXT)')
            
            # Handle migration dynamically if 'filled_qty' doesn't exist
            try:
                self.conn.execute('ALTER TABLE trades ADD COLUMN filled_qty REAL DEFAULT 0.0')
            except sqlite3.OperationalError:
                pass # Column already exists
                
            # Added for Comprehensive Rationale logging
            try:
                self.conn.execute('ALTER TABLE trades ADD COLUMN rationale_json TEXT')
            except sqlite3.OperationalError:
                pass

    def record_open_trade(self, exchange_order_id: str, symbol: str, side: str, qty: float, entry_price: float, sl: float, tp: float, thesis: str, rationale_json: str = "{}") -> int:
        with self.conn:
            cursor = self.conn.execute('INSERT INTO trades (exchange_order_id, symbol, side, qty, entry_price, sl, tp, open_time, thesis, rationale_json) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)', (exchange_order_id, symbol, side, qty, entry_price, sl, tp, int(time.time()), thesis, rationale_json))
            return cursor.lastrowid

    def update_trade_status(self, exchange_order_id: str, new_status: str, filled_qty: float = None):
        with self.conn:
            if filled_qty is not None:
                self.conn.execute('UPDATE trades SET status = ?, close_time = ?, filled_qty = ? WHERE exchange_order_id = ?', (new_status, int(time.time()), filled_qty, exchange_order_id))
            else:
                self.conn.execute('UPDATE trades SET status = ?, close_time = ? WHERE exchange_order_id = ?', (new_status, int(time.time()), exchange_order_id))

    def get_open_trades(self) -> List[Dict]:
        cursor = self.conn.execute("SELECT * FROM trades WHERE status = 'OPEN'")
        return [dict(row) for row in cursor.fetchall()]

    def get_stagnant_trades(self, hours_threshold: int = 16) -> List[Dict]:
        cutoff = int(time.time()) - (hours_threshold * 3600)
        cursor = self.conn.execute("SELECT * FROM trades WHERE status = 'OPEN' AND open_time < ?", (cutoff,))
        return [dict(row) for row in cursor.fetchall()]
