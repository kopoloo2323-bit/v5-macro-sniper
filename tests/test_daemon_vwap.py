import unittest
import math

def calculate_vwap_bands(klines):
    if not klines: return None
    tps, vols = [], []
    cum_vol = 0.0
    cum_vol_price = 0.0
    
    for k in klines:
        tp = (float(k[2]) + float(k[3]) + float(k[4])) / 3.0
        v = float(k[5])
        tps.append(tp)
        vols.append(v)
        cum_vol += v
        cum_vol_price += tp * v
        
    if cum_vol <= 0: return None # FIX: Защита от нулевого объема
    
    vwap = cum_vol_price / cum_vol
    var_sum = sum(v * ((tp - vwap) ** 2) for tp, v in zip(tps, vols))
    std_dev = math.sqrt(var_sum / cum_vol)
    
    return {
        "vwap": vwap, 
        "upper_3": vwap + 3 * std_dev, 
        "lower_3": vwap - 3 * std_dev
    }

def get_unique_symbols(positions):
    return list(set(p['symbol'] for p in positions))

def check_3sigma_exit(side, mark_price, vwap_data):
    if not vwap_data: return False
    if side == "Buy" and mark_price >= vwap_data['upper_3']: return True
    if side == "Sell" and mark_price <= vwap_data['lower_3']: return True
    return False

class TestDaemonIntegration(unittest.TestCase):
    def test_shared_cache_symbols(self):
        pos = [{'symbol':'QUSDT'}, {'symbol':'QUSDT'}, {'symbol':'BSBUSDT'}]
        syms = get_unique_symbols(pos)
        self.assertEqual(len(syms), 2)
        self.assertTrue('QUSDT' in syms and 'BSBUSDT' in syms)

    def test_zero_volume_protection(self):
        klines_zero_vol = [[0, "1", "1", "1", "1", "0"]] * 10
        self.assertIsNone(calculate_vwap_bands(klines_zero_vol))
        
    def test_3sigma_exit_logic(self):
        vwap_data = {"vwap": 10.0, "upper_3": 13.0, "lower_3": 7.0}
        self.assertTrue(check_3sigma_exit("Buy", 13.1, vwap_data))
        self.assertFalse(check_3sigma_exit("Buy", 12.9, vwap_data))
        self.assertTrue(check_3sigma_exit("Sell", 6.9, vwap_data))
        self.assertFalse(check_3sigma_exit("Sell", 7.1, vwap_data))

if __name__ == '__main__':
    unittest.main()
