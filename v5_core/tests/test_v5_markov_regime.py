import pytest
import numpy as np
import os
import sys

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from strategy.market_regime import calculate_ofi, evaluate_market_regime

def test_calculate_ofi():
    snapshot = {
        'bids': [[100, 10], [99, 15], [98, 20], [97, 25], [96, 30]],
        'asks': [[101, 10], [102, 10], [103, 10], [104, 10], [105, 10]]
    }
    ofi = calculate_ofi(snapshot)
    assert ofi == 50

def test_calculate_ofi_fewer_levels():
    snapshot = {
        'bids': [[100, 10], [99, 20]],
        'asks': [[101, 15]]
    }
    ofi = calculate_ofi(snapshot)
    assert ofi == 15

def test_evaluate_market_regime_stable():
    np.random.seed(42)
    ofi_series = np.random.normal(loc=0, scale=0.5, size=50).tolist()
    result = evaluate_market_regime(ofi_series)
    assert 'is_toxic' in result
    assert result['is_toxic'] is False

def test_evaluate_market_regime_toxic():
    np.random.seed(42)
    calm = np.random.normal(loc=0, scale=0.5, size=20)
    wild_up = np.random.normal(loc=50, scale=20, size=15)
    wild_down = np.random.normal(loc=-50, scale=20, size=15)
    ofi_series = np.concatenate([calm, wild_up, wild_down]).tolist()
    result = evaluate_market_regime(ofi_series)
    assert result['is_toxic'] is True

def test_evaluate_market_regime_short_series():
    ofi_series = [1, -1, 2, -2]
    result = evaluate_market_regime(ofi_series)
    assert 'is_toxic' in result
    assert result['is_toxic'] is False
