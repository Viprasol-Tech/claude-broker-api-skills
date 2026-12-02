---
name: ibkr-tws-api
description: Connect trading code to Interactive Brokers through the TWS API correctly in late 2026 - TWS vs IB Gateway, ports and API settings, client IDs and the master client, daily restart and the weekly Monday re-login, ib_async (the maintained successor to the archived ib_insync) for connecting, qualifying contracts, market data types, historical bars and orders, bracket and OCA orders, what-if margin checks, order IDs vs permIds, executions and the renamed commissionAndFeesReport, the error codes you will hit, message and historical-data pacing, the retirement of IBC, and the OVERNIGHT exchange ending on 6 December 2026. Use when someone builds or debugs an IBKR bot with the TWS API, ib_async or ibapi, gets disconnects or pacing errors, or automates IB Gateway.
---

# Interactive Brokers TWS API

The TWS API talks to a running TWS or IB Gateway over a local socket. Most
IBKR bot problems are about that process (logins, restarts, settings) rather
than the code. Facts checked 2 December 2026 against
interactivebrokers.com/docs/tws-api and the ib_async repository; sources in
`reference.md`.

## Setup

| | Live | Paper |
|---|---|---|
| TWS | 7496 | 7497 |
| IB Gateway | 4001 | 4002 |

- TWS and IB Gateway are identical to the API; Gateway uses about 40% fewer
  resources. A headless session without a GUI is not supported.
- API settings: enable "ActiveX and Socket Clients", untick "Read-Only API"
  to place orders, check the port. For remote connections, untick "Allow
  connection from localhost only" and add **single** trusted IPs (no subnets);
  better, tunnel over SSH and keep localhost-only.
- Up to 32 API clients per TWS/Gateway, each with a unique `clientId`
  (error 326 = in use). Client 0 also sees orders entered in TWS; a
  "Master API client ID" sees orders from all API clients.
- 2FA: IB Key, SMS and DSC+ work; the Security Code Card does not.
- Restarts: set auto-restart and never lock TWS. **Every Monday** the weekly
  authentication cycle needs a manual login. Plan for it: alert yourself, and
  make the bot survive being disconnected.
- **IBC** (the community tool that automated logins and dialogs) was **retired
  on 1 September 2026** and archived; its last release is 3.24.2. Existing
  setups keep working until something changes on IBKR's side; budget for
  manual or alternative login handling.

## ib_async

`ib_async` (2.1.0, Python 3.10+, `ib-api-reloaded/ib_async`) replaces
`ib_insync`, which has been archived since 2024. It does not need IBKR's
`ibapi` package.

```python
from ib_async import IB, Stock, LimitOrder, util

ib = IB()
ib.connect("127.0.0.1", 7497, clientId=11)      # paper TWS; wait for this before any request
ib.reqMarketDataType(3)                          # 1 live, 2 frozen, 3 delayed, 4 delayed-frozen

spy = Stock("SPY", "SMART", "USD")
ib.qualifyContracts(spy)                         # fills conId etc. in place; check it worked

bars = ib.reqHistoricalData(spy, endDateTime="", durationStr="30 D", barSizeSetting="1 hour",
                            whatToShow="TRADES", useRTH=True, timeout=60)
df = util.df(bars)

order = LimitOrder("BUY", 10, 500.00)
order.orderRef = "strategy-a:2026-12-02:001"     # your own tag, survives into executions
trade = ib.placeOrder(spy, order)               # Trade object, kept updated by events
ib.sleep(2)                                      # let events arrive; never time.sleep in the loop
print(trade.orderStatus.status, trade.fills)
```

- In Jupyter call `util.startLoop()` first; in scripts you can use
  `connectAsync` with `asyncio.run`.
- `ib.bracketOrder(...)` builds parent, take-profit and stop with the right
  `parentId` and `transmit` flags.

## Orders: the parts that bite

- **Order IDs** are yours: strictly increasing per client, starting from
  `nextValidId` (ib_async handles this). `permId` is IBKR's permanent ID.
  Store both, plus `orderRef`.
- **Brackets** (raw `ibapi`): children carry `parentId`; `transmit=False` on
  the parent and the first child, `True` on the last child, or a partial
  bracket goes live.
- An order sent with `transmit=False` only sits in TWS, is cleared on
  restart and cannot be seen through the API.
- **OCA groups**: same `ocaGroup`, one `ocaType` per group (1 cancel with
  block, 2 reduce with block, 3 reduce without block).
- **What-if** (`order.whatIf = True`): returns margin and commission impact in
  the order state without executing. Run it before large orders.
- **Executions**: `reqExecutions` returns today's executions (since midnight)
  in IB Gateway; TWS can return up to 7 days if its Trade Log setting allows.
  Persist fills as they arrive. The commission callback is
  `commissionAndFeesReport` in IBKR's own `ibapi`; ib_async 2.1.0 still calls
  it `commissionReport` (`commissionReportEvent`).
- Reconnects: TWS by default resubmits orders when the connection returns.
  After error 1101 ("restored, data lost") resubscribe market data and
  reconcile (`order-reconciliation`).
- **OVERNIGHT exchange ends 6 December 2026, 02:00 ET**: resting OVERNIGHT
  orders are cancelled and the OVT/OND time-in-force values are effectively
  deprecated. The new extended NYSE/Nasdaq hours are reached with
  `outsideRth`; the `EARLY` exchange covers only 20:00-21:00 ET. With
  ib_async, route to EARLY with `Contract.exchange = "EARLY"`:
  `Order.includeEarly` exists only in IBKR's `ibapi` 10.53.01+, and ib_async
  2.1.0 silently ignores the attribute if you set it.

## Errors you will see

| Code | Meaning | Do |
|---|---|---|
| 100 | message rate exceeded | slow down; after the third breach the session ends |
| 162 | historical data error (often pacing) | see `rate-limits` |
| 200 | no security definition | fix the contract (exchange, currency, expiry) and qualify it |
| 201 / 202 | order rejected / cancelled, with a reason | log the reason; do not retry blindly |
| 321 | invalid API request | check field values for this API version |
| 354 / 10089 | market data not subscribed | buy the subscription or use delayed data |
| 10197 | no market data during competing session | live and paper logged in at the same time: the other session holds the data |
| 502 / 504 | cannot connect / not connected | is TWS running, port right, API enabled? |
| 1100 / 1101 / 1102 | connection lost / restored with data lost / maintained | pause trading; on 1101 resubscribe and reconcile |
| 2104 / 2106 / 2158 | data farm OK | informational |

## Pacing

- Messages: market data lines / 2 per second (50 with the default 100
  lines). With "Reject messages above maximum allowed message rate" ticked you
  get error 100, and repeated breaches drop the connection.
- Historical bars of 30 seconds or less: no identical request within 15 s, no
  6+ requests for the same contract, exchange and tick type within 2 s, no more
  than 60 requests in 10 minutes; BID_ASK counts twice. Plan downloads with
  `rate-limits`.
