import aiohttp
import asyncio

class MacroLiquidityClient:
    def __init__(self, apify_token: str, fred_key: str):
        self.apify_token = apify_token
        self.fred_key = fred_key
        
    async def get_global_liquidity_trend(self) -> dict:
        if not self.apify_token or not self.fred_key: return {"trend": "NEUTRAL", "error": "Missing key"}
        url = "https://api.apify.com/v2/acts/innocent_goodness~global-liquidity-index/run-sync-get-dataset-items"
        params, payload = {"token": self.apify_token}, {"fred_api_key": self.fred_key}
        try:
            async with aiohttp.ClientSession() as session:
                async with session.post(url, params=params, json=payload, timeout=60) as resp:
                    if resp.status in (200, 201):
                        data = await resp.json()
                        if isinstance(data, list) and len(data) > 0 and isinstance(data[0], dict):
                            composite = data[0].get('composite', {})
                            return {"trend": composite.get('liquidity_trend', 'NEUTRAL'), "value_trillions": composite.get('global_liquidity_index_usd_trillions', 0.0)}
                    return {"trend": "NEUTRAL"}
        except Exception as e:
            logger.error(f"Apify error: {e}")
            raise Exception(f"Macro Apify Error: {e}")
