#!/usr/bin/env python3
"""Rebuild positions from your own fill log and compare them with the broker's.

Part of claude-broker-api-skills by Viprasol Tech Private Limited.

A trading bot's local view of its positions drifts from the broker's after a
missed fill event, a duplicate retry, a reconnect, a manual trade or a
corporate action. Run this on start-up and on a schedule; trade only when it
passes.

  python reconcile.py fills.csv positions.csv
  python reconcile.py fills.csv positions.csv --qty-tol 0.0001 --cost-tol-pct 0.5
  python reconcile.py fills.csv                       # positions and realised P&L from fills only
  python reconcile.py --self-test

fills.csv columns (names matched case-insensitively):
  symbol | ticker ; side | action (buy/sell, BOT/SLD, B/S; or signed qty) ;
  qty | quantity | shares | filled ; price | fill_price ; optional fee | commission ;
  optional exec_id | fill_id | execution_id (duplicates are reported and counted once;
  an IBKR execId ending .02 replaces the .01 execution it corrects) ;
  optional time (ISO 8601: fills are sorted by it, so newest-first exports work)
Fees are costs whatever their sign (IBKR Flex reports them as negative numbers).
A comma is accepted only as a thousands separator (1,250.50); "1,5" is refused.
positions.csv columns: symbol | ticker ; qty | quantity | position ; optional avg_cost | avg_price
Exit codes: 0 match, 1 mismatch, 2 input error.
"""

from __future__ import annotations

import argparse
import csv
import re
import sys
from datetime import datetime
from decimal import Decimal, DecimalException, InvalidOperation

SYMBOL = ("symbol", "ticker", "instrument", "conid")
SIDE = ("side", "action", "buy_sell", "buy/sell", "instruction")
QTY = ("qty", "quantity", "shares", "filled", "filled_qty", "position", "size")
PRICE = ("price", "fill_price", "exec_price", "avg_fill_price", "tradeprice", "trade_price")
FEE = ("fee", "fees", "commission", "commissions", "ibcommission")
EXEC = ("exec_id", "fill_id", "execution_id", "execid", "trade_id")
TIME = ("time", "datetime", "timestamp", "date", "date/time", "transaction_time", "filled_at")
COST = ("avg_cost", "avg_price", "average_cost", "cost_basis_per_share", "avgcost")
BUY = {"buy", "bot", "b", "bought", "long", "buy_to_cover", "buy_to_open", "buy_to_close"}
SELL = {"sell", "sld", "s", "sold", "short", "sell_short", "sell_to_open", "sell_to_close"}
MAX = Decimal(10) ** 15
THOUSANDS = re.compile(r"^-?\d{1,3}(,\d{3})+(\.\d+)?$")
# IBKR execId: a correction differs only in the digits after the final period (.01 -> .02)
IBKR_EXEC = re.compile(r"^([0-9a-fA-F]{8}\.[0-9a-fA-F]{8}\.\d{2})\.(\d{2})$")


def D(x: str, what: str) -> Decimal:
    s = x.strip()
    if "," in s:
        if not THOUSANDS.match(s):          # "1,5" may be a decimal comma: refuse rather than guess
            raise ValueError(f"{what}: ambiguous number {x!r} (use a dot for decimals)")
        s = s.replace(",", "")
    try:
        d = Decimal(s)
    except (InvalidOperation, AttributeError) as exc:
        raise ValueError(f"{what}: not a number: {x!r}") from exc
    if not d.is_finite() or abs(d) > MAX:
        raise ValueError(f"{what}: out of range: {x!r}")
    return d


def col(head: list[str], names: tuple, required: bool, what: str) -> int | None:
    low = [h.strip().lower() for h in head]
    for n in names:
        if n in low:
            return low.index(n)
    if required:
        raise ValueError(f"{what}: none of the columns {names} found in {head}")
    return None


def read(path: str) -> tuple[list[str], list[list[str]]]:
    with open(path, newline="", encoding="utf-8-sig") as fh:
        rows = [r for r in csv.reader(fh) if r and any(c.strip() for c in r)]
    if not rows:
        raise ValueError(f"{path}: empty file")
    return rows[0], rows[1:]


def load_fills(path: str) -> tuple[list[dict], list[str], list[str]]:
    head, rows = read(path)
    si, qi, pi = col(head, SYMBOL, True, path), col(head, QTY, True, path), col(head, PRICE, True, path)
    di, fi, ei = col(head, SIDE, False, path), col(head, FEE, False, path), col(head, EXEC, False, path)
    ti = col(head, TIME, False, path)
    fills, seen, dupes, ibkr, notes = [], set(), [], {}, []
    for n, r in enumerate(rows, start=2):
        where = f"{path} line {n}"
        try:
            sym = r[si].strip().upper()
            qty = D(r[qi], where)
            price = D(r[pi], where)
            side = r[di].strip().lower().replace(" ", "_") if di is not None else None
            fee = abs(D(r[fi], where)) if fi is not None and r[fi].strip() else Decimal(0)   # fees are costs
            eid = r[ei].strip() if ei is not None else ""
            when = r[ti].strip() if ti is not None else ""
        except IndexError as exc:
            raise ValueError(f"{where}: missing column") from exc
        if not sym:
            raise ValueError(f"{where}: empty symbol")
        if price < 0:
            raise ValueError(f"{where}: negative price")
        if side is not None:
            if not side:
                raise ValueError(f"{where}: empty side")
            if side in BUY:
                sign = 1
            elif side in SELL:
                sign = -1
            else:
                raise ValueError(f"{where}: unknown side {side!r}")
            if qty < 0 and sign == 1:
                raise ValueError(f"{where}: negative quantity on a buy")
            signed = abs(qty) * sign            # IBKR Flex reports sells as negative quantities too
        else:
            signed = qty                         # signed quantities: + buy, - sell
        if signed == 0:
            continue
        fill = {"symbol": sym, "qty": signed, "price": price, "fee": fee, "time": when, "line": n}
        m = IBKR_EXEC.match(eid) if eid else None
        if m:                                    # corrections replace the execution they correct
            base, rev = m.group(1), int(m.group(2))
            if base in ibkr:
                old_rev, idx = ibkr[base]
                if rev == old_rev:
                    dupes.append(f"{eid} ({sym}, line {n})")
                elif rev > old_rev:
                    dupes.append(f"{eid} corrects an earlier execution ({sym}, line {n}); the correction is used")
                    fills[idx] = fill
                    ibkr[base] = (rev, idx)
                continue
            ibkr[base] = (rev, len(fills))
        elif eid:
            if eid in seen:
                dupes.append(f"{eid} ({sym}, line {n})")
                continue
            seen.add(eid)
        fills.append(fill)
    if ti is not None and fills:
        try:
            keyed = [(datetime.fromisoformat(f["time"].replace("Z", "+00:00")), i) for i, f in enumerate(fills)]
        except ValueError:
            notes.append("time column is not ISO 8601; fills processed in file order")
        else:
            if any(k.tzinfo is None for k, _ in keyed) and any(k.tzinfo is not None for k, _ in keyed):
                notes.append("mixed time zones; fills processed in file order")
            else:
                fills = [fills[i] for _, i in sorted(keyed)]   # newest-first exports are re-ordered
    return fills, dupes, notes


def positions_from_fills(fills: list[dict]) -> dict:
    """Average-cost positions; realised P&L when a fill reduces or flips a position (fees reduce it)."""
    pos: dict[str, dict] = {}
    for f in fills:
        p = pos.setdefault(f["symbol"], {"qty": Decimal(0), "avg": Decimal(0), "realised": Decimal(0)})
        q, px = f["qty"], f["price"]
        p["realised"] -= f["fee"]
        if p["qty"] == 0 or (p["qty"] > 0) == (q > 0):          # open or add
            new = p["qty"] + q
            p["avg"] = (p["avg"] * abs(p["qty"]) + px * abs(q)) / abs(new)
            p["qty"] = new
            continue
        closing = min(abs(q), abs(p["qty"]))                       # reduce, close or flip
        direction = 1 if p["qty"] > 0 else -1
        p["realised"] += (px - p["avg"]) * closing * direction
        rest = abs(q) - closing
        p["qty"] += q
        if p["qty"] == 0:
            p["avg"] = Decimal(0)
        elif rest > 0:                                             # flipped: new position at this price
            p["avg"] = px
    return pos


def load_positions(path: str) -> dict:
    head, rows = read(path)
    si, qi = col(head, SYMBOL, True, path), col(head, QTY, True, path)
    ci = col(head, COST, False, path)
    out = {}
    for n, r in enumerate(rows, start=2):
        where = f"{path} line {n}"
        try:
            sym = r[si].strip().upper()
            if not sym:
                raise ValueError(f"{where}: empty symbol")
            if sym in out:
                raise ValueError(f"{where}: {sym} listed twice")
            out[sym] = {"qty": D(r[qi], where),
                        "avg": D(r[ci], where) if ci is not None and r[ci].strip() else None}
        except IndexError as exc:
            raise ValueError(f"{where}: missing column") from exc
    return out


def compare(local: dict, broker: dict, qty_tol: Decimal, cost_tol_pct: Decimal) -> list[str]:
    problems = []
    for sym in sorted(set(local) | set(broker)):
        lq = local.get(sym, {}).get("qty", Decimal(0))
        bq = broker.get(sym, {}).get("qty", Decimal(0))
        if abs(lq - bq) > qty_tol:
            problems.append(f"{sym}: quantity local {lq.normalize():f} vs broker {bq.normalize():f} "
                            f"(diff {(bq - lq).normalize():f})")
            continue
        la, ba = local.get(sym, {}).get("avg"), broker.get(sym, {}).get("avg")
        if lq != 0 and la and ba is not None and ba > 0:
            diff = abs(la - ba) / ba * 100
            if diff > cost_tol_pct:
                problems.append(f"{sym}: average cost local {la:.4f} vs broker {ba:.4f} ({diff:.2f}% apart; "
                                "fees in cost basis, a split or a missed fill?)")
    return problems


def _self_test() -> None:
    import os
    import tempfile
    d = tempfile.mkdtemp()
    fills = os.path.join(d, "fills.csv")
    with open(fills, "w", newline="", encoding="utf-8") as fh:
        fh.write("time,symbol,side,qty,price,commission,exec_id\n"
                 "t1,AAPL,BUY,100,190.00,1.00,e1\n"
                 "t2,AAPL,BUY,100,200.00,1.00,e2\n"
                 "t2,AAPL,BUY,100,200.00,1.00,e2\n"         # duplicate event from a reconnect
                 "t3,AAPL,SELL,50,210.00,1.00,e3\n"
                 "t4,TSLA,SLD,10,250,0.5,e4\n"
                 "t5,TSLA,BOT,30,240,0.5,e5\n"              # covers 10, flips to +20 at 240
                 "t6,MSFT,B,5,400,0,e6\n"
                 "t7,MSFT,S,5,410,0,e7\n")
    f, dupes, notes = load_fills(fills)
    assert dupes == ["e2 (AAPL, line 4)"] and "not ISO 8601" in notes[0], (dupes, notes)
    p = positions_from_fills(f)
    assert p["AAPL"]["qty"] == 150 and p["AAPL"]["avg"] == Decimal(195), p["AAPL"]
    assert p["AAPL"]["realised"] == Decimal(50 * 15 - 3), p["AAPL"]["realised"]
    assert p["TSLA"]["qty"] == 20 and p["TSLA"]["avg"] == 240 and p["TSLA"]["realised"] == Decimal(100 - 1)
    assert p["MSFT"]["qty"] == 0 and p["MSFT"]["avg"] == 0 and p["MSFT"]["realised"] == 50
    pos = os.path.join(d, "pos.csv")
    with open(pos, "w", newline="", encoding="utf-8") as fh:
        fh.write("Symbol,Quantity,Avg_Cost\nAAPL,150,195.02\nTSLA,20,240\nNVDA,10,100\n")
    b = load_positions(pos)
    probs = compare(p, b, Decimal(0), Decimal("0.5"))
    assert probs == ["NVDA: quantity local 0 vs broker 10 (diff 10)"], probs
    assert compare(p, {**b, "AAPL": {"qty": Decimal(150), "avg": Decimal(210)}}, Decimal(0), Decimal("0.5"))[0] \
        .startswith("AAPL: average cost")
    # signed quantities without a side column
    signed = os.path.join(d, "signed.csv")
    with open(signed, "w", newline="", encoding="utf-8") as fh:
        fh.write("ticker,quantity,fill_price\nES,2,5000\nES,-3,5010\n")
    sp = positions_from_fills(load_fills(signed)[0])
    assert sp["ES"]["qty"] == -1 and sp["ES"]["avg"] == 5010 and sp["ES"]["realised"] == 20
    # IBKR Flex style: Buy/Sell column, negative sell quantities, negative commissions, an execution
    # correction (.02 replaces .01), newest-first ISO times, thousands separators
    flex = os.path.join(d, "flex.csv")
    with open(flex, "w", newline="", encoding="utf-8") as fh:
        fh.write("Symbol,Buy/Sell,Quantity,TradePrice,IBCommission,ExecID,Date/Time\n"
                 'SPY,SELL,-10,510,-1,0000e0d5.6576fd38.01.01,2026-11-03T15:00:00\n'
                 'SPY,BUY,"1,000",500,-1,0000e0d5.6576fd37.01.01,2026-11-03T14:00:00\n'
                 'SPY,BUY,"1,000",501,-1,0000e0d5.6576fd37.01.02,2026-11-03T14:00:00\n')
    ff, fd, fn = load_fills(flex)
    fp = positions_from_fills(ff)
    assert fn == [] and len(fd) == 1 and "corrects" in fd[0], (fd, fn)
    assert fp["SPY"]["qty"] == 990 and fp["SPY"]["avg"] == 501, fp["SPY"]       # correction used, bought first
    assert fp["SPY"]["realised"] == Decimal(10 * 9 - 2), fp["SPY"]["realised"]   # fees always reduce P&L
    for bad in ("symbol,side,qty,price\nX,HOLD,1,1\n", "symbol,side,qty,price\nX,BUY,abc,1\n",
                "symbol,side,qty,price\nX,BUY,-5,1\n", "symbol,side,qty,price\nX,BUY,1e999,1\n", "foo,bar\n1,2\n",
                "symbol,side,qty,price\nX,BUY,10,1\nX,,5,1\n", 'symbol,side,qty,price\nX,BUY,"1,5",1\n'):
        bp = os.path.join(d, "bad.csv")
        with open(bp, "w", newline="", encoding="utf-8") as fh:
            fh.write(bad)
        try:
            load_fills(bp)
        except ValueError:
            continue
        raise AssertionError(f"bad fills accepted: {bad!r}")
    print("reconcile self-test passed")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Rebuild positions from fills and compare with the broker")
    ap.add_argument("fills", nargs="?")
    ap.add_argument("positions", nargs="?", help="broker positions CSV (omit to just print positions)")
    ap.add_argument("--qty-tol", default="0", help="allowed quantity difference (fractional shares)")
    ap.add_argument("--cost-tol-pct", default="0.5", help="allowed average-cost difference in percent")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args(argv)
    if a.self_test:
        _self_test()
        return 0
    if not a.fills:
        ap.print_help()
        return 2
    try:
        qty_tol, cost_tol = D(a.qty_tol, "--qty-tol"), D(a.cost_tol_pct, "--cost-tol-pct")
        if qty_tol < 0 or cost_tol < 0:
            raise ValueError("tolerances must be >= 0")
        fills, dupes, notes = load_fills(a.fills)
        local = positions_from_fills(fills)
        broker = load_positions(a.positions) if a.positions else None
    except (OSError, ValueError, DecimalException, csv.Error) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(f"{len(fills)} fills, {len(local)} symbols")
    for sym in sorted(local):
        p = local[sym]
        print(f"  {sym:10} qty {p['qty'].normalize():f}  avg {p['avg']:.4f}  realised {p['realised']:.2f}")
    for dup in dupes:
        print(f"duplicate fill ignored: {dup}")
    for note in notes:
        print(f"note: {note}")
    if broker is None:
        return 0
    problems = compare(local, broker, qty_tol, cost_tol)
    if not problems:
        print("MATCH: local positions agree with the broker")
        return 0
    print("MISMATCH: stop trading until explained")
    for pr in problems:
        print(f"  {pr}")
    return 1


if __name__ == "__main__":
    sys.exit(main())
