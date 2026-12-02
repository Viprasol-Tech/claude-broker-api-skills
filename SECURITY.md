# Security policy

## Reporting a vulnerability

Please report security problems privately through
[GitHub security advisories](https://github.com/Viprasol-Tech/claude-broker-api-skills/security/advisories/new)
or by email to [support@viprasol.com](mailto:support@viprasol.com). Do not open a public issue.
We aim to reply within 3 working days.

## Scope

- The bundled scripts (`reconcile.py`, `pacing.py`) read CSV files you pass
  in. They make no network calls, place no orders and never need keys.
- Skill instructions that could lead an assistant to leak keys or tokens,
  place unintended live orders, or retry orders unsafely.

## Keep secrets out of chats

These skills never need your keys. Never paste broker API keys, OAuth
tokens, token files (for example schwab-py's token JSON) or account numbers
into an issue, pull request or chat. If one has been exposed, revoke it with
the broker immediately.
