"""Paired absolute savings. No extrapolation beyond the monitored transaction stream."""
from collections import Counter, defaultdict
import json
from pathlib import Path
from statistics import median

from .sender import CASES

ROOT = Path(__file__).resolve().parent


def read(name):
    return json.loads((ROOT/name).read_text())


def aggregate(group):
    totals = {}
    for field in ("events", "wrong", "trials", "windows", "inputs", "first_ns"):
        totals[field] = sum(row[field] for row in group)
    tables = defaultdict(Counter)
    for row in group:
        tables["reader"].update(row["work"]["reader"])
        tables["sender"].update(row["work"]["sender"])
        tables["setup"].update(row["setup"])
        for name, data in row["groups"].items():
            tables[name].update(data)
    for key in ("sender", "reader", "setup"):
        totals[key] = dict(tables.pop(key))
    totals["groups"] = {key: dict(v) for key, v in tables.items()}
    totals["files"] = sum(row["retained"]["retained"] for row in group)
    samples = [value for row in group for value in row["restart_ns"].values()]
    totals["restart_ns"] = dict(count=len(samples), total=sum(samples), median=median(samples),
                                maximum=max(samples), minimum=min(samples))
    for name in ("transactions", "logical", "db_wchar", "db_syscw", "cpu", "write_bytes", "cancelled_write_bytes"):
        totals[name] = totals["reader"][name]+totals["sender"][name]
    return totals


def difference(before, after):
    change = {k: before[k]-after[k] for k in ("transactions", "logical", "db_wchar", "db_syscw", "cpu", "files")}
    change["groups"] = detail = {}
    assert before["groups"].keys() == after["groups"].keys()
    for key, row in before["groups"].items():
        other = after["groups"][key]
        assert row["count"] == other["count"] and row["logical"] == other["logical"]
        detail[key] = dict(count=row["count"], **{k: row[k]-other[k] for k in ("wchar", "syscw", "tx", "cpu")})
    for name, field in (("transactions", "tx"), ("db_wchar", "wchar"), ("db_syscw", "syscw")):
        assert sum(v[field] for v in detail.values()) == change[name]
    return change


def summary():
    rows = read("results.json")["streams"]
    out = {}
    for size, mode in CASES:
        key = str(size)
        out.setdefault(key, {})[mode] = aggregate([entry[key][mode] for entry in rows.values()])
    for group in out.values():
        group["saved"] = difference(group["separate"], group["combined"])
    return out


if __name__ == "__main__":
    print(json.dumps(summary(), sort_keys=True, indent=2))
