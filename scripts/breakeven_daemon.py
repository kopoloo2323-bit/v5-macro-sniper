import os
import time
import hmac
import hashlib
import requests
import logging
import math
from dotenv import load_dotenv
from decimal import Decimal, ROUND_DOWN

logging.basicConfig(level=logging.INFO, format='%(message)s')

load_dotenv(os.path.expanduser('~/.hermes/.env'))
API_KEY = os.getenv('BYBIT_API_KEY')
API_SECRET = os.getenv('BYBIT_API_SECRET')

BYBIT_V5_URL = "https://api.bybit.com/v5"
ROI_THRESHOLD = 50.0  

def generate_signature(secret, payload):
    return hmac.new(bytes(secret, "utf-8"), payload.encode("utf-8"), hashlib.sha256).hexdigest()

def send_v5_request(method, endpoint, payload_str=""):
    url = BYBIT_V5_URL + endpoint
    timestamp = str(int(time.time() * 1000))
    recv_window = "5000"
    
    sign_payload = timestamp + API_KEY + recv_window + payload_str
    signature = generate_signature(API_SECRET, sign_payload)
    
    headers = {
        'X-BAPI-API-KEY': API_KEY, 'X-BAPI-SIGN': signature,
        'X-BAPI-TIMESTAMP': timestamp, 'X-BAPI-RECV-WINDOW': recv_window,
        'Content-Type': 'application/json'
    }
    
    try:
        if method == "GET":
            res = requests.get(url + "?" + payload_str, headers=headers).json()
        else:
            res = requests.post(url, data=payload_str, headers=headers).json()
        return res
    except Exception as e:
        return {"retCode": -1, "retMsg": str(e)}

def round_price(price, tick_size):
    d_val = Decimal(str(price))
    d_step = Decimal(str(tick_size))
    rounded = (d_val / d_step).quantize(Decimal('1'), rounding=ROUND_DOWN) * d_step
    return str(rounded.normalize())

def calculate_vwap_bands(klines):
    if not klines or len(klines) < 10: return None
    tps, vols = [], []
    cum_vol = 0.0
    cum_vol_price = 0.0
    
    for k in klines:
        tp = (float(k[2]) + float(k[3]) + float(k[4])) / 3.0
        v = float(k[5])
        tps.append(tp)
        vols.append(v)
        cum_vol += v
        cum_vol_price += tp * v
        
    if cum_vol <= 0: return None
    
    vwap = cum_vol_price / cum_vol
    var_sum = sum(v * ((tp - vwap) ** 2) for tp, v in zip(tps, vols))
    std_dev = math.sqrt(var_sum / cum_vol)
    
    return {
        "vwap": vwap, 
        "upper_3": vwap + 3 * std_dev, 
        "lower_3": vwap - 3 * std_dev
    }

def run_check():
    pos_data = send_v5_request("GET", "/position/list", "category=linear&settleCoin=USDT")
    if pos_data.get('retCode') == 0:
        positions = [p for p in pos_data['result']['list'] if float(p.get('size', 0)) > 0]
        
        # SHARED CACHE: Only fetch VWAP Klines once per symbol to save API limits
        vwap_cache = {}
        unique_symbols = list(set(p['symbol'] for p in positions))
        for sym in unique_symbols:
            kline_res = send_v5_request("GET", "/market/kline", f"category=linear&symbol={sym}&interval=15&limit=50")
            if kline_res.get('retCode') == 0:
                klines = kline_res['result']['list']
                vwap_cache[sym] = calculate_vwap_bands(klines)

        for p in positions:
            sym = p['symbol']
            side = p['side']
            entry = float(p['avgPrice'])
            mark = float(p['markPrice'])
            current_sl = float(p.get('stopLoss', 0))
            pnl = float(p['unrealisedPnl'])
            im = float(p['positionIM'])          
            cum_real = float(p.get('cumRealisedPnl', 0)) 
            idx = p['positionIdx']               
            size = float(p['size'])
            
            if im <= 0: continue
            
            roi = (pnl / im) * 100
            
            # --- FEATURE 2: 3-SIGMA VWAP EXTREMUM EXITS ---
            # Execute Market Close if price violates 3 SD bands
            vwap_bands = vwap_cache.get(sym)
            if vwap_bands:
                sigma_trigger = False
                if side == "Buy" and mark >= vwap_bands['upper_3']: sigma_trigger = True
                if side == "Sell" and mark <= vwap_bands['lower_3']: sigma_trigger = True
                
                if sigma_trigger:
                    logging.info(f"[{sym}] 🚨 3-SIGMA VWAP EXTREMUM REACHED! Mark ({mark}) surpassed VWAP band. Executing Market Close.")
                    close_side = "Sell" if side == "Buy" else "Buy"
                    payload = f'{{"category":"linear","symbol":"{sym}","orderType":"Market","side":"{close_side}","qty":"{size}","reduceOnly":true,"timeInForce":"IOC"}}'
                    send_v5_request("POST", "/order/create", payload)
                    continue # skip breakeven logic since we just closed it

            # --- FEATURE 1: ROBUST TRUE BREAKEVEN ---
            if roi >= ROI_THRESHOLD:
                res_info = send_v5_request("GET", "/market/instruments-info", f"category=linear&symbol={sym}")
                try: tick_size = res_info['result']['list'][0]['priceFilter']['tickSize']
                except: tick_size = "0.0001"
                
                funding_drain = abs(cum_real) / size if cum_real < 0 else 0.0
                total_offset = (entry * 0.0015) + funding_drain
                
                trigger = False
                new_sl = ""
                flash_crash_abort = False
                
                if side == "Buy":
                    true_be = entry + total_offset
                    if current_sl == 0 or current_sl < true_be:
                        trigger = True
                        new_sl = round_price(true_be, tick_size)
                        if mark <= true_be: flash_crash_abort = True
                        
                elif side == "Sell":
                    true_be = entry - total_offset
                    if current_sl == 0 or current_sl > true_be:
                        trigger = True
                        new_sl = round_price(true_be, tick_size)
                        if mark >= true_be: flash_crash_abort = True
                
                if trigger:
                    if flash_crash_abort:
                        logging.error(f"[{sym}] FLASH CRASH DETECTED. Mark Price ({mark}) already past True BE ({true_be}). Executing EMERGENCY MARKET CLOSE!")
                        close_side = "Sell" if side == "Buy" else "Buy"
                        payload = f'{{"category":"linear","symbol":"{sym}","orderType":"Market","side":"{close_side}","qty":"{size}","reduceOnly":true,"timeInForce":"IOC"}}'
                        response = send_v5_request("POST", "/order/create", payload)
                    else:
                        logging.info(f"[{sym}] ROI {roi:.1f}% -> Deploying True BE Stop ({new_sl}) using positionIdx {idx}.")
                        payload = f'{{"category":"linear","symbol":"{sym}","stopLoss":"{new_sl}","positionIdx":{idx}}}'
                        send_v5_request("POST", "/position/trading-stop", payload)

if __name__ == '__main__':
    run_check()
