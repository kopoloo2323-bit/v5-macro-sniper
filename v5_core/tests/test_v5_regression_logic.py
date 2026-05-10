import pytest
import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from strategy.macro_filters import enforce_time_decay_rule
from strategy.alpha_signals import get_alpha_signal
import time

def test_time_decay_rule_triggers_correctly():
    current_time = time.time()
    
    # Under 16 hours -> False (Don't close)
    open_time_recent = current_time - (10 * 3600)
    assert not enforce_time_decay_rule(open_time_recent, current_time, max_hours=16)

    # Over 16 hours -> True (Close it)
    open_time_stagnant = current_time - (20 * 3600)
    assert enforce_time_decay_rule(open_time_stagnant, current_time, max_hours=16)

def test_spoofing_blocks_alpha():
    # Perfect long setup
    signal = get_alpha_signal(
        current_price=10.0, vwap=10.0, current_oi=100.0, 
        median_60d_oi=50.0, cvd_z_score=3.0, trap_ratio=1.0, 
        spoofing_detected=True # But spoofing is detected
    )
    assert signal == "NEUTRAL", "Spoofing should force neutral"

def test_btc_lead_lag_blocks_counter_trend():
    # Good short setup
    signal = get_alpha_signal(
        current_price=10.0, vwap=5.0, current_oi=1000.0, 
        median_60d_oi=50.0, cvd_z_score=-3.0, trap_ratio=1.0, 
        spoofing_detected=False,
        btc_lead_lag_status="BULLISH_BREAKOUT" # BTC is breaking out, don't be stupid and short
    )
    assert signal == "NEUTRAL", "Lead-lag should block bad counter-trend shorts"

