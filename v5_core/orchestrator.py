import os
from dotenv import load_dotenv
load_dotenv(os.path.expanduser('~/.hermes/.env'))
import asyncio
import aiohttp
from data_providers.async_market_data import get_orderbook_async
import logging
from typing import Dict, List
import sys

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
if BASE_DIR not in sys.path:
    sys.path.append(BASE_DIR)

from data_providers.market_scanner import DataScanner
from data_providers.macro_apify import MacroLiquidityClient
from data_providers.spoofing_detector import detect_spoofing
from data_providers.spoofing_detector import get_orderbook
from data_providers.lead_lag_scanner import check_lead_lag
from strategy.market_regime import calculate_ofi, evaluate_market_regime
from strategy.macro_filters import calculate_vwap, compute_vwap_deviation, calculate_atr, evaluate_vwap_macro_regime
from strategy.alpha_signals import calculate_trap_ratio, get_alpha_signal
from data_providers.deribit_options import OptionsGEXProvider
from risk_management.position_sizing import PositionSizer
from execution.bybit_execution import deploy_smart_grid_raw, emergency_exit_market, get_open_positions, get_open_orders, cancel_grid_circuit_breaker_raw
from portfolio.state_db import StateDB
from infrastructure.telemetry import track_performance

logging.basicConfig(level=logging.INFO, format='%(asctime)s [%(levelname)s] %(message)s')
logger = logging.getLogger("Orchestrator")

class MasterOrchestrator:
    def __init__(self, risk_usd: float = 2.0):
        self.scanner = DataScanner(os.getenv("COINALYZE_API_KEY", "dummy_coinalyze"))
        self.macro_client = MacroLiquidityClient(os.getenv("APIFY_API_TOKEN"), os.getenv("FRED_API_KEY"))
        self.sizer = PositionSizer(risk_usd=risk_usd)
        self.gex_provider = OptionsGEXProvider()
        self.db = StateDB()
        self.api_key = os.getenv("BYBIT_API_KEY", "dummy_key")
        self.api_secret = os.getenv("BYBIT_API_SECRET", "dummy_secret")
        
    @track_performance(layer_name="portfolio", event_name="sync_live_positions")
    async def reconcile_state_with_exchange(self):
        logger.info("Synchronizing StateDB with live Bybit positions & orders...")
        if self.api_key == "dummy_key":
            logger.warning("Dummy keys used, skipping live exchange reconciliation.")
            return

        open_trades = self.db.get_open_trades()
        if not open_trades: return
        
        try:
            live_positions = get_open_positions(self.api_key, self.api_secret)
            live_orders = get_open_orders(self.api_key, self.api_secret)
            
            # Map order ID to its filled quantity natively from Exchange
            # Orders have 'cumExecQty', Positions use 'size'
            active_order_map = {o.get("orderId"): float(o.get("cumExecQty", 0.0)) for o in live_orders if o.get("orderId")}
            active_pos_symbols = {p.get("symbol"): float(p.get("size", 0.0)) for p in live_positions if p.get("symbol")}
            
            for trade in open_trades:
                sym = trade['symbol']
                order_id = trade['exchange_order_id']
                
                # Check if it exists as an active limit order waiting to be filled
                if order_id in active_order_map:
                     filled = active_order_map[order_id]
                     if filled > 0:
                         logger.info(f"Trade {order_id} for {sym} is PARTIALLY FILLED: {filled}/{trade['qty']}")
                         self.db.update_trade_status(order_id, "OPEN", filled_qty=filled)
                         
                # Check if it has transitioned entirely into an open position
                elif sym in active_pos_symbols:
                     pos_size = active_pos_symbols[sym]
                     # Position was opened based on this limit
                     self.db.update_trade_status(order_id, "OPEN_POSITION", filled_qty=pos_size)
                     
                # Neither an active order nor an open position -> therefore it hit SL, TP, or was canceled entirely
                else:
                    logger.info(f"Trade {trade['exchange_order_id']} for {trade['symbol']} no longer active on Bybit. Closing in DB.")
                    self.db.update_trade_status(trade['exchange_order_id'], "CLOSED_RECONCILED")
                    # Bybit v5 partial fills require us to monitor execution qty against db qty if needed. 
                    pass
        except Exception as e:
            logger.error(f"Reconciliation error: {e}")

    @track_performance(layer_name="portfolio", event_name="cancel_stagnant_orders")
    async def cancel_stale_orders(self):
        stagnant_trades = self.db.get_stagnant_trades(hours_threshold=16)
        for trade in stagnant_trades:
            logger.info(f"Cancelling stagnant trade: {trade['exchange_order_id']} for {trade['symbol']}")
            if self.api_key != "dummy_key":
                try: cancel_grid_circuit_breaker_raw(self.api_key, self.api_secret, trade['symbol'])
                except: pass
            self.db.update_trade_status(trade['exchange_order_id'], "CANCELLED_TIME_DECAY")

    @track_performance(layer_name="orchestrator", event_name="execute_macro_cycle")
    async def execute_cycle(self):
        logger.info("Starting V5 Macro-Sniper Cycle")
        await self.reconcile_state_with_exchange()
        await self.cancel_stale_orders()
        
        open_trades = self.db.get_open_trades()
        if len(open_trades) >= 10:
            logger.warning(f"Global exposure cap reached ({len(open_trades)}). Skipping new entries.")
            return

        try:
            macro_task = asyncio.create_task(self.macro_client.get_global_liquidity_trend())
            bybit_task = asyncio.create_task(self.scanner.get_top_volatile_symbols(limit=20))
            macro_data, top_symbols_raw = await asyncio.gather(macro_task, bybit_task)
            
            macro_trend = macro_data.get("trend", "NEUTRAL")
            
            btc_lead_lag_status = "NEUTRAL"
            if self.api_key != "dummy_key":
                try:
                    btc_lead_lag_status = await asyncio.to_thread(check_lead_lag)
                    if btc_lead_lag_status is None:
                        btc_lead_lag_status = "NEUTRAL"
                except: pass
            logger.info(f"Macro G7 Liquidity Trend: {macro_trend}")
            
            symbols = [s['symbol'] for s in top_symbols_raw]
            if not symbols: return
                
            batch_data = await self.scanner.fetch_coinalyze_batch(symbols)
            
            for data in batch_data:
                if isinstance(data, Exception) or 'symbol' not in data: continue
                    
                symbol = data['symbol']
                klines = data.get('klines')
                if not klines: continue  # Skip if no real market data could be fetched
                current_price = data.get('current_price')
                if not current_price: continue
                vwap = calculate_vwap(klines)
                current_oi = data.get('current_oi', 1000)
                median_60d_oi = data.get('median_60d_oi', 1000)
                cvd_z = data.get('cvd_z_score', 0.0)
                trap_ratio = calculate_trap_ratio(current_oi, data.get('turnover_24h', 5000) or 5000)
                
                # Extract volumes for starvation block
                vols = [k.get('volume', 0) for k in klines]
                current_vol = vols[-1] if vols else 0
                import statistics
                median_30d_vol = statistics.median(vols[-30:]) if len(vols) >= 30 else 0
                
                # --- PRE-EXECUTION GUARDS (HFT LAYER) ---
                spoofing_detected = False
                if self.api_key != "dummy_key":
                    try:
                        spoofing_detected = await asyncio.to_thread(detect_spoofing, symbol, self.api_key, self.api_secret)
                    except: pass
                    try:
                        spoofing_detected = await asyncio.to_thread(detect_spoofing, symbol, self.api_key, self.api_secret)
                    except: pass
                    
                signal = get_alpha_signal(current_price, vwap, current_oi, median_60d_oi, cvd_z, trap_ratio, spoofing_detected, btc_lead_lag_status, median_30d_vol, current_vol)
                
                hmm_toxic = False
                if signal != "NEUTRAL" and self.api_key != "dummy_key":
                    async def run_markov_hmm():
                        ofi_series = []
                        async with aiohttp.ClientSession() as session:
                            for _ in range(12):
                                ob = await get_orderbook_async(symbol, session)
                                ob_formatted = {
                                   'bids': [(float(p), float(s)) for p, s in ob.get('b', [])],
                                   'asks': [(float(p), float(s)) for p, s in ob.get('a', [])]
                                }
                                ofi_series.append(calculate_ofi(ob_formatted))
                                await asyncio.sleep(1.5)
                        # Offload the CPU-heavy HMM fitting to a thread
                        return await asyncio.to_thread(lambda: evaluate_market_regime(ofi_series).get('is_toxic', False))
                        
                    try:
                        logger.info(f"Signal {signal} generated for {symbol}. Running Markov Chain Guard (18s)...")
                        hmm_toxic = await run_markov_hmm()
                    except Exception as e:
                        logger.error(f"Markov guard failed: {e}")
                        hmm_toxic = True
                        

                if signal == "NEUTRAL" or hmm_toxic: continue
                    
                if signal == "LONG" and macro_trend == "BEARISH":
                    logger.warning(f"Blocked LONG on {symbol} due to BEARISH G7 Liquidity.")
                    continue
                    
                atr = calculate_atr(klines, period=7)
                if atr <= 0.0:
                    atr = current_price * 0.05 # fallback protection
                
                entry_offset = atr * 0.2
                if signal == "LONG":
                    safe_entry = current_price - entry_offset
                else: 
                    safe_entry = current_price + entry_offset
                
                # Fetch dynamically resolving GEX Magnet walls and ATR SL
                raw_tp, raw_sl = await self.sizer.resolve_dynamic_stops(
                    signal=signal, current_price=safe_entry, atr=atr, gex_provider=self.gex_provider
                )
                
                from decimal import Decimal
                # STRICLY NORMALIZE FLOATS: Prevent scientific notation crash for Bybit V5
                safe_entry = float(Decimal(str(safe_entry)).normalize())
                sl_price = float(Decimal(str(raw_sl)).normalize())
                tp_price = float(Decimal(str(raw_tp)).normalize())
                
                qty_step = data.get('qty_step', 0.01)

                # -- DYNAMIC HMM POSITION SIZING --
                # Calculate historical VWAP deviations to feed into the HMM Regime Detector
                vwap_history = []
                # Reconstruct historical VWAPs efficiently for the past 30 periods
                for i in range(30, 0, -1):
                    vwap_hist = calculate_vwap(klines[:-i], period=48)
                    vwap_history.append(compute_vwap_deviation(klines[-i][4], vwap_hist))
                
                macro_regime = evaluate_vwap_macro_regime(vwap_history)
                dynamic_risk = self.sizer.risk_usd
                
                if macro_regime['state'] != -1:
                    if macro_regime['is_trending']:
                        dynamic_risk = self.sizer.risk_usd  # Full Risk for clear impulse/trend
                    else:
                        dynamic_risk = self.sizer.risk_usd * Decimal('0.33')  # 1/3 Kelly (Contraction/Range mode)
                        logger.info(f"[{symbol}] HMM Ranging Market Detected. Reducing risk to ${dynamic_risk}")
                # ---------------------------------
                
                qty = self.sizer.calculate_qty(safe_entry, sl_price, qty_step=qty_step, override_risk_usd=float(dynamic_risk))
                
                if not self.sizer.validate_minimum_notional(qty, safe_entry): continue
                    
                bybit_side = "Buy" if signal == "LONG" else "Sell"
                logger.info(f"Submitting {signal} for {symbol} at {safe_entry} with SL {sl_price} and TP {tp_price}")
                
                import json
                rationale = {
                    "macro_trend": macro_trend,
                    "hmm_regime": macro_regime,
                    "hmm_toxic": hmm_toxic,
                    "cvd_z_score": cvd_z,
                    "trap_ratio": trap_ratio,
                    "spoofing_detected": spoofing_detected,
                    "volume_starvation_ratio": float(current_vol / median_30d_vol) if median_30d_vol > 0 else 0,
                    "atr_value": atr,
                    "vwap_deviation": compute_vwap_deviation(current_price, vwap),
                    "gex_magnet_target": tp_price
                }
                rationale_str = json.dumps(rationale)
                
                if self.api_key == "dummy_key":
                    mock_exchange_order_id = f"uuid-mock-{symbol}-{bybit_side}"
                    self.db.record_open_trade(mock_exchange_order_id, symbol, bybit_side, qty, safe_entry, sl_price, tp_price, f"Alpha {signal} Mock", rationale_str)
                else:
                    res = deploy_smart_grid_raw(self.api_key, self.api_secret, symbol, safe_entry, qty, atr, bybit_side)
                    if res and res.get("retCode") == 0:
                        order_id = res.get("result", {}).get("list", [{}])[0].get("orderId", f"manual-{symbol}")
                        self.db.record_open_trade(order_id, symbol, bybit_side, qty, safe_entry, sl_price, tp_price, f"Alpha {signal}", rationale_str)
                    else:
                        logger.error(f"Failed to place order for {symbol}: {res}")
                
        except Exception as e:
            logger.error(f"Cycle crashed gracefully: {e}")

if __name__ == "__main__":
    orchestrator = MasterOrchestrator()
    asyncio.run(orchestrator.execute_cycle())
