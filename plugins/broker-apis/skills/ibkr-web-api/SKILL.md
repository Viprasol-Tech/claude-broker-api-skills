---
name: ibkr-web-api
description: Use the Interactive Brokers Web API (Client Portal API) correctly - which access method an account can use (Client Portal Gateway for individuals; OAuth 1.0a/2.0 for institutions and OAuth 1.0a for third-party developers), Gateway limits, the brokerage session (24-hour maximum, 6-minute idle timeout, /tickle keepalive, auth status and ssodh/init), the order reply-confirmation flow and suppressing messages, global and per-endpoint pacing with the penalty box, and the websocket. Use when someone builds on the IBKR REST/Web API or Client Portal Gateway, gets 401s, dropped sessions or 429s, or asks whether to use the Web API or the TWS API.
---

# Interactive Brokers Web API

A REST and websocket API in front of the same accounts as TWS. It suits
web-style stacks, but the session handling is stricter than most REST APIs.
Facts checked 2 December 2026 against interactivebrokers.com/docs/web-api;
sources in `reference.md`.

## Who can use what

| Access | For | Notes |
|---|---|---|
| Client Portal Gateway (local Java proxy) | individual accounts | live account must be fully open, funded and IBKR Pro; log in through a browser **on the same machine**; all calls from that machine; no remote desktop |
| OAuth 1.0a / 2.0 | advisors, brokers, prop groups, funds, institutions | first-party OAuth requested from IBKR |
| OAuth 1.0a | third-party developers | the only method for third parties |

For one person automating their own account, the Gateway (or the TWS API,
`ibkr-tws-api`) is the path.

## The session

1. Log in through the Gateway's browser page.
2. `POST /iserver/auth/ssodh/init?publish=true&compete=true` to open the
   brokerage session; wait about 2 seconds; check `GET /iserver/accounts`
   returns accounts.
3. `GET /iserver/auth/status`: `authenticated: true` means you can trade; if it
   is false while `connected` is true, call `ssodh/init` again.
4. Call `/tickle` about **once a minute**: the session times out after about
   6 minutes without traffic.
5. A session lasts at most 24 hours and resets around midnight (New York, Zug
   or Hong Kong, by region). One brokerage session per username across all
   IBKR platforms: logging in on the phone or TWS can knock the API session
   out.

## Orders and reply messages

Placing an order can return a **reply** instead of an order ID: a warning
the API wants you to confirm (price far from market, size, and so on).

```text
POST /iserver/account/{accountId}/orders   -> [{"id": "a1b2...", "message": [...], "messageIds": ["o163"]}]
POST /iserver/reply/a1b2...  {"confirmed": true}   -> order accepted (or another reply)
```

- Loop until you get an `order_id`, with a cap on the number of replies.
- Read each message before confirming it in code. Message types you have
  reviewed can be suppressed with `/iserver/questions/suppress` and the
  `messageIds`.
- Never auto-confirm everything blindly: some replies warn about real
  mistakes.

## Pacing

- **Global**: 10 requests per second per username; over it you get HTTP 429,
  and repeat offenders' IPs go into a 10-minute penalty box (and can be
  blocked).
- Per-endpoint examples: market data snapshot 10/s; history 10/s or 50 per
  minute; `/iserver/orders` and `/iserver/trades` once every 5 seconds;
  `/tickle` 1/s; `/sso/validate` once a minute; scanner parameters once per
  15 minutes.
- Use one throttled client for the whole process (`rate-limits`), and back
  off on 429 rather than retrying immediately.

## Websocket

Gateway: `wss://localhost:5000/v1/api/ws` with the cookie
`api={session from /tickle}`. OAuth: `wss://api.ibkr.com/v1/api/ws`. Send a
User-Agent header, and with OAuth pass the `oauth_token` (OAuth 1.0a) or
`bearer_token` (OAuth 2.0) query parameter. Keep the REST session alive with
`/tickle` while streaming.

## Gateway checklist

- [ ] Runs on the same machine as the bot; login done in a browser there.
- [ ] Keepalive every ~60 s and an auth-status check before each order batch.
- [ ] Order placement loops through reply messages with a cap and logs each.
- [ ] Global rate limiter at under 10 req/s; slow endpoints polled no faster
      than their limits.
- [ ] Plan for the daily reset and the one-session-per-username rule.
