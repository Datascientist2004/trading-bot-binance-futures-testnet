"""
Unit tests for bot.validators. Run with: python -m pytest tests/
or: python -m unittest discover tests
"""

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from bot.validators import ValidationError, validate_order_params


class TestValidators(unittest.TestCase):
    def test_valid_market_order(self):
        result = validate_order_params("btcusdt", "buy", "market", "0.01")
        self.assertEqual(result["symbol"], "BTCUSDT")
        self.assertEqual(result["side"], "BUY")
        self.assertEqual(result["order_type"], "MARKET")
        self.assertEqual(result["quantity"], 0.01)
        self.assertIsNone(result["price"])

    def test_valid_limit_order(self):
        result = validate_order_params("ETHUSDT", "SELL", "LIMIT", "1.5", "3200.5")
        self.assertEqual(result["price"], 3200.5)

    def test_valid_stop_order(self):
        result = validate_order_params(
            "BTCUSDT", "SELL", "STOP", "0.01", price="40000", stop_price="40500"
        )
        self.assertEqual(result["price"], 40000.0)
        self.assertEqual(result["stop_price"], 40500.0)

    def test_limit_order_missing_price_raises(self):
        with self.assertRaises(ValidationError):
            validate_order_params("BTCUSDT", "BUY", "LIMIT", "0.01")

    def test_stop_order_missing_stop_price_raises(self):
        with self.assertRaises(ValidationError):
            validate_order_params("BTCUSDT", "BUY", "STOP", "0.01", price="40000")

    def test_invalid_symbol_raises(self):
        with self.assertRaises(ValidationError):
            validate_order_params("bt", "BUY", "MARKET", "0.01")

    def test_invalid_side_raises(self):
        with self.assertRaises(ValidationError):
            validate_order_params("BTCUSDT", "HOLD", "MARKET", "0.01")

    def test_invalid_order_type_raises(self):
        with self.assertRaises(ValidationError):
            validate_order_params("BTCUSDT", "BUY", "ICEBERG", "0.01")

    def test_non_numeric_quantity_raises(self):
        with self.assertRaises(ValidationError):
            validate_order_params("BTCUSDT", "BUY", "MARKET", "abc")

    def test_zero_quantity_raises(self):
        with self.assertRaises(ValidationError):
            validate_order_params("BTCUSDT", "BUY", "MARKET", "0")

    def test_negative_price_raises(self):
        with self.assertRaises(ValidationError):
            validate_order_params("BTCUSDT", "BUY", "LIMIT", "0.01", "-100")


if __name__ == "__main__":
    unittest.main()
