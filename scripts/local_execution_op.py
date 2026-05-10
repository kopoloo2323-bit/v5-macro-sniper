import asyncio
import os
import sys

# Ensure Python can find the local modules
sys.path.insert(0, os.path.expanduser("~/.hermes/skills/macro-trading/v5-macro-sniper"))

from v5_core.execution.order_router import route_order_to_bybit
from v5_core.risk_management.position_sizing import calculate_position_size
from decimal import Decimal

# User configuration / Env
api_key = os.environ.get("BYBIT_API_KEY")
api_secret = os.environ.get("BYBIT_API_SECRET")

if not api_key or not api_secret:
    print("ERROR: Bybit keys not found in environment.")
    sys.exit(1)

# Critic Validated Output for OPUSDT
symbol = "OPUSDT"
entry_price = "0.16440"
stop_loss = "0.16120"
take_profit = "0.17400"
safe_risk_usd = 2.00 # Max risk

async def main():
    # Attempting to load dynamic step size and position sizes
    from pybit.unified_trading import HTTP
    session = HTTP(testnet=False, api_key=api_key, api_secret=api_secret)
    
    try:
        res = session.get_instruments_info(category="linear", symbol=symbol)
        qty_step = res["result"]["list"][0]["lotSizeFilter"]["qtyStep"]
    except Exception as e:
        print(f"Failed to get qty step: {e}")
        return
        
    print(f"Tick Size/Qty Step acquired: {qty_step}")
    
    # 1. Calc qty based on Risk rule (USD Max drawdown)
    # distance to SL
    distance = Decimal(entry_price) - Decimal(stop_loss)
    raw_qty = Decimal(safe_risk_usd) / distance
    
    # Round qty
    step_dec = Decimal(qty_step)
    qty = str((raw_qty // step_dec) * step_dec)
    
    print(f"Calculated Qty: {qty} OP for ${safe_risk_usd} risk.")
    
    # 2. Fire the post-only limit order payload based on strict V5 structure
    order_payload = {
        "symbol": symbol,
        "side": "Buy",
        "orderType": "Limit",
        "qty": qty,
        "price": entry_price,
        "timeInForce": "PostOnly", # Maker survive rule
        "takeProfit": take_profit,
        "stopLoss": stop_loss,
        "tpslMode": "Full",
        "category": "linear",
    }
    
    print("Executing Maker-only limit payload via V5 Order Router...")
    rationale = {"trigger": "actor_critic_v5", "vwap_dev": -0.8, "cvd": 1.3}
    
    try:
        response = await route_order_to_bybit(order_payload, rationale_data=rationale)
        print("Response:", response)
    except Exception as e:
        print("Execution failed:", e)

if __name__ == "__main__":
    asyncio.run(main())
