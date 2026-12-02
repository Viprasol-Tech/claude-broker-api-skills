# Changelog

All notable changes are listed here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses
[Semantic Versioning](https://semver.org/).

## [1.0.0] - 2026-12-02

### Added
- `broker-apis` Claude Code plugin with 6 skills: `ibkr-tws-api`,
  `ibkr-web-api`, `alpaca-api`, `schwab-api`, `rate-limits`,
  `order-reconciliation`.
- `pacing.py`: schedule or check requests against IBKR (TWS messages,
  small-bar history, Web API), Alpaca and Tradier limits.
- `reconcile.py`: rebuild positions, average cost and realised P&L from a
  fill log (duplicates removed) and compare with broker positions.
- ib_async 2.1.0, alpaca-py 0.45.0 and schwab-py 1.6.0 examples were checked
  offline against the installed packages.
