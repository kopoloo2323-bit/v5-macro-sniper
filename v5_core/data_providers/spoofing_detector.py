import time
import requests

def get_orderbook(symbol: str) -> dict:
    url = f"https://api.bybit.com/v5/market/orderbook?category=linear&symbol={symbol}&limit=50"
    response = requests.get(url)
    response.raise_for_status()
    data = response.json()
    if data.get('retCode') != 0:
        raise Exception(f"API Error: {data.get('retMsg')}")
    return data.get('result', {})

def find_thickest_wall(orderbook_side: list, best_price: float, threshold_pct: float = 0.05) -> tuple:
    """Finds the thickest wall within threshold_pct of best_price."""
    thickest_wall_price = 0.0
    thickest_wall_size = 0.0
    
    for level in orderbook_side:
        price = float(level[0])
        size = float(level[1])
        
        # Check if price is within threshold
        if abs(price - best_price) / best_price <= threshold_pct:
            if size > thickest_wall_size:
                thickest_wall_size = size
                thickest_wall_price = price
                
    return thickest_wall_price, thickest_wall_size

def detect_spoofing(symbol: str, api_key: str, api_secret: str, side: str = 'Buy', wait_time: float = 5, threshold_pct: float = 0.05) -> bool:
    try:
        # Snapshot 1
        ob1 = get_orderbook(symbol)
        if not ob1.get('b') or not ob1.get('a'):
            return False

        if side == 'Buy':
            levels = ob1['b']
            best_price = float(levels[0][0])
            wall_price1, wall_size1 = find_thickest_wall(levels, best_price, threshold_pct)
        else:
            levels = ob1['a']
            best_price = float(levels[0][0])
            wall_price1, wall_size1 = find_thickest_wall(levels, best_price, threshold_pct)

        if wall_size1 == 0:
            return False # No significant wall found

        time.sleep(wait_time)

        # Snapshot 2
        ob2 = get_orderbook(symbol)
        if not ob2.get('b') or not ob2.get('a'):
            return False

        if side == 'Buy':
            levels = ob2['b']
            best_price2 = float(levels[0][0])
            wall_price2, wall_size2 = find_thickest_wall(levels, best_price2, threshold_pct)
            
            original_wall_size_in_ob2 = 0.0
            for p, s in levels:
                if float(p) == wall_price1:
                    original_wall_size_in_ob2 = float(s)
                    break
            
            if original_wall_size_in_ob2 < wall_size1 * 0.5:
                 if best_price2 <= wall_price1:
                     return False 
                 return True # Spoofed (pulled without executing)
            return False

        else:
            levels = ob2['a']
            best_price2 = float(levels[0][0])
            wall_price2, wall_size2 = find_thickest_wall(levels, best_price2, threshold_pct)
            
            original_wall_size_in_ob2 = 0.0
            for p, s in levels:
                if float(p) == wall_price1:
                    original_wall_size_in_ob2 = float(s)
                    break
                    
            if original_wall_size_in_ob2 < wall_size1 * 0.5:
                 if best_price2 >= wall_price1:
                     return False
                 return True 
            return False

    except Exception as e:
        raise Exception(f"Orderbook error: {e}")