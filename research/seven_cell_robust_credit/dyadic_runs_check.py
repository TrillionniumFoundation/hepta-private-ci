"""Check crossed run order, retained decisions, call accounting and time summaries."""
import json
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parent
MODES = ("base", "exact", "reuse")


def require(ok):
    if not ok:
        raise ValueError("dyadic timing evidence")


def measure(rows, mode):
    matched = [next(r for r in x["runs"] if r["mode"] == mode) for x in rows]
    walls = [r["wall_ns"] for r in matched]
    cpu = [r["cpu_ns"] for r in matched]
    baseline = [next(r["wall_ns"] for r in x["runs"] if r["mode"] == "base") for x in rows]
    return dict(medianWall=median(walls), medianCpu=median(cpu), low=min(walls), high=max(walls),
                faster=sum(x<y for x,y in zip(walls,baseline,strict=True)),
                ratio=median(baseline)/median(walls),
                pair=median(y/x for x,y in zip(walls,baseline,strict=True)))


def verify():
    from itertools import permutations
    actual = json.loads((ROOT/"dyadic_runs.json").read_bytes())
    orders = list(permutations(MODES))
    journals = set()
    traces = {}
    require(actual["R"]["native"] == actual["P"]["native"])
    for name in ("R","P"):
        data = actual[name]
        require([x["order"] for x in data["rows"]] == list(range(6))[::1 if name=="R" else -1])
        for record in data["rows"]+[data["first"]]:
            require(record["checks"] == actual["R"]["first"]["checks"])
            require(tuple(v["mode"] for v in record["runs"]) == orders[record["order"]])
            for v in record["runs"]:
                base = v["mode"] == "base"
                require(v["calls"] == 2*v["proposals"] == (1754 if base else 550))
                require(v["accepted"] == 205 and v["stops"] == (0 if base else 24))
                require(v["checks"] == (0 if base else 229))
                require(min(v["cpu_ns"],v["wall_ns"],v["journal_bytes"]) > 0)
                require(v["updates"] not in journals and len(v["updates"])==64)
                journals.add(v["updates"])
                require(traces.setdefault(base,v["trace"]) == v["trace"])
        require({m:measure(data["rows"],m) for m in MODES} == data["timings"])
    require(len(set(traces.values()))==2 and len(journals)==42)
    print("two pilots plus twelve three-way timing blocks verified")


if __name__ == "__main__":
    verify()
