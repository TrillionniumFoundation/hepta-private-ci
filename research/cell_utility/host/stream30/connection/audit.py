"""Reprice the published aggregate without SDK, archives or user records."""
import json
from pathlib import Path


def need(test):
    if not test:
        raise ValueError("inconsistent aggregate")


def load(name):
    return json.loads(Path(__file__).with_name(name+".json").read_text())


def teaching(training, arm, axis):
    if arm not in "BCKM":
        return 0
    phases = training["phases"]
    return sum(phases[name][axis] for name in (
        "projection", "load", "fit_read_check", "dev_read_check", arm+"_fit", arm+"_select"))


def budget(doc, training):
    expect = training["frozen"]
    for arm, table in expect["validation"].items():
        best = max(table, key=lambda v: (2*v[2]-v[1], -v[1]))
        need(best[0] == expect["selected"][arm])
    need([sum(expect["counts"][s].values()) for s in ("fit", "dev")] == [66, 33])
    need(doc["sdk"] == "0.30.0" and len(doc["results"]) == 8)
    stack, identities = {}, {}
    roster = {s: (n, c) for s, n, c in doc["inventory"]}
    for phase, panel in doc["results"].items():
        layer, wait, reverse = phase.split("_")
        n, counts = roster[layer]
        total = 51 if layer == "first" else 153
        need(sum(counts.values()) == total and n == sum(counts.get(s, 0)
                                                         for s in ("demand", "different", "other")))
        need(set(panel) == set("DAEBCKM"))
        demand = counts.get("demand", 0)
        for arm, raw in panel.items():
            r = dict(zip(doc["columns"], raw, strict=True))
            need(all(type(v) is int and v >= 0 for v in raw))
            need(n == r["n"] and r["demand"] == r["delivered"] == demand)
            need(r["runners"] == n+demand and r["hit"] == r["taken"] <= demand)
            need(r["pred"] == r["hit"]+r["waste"] <= n and r["waste"] == r["dropped"])
            need(r["scans"] == demand+r["waste"] and not r["fallback"])
            need(r["early_hit"] <= min(r["early"], r["taken"]) and r["early"] <= r["pred"])
            need(r["clock"] <= r["see"] and r["service"] <= r["output"] <= r["terminal"])
            need(r["dispatch"]+r["lookup"] == r["output"])
            if wait == "0":
                need(r["early"] == 0 and r["stale"] == r["pred"])
            projected = expect["selected"]["B"] if arm == "B" else arm
            if projected in "DAE":
                fixed = {"D": (0, 0), "A": (n, demand), "E": (r["empty"], r["empty_hit"])}
                need((r["pred"], r["hit"]) == fixed[projected])
            elif expect["selected"][arm] is None:
                need(r["pred"] == 0)
            invariant = (r["pred"], r["taken"], r["waste"], r["scans"])
            need(identities.setdefault((layer, arm), invariant) == invariant)
            r["cpu"] = r["host_cpu"]+r["desk_cpu"]+r["gate_cpu"]
            r["bytes"] = r["desk_bytes"]+r["gate_bytes"]
            r["cpu_plus_training"] = r["cpu"]+teaching(training, arm, 1)
            r["wall_plus_training"] = r["wall"]+teaching(training, arm, 0)
            stack[(layer, int(wait), int(reverse), arm)] = r
    need(len(stack) == 56)
    if doc["controls"]["positive"]:
        need(doc["controls"]["discard"] == [2, 1, 0, 1, 2, 0])
        need(doc["controls"]["deny_demand"] == [1, 1, 0, 0, 1, 0])
    return stack


def report():
    budgeted = budget(load("results"), load("training"))
    print("layer delay order arm n demand pred hit early_hit wasted bytes output terminal wall cpu with_fit_cpu")
    for (layer, wait, reverse, arm), r in sorted(budgeted.items()):
        print(layer, wait, reverse, arm,
              *(r[k] for k in ("n", "demand", "pred", "hit", "early_hit", "waste", "bytes")),
              *(round(r[k]/1e6, 4) for k in ("output", "terminal", "wall", "cpu", "cpu_plus_training")))


if __name__ == "__main__":
    report()
