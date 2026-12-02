# Contributing

Thanks for helping people connect trading code to brokers safely. Fixes, new skills, better
checklists and corrections are all welcome.

## Ways to help

- **Fix a fact.** Broker APIs, limits and rules change often; link the broker's own docs page for every fact. If a rule, limit
  or header is out of date, open a PR with a link to the official source.
- **Improve a skill.** Each skill is a folder in `plugins/broker-apis/skills/`
  with a `SKILL.md` (YAML frontmatter `name` + `description`, then instructions).
- **Add a skill.** Same layout. Keep `SKILL.md` under 500 lines; put long
  reference material in a separate file linked from it.
- **Improve the scripts** in `order-reconciliation/scripts` and `rate-limits/scripts`.
  They must stay standard-library only and keep their `--self-test` passing.

## Before you open a PR

```bash
python tests/validate_repo.py
python plugins/broker-apis/skills/order-reconciliation/scripts/reconcile.py --self-test
python plugins/broker-apis/skills/rate-limits/scripts/pacing.py --self-test
```

Code must run as written against a paper account or offline; never include
API keys, tokens, token files or account numbers.

## Ground rules

- Accuracy over volume: cite official docs for platform facts.
- Legal and tax notes are general information, not advice; cite the broker's docs.
- Never include personal data, account ids or keys.
