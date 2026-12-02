# Sources (checked 2 December 2026)

- Installing and configuring TWS for the API (ports 7496/7497, Gateway 4001/4002): https://www.interactivebrokers.com/campus/trading-lessons/installing-configuring-tws-for-the-api/
- TWS vs IB Gateway, no headless sessions: https://www.interactivebrokers.com/docs/tws-api/doc/download-tws
- API settings and remote connections (single trusted IPs): https://www.interactivebrokers.com/docs/tws-api/doc/api-settings and https://www.interactivebrokers.com/docs/tws-api/doc/connectivity/remote-tws-api-connections-with-trader-workstation
- Architecture (32 clients), master client ID: https://www.interactivebrokers.com/docs/tws-api/doc/architecture and https://www.interactivebrokers.com/docs/tws-api/doc/order-management/master-client-id
- Daily and weekly re-authentication: https://www.interactivebrokers.com/docs/tws-api/doc/tws-settings/daily-weekly-reauthentication
- Supported 2FA: https://www.interactivebrokers.com/docs/tws-api/doc/notes-limitations/supported-two-factor-authentication-2-fa
- Pacing (lines / 2 per second, error 100): https://www.interactivebrokers.com/docs/tws-api/doc/pacing-limitations
- Historical data limitations (small bars): https://www.interactivebrokers.com/docs/tws-api/doc/md/market-data-limitations
- Delayed and frozen data types: https://www.interactivebrokers.com/docs/tws-api/doc/md/delayed-data
- Orders: place order, brackets, OCA, what-if, order IDs: https://www.interactivebrokers.com/docs/tws-api/doc/orders/place-order, https://www.interactivebrokers.com/docs/tws-api/order-types/bracket-orders, https://www.interactivebrokers.com/docs/tws-api/order-types/oca-types, https://www.interactivebrokers.com/docs/tws-api/doc/orders/whatif, https://www.interactivebrokers.com/docs/tws-api/doc/quick-start/order-id
- Executions and commissionAndFeesReport: https://www.interactivebrokers.com/docs/tws-api/doc/order-management/execution-details and https://www.interactivebrokers.com/docs/tws-api/doc/order-management/commission-and-fees-report
- Error codes: https://www.interactivebrokers.com/docs/tws-api/doc/error/codes
- Changelog (OVERNIGHT ending 6 December 2026, EARLY / includeEarly): https://www.interactivebrokers.com/docs/tws-api/changelog
- ib_async (2.1.0; replaces ib_insync): https://github.com/ib-api-reloaded/ib_async and https://ib-api-reloaded.github.io/ib_async/api.html
- IBC (retired 1 September 2026): https://github.com/IbcAlpha/IBC

The ib_async example was checked offline against the installed 2.1.0 package
(imports, method names, parameters); no TWS connection was made.
