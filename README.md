<div align="center">

<img src=".github/social-preview.png" alt="Claude Broker API Skills: Claude Code skills for connecting trading bots to Interactive Brokers, Alpaca and Schwab." width="100%">

# Claude Broker API Skills: Interactive Brokers, Alpaca and Schwab

Claude Code skills for connecting trading bots to brokers, current to late 2026.

**Interactive Brokers (TWS and Web API) · Alpaca · Schwab · rate limits · order reconciliation**<br>
IBC retired, ib_insync archived, IBKR's OVERNIGHT ends 6 Dec, the PDT rule is gone, Schwab logs you out weekly. Your bot needs to know.

[![Stars](https://img.shields.io/github/stars/Viprasol-Tech/claude-broker-api-skills?style=for-the-badge&logo=github&color=d9ae58)](https://github.com/Viprasol-Tech/claude-broker-api-skills/stargazers)
[![License: MIT](https://img.shields.io/badge/license-MIT-25342f?style=for-the-badge)](LICENSE)
[![Claude Code](https://img.shields.io/badge/Claude_Code-skills_%2B_plugin-d97757?style=for-the-badge)](https://code.claude.com/docs/en/skills)
[![Skills](https://img.shields.io/badge/skills-6-765820?style=for-the-badge)](#-whats-inside)
[![CI](https://img.shields.io/github/actions/workflow/status/Viprasol-Tech/claude-broker-api-skills/ci.yml?branch=main&style=for-the-badge&label=tests)](https://github.com/Viprasol-Tech/claude-broker-api-skills/actions/workflows/ci.yml)

[Quick start](#-quick-start) · [What's inside](#-whats-inside) · [Examples](#-just-ask) · [Scripts](#-bundled-scripts) · [Questions](#-questions-people-ask) · [Changelog](CHANGELOG.md)

</div>

---

## 💬 Just ask

Install once, then talk to Claude Code normally. The right skill loads by itself.

```text
> Port my ib_insync bot to ib_async and make it survive the Monday re-login.
> I get error 162 downloading 1-second bars for 40 contracts. How should I pace it?
> My Client Portal Gateway session keeps dropping and orders come back with "reply" ids.
> Place Alpaca bracket orders with safe retries after a timeout.
> Set up schwab-py and warn me before the refresh token expires.
> After a disconnect my bot thinks it holds 300 AAPL; the broker says 150. What now?
```

## 📦 What's inside

| Skill | What it does |
| --- | --- |
| 🟥 **`ibkr-tws-api`** | TWS vs Gateway, ports and settings, the **Monday re-login**, **ib_async** (ib_insync is archived), brackets, OCA, what-if, error codes, **IBC retired**, **OVERNIGHT ending 6 Dec 2026**. |
| 🌐 **`ibkr-web-api`** | Who can use the Gateway vs OAuth, the **session and /tickle keepalive**, the **order reply-confirmation flow**, 10 req/s and the penalty box. |
| 🦙 **`alpaca-api`** | alpaca-py, order and time-in-force rules, extended and **24/5 overnight** hours, fractional orders, `client_order_id`, **PDT rule gone (FINRA 26-10)**, IEX vs SIP data. |
| 🏦 **`schwab-api`** | App approval, OAuth with HTTPS callback, **7-day refresh token = weekly login**, account hashes, schwab-py (and pinning before 2.0). |
| ⏱️ **`rate-limits`** | Every broker's limits in one table, one limiter per account, backoff, bulk history downloads. Ships a **pacing planner and log checker**. |
| 🧾 **`order-reconciliation`** | Idempotent orders, no blind retries, duplicate fills, start-up reconciliation, kill switches. Ships a **positions reconciler**. |

Broker facts link to each broker's own docs in every skill's `reference.md`
(checked 2 December 2026); Schwab's docs are login-gated, so some Schwab
figures come from schwab-py and are marked. Engineering guidance only, not
investment advice.

## ⚡ Quick start

**Option A: Claude Code plugin (recommended)**

```bash
claude plugin marketplace add Viprasol-Tech/claude-broker-api-skills
claude plugin install broker-apis@claude-broker-api-skills
```

Skills are then available as `/broker-apis:<skill>` and load automatically
when your request matches.

Want every Viprasol plugin? Add the [Viprasol marketplace](https://github.com/Viprasol-Tech/claude-plugins) once:
`claude plugin marketplace add Viprasol-Tech/claude-plugins`, then
`claude plugin install <plugin>@viprasol`.

**Option B: the open `skills` installer** ([skills.sh](https://skills.sh), needs Node.js)

```bash
npx skills add Viprasol-Tech/claude-broker-api-skills --agent claude-code
```

Choose all skills when it asks: some of them share a script.

**Option C: installer** (copies the skills to `~/.claude/skills`, replacing
any existing skills with the same names)

```bash
git clone https://github.com/Viprasol-Tech/claude-broker-api-skills
cd claude-broker-api-skills
bash install.sh                                        # macOS / Linux
powershell -ExecutionPolicy Bypass -File install.ps1   # Windows
```

No API keys, no accounts, no network calls. The scripts need only Python 3.10+.

## 🧰 Bundled scripts

**`reconcile.py`** - does your bot agree with the broker? (A reconnect replayed
fill `e2`; someone bought NVDA by hand.)

```text
$ python reconcile.py fills.csv positions.csv
4 fills, 2 symbols
  AAPL       qty 150  avg 195.0000  realised 747.00
  MSFT       qty 20  avg 410.0000  realised -1.00
duplicate fill ignored: e2 (AAPL, line 4)
MISMATCH: stop trading until explained
  NVDA: quantity local 0 vs broker 5 (diff 5)
```

Exit code 1 on a mismatch, so the bot or a scheduler can refuse to trade.

**`pacing.py`** - how long will that IBKR history download really take?

```text
$ python pacing.py plan --preset ibkr-hist --contracts 40 --per-contract 12
480 requests (ibkr-hist): last one at 70.0 min after the first
the first 60 go out immediately; then the limits pace the rest
```

`pacing.py check` replays your own request log and lists every violation.

## ❓ Questions people ask

### Why does the Schwab API return invalid_client after a week?

Schwab's refresh token lasts 7 days according to the schwab-py docs. After that the API returns `invalid_client` until a person logs in through the browser again. The access token lasts 30 minutes and the client refreshes it automatically. These lifetimes could not be verified on Schwab's own login-gated pages.
[More on this](plugins/broker-apis/skills/schwab-api/SKILL.md)

### Is the pattern day trader rule gone for Alpaca accounts?

Alpaca's intraday-margin page says the PDT definition and the $25,000 minimum have been eliminated. FINRA Regulatory Notice 26-10 replaced the rule, effective 4 June 2026, and firms may phase in until 20 October 2027. Some older Alpaca pages still mention day-trade counts, so trust the account's own API flags.
[More on this](plugins/broker-apis/skills/alpaca-api/SKILL.md)

### Why does my IBKR Web API session keep dropping?

Call `/tickle` about once a minute, because the IBKR Web API session times out after about 6 minutes without traffic. A session also lasts at most 24 hours. Only one brokerage session per username is allowed across all IBKR platforms, so logging in on the phone or TWS can knock the API session out.
[More on this](plugins/broker-apis/skills/ibkr-web-api/SKILL.md)

### What do IBKR TWS API errors 10197 and 354 mean for market data?

Error 10197 means no market data during a competing session: live and paper are logged in at the same time, and the other session holds the data. Errors 354 and 10089 mean market data is not subscribed, so buy the subscription or use delayed data.
[More on this](plugins/broker-apis/skills/ibkr-tws-api/SKILL.md)

Answers come from the linked skills, checked in November and December 2026. Rules, fees and limits change, so confirm one before you rely on it.

## 🗂️ Repository layout

```text
.claude-plugin/marketplace.json          marketplace manifest
plugins/broker-apis/
  .claude-plugin/plugin.json             plugin manifest
  skills/<skill>/SKILL.md                one folder per skill
  skills/<skill>/reference.md            sources
  skills/order-reconciliation/scripts/reconcile.py
  skills/rate-limits/scripts/pacing.py
tests/validate_repo.py                   CI: manifests, frontmatter, links, scripts
```

## ⚠️ Disclaimer

This project is for **educational and engineering purposes only** and is
**not financial or investment advice**. Test every change on a paper account
first. Viprasol Tech is not affiliated with Interactive Brokers, Alpaca,
Charles Schwab, Tradier or FINRA.

## 🤝 Contributing

Corrections that link the broker's own docs are the most valuable
contribution: these APIs changed several times in 2026. See
[CONTRIBUTING.md](CONTRIBUTING.md) and run `python tests/validate_repo.py`
before opening a PR. More free Claude Code packs from Viprasol:
[claude-youtube-analytics-skills](https://github.com/Viprasol-Tech/claude-youtube-analytics-skills) ·
[claude-mt5-skills](https://github.com/Viprasol-Tech/claude-mt5-skills) ·
[claude-trading-risk-skills](https://github.com/Viprasol-Tech/claude-trading-risk-skills) ·
[claude-execution-tca-skills](https://github.com/Viprasol-Tech/claude-execution-tca-skills) ·
[claude-discord-bot-skills](https://github.com/Viprasol-Tech/claude-discord-bot-skills) ·
[claude-freqtrade-skills](https://github.com/Viprasol-Tech/claude-freqtrade-skills) ·
[claude-whatsapp-business-skills](https://github.com/Viprasol-Tech/claude-whatsapp-business-skills) ·
[claude-telegram-bot-skills](https://github.com/Viprasol-Tech/claude-telegram-bot-skills) ·
[claude-trading-skills](https://github.com/Viprasol-Tech/claude-trading-skills) ·
[claude-backtesting-skills](https://github.com/Viprasol-Tech/claude-backtesting-skills) ·
[claude-options-trading-skills](https://github.com/Viprasol-Tech/claude-options-trading-skills) ·
[claude-ai-trading-agent-skills](https://github.com/Viprasol-Tech/claude-ai-trading-agent-skills) ·
[claude-tradingview-automation-skills](https://github.com/Viprasol-Tech/claude-tradingview-automation-skills) ·
[claude-prediction-market-skills](https://github.com/Viprasol-Tech/claude-prediction-market-skills) ·
[claude-ml-trading-skills](https://github.com/Viprasol-Tech/claude-ml-trading-skills) ·
[claude-market-data-skills](https://github.com/Viprasol-Tech/claude-market-data-skills) ·
[claude-prop-firm-skills](https://github.com/Viprasol-Tech/claude-prop-firm-skills) ·
[claude-crypto-bot-skills](https://github.com/Viprasol-Tech/claude-crypto-bot-skills) ·
[claude-fintech-skills](https://github.com/Viprasol-Tech/claude-fintech-skills) ·
[claude-india-stack-skills](https://github.com/Viprasol-Tech/claude-india-stack-skills) ·
[claude-voice-agent-skills](https://github.com/Viprasol-Tech/claude-voice-agent-skills) ·
[claude-video-editing-skills](https://github.com/Viprasol-Tech/claude-video-editing-skills) ·
[claude-audio-editing-skills](https://github.com/Viprasol-Tech/claude-audio-editing-skills).

## 📬 Contact — Viprasol Tech Private Limited

Need a broker integration built with proper order management? We build them.

- 🌐 Website: [viprasol.com](https://viprasol.com)
- ✉️ Email: [support@viprasol.com](mailto:support@viprasol.com)
- 💬 Telegram: [t.me/viprasol_help](https://t.me/viprasol_help) · 📱 WhatsApp: +91 96336 52112
- 🐙 GitHub: [@Viprasol-Tech](https://github.com/Viprasol-Tech) · 💼 [LinkedIn](https://www.linkedin.com/in/viprasol/) · 𝕏 [@viprasol](https://twitter.com/viprasol)

## License

[MIT](LICENSE) © 2026 Viprasol Tech Private Limited
