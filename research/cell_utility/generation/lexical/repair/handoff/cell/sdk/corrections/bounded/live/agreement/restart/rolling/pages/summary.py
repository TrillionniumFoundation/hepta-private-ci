"""Report actual charges and the range of additional write-call prices for each choice."""
from collections import Counter
from fractions import Fraction
import json
from pathlib import Path
from statistics import median

from .layout import MODES, PAGES

ROOT = Path(__file__).resolve().parent


def read(name):
    return json.loads((ROOT/name).read_text())


def charge(totals, page):
    db = totals["db_wchar"]
    calls = totals["db_syscw"]
    transactions = totals["transactions"]
    over_bytes = db-(4*page+540)*transactions
    over_calls = calls-10*transactions
    # Conditional equivalent counts, not a trace of individual writes.
    old = Fraction(page*over_calls-over_bytes, 2*page-8)
    new = over_calls-3*old
    return dict(extra_bytes=over_bytes, extra_calls=over_calls, fitted_old=str(old), fitted_new=str(new))


def aggregate(data, size, mode):
    group = [v[str(size)][mode] for v in data.values()]
    row = {}
    for field in ("trials", "events", "wrong", "inputs", "windows", "first_ns"):
        row[field] = sum(item[field] for item in group)
    row["files"] = sum(item["retained"]["retained"] for item in group)
    restarts = [duration for item in group for duration in item["restart_ns"].values()]
    row["restart_ns"] = dict(count=len(restarts), total=sum(restarts), median=median(restarts),
                             minimum=min(restarts), maximum=max(restarts))
    for side in ("reader", "sender"):
        sums = Counter()
        for item in group:
            sums.update(item["work"][side])
            layout = item["retained"]["layout"][side]
            sums.update(overflow=layout["overflow"], pages=layout["page_count"], free=layout["freelist_count"])
        sums["files"] = sums["pages"]*size
        row[side] = {**sums, **charge(sums, size)}
    both = {}
    for field in ("db_syscw", "db_wchar", "transactions", "logical", "cpu", "write_bytes",
                  "cancelled_write_bytes", "extra_bytes", "extra_calls", "overflow", "files"):
        both[field] = sum(row[side][field] for side in ("reader", "sender"))
    assert row["files"] == both["files"]
    row["both"] = both
    return row


def interval(costs, page):
    # a_i + x s_i <= a_j + x s_j simultaneously, x >= 0. Rational endpoints include ties.
    a, s = costs[page]
    low, high = Fraction(0), None
    for b, t in costs.values():
        if s > t:
            limit = Fraction(b-a, s-t)
            high = limit if high is None else min(high, limit)
        elif s < t:
            low = max(low, Fraction(a-b, t-s))
        elif a > b:
            return None
    if high is not None and high < low:
        return None
    return dict(low=str(low), high=None if high is None else str(high))


def choices(table, key):
    out = {}
    for side in ("sender", "reader", "both"):
        costs = {p: (v[side][key], v[side]["db_syscw"]) for p, v in table.items()}
        out[side] = {p: interval(costs, p) for p in costs}
    return out


def summary():
    raw = read("results.json")
    out = {}
    for mode in MODES:
        table = {str(p): aggregate(raw["streams"], p, mode) for p in PAGES}
        out[mode] = dict(data=table, bytes_per_call=choices(table, "db_wchar"),
                         cpu_ns_per_call=choices(table, "cpu"))
    return out


if __name__ == "__main__":
    print(json.dumps(summary(), indent=2, sort_keys=True))
