#!/usr/bin/env python3
"""Plan and check API request pacing against broker rate limits.

Part of claude-broker-api-skills by Viprasol Tech Private Limited.

  python pacing.py plan --preset ibkr-hist --contracts 40 --per-contract 12
  python pacing.py plan --preset ibkr-hist --contracts 40 --per-contract 12 --bid-ask
  python pacing.py plan --preset alpaca --requests 5000
  python pacing.py check --preset ibkr-hist requests.csv      # time,key[,what] log of requests you sent
  python pacing.py --self-test

`plan` schedules requests as early as the rules allow and reports how long
they take; `check` replays a log of real request times and lists every request
that broke a rule (and which rule). Rules are sliding windows ("at most N in
any W seconds"), optionally per key (contract), plus a minimum gap between
identical requests (same key and same `what`).

Presets (checked 2 December 2026; re-check the broker's page):
  ibkr-hist       TWS API historical data, bars of 30 s or less: at most 60 per 10 min;
                  at most 5 per 2 s for the same contract, exchange and tick type (six
                  is a violation); no identical request within 15 s; BID_ASK counts
                  twice (--bid-ask)
  ibkr-tws        TWS API messages: 50 per second (100 market data lines / 2)
  ibkr-web        IBKR Web API: 10 requests per second per username (global)
  ibkr-web-hist   IBKR Web API history: 10 per second and 50 per minute
  alpaca          Alpaca Trading API: 200 per minute per account
  tradier-trade   Tradier trading: 60 per minute per token (sandbox same)
  tradier-std     Tradier standard and market data: 120 per minute (sandbox 60)
"""

from __future__ import annotations

import argparse
import csv
import math
import sys
from collections import defaultdict, deque
from datetime import datetime

# rule: (limit, window seconds, per_key)
PRESETS = {
    "ibkr-hist": {"rules": [(60, 600.0, False), (5, 2.0, True)], "identical_gap": 15.0},
    "ibkr-tws": {"rules": [(50, 1.0, False)], "identical_gap": 0.0},
    "ibkr-web": {"rules": [(10, 1.0, False)], "identical_gap": 0.0},
    "ibkr-web-hist": {"rules": [(10, 1.0, False), (50, 60.0, False)], "identical_gap": 0.0},
    "alpaca": {"rules": [(200, 60.0, False)], "identical_gap": 0.0},
    "tradier-trade": {"rules": [(60, 60.0, False)], "identical_gap": 0.0},
    "tradier-std": {"rules": [(120, 60.0, False)], "identical_gap": 0.0},
}
EPS = 1e-9


class Pacer:
    """Sliding-window limits. Each request has a key (contract) and an identity (exact request)."""

    def __init__(self, rules: list[tuple[int, float, bool]], identical_gap: float = 0.0, margin: float = 0.0):
        self.rules, self.gap, self.margin = rules, identical_gap, margin
        self.hist: dict[tuple, deque] = defaultdict(deque)
        self.last_identical: dict[str, float] = {}

    def _queues(self, key: str):
        for i, (limit, window, per_key) in enumerate(self.rules):
            yield (limit, window, self.hist[(i, key if per_key else None)])

    def earliest(self, t: float, key: str, ident: str, weight: int = 1) -> float:
        """Earliest time >= t at which this request (counting `weight` times) fits every rule."""
        start = t
        if self.gap and ident in self.last_identical:
            start = max(start, self.last_identical[ident] + self.gap + self.margin)
        for limit, window, q in self._queues(key):
            if weight > limit:
                raise ValueError(f"a single request of weight {weight} exceeds the limit {limit}")
            times = [x for x in q if x > start - window + EPS]
            if len(times) + weight > limit:
                # must wait until enough old requests leave the window
                start = max(start, times[len(times) + weight - limit - 1] + window + self.margin)
        return start

    def record(self, t: float, key: str, ident: str, weight: int = 1) -> None:
        for _, window, q in self._queues(key):
            for _ in range(weight):
                q.append(t)
            while q and q[0] <= t - window - 1e-6:
                q.popleft()
        self.last_identical[ident] = t

    def violations(self, t: float, key: str, ident: str, weight: int = 1) -> list[str]:
        out = []
        if self.gap and ident in self.last_identical and t - self.last_identical[ident] < self.gap - EPS:
            out.append(f"identical request again after {t - self.last_identical[ident]:.1f}s (< {self.gap:g}s)")
        for (limit, window, per_key), (_, _, q) in zip(self.rules, self._queues(key)):
            n = sum(1 for x in q if x > t - window + EPS) + weight
            if n > limit:
                out.append(f"{n} requests in {window:g}s{' for ' + key if per_key else ''} (limit {limit})")
        return out


def plan(preset: str, keys: list[str], per_key: int, weight: int = 1, margin: float = 0.05) -> tuple[float, list]:
    """Round-robin over keys (spreads per-contract load); returns total seconds and the schedule."""
    p = PRESETS[preset]
    pacer = Pacer(p["rules"], p["identical_gap"], margin)
    t, sched = 0.0, []
    for i in range(per_key):
        for k in keys:
            ident = f"{k}#{i}"                 # each request differs (e.g. a different end date)
            t = pacer.earliest(t, k, ident, weight)
            pacer.record(t, k, ident, weight)
            sched.append((t, k, ident))
    return (sched[-1][0] if sched else 0.0), sched


def check(preset: str, rows: list[tuple[float, str, str]], weight_of=lambda what: 1) -> list[str]:
    p = PRESETS[preset]
    pacer, found = Pacer(p["rules"], p["identical_gap"]), []
    for t, key, what in sorted(rows):
        w, ident = weight_of(what), f"{key}|{what}"      # identical = same contract AND same request
        for v in pacer.violations(t, key, ident, w):
            found.append(f"t={t:.3f}s {key}: {v}")
        pacer.record(t, key, ident, w)
    return found


def fmt_secs(s: float) -> str:
    return f"{s:.1f} s" if s < 120 else f"{s / 60:.1f} min" if s < 7200 else f"{s / 3600:.2f} h"


def load_log(path: str) -> list[tuple[float, str, str]]:
    with open(path, newline="", encoding="utf-8-sig") as fh:
        rows = [r for r in csv.reader(fh) if r and any(c.strip() for c in r)]
    if len(rows) < 2:
        raise ValueError("need a header and at least one request")
    head = [h.strip().lower() for h in rows[0]]
    try:
        ti, ki = head.index("time"), head.index("key")
    except ValueError as exc:
        raise ValueError(f"columns 'time' and 'key' required, got {rows[0]}") from exc
    wi = head.index("what") if "what" in head else None
    out, t0 = [], None
    for n, r in enumerate(rows[1:], start=2):
        if len(r) <= max(ti, ki):
            raise ValueError(f"line {n}: missing time or key")
        raw = r[ti].strip()
        try:
            t = float(raw)
        except ValueError:
            try:
                t = datetime.fromisoformat(raw.replace("Z", "+00:00")).timestamp()
            except ValueError as exc:
                raise ValueError(f"line {n}: bad time {raw!r}") from exc
        if not math.isfinite(t):
            raise ValueError(f"line {n}: bad time {raw!r}")
        t0 = t if t0 is None else min(t0, t)
        key = r[ki].strip()
        out.append((t, key, r[wi].strip() if wi is not None and wi < len(r) and r[wi].strip() else f"{key}@{n}"))
    return [(t - t0, k, w) for t, k, w in out]


def _self_test() -> None:
    # IBKR historical: 40 contracts x 12 requests = 480 requests, 60 per 10 min -> 7 full windows + start
    secs, sched = plan("ibkr-hist", [f"C{i}" for i in range(40)], 12, margin=0)
    assert len(sched) == 480 and abs(secs - 7 * 600) < 1e-6, secs
    assert check("ibkr-hist", [(t, k, i) for t, k, i in sched]) == []
    # BID_ASK counts twice -> 30 per 10 min, and 2 per 2 s per contract (weight 2, limit 5)
    secs2, _ = plan("ibkr-hist", ["A", "B", "C"], 20, weight=2, margin=0)
    assert abs(secs2 - 608) < 1e-6, secs2
    # same contract: six or more within 2 s is a violation, so the 6th must wait
    p = Pacer(PRESETS["ibkr-hist"]["rules"])
    for i in range(5):
        p.record(i * 0.1, "SPY", f"r{i}")
    assert abs(p.earliest(0.5, "SPY", "r5") - 2.0) < 1e-9 and p.earliest(0.5, "QQQ", "q0") == 0.5
    six = [(i * 0.2, "SPY", f"SPY {i} D TRADES") for i in range(6)]
    assert len(check("ibkr-hist", six)) == 1 and "6 requests in 2s for SPY" in check("ibkr-hist", six)[0]
    # identical within 15 s: same contract AND same request only
    assert any("identical" in v for v in check("ibkr-hist", [(0, "SPY", "x"), (10, "SPY", "x")]))
    assert check("ibkr-hist", [(0, "SPY", "x"), (15.5, "SPY", "x")]) == []
    assert check("ibkr-hist", [(0, "AAPL", "BID_ASK 1 D"), (1, "MSFT", "BID_ASK 1 D")]) == []
    # Alpaca 200/min: 1000 requests -> 4 extra minutes
    s3, _ = plan("alpaca", ["acct"], 1000, margin=0)
    assert abs(s3 - 240) < 1e-6, s3
    bursts = [(i * 0.001, "acct", f"o{i}") for i in range(201)]
    assert check("alpaca", bursts)[0].startswith("t=0.200s acct: 201 requests in 60s")
    # web API history: 10/s and 50/min -> 50 by t=4, then 50 more from t=60 at 10/s -> last at 64
    s4, _ = plan("ibkr-web-hist", ["h"], 100, margin=0)
    assert abs(s4 - 64) < 1e-6, s4
    try:
        plan("ibkr-tws", ["x"], 1, weight=60)
    except ValueError:
        pass
    else:
        raise AssertionError("oversized request accepted")
    print("pacing self-test passed")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Plan or check broker API request pacing")
    ap.add_argument("--self-test", action="store_true")
    sub = ap.add_subparsers(dest="cmd")
    pl = sub.add_parser("plan")
    pl.add_argument("--preset", choices=sorted(PRESETS), required=True)
    g = pl.add_mutually_exclusive_group(required=True)
    g.add_argument("--contracts", type=int, help="number of contracts (keys)")
    g.add_argument("--requests", type=int, help="total requests against one key")
    pl.add_argument("--per-contract", type=int, default=1, help="requests per contract")
    pl.add_argument("--bid-ask", action="store_true", help="IBKR BID_ASK history counts twice")
    pl.add_argument("--margin", type=float, default=0.05, help="safety seconds added after each wait")
    ck = sub.add_parser("check")
    ck.add_argument("--preset", choices=sorted(PRESETS), required=True)
    ck.add_argument("log", help="CSV with time (epoch seconds or ISO) and key, optional what (request identity)")
    ck.add_argument("--bid-ask", action="store_true", help="count requests whose 'what' contains BID_ASK twice")
    a = ap.parse_args(argv)
    if a.self_test:
        _self_test()
        return 0
    if not a.cmd:
        ap.print_help()
        return 2
    try:
        if a.cmd == "plan":
            if a.bid_ask and a.preset != "ibkr-hist":
                raise ValueError("--bid-ask only applies to --preset ibkr-hist")
            if a.contracts is not None:
                if not (1 <= a.contracts <= 100_000 and 1 <= a.per_contract <= 100_000
                        and a.contracts * a.per_contract <= 1_000_000):
                    raise ValueError("--contracts and --per-contract must be >= 1, with at most 1,000,000 requests")
                keys, per = [f"c{i}" for i in range(a.contracts)], a.per_contract
            else:
                if not 1 <= a.requests <= 1_000_000:
                    raise ValueError("--requests must be 1..1000000")
                keys, per = ["k"], a.requests
            if not (math.isfinite(a.margin) and 0 <= a.margin <= 10):
                raise ValueError("--margin must be 0..10 seconds")
            weight = 2 if a.bid_ask else 1
            secs, sched = plan(a.preset, keys, per, weight, a.margin)
            n, label = len(sched), a.preset + (", BID_ASK x2" if a.bid_ask else "")
            print(f"{n} requests ({label}): last one at {fmt_secs(secs)} after the first" if secs > 0 else
                  f"{n} requests ({label}): all can go out at once")
            first_wait = next((i for i in range(1, n) if sched[i][0] - sched[i - 1][0] > a.margin + 1e-9), None)
            if first_wait is not None:
                print(f"the first {first_wait} go out immediately; then the limits pace the rest")
        else:
            rows = load_log(a.log)
            found = check(a.preset, rows, (lambda w: 2 if a.bid_ask and "BID_ASK" in w.upper() else 1))
            if not found:
                print(f"OK: {len(rows)} requests within {a.preset} limits")
                return 0
            print(f"{len(found)} violations of {a.preset} limits (first 20):")
            for v in found[:20]:
                print(f"  {v}")
            return 1
    except (OSError, ValueError, csv.Error) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
