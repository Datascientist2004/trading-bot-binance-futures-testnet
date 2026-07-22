"""
Order placement orchestration.

Sits between the CLI and the API client: takes already-validated
parameters, logs a clear "order request summary", calls the client,
and formats a clean success/failure result for display.
"""

import logging

from .client import (
    BinanceAPIError,
    BinanceFuturesTestnetClient,
    BinanceNetworkError,
    build_order_params,
)

logger = logging.getLogger("trading_bot")


class OrderResult:
    """Simple container for a formatted order outcome."""

    def __init__(self, success: bool, message: str, data: dict = None):
        self.success = success
        self.message = message
        self.data = data or {}

    def __str__(self):
        return self.message


def build_order_summary(
    symbol: str, side: str, order_type: str, quantity: float, price=None, stop_price=None
) -> str:
    lines = [
        "Order Request Summary",
        "----------------------",
        f"Symbol   : {symbol}",
        f"Side     : {side}",
        f"Type     : {order_type}",
        f"Quantity : {quantity}",
    ]
    if order_type in ("LIMIT", "STOP"):
        lines.append(f"Price    : {price}")
    if order_type == "STOP":
        lines.append(f"Stop Price : {stop_price}")
    return "\n".join(lines)


def format_order_response(response: dict) -> str:
    order_id = response.get("orderId", "N/A")
    status = response.get("status", "N/A")
    executed_qty = response.get("executedQty", "N/A")
    avg_price = response.get("avgPrice", "N/A")

    lines = [
        "Order Response Details",
        "-----------------------",
        f"Order ID     : {order_id}",
        f"Status       : {status}",
        f"Executed Qty : {executed_qty}",
        f"Avg Price    : {avg_price}",
    ]
    return "\n".join(lines)


def place_order(
    client: BinanceFuturesTestnetClient,
    symbol: str,
    side: str,
    order_type: str,
    quantity: float,
    price: float = None,
    stop_price: float = None,
) -> OrderResult:
    """
    Place an order and return a structured OrderResult. All exceptions
    from the client layer are caught here and converted into a clean
    failure result plus a log entry, so the CLI layer never has to know
    about Binance-specific exception types.
    """
    summary = build_order_summary(symbol, side, order_type, quantity, price, stop_price)
    print(summary)
    logger.info("Order request | %s", summary.replace("\n", " | "))

    try:
        response = client.place_order(
            symbol=symbol,
            side=side,
            order_type=order_type,
            quantity=quantity,
            price=price,
            stop_price=stop_price,
        )
    except BinanceAPIError as exc:
        message = f"FAILED: Binance rejected the order -> {exc}"
        logger.error(message)
        return OrderResult(success=False, message=message)
    except BinanceNetworkError as exc:
        message = f"FAILED: Network error while placing order -> {exc}"
        logger.error(message)
        return OrderResult(success=False, message=message)
    except Exception as exc:  # noqa: BLE001 - final safety net, always log unexpected errors
        message = f"FAILED: Unexpected error -> {exc}"
        logger.exception("Unexpected error placing order")
        return OrderResult(success=False, message=message)

    details = format_order_response(response)
    print(details)
    logger.info("Order response | %s", details.replace("\n", " | "))

    success_message = f"SUCCESS: {side} {order_type} order for {quantity} {symbol} placed."
    logger.info(success_message)
    return OrderResult(success=True, message=success_message, data=response)


def preview_order(
    symbol: str,
    side: str,
    order_type: str,
    quantity: float,
    price: float = None,
    stop_price: float = None,
) -> OrderResult:
    """
    Build and display exactly what would be sent to Binance for this
    order, WITHOUT making any network call or requiring API credentials.
    Used by `cli.py --dry-run` so a candidate/reviewer can sanity-check
    request construction (and see the logging output) with no testnet
    account needed.
    """
    summary = build_order_summary(symbol, side, order_type, quantity, price, stop_price)
    print(summary)
    logger.info("[DRY RUN] Order request | %s", summary.replace("\n", " | "))

    # Unsigned params only -- no API secret is available (or needed) in
    # dry-run mode, so timestamp/recvWindow/signature are shown as
    # placeholders to illustrate the shape of the real signed request.
    params = build_order_params(
        symbol=symbol,
        side=side,
        order_type=order_type,
        quantity=quantity,
        price=price,
        stop_price=stop_price,
    )
    preview_params = dict(params)
    preview_params["timestamp"] = "<generated at send time>"
    preview_params["recvWindow"] = 5000
    preview_params["signature"] = "<computed via HMAC-SHA256 with your API secret>"

    lines = [
        "",
        "DRY RUN — no order was sent to Binance",
        "----------------------------------------",
        "This is the exact request that WOULD be sent to:",
        f"  POST {BinanceFuturesTestnetClient.BASE_URL}{BinanceFuturesTestnetClient.ORDER_ENDPOINT}",
        "",
        "Request parameters:",
    ]
    for key, value in preview_params.items():
        lines.append(f"  {key:<12}: {value}")
    preview_text = "\n".join(lines)
    print(preview_text)
    logger.info("[DRY RUN] Params preview | %s", dict(params))

    message = f"DRY RUN: {side} {order_type} order for {quantity} {symbol} was NOT sent (preview only)."
    logger.info(message)
    return OrderResult(success=True, message=message, data=params)
