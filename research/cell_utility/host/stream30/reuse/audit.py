"""No imports from the SDK or the replay implementation. Reconcile all published cells."""
from collections import Counter
from pathlib import Path
import json


def need(value):
    if not value:
        raise ValueError("inconsistent publication")


def load(name):
    return json.loads(Path(__file__).with_name(name+".json").read_bytes())


def totals(records):
    costs = Counter()
    for row in records:
        for key, value in row.items():
            if key in ("size", "slots"):
                costs[key] = max(costs[key], value)
            else:
                costs[key] += value
    return costs


def reconcile(data, limits):
    need(data["sdk"] == "0.30.0" and len(data["results"]) == 64)
    groups = {w+k for w in ("first", "repeat") for k in ("17", "33")}
    need(set(limits) == groups)
    want = {}
    for g, block in limits.items():
        need(block["coverage"]["episodes"] == int(g[-2:])*(3 if g.startswith("first") else 9))
        bound = Counter(block["bounds"])
        want[g] = bound
        for category in ("", "_empty", "_direct", "_connect"):
            n, b, u, m, h, x, y = (bound[k+category] for k in
                                    ("n", "b", "u", "same", "prior", "lru1", "lru4"))
            need(n-b == m and b-u == h and 0 <= x <= y <= h)
        for k in ("n", "b", "u", "same", "prior", "lru1", "lru4"):
            need(bound[k] == bound[k+"_direct"]+bound[k+"_connect"] >= bound[k+"_empty"])
    rows = {}
    for label, raw in data["results"].items():
        g, turn, method, cache = label.split("_")
        need(g in groups and method in ("full", "count") and turn in ("0", "1"))
        r = dict(zip(data["columns"], raw, strict=True))
        need(all(type(x) is int and x >= 0 for x in raw))
        b = want[g]
        cap = {"raw": 0, "merge": 0, "one": 1, "four": 4}[cache]
        need(b["n"] == r["calls"] and b["n_empty"] == r["empty"] and b["batches"] == r["runners"])
        need(r["same"] == (0 if cache == "raw" else b["same"]))
        need(r["prior"] == (0 if not cap else b["lru"+str(cap)]))
        need(r["scans"]+r["same"]+r["prior"] == r["calls"])
        need(r["slots"] <= cap and (r["slots"] == 0) == (r["size"] == 0))
        need(r["lookup_cpu"] <= r["service_cpu"] and r["verify_cpu"] <= r["host_cpu"])
        need(r["sdk"]+r["verify"]+r["settle"] <= r["wall"])
        r["cpu"] = r["host_cpu"]+r["service_cpu"]
        r["bytes"] = r["sent"]+r["received"]
        rows[g, turn, method, cache] = r
    need(len(rows) == 64)
    for trial in data["controls"].values():
        need(trial["same"] == 1 and trial["prior"] == 1 and trial["refused"] == 7
             and trial["renewed_scans"] == 1 and trial["no_grants_scans"] == 3)
    return rows


def report():
    rows = reconcile(load("results"), load("counts"))
    print("layer order projection cache deliveries same prior computed lookup_cpu sdk wall cpu bytes peak")
    for (g, t, m, s), r in sorted(rows.items()):
        print(g, t, m, s, *(r[k] for k in ("calls", "same", "prior", "scans")),
              *(round(r[k]/1e6, 4) for k in ("lookup_cpu", "sdk", "wall", "cpu")), r["bytes"], r["size"])


if __name__ == "__main__":
    report()
