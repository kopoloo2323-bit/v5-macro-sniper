import pytest
import sys
import os

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from strategy.alpha_signals import get_alpha_signal

def test_long_signal_quiet_market_scalar():
    # Vol is exactly 60% of median (ratio=0.6).
    # Static was: cvd > 2.0. Dynamic is: > 1.2
    # cvd_z_score = 1.5 should PASS dynamic (1.5 > 1.2), but would have FAILED static (1.5 < 2.0)
    
    # Static trap was: >= 0.8. Dynamic is: >= 0.48
    # trap_ratio = 0.5 should PASS dynamic (0.5 >= 0.48), but would have FAILED static
    
    # Static vwap_dev was < 3.0. Dynamic = < 1.8
    # vwap_dev = 1.0 (since current_price=101, vwap=100) -> deviation is 1.0 < 1.8 (PASS)
    
    ans = get_alpha_signal(
        current_price=101.0,
        vwap=100.0,
        current_oi=1000,
        median_60d_oi=2000, # NOT a distribution -> triggers LONG path
        cvd_z_score=1.5, 
        trap_ratio=0.5,
        spoofing_detected=False,
        btc_lead_lag_status="NEUTRAL",
        median_30d_vol=1000.0,
        current_vol=600.0 # Ratio = 0.6
    )
    
    assert ans == "LONG"

def test_starvation_guard_drop_dead_noise():
    # Vol is 40% of median. The relaxed guard drops anything < 50%.
    # Even if parameters are perfect, it must return NEUTRAL.
    ans = get_alpha_signal(
        current_price=101.0, vwap=100.0,
        current_oi=1000, median_60d_oi=2000,
        cvd_z_score=10.0, trap_ratio=5.0, # Huge signals
        spoofing_detected=False, btc_lead_lag_status="NEUTRAL",
        median_30d_vol=1000.0,
        current_vol=400.0 # < 50% median
    )
    assert ans == "NEUTRAL"
