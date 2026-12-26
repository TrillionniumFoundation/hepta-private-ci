"""Aggregate costs by endpoint, keeping the changed availability requirement explicit."""
from collections import Counter, defaultdict
import json
from pathlib import Path

from ..host.summary import aggregate
from .authority import MODES

ROOT = Path(__file__).resolve().parent


def read(name):
    return json.loads((ROOT/name).read_text())


def groups(rows):
    result = defaultdict(Counter)
    for row in rows:
        for label, body in row["groups"].items():
            result[label].update(body)
    return result


def summary():
    data = read("results.json")
    overall, detail = {}, {}
    for mode in MODES:
        rows = [entry[mode] for entry in data["streams"].values()]
        detail[mode] = groups(rows)
        overall[mode] = aggregate(rows)
        overall[mode]["crossing"] = sum(row["crossing"] for row in rows)
    before, after = (overall[m] for m in MODES)
    fields = ("db_wchar", "db_syscw", "transactions", "logical", "files", "cpu")
    delta = {key: before[key]-after[key] for key in fields}
    delta["groups"] = values = {}
    stats = ("wchar", "syscw", "tx", "logical", "cpu")
    for name, a in detail["duplicate"].items():
        b = detail["sole"][name]
        assert a["count"] == b["count"]
        diff = {key: a[key]-b[key] for key in stats}
        assert diff["tx"] == a["count"]*int(name[1] != "0")
        values[name] = dict(count=a["count"], **diff)
    for key, total in (("tx", "transactions"), ("wchar", "db_wchar"), ("syscw", "db_syscw"), ("logical", "logical")):
        assert sum(item[key] for item in values.values()) == delta[total]
    assert before["sender"]["snapshot_size"]-after["sender"]["snapshot_size"] == delta["logical"]
    overall["saved"] = delta
    return overall


if __name__ == "__main__":
    print(json.dumps(summary(), sort_keys=True, indent=2))
