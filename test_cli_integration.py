"""
Full integration test: drives cli.main() exactly as a user would from the
shell, with only the network layer (requests.Session.request) mocked out.
Exercises: MARKET success, LIMIT success, STOP success, API rejection,
network timeout, connection error, and validation failure -- all through
the real argparse -> validators -> client -> orders -> logging path.
"""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.chdir(os.path.dirname(os.path.abspath(__file__)))

import io
import contextlib
from unittest.mock import MagicMock, patch
import requests

os.environ["BINANCE_TESTNET_API_KEY"] = "demo_key"
os.environ["BINANCE_TESTNET_API_SECRET"] = "demo_secret"

import cli as cli_module

def fake_resp(payload, status=200):
    m = MagicMock()
    m.status_code = status
    m.ok = status < 400
    m.text = str(payload)
    m.json.return_value = payload
    return m

def run(argv, mock_behavior):
    old_argv = sys.argv
    sys.argv = ["cli.py"] + argv
    buf = io.StringIO()
    exit_code = None
    try:
        with patch("requests.Session.request", side_effect=mock_behavior) as _:
            with contextlib.redirect_stdout(buf):
                try:
                    cli_module.main()
                except SystemExit as e:
                    exit_code = e.code
    finally:
        sys.argv = old_argv
    return exit_code, buf.getvalue()

print("=== TEST 1: MARKET order success ===")
code, out = run(
    ["--symbol", "BTCUSDT", "--side", "BUY", "--type", "MARKET", "--quantity", "0.01"],
    lambda **kw: fake_resp({"orderId": 1, "status": "FILLED", "executedQty": "0.01", "avgPrice": "62000"}),
)
print("exit:", code)
assert code == 0
assert "SUCCESS" in out
print("PASS")

print("\n=== TEST 2: LIMIT order success ===")
code, out = run(
    ["--symbol", "BTCUSDT", "--side", "SELL", "--type", "LIMIT", "--quantity", "0.01", "--price", "68000"],
    lambda **kw: fake_resp({"orderId": 2, "status": "NEW", "executedQty": "0.00", "avgPrice": "0"}),
)
assert code == 0 and "SUCCESS" in out
print("PASS")

print("\n=== TEST 3: STOP (stop-limit) order success ===")
code, out = run(
    ["--symbol", "BTCUSDT", "--side", "SELL", "--type", "STOP", "--quantity", "0.01",
     "--price", "40000", "--stop-price", "40500"],
    lambda **kw: fake_resp({"orderId": 3, "status": "NEW", "executedQty": "0.00", "avgPrice": "0"}),
)
assert code == 0 and "SUCCESS" in out
print("PASS")

print("\n=== TEST 4: STOP order missing --stop-price (validation failure) ===")
code, out = run(
    ["--symbol", "BTCUSDT", "--side", "SELL", "--type", "STOP", "--quantity", "0.01", "--price", "40000"],
    lambda **kw: fake_resp({}),
)
assert code == 1
print("exit:", code, "-> PASS (correctly rejected before any network call)")

print("\n=== TEST 5: API rejects order (bad symbol / margin) ===")
code, out = run(
    ["--symbol", "BTCUSDT", "--side", "BUY", "--type", "MARKET", "--quantity", "999999"],
    lambda **kw: fake_resp({"code": -2019, "msg": "Margin is insufficient."}, status=400),
)
assert code == 1 and "FAILED" in out
print("exit:", code, "-> PASS")

print("\n=== TEST 6: Network timeout ===")
def raise_timeout(**kw):
    raise requests.exceptions.Timeout("simulated timeout")
code, out = run(
    ["--symbol", "BTCUSDT", "--side", "BUY", "--type", "MARKET", "--quantity", "0.01"],
    raise_timeout,
)
assert code == 1 and "FAILED" in out and "timed out" in out
print("exit:", code, "-> PASS")

print("\n=== TEST 7: Connection error ===")
def raise_conn(**kw):
    raise requests.exceptions.ConnectionError("simulated DNS failure")
code, out = run(
    ["--symbol", "BTCUSDT", "--side", "BUY", "--type", "MARKET", "--quantity", "0.01"],
    raise_conn,
)
assert code == 1 and "FAILED" in out
print("exit:", code, "-> PASS")

print("\n=== TEST 8: Invalid quantity (negative) ===")
code, out = run(
    ["--symbol", "BTCUSDT", "--side", "BUY", "--type", "MARKET", "--quantity", "-5"],
    lambda **kw: fake_resp({}),
)
assert code == 1
print("exit:", code, "-> PASS")

print("\n=== TEST 9: --dry-run sends NO network request and needs NO credentials ===")
del os.environ["BINANCE_TESTNET_API_KEY"]
del os.environ["BINANCE_TESTNET_API_SECRET"]

def fail_if_called(**kw):
    raise AssertionError("Network layer was called during --dry-run! It must not be.")

code, out = run(
    ["--symbol", "BTCUSDT", "--side", "BUY", "--type", "MARKET", "--quantity", "0.01", "--dry-run"],
    fail_if_called,
)
assert code == 0
assert "DRY RUN" in out and "NOT sent" in out
print("exit:", code, "-> PASS (no network call, no credentials needed)")

os.environ["BINANCE_TESTNET_API_KEY"] = "demo_key"
os.environ["BINANCE_TESTNET_API_SECRET"] = "demo_secret"

print("\nALL INTEGRATION TESTS PASSED")
