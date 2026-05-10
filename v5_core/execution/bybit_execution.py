import time
import hmac
import hashlib
import json
import urllib.request
import urllib.error
from decimal import Decimal, ROUND_DOWN

BYBIT_V5_URL = "https://api.bybit.com/v5"

def generate_signature(api_secret: str, timestamp: str, api_key: str, recv_window: str, payload: str) -> str:
    param_str = timestamp + api_key + recv_window + payload
    return hmac.new(bytes(api_secret, "utf-8"), param_str.encode("utf-8"), hashlib.sha256).hexdigest()

def send_v5_request(method: str, endpoint: str, api_key: str, api_secret: str, payload_dict: dict = None):
    url = BYBIT_V5_URL + endpoint
    timestamp = str(int(time.time() * 1000))
    recv_window = "5000"
    
    # Bybit HMAC Rule: for GET, the payload signed must be strictly the exact sorted query string.
    # Our previous naive dictionary dump failed the HMAC check on GET requests.
    payload_str = ''
    if method == "GET" and payload_dict:
        # Sort params as required by some exchanges (Bybit doesn't strictly demand sort if raw string matches query, but matching is vital)
        query_string = urllib.parse.urlencode({k: str(v) for k, v in payload_dict.items() if v is not None})
        url += f"?{query_string}"
        payload_str = query_string # For GET, signature payload is the query string itself
    elif method in ["POST", "PUT"] and payload_dict:
        payload_str = json.dumps(payload_dict)
        
    signature = generate_signature(api_secret, timestamp, api_key, recv_window, payload_str)
    headers = {
        'X-BAPI-API-KEY': api_key, 'X-BAPI-SIGN': signature,
        'X-BAPI-TIMESTAMP': timestamp, 'X-BAPI-RECV-WINDOW': recv_window,
        'Content-Type': 'application/json'
    }
    
    req = urllib.request.Request(url, data=payload_str.encode('utf-8') if method in ["POST", "PUT"] else None, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req) as response:
            return json.loads(response.read().decode())
    except urllib.error.HTTPError as e:
        return {"retCode": -1, "retMsg": f"HTTPError: {e.code} - {e.read().decode()}"}

def get_instrument_info(api_key: str, secret: str, symbol: str):
    res = send_v5_request("GET", "/market/instruments-info", api_key, secret, {"category": "linear", "symbol": symbol})
    if res and res.get("retCode") == 0 and res.get("result", {}).get("list"):
        info = res["result"]["list"][0]
        qty_step = info.get("lotSizeFilter", {}).get("qtyStep", "1")
        tick_size = info.get("priceFilter", {}).get("tickSize", "0.1")
        return {"qtyStep": qty_step, "tickSize": tick_size}
    return {"qtyStep": "1", "tickSize": "0.1"}

def round_step(value: float, step: str) -> str:
    d_val = Decimal(str(value))
    if 'e' in str(value).lower():
        d_val = Decimal(f"{value:.10f}")
    d_step = Decimal(step)
    rounded = (d_val / d_step).quantize(Decimal('1'), rounding=ROUND_DOWN) * d_step
    # Quantize to eliminate trailing zeros and scientific notation
    return str(rounded.normalize())

def deploy_smart_grid_raw(api_key: str, secret: str, symbol: str, entry_price: float, qty: float, atr: float, side: str = "Buy"):
    info = get_instrument_info(api_key, secret, symbol)
    safe_qty = round_step(qty, info["qtyStep"])
    if float(safe_qty) <= 0: return {"retCode": -1, "retMsg": "Quantity rounded to 0"}
    
    entry_offset = atr * 0.2
    sl_distance = atr * 1.5
    tp_distance = atr * 4.5
    
    if side == "Buy":
        safe_entry = entry_price - entry_offset
        stop_loss = safe_entry - sl_distance
        take_profit = safe_entry + tp_distance
    else: 
        safe_entry = entry_price + entry_offset
        stop_loss = safe_entry + sl_distance
        take_profit = safe_entry - tp_distance
        
    payload = {
        "category": "linear",
        "request": [{
            "symbol": symbol, "orderType": "Limit", "side": side, "qty": safe_qty,
            "price": round_step(safe_entry, info["tickSize"]), "timeInForce": "PostOnly",
            "stopLoss": round_step(stop_loss, info["tickSize"]), "takeProfit": round_step(take_profit, info["tickSize"])
        }]
    }
    return send_v5_request("POST", "/order/create-batch", api_key, secret, payload)

def emergency_exit_market(api_key: str, secret: str, symbol: str, position_qty: float, side: str):
    info = get_instrument_info(api_key, secret, symbol)
    safe_qty = round_step(position_qty, info["qtyStep"])
    exit_side = "Sell" if side == "Buy" else "Buy"
    payload = {
        "category": "linear", "symbol": symbol, "orderType": "Market", 
        "side": exit_side, "qty": safe_qty, "reduceOnly": True, "timeInForce": "IOC"
    }
    return send_v5_request("POST", "/order/create", api_key, secret, payload)

def cancel_grid_circuit_breaker_raw(api_key: str, secret: str, symbol: str):
    return send_v5_request("POST", "/order/cancel-all", api_key, secret, {"category": "linear", "symbol": symbol})


def get_open_positions(api_key: str, secret: str, symbol: str = None):
    payload = {"category": "linear", "settleCoin": "USDT"}
    if symbol: payload["symbol"] = symbol
    res = send_v5_request("GET", "/position/list", api_key, secret, payload)
    if res and res.get("retCode") == 0:
        list_pos = res.get("result", {}).get("list", [])
        return [p for p in list_pos if float(p.get("size", 0)) > 0]
    return []

def get_open_orders(api_key: str, secret: str, symbol: str = None):
    payload = {"category": "linear", "settleCoin": "USDT"}
    if symbol: payload["symbol"] = symbol
    res = send_v5_request("GET", "/order/realtime", api_key, secret, payload)
    if res and res.get("retCode") == 0:
        list_orders = res.get("result", {}).get("list", [])
        return list_orders
    return []
