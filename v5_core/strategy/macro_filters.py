import numpy as np
from hmmlearn import hmm
import warnings

def calculate_vwap(klines: list) -> float:
    cumulative_pv, cumulative_volume = 0.0, 0.0
    for k in klines:
        tp = (k['high'] + k['low'] + k['close']) / 3.0
        cumulative_pv += tp * k['volume']
        cumulative_volume += k['volume']
    if cumulative_volume == 0.0:
        raise ValueError("cumulative_volume is 0.0")
    return cumulative_pv / cumulative_volume

def compute_vwap_deviation(current_price: float, vwap: float) -> float:
    if vwap == 0: 
        raise ValueError("vwap is 0.0")
    return ((current_price - vwap) / vwap) * 100

def enforce_time_decay_rule(open_time_unix: float, current_time_unix: float, max_hours: int = 16) -> bool:
    """If an order has been open and stagnant for more than 16 hours, it should be closed to free margin."""
    hours_open = (current_time_unix - open_time_unix) / 3600
    return hours_open > max_hours

def is_distribution_trap(current_oi: float, median_60d_oi: float) -> bool:
    return current_oi > (median_60d_oi * 1.4)


def calculate_atr(klines: list, period: int = 14) -> float:
    if len(klines) < 2: 
        raise ValueError("len(klines) < 2")
    tr_list = []
    for i in range(1, len(klines)):
        h = klines[i].get("high", 0)
        l = klines[i].get("low", 0)
        pc = klines[i-1].get("close", 0)
        tr = max(h - l, abs(h - pc), abs(l - pc))
        tr_list.append(tr)
    period = min(period, len(tr_list))
    if period == 0: 
        raise ValueError("period is 0")
    
    # Implement IQR/Median clipping to prevent massive squeeze shadows from blowing up ATR calculation
    sorted_tr = sorted(tr_list[-period:])
    median_tr = sorted_tr[len(sorted_tr)//2]
    # Clip any single True Range anomaly to maximum 3x the median True Range
    clipped_tr_list = [min(tr, median_tr * 3.0) for tr in tr_list[-period:]]
    return sum(clipped_tr_list) / period

def evaluate_vwap_macro_regime(vwap_deviations):
    """
    Evaluates the macro regime using a Gaussian HMM on historical VWAP Deviations.
    Returns the probable state: 0 (Trending/High Vol), 1 (Ranging/Low Vol) or -1 (Unknown).
    """
    if not vwap_deviations or len(vwap_deviations) < 10:
        return {'state': -1, 'is_trending': False}

    X = np.array(vwap_deviations).reshape(-1, 1)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        model = hmm.GaussianHMM(n_components=2, covariance_type="diag", n_iter=100, random_state=42)
        try:
            model.fit(X)
        except ValueError:
            return {'state': -1, 'is_trending': False}

    hidden_states = model.predict(X)
    
    var_0 = model.covars_[0][0][0]
    var_1 = model.covars_[1][0][0]
    
    trending_state = 0 if var_0 > var_1 else 1
    current_state = hidden_states[-1]
    
    return {
        'state': int(current_state),
        'is_trending': bool(current_state == trending_state),
    }
