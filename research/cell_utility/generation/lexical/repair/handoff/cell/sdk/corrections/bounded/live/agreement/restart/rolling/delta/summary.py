"""Aggregate per-archive work, no trial or response detail."""
from collections import Counter
import json
from pathlib import Path
from statistics import median

from .state import NAMES

ROOT = Path(__file__).resolve().parent


def read(name):
    return json.loads((ROOT/name).read_text())


def summary():
    raw = read("results.json")
    totals = {}
    for mode in NAMES:
        streams = [archive[mode] for archive in raw["streams"].values()]
        totals[mode] = row = dict()
        for name in ("events", "trials", "inputs", "wrong", "windows"):
            row[name] = sum(archive[name] for archive in streams)
        for side in ("reader", "sender"):
            sums = Counter()
            for archive in streams:
                sums.update(archive["work"][side])
            row[side] = dict(sums)
        kept = Counter()
        for archive in streams:
            kept.update(archive["retained"])
        row["retained"] = dict(kept)
        row["payload"] = kept["checkpoint"]+kept["reader_body"]+kept["tail"]
        for name in ("logical", "db_wchar", "db_syscw", "transactions", "cpu",
                     "write_bytes", "cancelled_write_bytes"):
            row[name] = row["reader"][name]+row["sender"][name]
        restarts = [value for archive in streams for value in archive["restart_ns"].values()]
        row["recovery_ns"] = dict(count=len(restarts), total=sum(restarts), median=median(restarts),
                                  minimum=min(restarts), maximum=max(restarts))
        row["ready_ns"] = sum(archive["first_ns"] for archive in streams)
    for mode in NAMES[1:]:
        gains = {}
        for name, archive in raw["streams"].items():
            gains[name] = {side: archive["existing"]["work"][side]["cpu"]-archive[mode]["work"][side]["cpu"]
                           for side in ("reader", "sender")}
        totals[mode]["cpu_saved_ns"] = gains
    return totals


if __name__ == "__main__":
    print(json.dumps(summary(), indent=2, sort_keys=True))
