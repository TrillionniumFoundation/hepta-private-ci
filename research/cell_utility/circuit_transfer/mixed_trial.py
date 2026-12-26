"""Measure the mixed delivery rule and verify it against exhaustive assignment."""
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import sys

import numpy as np

from gather_trial import views, dispatch
from laplace import q24
from local_workers import hosts
from mixed_pack import ROUTES, RULES, Cost, Planner, layout, participate
from teachers import HERE, require
from tree_trial import material


def expected(args, rotation, route, rules):
    order, graph, _, ref, bank, _ = args
    p, sub = layout(order, graph, rotation, route)
    totals = {k: Cost() for k in rules}
    for i in order:
        if p[i] is None:
            selected = {v: bank[v] for v in sub[i]}
            heads = {v: q24(ref[order.index(v)]) for v in sub[i]}
            planner = Planner(selected, heads, p, sub)
            for rule in rules:
                target = planner.brute(i, rule)
                require(target == planner.choose(i, rule)[0], "incorrect dynamic program")
                totals[rule] += target
    return totals


def audit(case, values, target, members, anchor):
    order, graph, _, ref, _, study = case
    tx, rx = [np.array([v[t] for v in values.values()]) for t in ("tx", "rx")]
    require(np.array_equal(tx.sum(0), rx.sum(0)), "byte ledger")
    stages = tx.sum(0).tolist()
    require(stages[0] == anchor["stages"][0] and stages[-1] == 24*graph.bit_count(), "fixed legs")
    counts = [r["counts"] for r in values.values() if r["counts"] is not None]
    n = diff = 0
    for j, i in enumerate(order):
        v = values[i]
        x = members[i][study.domain]
        n += len(x)
        require(np.array_equal(v["q"], q24(ref[j])), "head equality")
        diff += int((v["pred"] != (x@v["q"]).argmax(1)).sum())
    require(sum(r[0] for r in counts) == sum(r[1] for r in counts) == n == anchor["actions"], "n")
    reported = sum((v["plan"] for v in values.values() if v["plan"] is not None), Cost())
    copies = sum(v["copied"] for v in values.values())
    reads = sum(v["exposed"] for v in values.values())
    require(target == reported == Cost(stages[1]+stages[2], copies, reads), "plan vs execution")
    return dict(actions=n, changed=diff, stages=stages, bytes=sum(stages), added_solves=copies,
                additional_receivers=reads, peak=int((tx+rx).sum(1).max()), roots=len(counts))


def run(folder, result, timing):
    inputs, cases = material(folder)
    prior = json.loads((HERE/"gather_counts.json").read_bytes())
    samples = views(inputs, cases)
    names = list(product(ROUTES, RULES))
    records = {k+"/"+r: {} for k, r in names}
    clocks = {k: [] for k in records}
    targets = {}
    for label, case in cases.items():
        for offset in range(len(case[0])):
            for route in ROUTES:
                targets[label, offset, route] = expected(case, offset, route, RULES)
    job = 0
    with hosts(participate, inputs, samples) as drivers:
        for repeat in range(4):
            for j, label in enumerate(sorted(cases, reverse=repeat % 2 == 1)):
                order, graph, mu, *_ = case = cases[label]
                for offset in range(len(order)):
                    name = label+"_"+str(offset)
                    shift = (j+offset+repeat) % len(names)
                    for route, rule in names[shift:]+names[:shift]:
                        job += 1
                        spec = job, order, graph, mu, offset, route, rule
                        rows, elapsed = dispatch(drivers, label, spec)
                        key = route+"/"+rule
                        ancestor = prior["details"][route][name]
                        target = targets[label, offset, route][rule]
                        info = audit(case, rows, target, samples, ancestor)
                        require(info["changed"] == 0 and records[key].setdefault(name, info) == info, "replay")
                        if rule == "models":
                            require(info["bytes"] == ancestor["bytes"], "root reference")
                        if rule in ("bytes", "price"):
                            require(info["bytes"] <= ancestor["bytes"], "dominance")
                        if repeat:
                            clocks[key].append(elapsed)
    summary = {}
    for key, rows in records.items():
        base = prior["details"][key.split("/")[0]]
        require(base.keys() == rows.keys(), "coverage")
        s = {k: sum(v[k] for v in rows.values()) for k in
             ("bytes", "added_solves", "roots", "additional_receivers", "actions", "changed")}
        s.update(peak=max(v["peak"] for v in rows.values()),
                 smaller=sum(v["bytes"] < base[n]["bytes"] for n, v in rows.items()),
                 larger=sum(v["bytes"] > base[n]["bytes"] for n, v in rows.items()),
                 stages=[sum(v["stages"][j] for v in rows.values()) for j in range(4)])
        summary[key] = s
    files = ("MIX_PLAN.md", "mixed_pack.py", "mixed_trial.py", "gather_counts.json", "root_round.py")
    out = dict(summary=summary, jobs=job, cases=records,
               files={p: sha256((HERE/p).read_bytes()).hexdigest() for p in files})
    for path, data in ((result, out), (timing, clocks)):
        with path.open("x") as f:
            json.dump(data, f, separators=(",", ":"), sort_keys=True)
            f.write("\n")


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
