# Simplified Trading Bot — Binance Futures Testnet (USDT-M)

A small, structured Python CLI application that places **MARKET**, **LIMIT**,
and (bonus) **STOP-LIMIT** orders on the Binance USDT-M Futures Testnet, with
input validation, structured logging, and clean error handling.

## Project Structure

```
trading_bot/
  bot/
    __init__.py
    client.py          # Binance REST API client wrapper (requests + HMAC signing)
    orders.py           # Order placement orchestration (summary, response formatting)
    validators.py        # CLI input validation
    logging_config.py    # Logging setup (console + rotating file handler)
  scripts/
    generate_demo_logs.py  # Generates the sample log files included in logs/
  tests/
    test_validators.py     # Unit tests for input validation
  logs/
    sample_run_demo.log    # Sample MARKET + LIMIT + failed-order log output
  cli.py                # CLI entry point
  requirements.txt
  .env.example
  README.md
```

**Layering:**
- `client.py` — pure API layer. Knows how to sign and send requests to
  Binance Futures Testnet and raises typed exceptions (`BinanceAPIError`,
  `BinanceNetworkError`). Knows nothing about the CLI.
- `orders.py` — orchestration layer. Builds a human-readable order summary,
  calls the client, formats the response, and converts any exception into a
  clean `OrderResult`.
- `validators.py` — pure functions, no I/O. Validates and normalizes
  symbol/side/type/quantity/price(/stop price).
- `cli.py` — thin entry point that wires argparse → validators → client →
  orders → stdout.

## Setup

### 1. Binance Futures Testnet account
1. Go to https://testnet.binancefuture.com and register/log in (GitHub login
   supported).
2. Under **API Key**, generate a new Testnet API key and secret.
3. Fund your testnet futures wallet using the built-in faucet if needed.

### 2. Install dependencies
```bash
python3 -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
```
Only dependency: `requests`.

### 3. Configure credentials
Copy `.env.example` to `.env` and fill in your testnet keys, then export
them into your shell (the app reads plain environment variables — it does
not parse `.env` automatically, to keep the dependency list minimal):

```bash
export BINANCE_TESTNET_API_KEY="your_key_here"
export BINANCE_TESTNET_API_SECRET="your_secret_here"
```

On Windows PowerShell:
```powershell
$env:BINANCE_TESTNET_API_KEY="your_key_here"
$env:BINANCE_TESTNET_API_SECRET="your_secret_here"
```

## How to Run

### Market order
```bash
python cli.py --symbol BTCUSDT --side BUY --type MARKET --quantity 0.01
```

### Limit order
```bash
python cli.py --symbol BTCUSDT --side SELL --type LIMIT --quantity 0.01 --price 68000
```

### Stop-limit order (bonus)
```bash
python cli.py --symbol BTCUSDT --side SELL --type STOP --quantity 0.01 \
  --price 40000 --stop-price 40500
```

### Verbose console logging
```bash
python cli.py --symbol BTCUSDT --side BUY --type MARKET --quantity 0.01 --log-level DEBUG
```

### Dry run (no order sent, no credentials required)
```bash
python cli.py --symbol BTCUSDT --side SELL --type LIMIT --quantity 0.01 --price 68000 --dry-run
```
Runs input validation and prints exactly what request *would* be sent
(endpoint, method, and every parameter Binance would receive), without
making any network call and without needing `BINANCE_TESTNET_API_KEY` /
`BINANCE_TESTNET_API_SECRET` to be set. Useful for quickly sanity-checking
CLI arguments or reviewing request construction before wiring up real
testnet credentials. `timestamp`, `recvWindow`, and `signature` are shown
as placeholders since those are only computed at send time against a real
API secret.

Every run prints:
1. **Order Request Summary** — symbol, side, type, quantity, price
2. **Order Response Details** — orderId, status, executedQty, avgPrice
3. A final **SUCCESS**/**FAILED** message (also reflected in the process exit code)

All requests, responses, and errors are additionally written to
`logs/trading_bot.log` (rotating, 2MB × 5 files, DEBUG level — includes full
request/response payloads with the signature redacted). Console output is
capped at INFO by default.

## Running Tests
```bash
python -m unittest discover tests
```
- `tests/test_validators.py` — 11 unit tests covering valid/invalid symbol,
  side, order type, quantity, price, and stop-price combinations.
- `tests/test_cli_integration.py` — 9 end-to-end tests that drive `cli.main()`
  exactly as a shell invocation would, with only the network layer
  (`requests.Session.request`) mocked out. Covers MARKET/LIMIT/STOP success,
  API rejection (e.g. insufficient margin), pre-flight validation failure,
  a simulated network timeout, a simulated connection error, and `--dry-run`
  (asserting the network layer is never called and no credentials are
  required) — verifying both the printed output and the process exit code
  for each case.

## Sample Logs
`logs/sample_run_demo.log` contains a full run covering:
- one successful MARKET order (BUY, filled)
- one successful LIMIT order (SELL, new/open)
- one **failed** LIMIT order (insufficient margin), to demonstrate the
  error-handling/logging path

This file was generated by `scripts/generate_demo_logs.py`, which exercises
the real validation → client → orders → logging code path with the HTTP
layer mocked out, because this development sandbox has no outbound network
access to reach `testnet.binancefuture.com`. Running `cli.py` against real
testnet credentials on a machine with internet access produces log entries
in the exact same format, populated with genuine Binance responses.

## Error Handling
- **Invalid input** (bad symbol format, invalid side/type, non-numeric or
  non-positive quantity/price, missing price for LIMIT/STOP orders) is
  caught in `validators.py` and reported before any network call is made.
- **API errors** (e.g. insufficient margin, invalid symbol, bad signature)
  raise `BinanceAPIError`, are logged with the Binance error code/message,
  and produce a `FAILED:` message instead of a stack trace.
- **Network errors** (timeout, DNS failure, connection refused) raise
  `BinanceNetworkError` and are handled the same way.
- Any other unexpected exception is caught by a final safety net in
  `orders.place_order`, logged with a full traceback (`logger.exception`),
  and surfaced as a `FAILED:` message rather than crashing the CLI.

## Assumptions
- Credentials are supplied via environment variables rather than CLI flags,
  to avoid API secrets showing up in shell history or process listings.
- `timeInForce` defaults to `GTC` for LIMIT/STOP orders (not exposed as a
  CLI flag, to keep the interface minimal per the task's core requirements).
- The bonus order type implemented is **Stop-Limit** (`--type STOP`), using
  Binance Futures' native `STOP` order type (trigger `stopPrice` + limit
  `price`).
- Only USDT-M Futures Testnet is targeted, per the task spec; the client is
  not adapted for Spot or Coin-M endpoints.
- This was developed and tested in a sandboxed environment without live
  outbound internet access, so the included sample log was produced against
  a mocked HTTP layer exercising the real code path (see "Sample Logs"
  above) rather than a live testnet call. The code itself talks to
  `https://testnet.binancefuture.com` with no sandbox-specific branches.

## Bonus Implemented
- **Third order type**: Stop-Limit (`--type STOP`, requires `--price` and
  `--stop-price`).
