import decimal
from decimal import Decimal, ROUND_DOWN
import logging
from typing import Tuple

logger = logging.getLogger(__name__)

class PositionSizer:
    def __init__(self, risk_usd: float):
        self.risk_usd = Decimal(str(risk_usd))

    def calculate_qty(self, entry_price: float, stop_loss_price: float, qty_step: float, override_risk_usd: float = None) -> float:
        entry = Decimal(str(entry_price))
        sl = Decimal(str(stop_loss_price))
        step = Decimal(str(qty_step))
        active_risk = Decimal(str(override_risk_usd)) if override_risk_usd is not None else self.risk_usd
        if entry == sl: 
            raise ValueError("Entry price cannot equal Stop Loss price.")
        risk_per_token = abs(entry - sl)
        raw_qty = active_risk / risk_per_token
        quantized_qty = (raw_qty / step).quantize(Decimal('1'), rounding=ROUND_DOWN) * step
        return float(quantized_qty)

    def validate_minimum_notional(self, qty: float, price: float, min_notional: float = 5.0) -> bool:
        return (qty * price) >= min_notional

    async def resolve_dynamic_stops(self, signal: str, current_price: float, atr: float, gex_provider=None, rr_ratio: float = 1.5) -> Tuple[float, float]:
        """
        Calculates SL using protective ATR. 
        Calculates TP aiming for Deribit GEX Options Walls.
        If the GEX wall provides a worse Risk-Reward than standard ATR multiplier, it falls back to ATR.
        """
        if signal not in ["LONG", "SHORT"]:
            raise ValueError(f"Invalid signal type '{signal}' provided.")
            
        base_tp = 0.0
        sl = 0.0
        
        if signal == "LONG":
            sl = current_price - atr
            base_tp = current_price + (atr * rr_ratio)
        else:  # SHORT
            sl = current_price + atr
            base_tp = current_price - (atr * rr_ratio)

        # Attempt to use Options Magnet Wall
        if gex_provider:
            try:
                walls = await gex_provider.get_gamma_walls("BTC")
                if signal == "LONG" and walls["upper_call_wall"] > current_price:
                    # Is the Wall better than our base TP?
                    if walls["upper_call_wall"] > base_tp:
                        return walls["upper_call_wall"], sl
                elif signal == "SHORT" and walls["lower_put_wall"] < current_price:
                    # For shorts, a 'better' TP is a LOWER price.
                    if walls["lower_put_wall"] < base_tp:
                        return walls["lower_put_wall"], sl
            except Exception as e:
                logger.warning(f"GEX Provider resolution failed, falling back to ATR TP: {e}")

        # Fallback to mathematical ATR multiplier if no GEX provider, wall too close, or error
        return base_tp, sl
