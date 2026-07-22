#!/usr/bin/env python3
"""
CLI entry point for the Simplified Trading Bot (Binance Futures Testnet).

Usage examples:
    python cli.py --symbol BTCUSDT --side BUY --type MARKET --quantity 0.01

    python cli.py --symbol BTCUSDT --side SELL --type LIMIT \
        --quantity 0.01 --price 45000

Credentials are read from environment variables (see README.md):
    BINANCE_TESTNET_API_KEY
    BINANCE_TESTNET_API_SECRET
"""

import argparse
import os
import sys

from bot.client import BinanceFuturesTestnetClient
from bot.logging_config import setup_logging
from bot.orders import place_order, preview_order
from bot.validators import ValidationError, validate_order_params


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Place MARKET or LIMIT orders on Binance Futures Testnet (USDT-M)."
    )
    parser.add_argument("--symbol", required=True, help="Trading pair, e.g. BTCUSDT")
    parser.add_argument("--side", required=True, choices=["BUY", "SELL", "buy", "sell"], help="Order side")
    parser.add_argument(
        "--type",
        dest="order_type",
        required=True,
        choices=["MARKET", "LIMIT", "STOP", "market", "limit", "stop"],
        help="Order type (STOP = stop-limit, bonus feature)",
    )
    parser.add_argument("--quantity", required=True, help="Order quantity")
    parser.add_argument(
        "--price", required=False, default=None, help="Price (required for LIMIT and STOP orders)"
    )
    parser.add_argument(
        "--stop-price",
        dest="stop_price",
        required=False,
        default=None,
        help="Trigger price (required for STOP orders)",
    )
    parser.add_argument(
        "--log-level",
        default="INFO",
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
        help="Console log verbosity (file log always captures DEBUG)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Validate input and print the exact request that would be sent, "
        "without calling Binance or requiring API credentials.",
    )
    return parser


def get_credentials():
    api_key = os.environ.get("BINANCE_TESTNET_API_KEY")
    api_secret = os.environ.get("BINANCE_TESTNET_API_SECRET")
    if not api_key or not api_secret:
        print(
            "ERROR: Missing API credentials. Set BINANCE_TESTNET_API_KEY and "
            "BINANCE_TESTNET_API_SECRET as environment variables.\n"
            "See README.md for setup instructions.",
            file=sys.stderr,
        )
        sys.exit(1)
    return api_key, api_secret


def main():
    parser = build_arg_parser()
    args = parser.parse_args()

    logger = setup_logging(args.log_level)

    try:
        clean = validate_order_params(
            symbol=args.symbol,
            side=args.side,
            order_type=args.order_type,
            quantity=args.quantity,
            price=args.price,
            stop_price=args.stop_price,
        )
    except ValidationError as exc:
        print(f"Invalid input: {exc}", file=sys.stderr)
        logger.error("Validation failed: %s", exc)
        sys.exit(1)

    if args.dry_run:
        result = preview_order(
            symbol=clean["symbol"],
            side=clean["side"],
            order_type=clean["order_type"],
            quantity=clean["quantity"],
            price=clean["price"],
            stop_price=clean["stop_price"],
        )
        print(result.message)
        sys.exit(0)

    api_key, api_secret = get_credentials()

    try:
        client = BinanceFuturesTestnetClient(api_key=api_key, api_secret=api_secret)
    except ValueError as exc:
        print(f"Client initialization failed: {exc}", file=sys.stderr)
        sys.exit(1)

    result = place_order(
        client=client,
        symbol=clean["symbol"],
        side=clean["side"],
        order_type=clean["order_type"],
        quantity=clean["quantity"],
        price=clean["price"],
        stop_price=clean["stop_price"],
    )

    print(result.message)
    sys.exit(0 if result.success else 1)


if __name__ == "__main__":
    main()
