"""
Generates example log output by running the bot's real order-placement
flow (validation -> client -> orders -> logging) against a MOCKED HTTP
layer standing in for the Binance Futures Testnet API.

This is only used to produce sample logs for the submission when a live
testnet connection isn't available in the current environment. When you
run cli.py with real BINANCE_TESTNET_API_KEY / SECRET and network access,
the exact same code path hits the real testnet and produces the same log
format with genuine responses.
"""

import os
import sys
from unittest.mock import MagicMock, patch

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from bot.client import BinanceFuturesTestnetClient
from bot.logging_config import setup_logging
from bot.orders import place_order
from bot.validators import validate_order_params


def fake_response(payload, status_code=200):
    mock_resp = MagicMock()
    mock_resp.status_code = status_code
    mock_resp.ok = status_code < 400
    mock_resp.text = str(payload)
    mock_resp.json.return_value = payload
    return mock_resp


def run_market_order(logger):
    clean = validate_order_params("BTCUSDT", "BUY", "MARKET", "0.01")
    client = BinanceFuturesTestnetClient(api_key="demo_key", api_secret="demo_secret")

    fake_payload = {
        "orderId": 5011235123,
        "symbol": "BTCUSDT",
        "status": "FILLED",
        "side": "BUY",
        "type": "MARKET",
        "executedQty": "0.010",
        "avgPrice": "62345.10",
        "cumQuote": "623.4510",
    }
    with patch.object(client.session, "request", return_value=fake_response(fake_payload)):
        result = place_order(
            client=client,
            symbol=clean["symbol"],
            side=clean["side"],
            order_type=clean["order_type"],
            quantity=clean["quantity"],
        )
    print("MARKET order result:", result)


def run_limit_order(logger):
    clean = validate_order_params("BTCUSDT", "SELL", "LIMIT", "0.01", "68000")
    client = BinanceFuturesTestnetClient(api_key="demo_key", api_secret="demo_secret")

    fake_payload = {
        "orderId": 5011235987,
        "symbol": "BTCUSDT",
        "status": "NEW",
        "side": "SELL",
        "type": "LIMIT",
        "price": "68000.00",
        "executedQty": "0.000",
        "avgPrice": "0.00",
        "timeInForce": "GTC",
    }
    with patch.object(client.session, "request", return_value=fake_response(fake_payload)):
        result = place_order(
            client=client,
            symbol=clean["symbol"],
            side=clean["side"],
            order_type=clean["order_type"],
            quantity=clean["quantity"],
            price=clean["price"],
        )
    print("LIMIT order result:", result)


def run_failed_order_example(logger):
    """Also demonstrate error-path logging with a rejected order."""
    clean = validate_order_params("ETHUSDT", "BUY", "LIMIT", "1000", "3000")
    client = BinanceFuturesTestnetClient(api_key="demo_key", api_secret="demo_secret")

    fake_payload = {"code": -2019, "msg": "Margin is insufficient."}
    with patch.object(client.session, "request", return_value=fake_response(fake_payload, status_code=400)):
        result = place_order(
            client=client,
            symbol=clean["symbol"],
            side=clean["side"],
            order_type=clean["order_type"],
            quantity=clean["quantity"],
            price=clean["price"],
        )
    print("Failed order result:", result)


if __name__ == "__main__":
    logger = setup_logging("INFO")
    logger.info("=== Demo run: generating sample logs (mocked HTTP layer) ===")
    run_market_order(logger)
    run_limit_order(logger)
    run_failed_order_example(logger)
    logger.info("=== Demo run complete ===")
