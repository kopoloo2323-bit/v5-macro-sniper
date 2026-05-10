import pytest
import numpy as np
import warnings
from hmmlearn import hmm

def test_hmm_shape():
    try:
        from v5_core.strategy.market_regime import evaluate_market_regime
    except ImportError:
        import sys
        import os
        sys.path.append(os.path.abspath('./v5_core'))
        from strategy.market_regime import evaluate_market_regime
        
    print("Test ready")

if __name__ == "__main__":
    test_hmm_shape()
