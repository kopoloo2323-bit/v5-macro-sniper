import pytest
import os
import json
import sys
BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
sys.path.insert(0, BASE_DIR)
from infrastructure.telemetry import track_performance

@track_performance(layer_name="test_layer", event_name="test_sync")
def dummy_sync_function(): return "ok"

@track_performance(layer_name="test_layer", event_name="test_async_fail")
async def dummy_async_fail(): raise ValueError("Boom")

def test_telemetry_sync():
    log_path = os.path.join(BASE_DIR, "portfolio", "telemetry.log")
    dummy_sync_function()
    with open(log_path, 'r') as f: data = json.loads(f.readlines()[-1].strip())
    assert data["layer"] == "test_layer"
    assert data["status"] == "SUCCESS"

@pytest.mark.asyncio
async def test_telemetry_async_error():
    log_path = os.path.join(BASE_DIR, "portfolio", "telemetry.log")
    with pytest.raises(ValueError): await dummy_async_fail()
    with open(log_path, 'r') as f: data = json.loads(f.readlines()[-1].strip())
    assert data["status"] == "ERROR"
