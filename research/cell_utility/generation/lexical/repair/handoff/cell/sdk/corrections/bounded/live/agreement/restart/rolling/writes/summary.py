"""Joint replay-cost and write-price model. Only aggregate file access."""
from collections import Counter
import json
from pathlib import Path

from ..summary import envelope, PERIODS

ROOT = Path(__file__).resolve().parent
PRICES = (0, 1, 10, 100, 1000)
RATIOS = ((0, 1), (1, 1000), (1, 100), (1, 10), (1, 1))


def load(name):
    return json.loads((ROOT/name).read_text())


def aggregated(rows):
    out = Counter()
    for row in rows:
        out.update(row)
    return dict(out)


def policy(states):
    at_price = {str(b): envelope({k: (r["service"]+b*r["written"], r["rebuild"])
                                 for k, r in states.items()}) for b in PRICES}
    at_rate = {str(p)+"/"+str(q): envelope({k: (q*r["service"]+p*r["rebuild"], q*r["written"])
                                           for k, r in states.items()}) for p, q in RATIOS}
    return dict(by_byte_price=at_price, by_restart_rate=at_rate)


def summarize(data, old, owners):
    states = {}
    for k in PERIODS:
        records = [data[name][k] for name in owners]
        base = [old[name][k] for name in owners]
        for item, earlier in zip(records, base):
            assert item["retained"] == earlier["final"]
            for component in ("sender", "reader"):
                measured = item["work"][component]
                assert measured["logical"] == earlier["work"][component]["logical"]
                assert measured["wchar"] >= measured["db_wchar"] > 0
                assert measured["syscw"] >= measured["db_syscw"] > 0
        a = aggregated(r["work"]["sender"] for r in records)
        b = aggregated(r["work"]["reader"] for r in records)
        states[k] = dict(sender=a, reader=b, written=a["db_wchar"]+b["db_wchar"],
                         calls=a["db_syscw"]+b["db_syscw"],
                         logical=a["logical"]+b["logical"],
                         service=sum(r["work"]["sender"]["cpu"]+r["work"]["reader"]["cpu"] for r in base),
                         rebuild=sum(r["restore_ns"]["total"] for r in base),
                         instrumented_cpu=a["cpu"]+b["cpu"])
    return dict(states=states, **policy(states))


def summary():
    data, old = load("results.json")["streams"], load("../results.json")["streams"]
    assert set(old) == set(data)
    grouped = summarize(data, old, tuple(data))
    grouped["separate"] = {key: summarize(data, old, (key,))["by_restart_rate"] for key in old}
    return grouped


if __name__ == "__main__":
    print(json.dumps(summary(), indent=2, sort_keys=True))
