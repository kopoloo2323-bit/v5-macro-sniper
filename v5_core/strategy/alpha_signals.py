from .macro_filters import compute_vwap_deviation, is_distribution_trap

def calculate_trap_ratio(open_interest_usd: float, turnover_24h: float) -> float:
    if turnover_24h == 0.0:
        raise ValueError("turnover_24h is 0.0")
    return open_interest_usd / turnover_24h

def get_alpha_signal(current_price: float, vwap: float, current_oi: float, median_60d_oi: float, cvd_z_score: float, trap_ratio: float, spoofing_detected: bool = False, btc_lead_lag_status: str = "NEUTRAL",  median_30d_vol: float = 0, current_vol: float = 0) -> str:
    # Relaxed Starvation Rule: Ignore only DEAD noise candles (< 50% median vol)
    if median_30d_vol > 0 and current_vol < (median_30d_vol * 0.5):
        return "NEUTRAL"
        
    if spoofing_detected:
        return "NEUTRAL"  # Hard block on toxic spoofed liquidity
        
    vwap_dev = compute_vwap_deviation(current_price, vwap)
    distribution = is_distribution_trap(current_oi, median_60d_oi)
    
    # Calculate Dynamic Decay Scalar based on volatility shifting
    vol_scalar = 1.0 # Base scalar 
    if median_30d_vol > 0 and current_vol > 0:
        ratio = current_vol / median_30d_vol
        # Clamp multiplier between 0.5 (prevent noise entry) and 1.2 (avoid impossible conditions)
        vol_scalar = max(0.5, min(ratio, 1.2))

    # Apply Slider to static thresholds
    dynamic_cvd_short = -2.0 * vol_scalar
    dynamic_vwap_short = 5.0 * vol_scalar
    dynamic_cvd_long = 2.0 * vol_scalar
    dynamic_vwap_long = 3.0 * vol_scalar
    dynamic_trap_ratio = 0.8 * vol_scalar

    # Incorporate Lead-Lag (BTC Seismograph) constraint into standard signal
    if distribution and cvd_z_score < dynamic_cvd_short and vwap_dev > dynamic_vwap_short:
        if btc_lead_lag_status == "BULLISH_BREAKOUT":
             return "NEUTRAL" # Don't short if BTC is breaking out
        return "SHORT"
        
    if not distribution and cvd_z_score > dynamic_cvd_long and vwap_dev < dynamic_vwap_long and trap_ratio >= dynamic_trap_ratio:
        if btc_lead_lag_status == "BEARISH_DUMP":
             return "NEUTRAL" # Don't long if BTC is dumping
        return "LONG"
        
    return "NEUTRAL"
