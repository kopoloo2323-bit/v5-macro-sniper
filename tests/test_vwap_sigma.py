import unittest
import math

def calculate_vwap_bands(klines):
    if not klines: return None
    tps, vols = [], []
    cum_vol = 0.0
    cum_vol_price = 0.0
    
    for k in klines:
        # Typical Price = (High + Low + Close) / 3
        tp = (float(k[2]) + float(k[3]) + float(k[4])) / 3.0
        v = float(k[5])
        tps.append(tp)
        vols.append(v)
        cum_vol += v
        cum_vol_price += tp * v
        
    if cum_vol == 0: return None
    
    vwap = cum_vol_price / cum_vol
    
    # Volume-weighted variance
    var_sum = sum(v * ((tp - vwap) ** 2) for tp, v in zip(tps, vols))
    std_dev = math.sqrt(var_sum / cum_vol)
    
    return {
        "vwap": vwap, 
        "std_dev": std_dev, 
        "upper_3": vwap + 3 * std_dev, 
        "lower_3": vwap - 3 * std_dev
    }

class TestVWAPSigma(unittest.TestCase):
    def test_vwap_bands_calculation(self):
        # Симуляция свечей [timestamp, open, high, low, close, volume]
        klines = [
            [0, "10", "11", "9", "10", "100"],
            [0, "10", "12", "9", "11", "200"],
            [0, "11", "15", "10", "14", "100"], 
        ]
        res = calculate_vwap_bands(klines)
        
        self.assertIsNotNone(res)
        self.assertTrue(res['upper_3'] > res['vwap'])
        self.assertTrue(res['lower_3'] < res['vwap'])
        
    def test_squeeze_trigger_logic(self):
        # Проверяем логику триггера: цена пробила верхнюю полосу (Лонг-Экстремум)
        res = {"vwap": 10.0, "std_dev": 0.5, "upper_3": 11.5, "lower_3": 8.5}
        mark_price_long_squeeze = 11.8
        
        should_close_long = mark_price_long_squeeze >= res['upper_3']
        self.assertTrue(should_close_long)

if __name__ == '__main__':
    unittest.main()
