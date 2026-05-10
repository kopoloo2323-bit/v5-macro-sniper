import sys
import os
from bybit_raw_execution import deploy_smart_grid_raw, get_instrument_info

api_key = os.environ.get("BYBIT_API_KEY")
api_secret = os.environ.get("BYBIT_API_SECRET")

if not api_key or not api_secret:
    print("Zero Bybit Keys. Check env. Mocking execution details.")
    api_key = "dummy"
    api_secret = "dummy"
    
res = deploy_smart_grid_raw(api_key, api_secret, "OPUSDT", 0.16483, float(2.0/0.0032), 0.002133, "Buy")
print(f"Bybit Batch Order Response: {res}")
