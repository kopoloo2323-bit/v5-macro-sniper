from decimal import Decimal

class OrderRouter:
    def __init__(self, api_key: str, api_secret: str):
        self.api_key = api_key
        self.api_secret = api_secret

    def _format_float(self, value: float) -> str:
        d = Decimal(str(value))
        return format(d, 'f')

    def build_order_payload(self, symbol: str, side: str, qty: float, price: float, sl: float = None, tp: float = None, mode: str = "MAKER_ONLY") -> dict:
        if qty <= 0 or price <= 0: raise ValueError("Values bounds exceeded")
        payload = {"category": "linear", "symbol": symbol, "side": side, "orderType": "Limit", "qty": self._format_float(qty), "price": self._format_float(price), "positionIdx": 0, "reduceOnly": False}
        if mode == "MAKER_ONLY": payload["timeInForce"] = "PostOnly"
        elif mode == "CHASER": payload["timeInForce"] = "IOC"
        if sl or tp: payload["tpslMode"] = "Full"
        if sl: payload["stopLoss"] = self._format_float(sl); payload["slTriggerBy"] = "MarkPrice"
        if tp: payload["takeProfit"] = self._format_float(tp); payload["tpTriggerBy"] = "MarkPrice"
        return payload
