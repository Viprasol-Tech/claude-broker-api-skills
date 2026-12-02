---
name: order-reconciliation
description: Keep a trading bot's view of orders and positions in sync with the broker - idempotent order submission with client order IDs (Alpaca client_order_id, IBKR orderRef and order IDs), what to do after a timeout or reconnect, partial fills and duplicate fill events, persisting fills as they arrive, start-up and scheduled reconciliation against broker positions, stopping trading on a mismatch, and kill switches. Includes a tested tool that rebuilds positions from a fill log and compares them with the broker. Use when someone builds order management for a live bot, sees duplicate orders or wrong positions after a disconnect, or needs a pre-trade safety check.
allowed-tools: Bash(python ${CLAUDE_SKILL_DIR}/scripts/reconcile.py *)
---

# Order state and reconciliation

The expensive bugs in live bots are not in the strategy: they are a retry
that sent an order twice, a fill missed during a reconnect, or a manual trade
the bot did not know about. The defence is boring: unique IDs, persisted
fills, and a reconciliation that must pass before the bot trades.

## Tool

```bash
python ${CLAUDE_SKILL_DIR}/scripts/reconcile.py fills.csv positions.csv
python ${CLAUDE_SKILL_DIR}/scripts/reconcile.py fills.csv positions.csv --qty-tol 0.0001 --cost-tol-pct 0.5
python ${CLAUDE_SKILL_DIR}/scripts/reconcile.py fills.csv
```

It rebuilds positions, average costs and realised P&L from your fill log
(ignoring duplicate execution IDs, which it reports), compares them with a
broker positions export, and exits 1 on any mismatch so a scheduler or the bot
can refuse to trade.

## Submitting orders safely

| Broker | Your ID | Notes |
|---|---|---|
| Alpaca | `client_order_id` (up to 128 chars) | look the order up by it after a timeout |
| IBKR TWS API | `orderId` (strictly increasing per client) plus `orderRef` (free text) | `permId` is IBKR's permanent ID; store all three |
| IBKR Web API | order reply flow, then `order_id` | `cOID` field for your own ID |
| Schwab | order ID from the `Location` header of the placement response (schwab-py `Utils.extract_order_id`) | store it immediately |

1. Generate the ID **before** sending and write it, with the intent
   (symbol, side, size, price), to durable storage.
2. Send once. On a timeout or connection error, **do not resend**: query by
   your ID (or list today's orders) and only resend if the broker has no
   record of it, **reusing the same ID** (Alpaca rejects a duplicate
   `client_order_id`, which is exactly the protection you want).
3. Treat every status update as an event: new, partially filled, filled,
   cancelled, rejected, expired. Track filled and remaining quantity per
   order from fills, not from the order you sent.

## Fills

- Persist each fill (execution ID, order ID, time, symbol, side, quantity,
  price, fee) the moment it arrives. Brokers replay or resend fills after
  reconnects; deduplicate by execution ID. IBKR corrections arrive as a new
  execId that differs only after the final period (`.01` -> `.02`): the
  correction replaces the original, it is not a second fill. `reconcile.py`
  handles both, sorts fills by an ISO time column, and treats fees as costs
  whatever their sign.
- IBKR's `reqExecutions` returns only today's executions: a bot that only
  asks the broker at night loses earlier days.
- Fees arrive separately on some APIs (IBKR's `commissionAndFeesReport`):
  join them by execution ID.

## Reconciliation

Run on start-up, after every reconnect, and on a schedule (for example every
5 minutes and before the close):

1. Pull broker positions and open orders.
2. Compare with your own book (`reconcile.py`).
3. On any difference: **stop opening new positions**, alert a person, and
   explain the difference before trading again. Common causes: a missed fill
   during a disconnect, a duplicate fill counted twice, a manual trade in the
   broker's app, a corporate action (split, symbol change), or an assignment
   or expiry in options.
4. Never "fix" a mismatch automatically by trading the difference: you may be
   wrong about which side is right.

## Kill switches

- Broker side where available ("cancel all" endpoints, IBKR's global cancel).
- Bot side: maximum daily loss, maximum position per symbol, maximum orders
  per minute; on breach cancel open orders and stop until a person restarts it.
- A separate watchdog process that cancels open orders if the bot stops
  sending heartbeats.
