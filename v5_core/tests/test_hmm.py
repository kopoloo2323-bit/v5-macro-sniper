import pytest
import numpy as np
import sys
import os

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from strategy.macro_filters import evaluate_vwap_macro_regime

def test_evaluate_vwap_macro_regime_short():
    assert evaluate_vwap_macro_regime([0.1])['state'] == -1

def test_evaluate_vwap_macro_regime_valid():
    # Simulate a ranging market (small variance) then a trending market (large variance)
    calm = np.random.normal(0, 0.05, 30).tolist()
    trend = np.random.normal(5, 2.0, 20).tolist()
    data = calm + trend
    res = evaluate_vwap_macro_regime(data)
    assert 'state' in res
    assert 'is_trending' in res
