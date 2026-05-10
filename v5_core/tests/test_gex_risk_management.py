import pytest
import asyncio
from v5_core.risk_management.position_sizing import PositionSizer

@pytest.mark.asyncio
async def test_gex_take_profit_targeting():
    """TDD: Verify that position sizer can resolve TP using Deribit Gamma Walls instead of pure ATR."""
    sizer = PositionSizer(risk_usd=5.0)
    
    # Mocking the Deribit call strictly to test math resolution
    class MockGexProvider:
        async def get_gamma_walls(self, currency="BTC"):
            return {
                "spot_price": 80000.0,
                "upper_call_wall": 85000.0,
                "lower_put_wall": 70000.0
            }
            
    # LONG SCENARIO (Current logic: if entry is 80000, SL is 78000 (ATR 2000))
    # Standard ATR TP (1.5x) would be 80000 + 3000 = 83000
    # GEX TP should override it to the Upper Call Wall: 85000
    tp_long, sl_long = await sizer.resolve_dynamic_stops(
        signal="LONG", 
        current_price=80000.0, 
        atr=2000.0, 
        gex_provider=MockGexProvider()
    )
    
    assert sl_long == 78000.0
    assert tp_long == 85000.0 # Magnet wall preferred
    
    # SHORT SCENARIO
    tp_short, sl_short = await sizer.resolve_dynamic_stops(
        signal="SHORT", 
        current_price=80000.0, 
        atr=2000.0, 
        gex_provider=MockGexProvider()
    )
    
    assert sl_short == 82000.0
    assert tp_short == 70000.0 # Magnet wall preferred
    
    # ABORT SCENARIO: What if Deribit wall is too close to current price?
    # RR (Risk-Reward) becomes terrible. Bot MUST fallback to ATR (Math override).
    class MockBadGexProvider:
        async def get_gamma_walls(self, currency="BTC"):
            return {
                "spot_price": 80000.0,
                "upper_call_wall": 80500.0, # Only $500 away! Terribly close.
                "lower_put_wall": 79500.0 
            }
            
    tp_long_bad, _ = await sizer.resolve_dynamic_stops(
        signal="LONG", current_price=80000.0, atr=2000.0, gex_provider=MockBadGexProvider()
    )
    # Because 80500 represents worse RR than a standard 1.5x ATR (83000), 
    # it must fall back to the safe ATR multiplier calculation.
    assert tp_long_bad == 83000.0
    
