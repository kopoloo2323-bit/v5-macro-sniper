import numpy as np
from hmmlearn import hmm
import warnings

def calculate_ofi(orderbook_snapshot):
    """
    Calculates the Order Flow Imbalance (OFI) from an orderbook snapshot.
    OFI = Sum(Bid Vol) - Sum(Ask Vol) for the top 5 levels.
    """
    bids = orderbook_snapshot.get('bids', [])
    asks = orderbook_snapshot.get('asks', [])

    # Consider up to top 5 levels
    top_bids = bids[:5]
    top_asks = asks[:5]

    bid_vol = sum(level[1] for level in top_bids)
    ask_vol = sum(level[1] for level in top_asks)

    return bid_vol - ask_vol

def evaluate_market_regime(ofi_series):
    """
    Evaluates the prevailing market regime using a Gaussian Hidden Markov Model
    on a series of historical Order Flow Imbalances (OFI).
    
    Returns a dictionary with toxicity assessment and confidence.
    """
    # Need at least a few data points to attempt fitting an HMM
    if not ofi_series or len(ofi_series) < 10:
        return {'is_toxic': False, 'current_state': 0, 'confidence': 0.0}

    # Format data for hmmlearn: must be 2D array of shape (n_samples, n_features)
    X = np.array(ofi_series).reshape(-1, 1)

    # Suppress warnings from hmmlearn for short/simple series causing singular covariances
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        # Define and fit the Hidden Markov Model (2 states: likely 'Stable' and 'Volatile/Toxic')
        model = hmm.GaussianHMM(n_components=2, covariance_type="diag", n_iter=100, random_state=42)
        try:
            model.fit(X)
        except ValueError:
            # Fallback if HMM fails to fit (e.g. perfectly flat data causing variance=0)
            variance = np.var(ofi_series)
            is_toxic = variance > 100 # arbitrary simple fallback threshold
            return {'is_toxic': is_toxic, 'current_state': -1, 'confidence': 0.0}

    # Predict the hidden states for all observations
    hidden_states = model.predict(X)
    
    # Analyze the two states to determine which is 'Toxic'
    # 'Toxic' state typically shows higher variance or higher absolute mean OFI
    var_0 = model.covars_[0][0][0]
    var_1 = model.covars_[1][0][0]
    mean_0 = abs(model.means_[0][0])
    mean_1 = abs(model.means_[1][0])
    
    # HMM clustering might cluster noise if data is perfectly stable overall.
    # We only want to declare a state toxic if it actually has HIGH absolute variance,
    # not just the "higher of the two" if both are tiny.
    variance_threshold = 2.0
    
    if var_0 > var_1 and var_0 > variance_threshold:
         toxic_state = 0
    elif var_1 > var_0 and var_1 > variance_threshold:
         toxic_state = 1
    else:
         toxic_state = -1 # Neither state is toxic
         
    # It's also possible that variance is similar but mean absolute imbalance is huge in one
    # You can blend means and variances, but for OFI, variance of the flow is typically a great indicator of toxicity.

    current_state = hidden_states[-1]
    is_toxic = bool(current_state == toxic_state)
    
    # Calculate confidence (posterior probability of the current state)
    state_probabilities = model.predict_proba(X)
    current_state_prob = state_probabilities[-1][current_state]
    
    return {
        'is_toxic': is_toxic,
        'current_state': int(current_state),
        'confidence': float(current_state_prob)
    }
