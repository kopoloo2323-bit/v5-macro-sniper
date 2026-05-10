"""
Scanner and VWAP Structure Test Suite

This script replicates the core Bybit V5 structure logic for validating "Mean Reversion" quantitative criteria. It isolates VWAP deviation calculations and micro-CVD accumulation proxy logic.

Run this defensively via Python before proposing a coin to the macro-sniper logic, to prove structural validity.

Dependencies: requests, numpy
"""
import requests
import json
import numpy as np

def scan_for_perfect_setup(min_turnover_usd=30_000_000, target_vwap_dev=-0.8, cvd_lookback=10):
    url = "https://api.bybit.com/v5/market/tickers?category=linear"
    try:
        r = requests.get(url, timeout=10).json()
        if r.get("retCode") != 0:
            return {"error": "Failed fetching tickers"}
            
        tickers = r["result"]["list"]
        tradable = [t for t in tickers if float(t.get("turnover24h", 0)) > min_turnover_usd]
        
        valid_setups = []
        for t in tradable:
            symbol = t["symbol"]
            k_url = f"https://api.bybit.com/v5/market/kline?category=linear&symbol={symbol}&interval=15&limit=200"
            
            try:
                kr = requests.get(k_url, timeout=5).json()
                if kr.get("retCode") == 0:
                    klines = kr["result"]["list"][::-1]
                    if len(klines) < 50:
                        continue
                        
                    closes = np.array([float(k[4]) for k in klines])
                    vols = np.array([float(k[5]) for k in klines])
                    highs = np.array([float(k[2]) for k in klines])
                    lows = np.array([float(k[3]) for k in klines])
                    tp = (highs + lows + closes) / 3
                    
                    period = 24
                    vwap_arr = []
                    for i in range(len(tp)):
                        if i < period - 1:
                            vwap_arr.append(np.nan)
                        else:
                            w_tp = tp[i-period+1:i+1]
                            w_vol = vols[i-period+1:i+1]
                            vwap_arr.append(np.sum(w_tp * w_vol) / np.sum(w_vol) if np.sum(w_vol)>0 else w_tp[-1])
                            
                    current_price = closes[-1]
                    current_vwap = vwap_arr[-1]
                    dev = ((current_price - current_vwap) / current_vwap) * 100
                    
                    if dev > target_vwap_dev:
                        continue
                        
                    cvd = 0
                    for k in klines[-cvd_lookback:]:
                        o, c, v = float(k[1]), float(k[4]), float(k[5])
                        cvd += v if c > o else -v
                        
                    if cvd > 0:
                        valid_setups.append({
                            "symbol": symbol,
                            "price": current_price,
                            "vwap_deviation": round(dev, 2),
                            "cvd_proxy": round(cvd, 2),
                            "turnover_24h": round(float(t.get("turnover24h", 0))/1_000_000, 2)
                        })
            except Exception:
                continue
                
        return sorted(valid_setups, key=lambda x: x["turnover_24h"], reverse=True)
        
    except Exception as e:
        return {"error": str(e)}

if __name__ == "__main__":
    print(json.dumps(scan_for_perfect_setup(), indent=2))
