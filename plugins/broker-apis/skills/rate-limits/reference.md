# Sources (checked 2 December 2026)

- IBKR TWS API pacing: https://www.interactivebrokers.com/docs/tws-api/doc/pacing-limitations
- IBKR TWS historical limitations (small bars): https://www.interactivebrokers.com/docs/tws-api/doc/md/market-data-limitations
- IBKR deprecated historical limitations page (1-minute bars and larger lifted, soft throttle): https://interactivebrokers.github.io/tws-api/historical_limitations.html
- IBKR Web API pacing: https://www.interactivebrokers.com/docs/web-api/trading/usage-and-availability/pacing-limitations
- Alpaca usage limit: https://alpaca.markets/support/usage-limit-api-calls
- Alpaca market data limits: https://docs.alpaca.markets/us/docs/about-market-data-api
- Tradier rate limits (400 Quota Violation): https://docs.tradier.com/brokerage-api/overview/rate-limits
- schwab-py order limit guidance: https://schwab-py.readthedocs.io/en/latest/getting-started.html

The relaxation for 1-minute and larger bars is stated only on IBKR's
deprecated page; the current page scopes its rules to bars of 30 seconds or less.
