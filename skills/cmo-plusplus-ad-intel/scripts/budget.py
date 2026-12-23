#!/usr/bin/env python3
"""One spending limit for a whole ad-intel report. Standard library only.

  budget.py --file run/budget.json start --total 3.00 --user-confirmed
  budget.py --file run/budget.json reserve discovery 0.40   before every paid run
  budget.py --file run/budget.json settle discovery 0.21    after it, with the actual cost
  budget.py --file run/budget.json status
  budget.py --file run/budget.json extend --total 4.00 --user-confirmed

`reserve` exits with code 2 and must stop the run if the total would be passed.
The number it approves is the maxTotalChargeUsd for that run. `extend` raises
the total only after a new confirmation, and keeps everything already spent.
Settle a run only once it has finished, with the cost Apify reports.
This is a record Claude keeps to. The hard stops are Apify's cap on each run and
the usage limit on your Apify account.
"""
import argparse
import json
import os
import re
import sys
from decimal import Decimal, InvalidOperation

CEILING = Decimal("25")


def money(text):
    try:
        value = Decimal(text)
    except InvalidOperation:
        raise argparse.ArgumentTypeError("not an amount: %r" % text)
    if not value.is_finite() or value < 0:
        raise argparse.ArgumentTypeError("must be zero or more")
    return value


def committed(state):
    return sum((Decimal(r["cap"] if r["actual"] is None else r["actual"])
                for r in state["runs"].values()), Decimal(0))


def save(path, state):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(state, f, indent=2)
    os.replace(tmp, path)


def main(argv=None):
    p = argparse.ArgumentParser(description="Whole-report spending limit")
    p.add_argument("--file", required=True)
    sub = p.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("start")
    a.add_argument("--total", type=money, required=True)
    a.add_argument("--user-confirmed", action="store_true")
    for name in ("reserve", "settle"):
        a = sub.add_parser(name)
        a.add_argument("run")
        a.add_argument("amount", type=money)
    sub.add_parser("status")
    a = sub.add_parser("extend")
    a.add_argument("--total", type=money, required=True)
    a.add_argument("--user-confirmed", action="store_true")
    o = p.parse_args(argv)

    def stop(message):
        print("STOP: " + message, file=sys.stderr)
        return 2

    if o.cmd == "start":
        if not o.user_confirmed:
            return stop("the user has not confirmed this total yet.")
        if os.path.exists(o.file):
            return stop("a budget already exists here. It cannot be replaced or raised.")
        if not 0 < o.total <= CEILING:
            return stop("the total must be above 0 and at most USD %s." % CEILING)
        os.makedirs(os.path.dirname(os.path.abspath(o.file)), exist_ok=True)
        save(o.file, {"total": str(o.total), "runs": {}})
        print("Budget set: USD %s for the whole report." % o.total)
        return 0

    if not os.path.exists(o.file):
        return stop("no confirmed budget. Run `start` first.")
    with open(o.file, encoding="utf-8") as f:
        state = json.load(f)
    total, runs = Decimal(state["total"]), state["runs"]

    if o.cmd == "extend":
        if not o.user_confirmed:
            return stop("the user has not confirmed the new total yet.")
        if not total < o.total <= CEILING:
            return stop("the new total must be above %s and at most %s." % (total, CEILING))
        state["total"] = str(o.total)
        total = o.total
        save(o.file, state)
    elif o.cmd == "reserve":
        if not re.fullmatch(r"[a-z0-9-]{1,40}", o.run):
            return stop("run names use a-z, 0-9 and hyphens.")
        if o.run in runs:
            return stop("%s is already reserved. Use a new name for another run." % o.run)
        if o.amount <= 0:
            return stop("the cap must be above 0.")
        left = total - committed(state)
        if o.amount > left:
            return stop("USD %s asked, USD %s left of USD %s. Do not start this run." % (o.amount, left, total))
        runs[o.run] = {"cap": str(o.amount), "actual": None}
        save(o.file, state)
        print("OK: start %s with maxTotalChargeUsd %s" % (o.run, o.amount))
    elif o.cmd == "settle":
        if o.run not in runs:
            return stop("%s was never reserved." % o.run)
        runs[o.run]["actual"] = str(o.amount)
        save(o.file, state)
        if committed(state) > total:
            return stop("actual spend has passed the total. Start nothing else.")
    spent = sum((Decimal(r["actual"]) for r in runs.values() if r["actual"] is not None), Decimal(0))
    print("Spent USD %s, held USD %s, left USD %s of USD %s"
          % (spent, committed(state) - spent, total - committed(state), total))
    return 0


if __name__ == "__main__":
    sys.exit(main())
