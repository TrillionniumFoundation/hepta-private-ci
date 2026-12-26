"""Reconcile three independent stores, packet bytes and admission-level retry thresholds."""
from collections import Counter
from fractions import Fraction
import json
from pathlib import Path
from statistics import median

from .recover import CASES

ROOT = Path(__file__).resolve().parent
SIDES = ("host", "sender", "reader")


def read(name):
    return json.loads((ROOT/name).read_text())


def distribution(values):
    return dict(count=len(values), median=median(values), minimum=min(values), maximum=max(values), total=sum(values))


def aggregate(rows):
    totals = {}
    for field in ("events", "wrong", "inputs", "trials", "windows", "ready_ns", "sent", "returned",
                  "host_source_retry_bytes"):
        totals[field] = sum(row[field] for row in rows)
    ticks = [ts for row in rows for ts in row["restart_ns"].values()]
    totals["restart_ns"] = distribution(ticks)
    for side in SIDES:
        costs, setup = Counter(), Counter()
        for row in rows:
            costs.update(row["work"][side])
            setup.update(row["setup"][side])
            costs.update(files=row["files"][side])
        totals[side] = {**costs, "setup": dict(setup)}
    host = totals["host"]
    totals["sender_reader"] = totals["sent"]+totals["returned"]
    totals["host_sender"] = host["sent"]+host["returned"]
    totals["host_sender_retries"] = host["retry_sent"]+host["retry_returned"]
    for field in ("cpu", "transactions", "db_wchar", "db_syscw", "logical", "files", "write_bytes",
                  "cancelled_write_bytes"):
        totals[field] = sum(totals[s][field] for s in SIDES)
    for field in ("wchar", "syscw", "ns"):
        totals["setup_"+field] = sum(totals[s]["setup"].get(field, 0) for s in SIDES)
    return totals


def prices(before, after):
    additional = {field: after[field]-before[field] for field in ("db_wchar", "db_syscw", "transactions", "cpu")}
    extra = additional["db_wchar"]
    saved = before["host_sender_retries"]-after["host_sender_retries"]
    assert before["host_sender"] == after["host_sender"] and saved > 0
    size = before["host_sender"]
    additional.update(saved_restart_bytes=saved, observed_break_even=str(Fraction(extra, saved)),
                      uniform_retry_break_even=str(Fraction(extra, size)),
                      average_end_bytes=str(Fraction(saved, before["restart_ns"]["count"])))
    return additional


def synthetic(group):
    return dict(cuts=len(group), host_found=sum(int(x["host_found"]) for x in group.values()),
                source_required=sum(int(x["source_required"]) for x in group.values()),
                local=sum(int(x["served_from_host"]) for x in group.values()),
                host_sender=sum(x["sent"]+x["returned"] for x in group.values()),
                sender_reader=sum(x["lower_sent"]+x["lower_returned"] for x in group.values()),
                duplicate=sum(x["duplicate"] for x in group.values()),
                ns=distribution([x["recovery_ns"] for x in group.values()]))


def summary():
    data = read("results.json")
    rows = {}
    for mode, strategy in CASES:
        group = [entry[mode][strategy] for entry in data["streams"].values()]
        report = aggregate(group)
        report["synthetic"] = synthetic(data["synthetic"][mode][strategy]["cuts"])
        rows.setdefault(strategy, {})[mode] = report
    for report in rows.values():
        report["increment"] = prices(report["input"], report["output"])
    return rows


if __name__ == "__main__":
    print(json.dumps(summary(), indent=2, sort_keys=True))
