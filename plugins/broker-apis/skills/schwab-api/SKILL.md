---
name: schwab-api
description: Connect to the Charles Schwab Trader API (the successor to TD Ameritrade's API) for an individual account - registering an app and waiting for approval, the OAuth authorization-code flow with an HTTPS callback, 30-minute access tokens and 7-day refresh tokens that force a weekly manual login, token files kept secret, account number hashes, order and request limits, and schwab-py (easy_client, token files, order builders). Use when someone builds or debugs a Schwab trading bot, gets invalid_client or token errors, or migrates code from the old TD Ameritrade API.
---

# Charles Schwab Trader API

Schwab's API replaced TD Ameritrade's in 2024. The hard part is
authentication: tokens expire, and a person must log in again every week.
Schwab's developer docs sit behind a login and a JavaScript portal, so some
figures below come from the `schwab-py` documentation and are marked as such;
sources in `reference.md` (checked 2 December 2026).

## Getting access

1. Register on developer.schwab.com and create an app for "Accounts and
   Trading Production" and market data.
2. Set the callback URL. Schwab: callback URLs **must be HTTPS**, comma-separated,
   at most 255 characters in total. schwab-py recommends
   `https://127.0.0.1:8182`, and the URL in your code must match exactly.
3. Wait: the app shows "Approved - Pending" before "Ready For Use", which can
   take a few days (schwab-py docs).

## Tokens (the weekly login)

| Token | Lifetime | Consequence |
|---|---|---|
| Access token | 30 minutes (schwab-py docs) | refreshed automatically by the client |
| Refresh token | 7 days (schwab-py docs) | after that the API returns `invalid_client`: a person must log in through the browser again |

Plan for the weekly login: alert yourself a day before the refresh token
expires, and make the bot stop trading cleanly (not crash mid-order) when
authentication fails. Treat the token file like a password: it gives trading
access to the account. Keep it out of the repository, backups you share and
chat logs.

## schwab-py

```python
import os
from schwab import auth

client = auth.easy_client(
    api_key=os.environ["SCHWAB_APP_KEY"], app_secret=os.environ["SCHWAB_APP_SECRET"],
    callback_url="https://127.0.0.1:8182", token_path="/secure/path/schwab_token.json")
hashes = client.get_account_numbers().json()      # [{"accountNumber": ..., "hashValue": ...}]
account_hash = hashes[0]["hashValue"]               # the API wants the hash, not the number
```

- `schwab-py` 1.6.0 needs Python 3.11+. It warns that **2.0 will change the
  library interface**: pin `schwab-py<2.0` until you have read its migration
  notes. `easy_client` reuses the token file
  and starts the browser login when it is missing or too old
  (`max_token_age`); `client_from_login_flow`, `client_from_manual_flow` and
  `client_from_token_file` are the explicit variants.
- `easy_client` is interactive by default (and treats tokens older than about
  6.5 days as expired), so a headless bot would block waiting for a browser.
  Log in once interactively, then let the bot use `client_from_token_file`
  (or `interactive=False`) and alert you when the login is due.
- The token file is rewritten on every refresh: keep it on persistent storage
  the bot can write to.
- Account endpoints take the **account hash** from `get_account_numbers`, not
  the raw account number.
- Use the library's order builders (equity and option templates) rather than
  hand-written JSON.

## Limits

The order-per-minute limit is chosen when you create the app; schwab-py
recommends 120 per minute. Treat other request limits as unknown until you
have read them in your app's portal page, and throttle conservatively
(`rate-limits`).

## Migrating from TD Ameritrade code

The TD Ameritrade API and `tda-api` no longer work. Schwab's endpoints,
authentication and account identifiers differ: port to `schwab-py` (same
author as `tda-api`) and re-test every order type on a small size.
