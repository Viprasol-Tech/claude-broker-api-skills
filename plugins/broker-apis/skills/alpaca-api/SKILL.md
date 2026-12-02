---
name: alpaca-api
description: Build on Alpaca's Trading and Market Data APIs correctly in late 2026 - alpaca-py clients, live vs paper hosts and keys, order types and time-in-force rules, extended hours and the 24/5 overnight session (changing on 6 December 2026), fractional and notional orders, client_order_id for idempotency, bracket/OCO/OTO order classes, wash-trade rejections, the end of the pattern-day-trader rule under FINRA Notice 26-10 and its phase-in, free IEX vs paid SIP data, websocket connection limits, and rate limits. Use when someone writes or debugs an Alpaca trading bot, gets order rejections or 429s, or chooses an Alpaca data plan.
---

# Alpaca

A commission-free US stock, options and crypto broker with a REST and
websocket API and a separate paper environment. Facts checked 2 December 2026
against docs.alpaca.markets; sources in `reference.md`.

## Hosts and keys

| | Host |
|---|---|
| Trading, live | `https://api.alpaca.markets` |
| Trading, paper | `https://paper-api.alpaca.markets` |
| Market data | `https://data.alpaca.markets` |

Headers `APCA-API-KEY-ID` and `APCA-API-SECRET-KEY`. Live and paper keys are
different: a live key fails on paper and the other way round. Keep them in
the environment or a secret store.

## alpaca-py

```python
import os, uuid
from alpaca.trading.client import TradingClient
from alpaca.trading.requests import LimitOrderRequest
from alpaca.trading.enums import OrderSide, TimeInForce

client = TradingClient(os.environ["APCA_API_KEY_ID"], os.environ["APCA_API_SECRET_KEY"], paper=True)
req = LimitOrderRequest(symbol="AAPL", qty=10, side=OrderSide.BUY, time_in_force=TimeInForce.DAY,
                        limit_price=190.00, client_order_id=f"strat-a-{uuid.uuid4().hex[:12]}")
order = client.submit_order(req)
```

`alpaca-py` (0.45, Python 3.10+) is the official SDK; the older
`alpaca-trade-api` package is no longer where development happens.

## Order rules

| Topic | Rule |
|---|---|
| Types | market, limit, stop, stop_limit, trailing_stop |
| Time in force | day, gtc, opg, cls, ioc, fok; crypto: gtc and ioc only |
| Trailing stops | day or gtc only; do not trigger outside regular hours |
| Extended hours | `extended_hours=true`, **limit** orders with day or gtc only. Sessions: overnight 8 pm-4 am ET (Sun-Fri), pre-market 4-9:30 am, after-hours 4-8 pm |
| 24/5 overnight | on by default for Trading API accounts. From 6 Dec 2026 NMS exchanges join the overnight session with an 8-9 pm ET maintenance pause; Alpaca expects no breaking API changes |
| Fractional / notional | market, limit, stop and stop-limit, `time_in_force=day`, from $1; notional to 2 decimals |
| `client_order_id` | up to 128 characters; auto-generated if omitted; set your own to make retries safe |
| Order classes | `bracket`, `oco` (exit orders only), `oto`; brackets do not support extended hours |
| Wash trades | an order that could trade against your own opposite order is rejected (HTTP 403) |

Idempotency: on a timeout, look the order up by `client_order_id` before
sending again (`order-reconciliation`).

## Pattern day trader rule: gone, with a phase-in

FINRA Regulatory Notice 26-10 replaced the pattern-day-trader rule
(effective 4 June 2026; firms may phase in until 20 October 2027). Alpaca's
intraday-margin page says the PDT definition and the $25,000 minimum have
been eliminated. Some older Alpaca pages still mention day-trade counts; trust
the account's own API flags over a fixed rule in your code.

## Market data

| Plan | Stocks | Limits |
|---|---|---|
| Basic (free) | real time from **IEX only**; consolidated (SIP) history except the latest 15 minutes | 30 websocket symbols, 200 historical calls per minute |
| Algo Trader Plus ($99/month) | all exchanges (SIP) | unlimited symbols, 10,000 calls per minute |

- IEX is a small share of volume: its quotes and bars differ from the
  consolidated tape. Do not backtest on SIP and trade on IEX without knowing it.
- One websocket connection per endpoint on most plans: a second gets error
  406 "connection limit exceeded". Share one connection inside your process.
- Options: indicative feed on the free plan, OPRA on Algo Trader Plus.
  Crypto streams 24/7.

## Rate limits

Trading API: 200 requests per minute per account, HTTP 429 above it (from
Alpaca's support article; not restated in the current docs). Batch reads, cache
account and position snapshots, and pace with `rate-limits`.
