"""Recompute the monetary breakpoints from aggregate counters only. No archive access."""
from collections import Counter
from fractions import Fraction
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
PRIMARY = ("gpt", "claude", "o4", "mini")


def read(path):
    return json.loads((HERE/path).read_text())


def projected(rows):
    """Project strict a*x + b*y < c onto y. Inputs include positivity of x and y."""
    lines = [(b, c) for a, b, c in rows if a == 0]
    for a, b, c in rows:
        if a < 0:
            for p, q, r in rows:
                if p > 0:
                    lines.append((p*b-a*q, p*c-a*r))
    if any(k == 0 and v <= 0 for k, v in lines):
        return None
    lo = max(Fraction(v, k) for k, v in lines if k < 0)
    hi = min((Fraction(v, k) for k, v in lines if k > 0), default=None)
    if hi is not None and hi <= lo:
        return None
    return [str(lo), str(hi) if hi is not None else None]


def prices(costs):
    """Open intervals of each price allowing a strict best at *some* positive other price."""
    out = {}
    for name, (h, f, w) in costs.items():
        planes = [(f-y, w-z, h-x) for x, y, z in costs.values() if (h, f, w) != (x, y, z)]
        planes.extend([(-1, 0, 0), (0, -1, 0)])
        byte = projected(planes)
        false = projected([(b, a, c) for a, b, c in planes])
        assert (byte is None) == (false is None)
        if byte is not None:
            out[name] = dict(false=false, byte=byte)
    return out


def amounts(items):
    total = Counter()
    for x in items:
        total.update(x)
    return {k: round(v, 6) if isinstance(v, float) else v for k, v in total.items()}


def counters(rows):
    names = ("alerts", "hits", "false", "blocked_hit", "first_error_hit")
    return amounts({k: row[k] for k in names} for row in rows)


def charged(rows):
    out = counters(row["counts"] for row in rows)
    fee = amounts(row["wire"]["parts"] for row in rows)
    out.update(local=fee.get("local", 0), upload=fee.get("upload", 0), metadata=fee.get("metadata", 0),
               cold=sum(row["wire"]["cold"] for row in rows),
               warm=sum(row["wire"]["delivered"] for row in rows))
    out["external"] = out["upload"]+out["metadata"]
    assert sum(fee.values()) == out["warm"]
    return out


def panel(results, audit, lock, owners):
    lead = results[owners[0]]
    data = {}
    for arm in lead["main"]:
        rows = [results[key]["main"][arm] for key in owners]
        totals = charged(rows)
        totals.update(amounts(audit[key][arm] for key in owners))
        totals.update(training=sum(lock[key]["methods"].get(arm, {}).get("training", 0) for key in owners))
        data[arm] = totals
    costs = {}
    for bill in ("cold", "external"):
        costs[bill] = prices(dict(off=(0, 0, 0), **{k: (v["hits"], v["false"], v[bill]) for k, v in data.items()}))
    controls = {}
    for case, entries in lead["controls"].items():
        other = {}
        for arm in entries:
            rows = [results[key]["controls"][case][arm] for key in owners]
            if case.startswith("matched"):
                other[arm] = dict(**charged(rows), training=sum(row["rows"] for row in rows))
            else:
                other[arm] = counters(rows)
        controls[case] = other
    counts = ("trials", "empty", "calls", "opportunity", "errors")
    base = amounts({k: results[key]["main"]["none"]["counts"][k] for k in counts} for key in owners)
    wire = amounts(results[key]["main"]["none"]["wire"]["parts"] for key in owners)
    return dict(coverage=base, base_wire=wire, main=data, prices=costs, controls=controls)


def summary():
    results, audit, lock = read("results.json")["targets"], read("audit.json")["main"], read("lock.json")
    other = tuple(k for k in results if k not in PRIMARY)
    assert len(other) == 14 and set(results) == set(audit) == set(lock)
    return dict(main=panel(results, audit, lock, PRIMARY), other=panel(results, audit, lock, other))


if __name__ == "__main__":
    print(json.dumps(summary(), indent=2, sort_keys=True))
