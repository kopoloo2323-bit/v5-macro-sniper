import aiohttp
import asyncio
from datetime import datetime, timezone
from typing import Dict, Optional

class OptionsGEXProvider:
    """
    Fetches Open Interest from Deribit to identify Gamma/Open Interest walls.
    These walls act as physical magnets/resistance for Take-Profit targeting.
    """
    def __init__(self):
        self.base_url = "https://deribit.com/api/v2/public/get_book_summary_by_currency"

    async def get_gamma_walls(self, currency: str = "BTC") -> Dict[str, float]:
        params = {
            "currency": currency,
            "kind": "option"
        }
        
        async with aiohttp.ClientSession() as session:
            async with session.get(self.base_url, params=params, timeout=10) as response:
                if response.status != 200:
                    raise ConnectionError(f"Deribit API Error: {response.status}")
                
                data = await response.json()
                if "result" not in data:
                    raise ValueError(f"Malformed Deribit response")
                
                instruments = data["result"]
                if not instruments:
                    return {"spot_price": 0.0, "upper_call_wall": 0.0, "lower_put_wall": 0.0}

                # 1. Safely establish the current spot index price first
                current_spot = 0.0
                for item in instruments:
                    if item.get("estimated_delivery_price"):
                        current_spot = item.get("estimated_delivery_price")
                        break
                
                if current_spot == 0.0:
                    raise ValueError("Deribit API failed to provide estimated_delivery_price (Spot)")

                max_call_oi = 0.0
                max_put_oi = 0.0
                upper_call_wall = 0.0
                lower_put_wall = 0.0
                
                now = datetime.now(timezone.utc)

                for item in instruments:
                    parts = item["instrument_name"].split("-")
                    if len(parts) != 4:
                        continue
                    
                    # 2. Expiration Date Filter
                    expiry_str = parts[1] # e.g. '27MAY22'
                    try:
                        expiry_date = datetime.strptime(expiry_str, "%d%b%y").replace(tzinfo=timezone.utc)
                    except ValueError:
                        continue
                    
                    days_to_expiry = (expiry_date - now).days
                    # Restrict to options expiring within 14 days (Short-term gravitational effect)
                    if days_to_expiry < 0 or days_to_expiry > 14:
                        continue

                    strike = float(parts[2])
                    opt_type = parts[3] # 'C' or 'P'
                    oi = item.get("open_interest", 0.0)
                    
                    # 3. OTM Filter Constraints
                    if opt_type == 'C' and strike > current_spot and oi > max_call_oi:
                        max_call_oi = oi
                        upper_call_wall = strike
                        
                    if opt_type == 'P' and strike < current_spot and oi > max_put_oi:
                        max_put_oi = oi
                        lower_put_wall = strike
                
                if upper_call_wall == 0.0:
                    raise ValueError("No valid upper call wall derived from Deribit data.")
                if lower_put_wall == 0.0:
                    raise ValueError("No valid lower put wall derived from Deribit data.")

                return {
                    "spot_price": current_spot,
                    "upper_call_wall": upper_call_wall,
                    "lower_put_wall": lower_put_wall
                }
