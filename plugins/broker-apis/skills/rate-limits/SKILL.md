---
name: rate-limits
description: Stay inside broker API rate limits instead of getting throttled, disconnected or penalty-boxed - the current limits for the IBKR TWS API (messages per second, historical-data pacing for small bars, BID_ASK counting twice), the IBKR Web API (10 requests per second globally, per-endpoint limits, penalty box), Alpaca (200 per minute), Tradier (per-token limits, quota errors returned as HTTP 400) and Schwab, how to build one shared limiter per account, backoff on 429, and how long a bulk history download will really take. Includes a tested pacing planner and log checker. Use when someone hits pacing violations, 429s or disconnects, plans a large historical download, or designs a broker client.
allowed-tools: Bash(python ${CLAUDE_SKILL_DIR}/scripts/pacing.py *)
---

# Broker API rate limits

Every broker limits requests, and the penalties range from a 429 to a
dropped connection or a 10-minute block. The fix is the same everywhere: one
limiter per account, shared by the whole process, set a little under the
published limit. Limits checked 2 December 2026; sources in `reference.md`.

## Tool

```bash
python ${CLAUDE_SKILL_DIR}/scripts/pacing.py plan --preset ibkr-hist --contracts 40 --per-contract 12
python ${CLAUDE_SKILL_DIR}/scripts/pacing.py plan --preset ibkr-hist --contracts 40 --per-contract 12 --bid-ask
python ${CLAUDE_SKILL_DIR}/scripts/pacing.py plan --preset alpaca --requests 5000
python ${CLAUDE_SKILL_DIR}/scripts/pacing.py check --preset ibkr-hist requests.csv
```

`plan` schedules requests as early as the rules allow (round-robin across
contracts) and says how long they take: 480 small-bar history requests take
about 70 minutes on IBKR, or 2.5 hours for BID_ASK. `check` replays a log
(`time,key[,what]`) of requests you actually sent and lists every request
that broke a rule (identical = same key and same `what`).

## Limits

| API | Limit | Over the limit |
|---|---|---|
| IBKR TWS API | messages: market data lines / 2 per second (50 by default) | error 100; repeated breaches drop the session |
| IBKR TWS historical, bars of 30 s or less | no identical request within 15 s; at most 5 per 2 s for the same contract, exchange and tick type (six is a violation); at most 60 per 10 minutes; BID_ASK counts twice | error 162 pacing violation |
| IBKR TWS historical, 1-minute bars and larger | the hard limits were lifted (older docs) but a soft throttle remains | slowed or disconnected |
| IBKR Web API | 10 requests/s per username; endpoint limits (history 10/s or 50/min, orders and trades lists once per 5 s, snapshots 10/s) | HTTP 429, then a 10-minute penalty box for the IP |
| Alpaca Trading | 200 requests/min per account | HTTP 429 |
| Alpaca data | 200/min (free) or 10,000/min (Algo Trader Plus) historical calls | HTTP 429 |
| Tradier | per token: standard and market data 120/min, trading 60/min (sandbox 60/min) | HTTP **400** "Quota Violation", not 429 |
| Schwab | order limit per minute set when creating the app (schwab-py suggests 120) | see your app's portal page |

## Designing the client

- **One limiter per account (or username), not per thread or module.** Two
  bots on one IBKR login share the 10 req/s budget.
- Leave headroom: plan at 80-90% of the published limit; brokers count on
  their side with their own clocks.
- Separate budgets for separate rules (e.g. Web API history vs. global) and
  per-contract rules keyed by contract.
- On 429 (or Tradier's 400 quota error): stop, wait with exponential backoff
  and jitter, honour `Retry-After` if sent, and never retry order submissions
  without checking whether the first one landed (`order-reconciliation`).
- Prefer streams over polling for prices and order status; poll slow
  endpoints (order lists, positions) at their own limit, not in a tight loop.
- Cache what does not change during the day (contract details, symbols).
- Log every request with a timestamp and key so `pacing.py check` can replay
  it after an incident.

## Bulk historical downloads (IBKR)

- Use the largest bar size and longest duration per request that the data
  allows; 1-minute bars and above avoid the small-bar pacing rules.
- Round-robin across contracts rather than finishing one contract first: the
  per-contract 6-in-2-seconds rule then rarely bites.
- Never repeat an identical request within 15 seconds; vary the end date.
- Save each chunk as it arrives and make the job resumable.
