"""
Thin, dependency-light wrapper around the Binance Futures (USDT-M) Testnet
REST API.

Implemented with `requests` + manual HMAC-SHA256 signing rather than the
`python-binance` package so the client has a single, well-understood
dependency and every request/response can be logged explicitly. Swapping
this out for `python-binance` later would only require changing this file
-- the CLI and validators layers are unaffected.
"""

import hashlib
import hmac
import logging
import time
from typing import Optional
from urllib.parse import urlencode

import requests

logger = logging.getLogger("trading_bot")


class BinanceAPIError(Exception):
    """Raised when the Binance API returns an error response."""

    def __init__(self, message, status_code=None, payload=None):
        super().__init__(message)
        self.status_code = status_code
        self.payload = payload


class BinanceNetworkError(Exception):
    """Raised when a request could not reach Binance at all (timeout, DNS, etc.)."""


def build_order_params(
    symbol: str,
    side: str,
    order_type: str,
    quantity: float,
    price: Optional[float] = None,
    stop_price: Optional[float] = None,
    time_in_force: str = "GTC",
) -> dict:
    """
    Build the (unsigned) request parameter dict for an order, shared by
    the real signed request and by --dry-run previews so the two never
    drift apart.
    """
    params = {
        "symbol": symbol,
        "side": side,
        "type": order_type,
        "quantity": quantity,
    }

    if order_type == "LIMIT":
        params["price"] = price
        params["timeInForce"] = time_in_force
    elif order_type == "STOP":
        # Binance Futures stop-limit order: STOP type requires both the
        # trigger price (stopPrice) and the limit price (price).
        params["price"] = price
        params["stopPrice"] = stop_price
        params["timeInForce"] = time_in_force

    return params


class BinanceFuturesTestnetClient:
    """
    Minimal REST client for Binance USDT-M Futures Testnet.

    Docs: https://binance-docs.github.io/apidocs/testnet/en/
    Base URL: https://testnet.binancefuture.com
    """

    BASE_URL = "https://testnet.binancefuture.com"
    ORDER_ENDPOINT = "/fapi/v1/order"
    RECV_WINDOW = 5000

    def __init__(self, api_key: str, api_secret: str, timeout: int = 10):
        if not api_key or not api_secret:
            raise ValueError("Both api_key and api_secret are required.")
        self.api_key = api_key
        self.api_secret = api_secret
        self.timeout = timeout
        self.session = requests.Session()
        self.session.headers.update({"X-MBX-APIKEY": self.api_key})

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------
    def _sign(self, params: dict) -> str:
        query_string = urlencode(params)
        signature = hmac.new(
            self.api_secret.encode("utf-8"),
            query_string.encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()
        return signature

    def _signed_request(self, method: str, endpoint: str, params: dict) -> dict:
        params = dict(params)
        params["timestamp"] = int(time.time() * 1000)
        params["recvWindow"] = self.RECV_WINDOW
        params["signature"] = self._sign(params)

        url = self.BASE_URL + endpoint
        logger.debug("API REQUEST | %s %s | params=%s", method, url, _redact(params))

        try:
            response = self.session.request(
                method=method, url=url, params=params, timeout=self.timeout
            )
        except requests.exceptions.Timeout as exc:
            logger.error("API request timed out: %s %s", method, url)
            raise BinanceNetworkError(f"Request to {url} timed out.") from exc
        except requests.exceptions.ConnectionError as exc:
            logger.error("Network/connection error contacting %s: %s", url, exc)
            raise BinanceNetworkError(f"Could not reach {url}: {exc}") from exc
        except requests.exceptions.RequestException as exc:
            logger.error("Unexpected request error contacting %s: %s", url, exc)
            raise BinanceNetworkError(str(exc)) from exc

        logger.debug(
            "API RESPONSE | status=%s | body=%s", response.status_code, response.text
        )

        try:
            data = response.json()
        except ValueError:
            data = {"raw": response.text}

        if not response.ok:
            error_msg = data.get("msg", "Unknown error") if isinstance(data, dict) else str(data)
            logger.error(
                "Binance API error | status=%s | code=%s | msg=%s",
                response.status_code,
                data.get("code") if isinstance(data, dict) else None,
                error_msg,
            )
            raise BinanceAPIError(
                error_msg, status_code=response.status_code, payload=data
            )

        return data

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------
    def place_order(
        self,
        symbol: str,
        side: str,
        order_type: str,
        quantity: float,
        price: Optional[float] = None,
        stop_price: Optional[float] = None,
        time_in_force: str = "GTC",
    ) -> dict:
        """
        Place a MARKET, LIMIT, or STOP (stop-limit) order on Binance
        Futures Testnet.

        Returns the parsed JSON response from Binance, e.g. containing
        orderId, status, executedQty, avgPrice (for MARKET orders once
        filled), etc.
        """
        params = build_order_params(
            symbol=symbol,
            side=side,
            order_type=order_type,
            quantity=quantity,
            price=price,
            stop_price=stop_price,
            time_in_force=time_in_force,
        )

        logger.info(
            "Placing %s %s order | symbol=%s qty=%s price=%s stopPrice=%s",
            side,
            order_type,
            symbol,
            quantity,
            price if order_type in ("LIMIT", "STOP") else "N/A",
            stop_price if order_type == "STOP" else "N/A",
        )

        return self._signed_request("POST", self.ORDER_ENDPOINT, params)

    def get_order_status(self, symbol: str, order_id: int) -> dict:
        params = {"symbol": symbol, "orderId": order_id}
        return self._signed_request("GET", self.ORDER_ENDPOINT, params)


def _redact(params: dict) -> dict:
    """Never log the signature itself, even at DEBUG level."""
    redacted = dict(params)
    if "signature" in redacted:
        redacted["signature"] = "***REDACTED***"
    return redacted
