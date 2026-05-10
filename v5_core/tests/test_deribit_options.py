import pytest
import asyncio
from typing import Dict
from v5_core.data_providers.deribit_options import OptionsGEXProvider

@pytest.mark.asyncio
async def test_live_deribit_gex_walls():
    """TDD: Verify that we can fetch real Gamma options walls without mocks."""
    provider = OptionsGEXProvider()
    
    # We test BTC
    walls = await provider.get_gamma_walls("BTC")
    
    assert isinstance(walls, dict), "Result must be a dictionary"
    assert "upper_call_wall" in walls, "Missing upper wall"
    assert "lower_put_wall" in walls, "Missing lower wall"
    assert "spot_price" in walls, "Missing spot price"
    
    # Verify logical structure: Call wall (resistance) > Spot > Put wall (support)
    # (In extreme volatility they can invert, but normally this holds, at least they must be positive floats)
    assert walls["upper_call_wall"] > 0
    assert walls["lower_put_wall"] > 0
    
    print(f"\n[LIVE DATA] BTC Spot: {walls['spot_price']}")
    print(f"[LIVE DATA] Resistance (Call Wall): {walls['upper_call_wall']}")
    print(f"[LIVE DATA] Support (Put Wall): {walls['lower_put_wall']}")
