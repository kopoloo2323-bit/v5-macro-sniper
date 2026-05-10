import pytest
from unittest.mock import patch, MagicMock
import sys
import os

BASE_DIR = "/home/nick/.hermes/skills/macro-trading/v5-macro-sniper/v5_core"
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from data_providers.lead_lag_scanner import check_lead_lag
from data_providers.spoofing_detector import detect_spoofing

@patch('data_providers.lead_lag_scanner.requests.get')
def test_lead_lag_bullish_breakout(mock_get):
    mock_response = MagicMock()
    mock_response.json.return_value = {
        'retCode': 0,
        'result': {
            'list': [{
                'symbol': 'BTCUSDT',
                'highPrice24h': '60000',
                'lowPrice24h': '50000',
                'lastPrice': '59000',
                'turnover24h': '100000000'
            }]
        }
    }
    mock_get.return_value = mock_response
    assert check_lead_lag() == "BULLISH_BREAKOUT"

@patch('data_providers.lead_lag_scanner.requests.get')
def test_lead_lag_bearish_dump(mock_get):
    mock_response = MagicMock()
    mock_response.json.return_value = {
        'retCode': 0,
        'result': {
            'list': [{
                'symbol': 'BTCUSDT',
                'highPrice24h': '60000',
                'lowPrice24h': '50000',
                'lastPrice': '51000',
                'turnover24h': '100000000'
            }]
        }
    }
    mock_get.return_value = mock_response
    assert check_lead_lag() == "BEARISH_DUMP"

@patch('data_providers.spoofing_detector.time.sleep', return_value=None)
@patch('data_providers.spoofing_detector.requests.get')
def test_detect_spoofing_buy_wall_pulled(mock_get, mock_sleep):
    mock_resp1 = MagicMock()
    mock_resp1.json.return_value = {'retCode': 0, 'result': {'b': [['10.0', '1000']], 'a': [['10.1', '10']]}}
    
    mock_resp2 = MagicMock()
    # The price must have moved AWAY from the wall (best_price2 > wall_price1) to prove it was spoofed not executed.
    mock_resp2.json.return_value = {'retCode': 0, 'result': {'b': [['10.2', '400']], 'a': [['10.3', '10']]}}
    
    mock_get.side_effect = [mock_resp1, mock_resp2]
    
    assert detect_spoofing('TEST', 'key', 'sec', side='Buy') == True

