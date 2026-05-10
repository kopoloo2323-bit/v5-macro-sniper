import time
import logging
import json
import asyncio
from functools import wraps
import os

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))

telemetry_logger = logging.getLogger("V5_Telemetry")
telemetry_logger.setLevel(logging.INFO)
telemetry_logger.propagate = False 

os.makedirs(os.path.join(BASE_DIR, "portfolio"), exist_ok=True)
log_path = os.path.join(BASE_DIR, "portfolio", "telemetry.log")

formatter = logging.Formatter('%(message)s')

# Ensure we recreate the handler fully
for handler in telemetry_logger.handlers[:]:
    telemetry_logger.removeHandler(handler)
fh = logging.FileHandler(log_path, mode='a')
fh.setFormatter(formatter)
telemetry_logger.addHandler(fh)

def track_performance(layer_name: str, event_name: str):
    def decorator(func):
        @wraps(func)
        async def async_wrapper(*args, **kwargs):
            start_time = time.time()
            status, err_msg = "SUCCESS", ""
            try: return await func(*args, **kwargs)
            except Exception as e:
                status, err_msg = "ERROR", str(e)
                raise
            finally:
                log_entry = {"timestamp": time.time(), "layer": layer_name, "event": event_name, "duration_ms": round((time.time() - start_time) * 1000, 2), "status": status}
                if err_msg: log_entry["error"] = err_msg
                telemetry_logger.info(json.dumps(log_entry))
        @wraps(func)
        def sync_wrapper(*args, **kwargs):
            start_time = time.time()
            status, err_msg = "SUCCESS", ""
            try: return func(*args, **kwargs)
            except Exception as e:
                status, err_msg = "ERROR", str(e)
                raise
            finally:
                log_entry = {"timestamp": time.time(), "layer": layer_name, "event": event_name, "duration_ms": round((time.time() - start_time) * 1000, 2), "status": status}
                if err_msg: log_entry["error"] = err_msg
                telemetry_logger.info(json.dumps(log_entry))
        if asyncio.iscoroutinefunction(func): return async_wrapper
        return sync_wrapper
    return decorator
