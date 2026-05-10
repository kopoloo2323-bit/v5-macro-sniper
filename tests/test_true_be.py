import unittest
from decimal import Decimal, ROUND_DOWN

# --- НОВАЯ КВАНТОВАЯ БИЗНЕС-ЛОГИКА ---
def round_price(price, tick_size):
    d_val = Decimal(str(price))
    d_step = Decimal(str(tick_size))
    rounded = (d_val / d_step).quantize(Decimal('1'), rounding=ROUND_DOWN) * d_step
    return str(rounded.normalize())

def evaluate_position(p, tick_size="0.0001"):
    sym = p['symbol']
    side = p['side']
    entry = float(p['avgPrice'])
    im = float(p['positionIM'])          # FIX 2: Используем нативную маржу биржи
    cum_realised = float(p.get('cumRealisedPnl', 0)) # FIX 3: Учет исторического фандинга
    current_sl = float(p.get('stopLoss', 0))
    pnl = float(p['unrealisedPnl'])
    idx = p['positionIdx']               # FIX 1: Сохраняем правильный индекс (Hedge Mode)
    size = float(p['size'])
    
    if im <= 0 or size <= 0:
        return None
        
    roi = (pnl / im) * 100
    
    if roi >= 50.0:
        # Расчет True Breakeven (0.15% Taker Fee buffer + Compensate for negative funding)
        funding_drain_rate = abs(cum_realised) / size if cum_realised < 0 else 0.0
        fee_buffer_rate = entry * 0.0015
        total_offset = fee_buffer_rate + funding_drain_rate
        
        if side == "Buy":
            true_be = entry + total_offset
            if current_sl == 0 or current_sl < true_be:
                return {"type": "SET_STOP", "sym": sym, "sl": round_price(true_be, tick_size), "idx": idx}
        elif side == "Sell":
            true_be = entry - total_offset
            if current_sl == 0 or current_sl > true_be:
                return {"type": "SET_STOP", "sym": sym, "sl": round_price(true_be, tick_size), "idx": idx}
                
    return None

# --- TDD ТЕСТЫ ---
class TestBreakevenLogic(unittest.TestCase):
    def test_fix1_hedge_mode_idx(self):
        # Если позиция имеет positionIdx=2 (Hedge Short), он должен передаться в команду
        p = {'symbol': 'BTCUSDT', 'side': 'Sell', 'avgPrice': 60000, 'positionIM': 600, 'unrealisedPnl': 300, 'cumRealisedPnl': 0, 'stopLoss': 0, 'positionIdx': 2, 'size': 0.1, 'markPrice': 55000}
        res = evaluate_position(p)
        self.assertIsNotNone(res)
        self.assertEqual(res['idx'], 2)
        
    def test_fix2_native_margin(self):
        # ROI должно считаться от positionIM
        p = {'symbol': 'BTCUSDT', 'side': 'Sell', 'avgPrice': 60000, 'positionIM': 100, 'unrealisedPnl': 60, 'cumRealisedPnl': 0, 'stopLoss': 0, 'positionIdx': 0, 'size': 0.1}
        # pnl 60 / IM 100 -> ROI 60% (>=50%)
        self.assertIsNotNone(evaluate_position(p))

    def test_fix3_true_be_with_funding_loss(self):
        # Если мы отдали $10 за фандинг, безубыток должен сместиться сильнее
        p = {'symbol': 'ETHUSDT', 'side': 'Buy', 'avgPrice': 3000, 'positionIM': 300, 'unrealisedPnl': 200, 'cumRealisedPnl': -15, 'stopLoss': 0, 'positionIdx': 1, 'size': 1.0}
        res = evaluate_position(p)
        # Entry = 3000. Fee buffer = 3000 * 0.0015 = 4.5. Funding drain = 15.
        # True BE = 3000 + 4.5 + 15 = 3019.5
        self.assertEqual(res['sl'], "3019.5")

if __name__ == '__main__':
    unittest.main()
