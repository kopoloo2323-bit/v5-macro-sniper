import requests
import time
import sys

def check_lead_lag():
    """
    Checks BTC's state for lead-lag alignment.
    """
    url = "https://api.bybit.com/v5/market/tickers"
    params = {"category": "linear"}
    res = requests.get(url, params=params).json()
    
    if res.get('retCode') != 0:
        print("Failed to fetch Bybit tickers")
        return
        
    tickers = res.get('result', {}).get('list', [])
    
    btc = next((t for t in tickers if t['symbol'] == 'BTCUSDT'), None)
    if not btc:
        print("BTCUSDT not found.")
        return
        
    btc_high = float(btc['highPrice24h'])
    btc_low = float(btc['lowPrice24h'])
    btc_current = float(btc['lastPrice'])
    btc_volatility_pct = ((btc_high - btc_low) / btc_low) * 100
    
    if btc_volatility_pct > 3.0:
        if btc_current > btc_low + (btc_high - btc_low) * 0.8:
             return "BULLISH_BREAKOUT"
        elif btc_current < btc_low + (btc_high - btc_low) * 0.2:
             return "BEARISH_DUMP"
             
    return "NEUTRAL"

if __name__ == "__main__":
    check_lead_lag()