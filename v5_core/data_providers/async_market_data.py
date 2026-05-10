import aiohttp
import asyncio

async def get_orderbook_async(symbol: str, session: aiohttp.ClientSession) -> dict:
    url = f"https://api.bybit.com/v5/market/orderbook?category=linear&symbol={symbol}&limit=50"
    async with session.get(url) as response:
        data = await response.json()
        if 'result' in data:
            return data['result']
        return {}
