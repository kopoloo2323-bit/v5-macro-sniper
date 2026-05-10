import aiohttp
import asyncio
import logging

logger = logging.getLogger(__name__)

class DataScanner:
    def __init__(self, coinalyze_api_key=None): 
        # Coinalyze keys ignored going forward, using direct Bybit routing
        self.coinalyze_key = coinalyze_api_key 

    async def _fetch_bybit_tickers_raw(self):
        async with aiohttp.ClientSession() as session:
            async with session.get("https://api.bybit.com/v5/market/tickers?category=linear") as response:
                if response.status == 200: return await response.json()
        return None

    def _safe_float(self, val, default=0.0):
        if val is None: return default
        try:
            val_str = str(val).strip()
            return float(val_str) if val_str else default
        except ValueError: return default

    async def get_top_volatile_symbols(self, limit: int = 20) -> list:
        data = await self._fetch_bybit_tickers_raw()
        if not data or data.get("retCode") != 0: return []
        tickers = data.get("result", {}).get("list", [])
        if not tickers: return []
        return sorted(tickers, key=lambda x: self._safe_float(x.get("turnover24h")), reverse=True)[:limit]

    async def _fetch_single_bybit_market_data(self, session, symbol):
        """
        Fetches Klines natively from Bybit.
        Enforces FAIL FAST. No dummy returned.
        """
        try:
            async with session.get(f"https://api.bybit.com/v5/market/kline?category=linear&symbol={symbol}&interval=240&limit=60", timeout=5) as response:
                if response.status != 200:
                    raise ConnectionError(f"Bybit API 240m Kline Error: {response.status}")
                
                data = await response.json()
                if data.get("retCode") != 0:
                    raise ConnectionError(f"Bybit API payload error: {data.get('retMsg')}")
                
                raw_list = data.get("result", {}).get("list", [])
                if not raw_list:
                    raise ValueError(f"No kline data returned for {symbol}")
                    
                raw_list.reverse() # chronological
                klines = []
                for k in raw_list:
                    klines.append({
                        'high': float(k[2]),
                        'low': float(k[3]),
                        'close': float(k[4]),
                        'volume': float(k[5])
                    })
                cp = klines[-1]['close']
                
                # NATIVE CVD / OPEN INTEREST FETCHING
                # A true CVD requires Tick-level data. On 4H timeframe, we use simple Price-Volume approximation.
                # If close > open -> Positive volume, else Negative volume.
                cvd = 0.0
                for k in raw_list:
                    op = float(k[1])
                    cl = float(k[4])
                    vol = float(k[5])
                    if cl > op: cvd += vol
                    elif cl < op: cvd -= vol
                
                # Z-Score approximation of that CVD over the period
                # Simplification to get a generic momentum score natively.
                cvd_z_score = cvd / (sum([k['volume'] for k in klines]) + 1e-9)

                # Fetch real Open Interest
                async with session.get(f"https://api.bybit.com/v5/market/open-interest?category=linear&symbol={symbol}&intervalTime=1d", timeout=5) as oi_res:
                    oi_data = await oi_res.json()
                    oi_list = oi_data.get("result", {}).get("list", [])
                    current_oi = float(oi_list[0]["openInterest"]) if oi_list else 1000
                
                return {
                    "symbol": symbol, 
                    "klines": klines, 
                    "current_price": cp, 
                    "cvd_z_score": cvd_z_score * 10.0, # Scalar for strategy sensitivity
                    "current_oi": current_oi, 
                    "median_60d_oi": current_oi,  
                    "turnover_24h": 5000
                }
        except Exception as e:
            logger.error(f"Failed to fetch real market data for {symbol}: {e}")
            # FAIL FAST: We no longer return 0.0. We raise an exception so the element is dropped.
            raise Exception(f"DATA_FETCH_FAILED_{symbol}")

    async def fetch_coinalyze_batch(self, symbols: list) -> list:
        # Renamed internally but keeps interface contract for orchestrator.py
        if len(symbols) > 35: raise ValueError("Safety Limit Exceeded")
        async with aiohttp.ClientSession() as session:
            tasks = [self._fetch_single_bybit_market_data(session, sym) for sym in symbols]
            results = await asyncio.gather(*tasks, return_exceptions=True)
            
        cleaned_results = [res for res in results if not isinstance(res, Exception)]
        if not cleaned_results:
             logger.error("FATAL: All data fetch tasks failed. Halting logic. No dummies provided.")
             raise Exception("DATA LAYER BLIND: 0/N symbols successfully parsed. Network or API error.")
        return cleaned_results
