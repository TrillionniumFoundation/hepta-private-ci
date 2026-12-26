"""Actual compressed comparisons with the same roots and graph assignments."""
from hashlib import sha256
import json
from pathlib import Path
import sys
from time import perf_counter_ns

import numpy as np

from gather import ROUTES, layout, participate
from laplace import NAMES, q24
from local_workers import hosts
from teachers import HERE, require
from tree_trial import material, recv


def views(inputs, cases):
    samples = {i: {} for i in inputs}
    for *_, study in cases.values():
        for i, name in enumerate(NAMES):
            if study.domain not in samples[i]:
                samples[i][study.domain] = np.array([(*v.x, 1) for v in study.collect(name, 2)], np.int64)
    return samples


def dispatch(drivers, label, job):
    start = perf_counter_ns()
    for i in job[1]:
        drivers[i].send((label, job))
    values = {}
    for i in job[1]:
        n, values[i] = recv(drivers[i])
        require(n == job[0], "participant order")
    return values, perf_counter_ns()-start


def check(values, case, spec, views):
    order, graph, weight, ref, _, study = case
    parents, groups = layout(order, graph, spec[-2], spec[-1])
    tx, rx = (np.array([v[field] for v in values.values()]) for field in ("tx", "rx"))
    require(np.array_equal(tx.sum(0), rx.sum(0)) and tx[:, -1].sum() == graph.bit_count()*24,
            "receipt totals")
    total = tx.sum(0).tolist()
    body = q24(ref)
    diff = count = n = 0
    root_proofs = {}
    for j, i in enumerate(order):
        v = values[i]
        x = views[i][study.domain]
        require(np.array_equal(v["pred"], (x@v["q"]).argmax(1)), "prediction mismatch")
        diff += int((v["q"] != body[j]).sum())
        count += int((v["pred"] != (x@body[j]).argmax(1)).sum())
        n += len(x)
        if parents[i] is None:
            p = v["report"]
            covered = sum(len(views[k][study.domain]) for k in groups[i])
            require(v["counts"] == (covered, covered*int(p["missing"] == 0)), "scope")
            require(p["entries"] == len(groups[i])*body[j].size, "parameters")
            root_proofs[i] = p
        else:
            require(v["report"] is v["counts"] is None, "non-root")
    return dict(bytes=sum(total), peak=int((tx+rx).sum(1).max()), stages=total, changed=count,
                q24_diff=diff, actions=n, roots=root_proofs,
                missing=sum(p["missing"] for p in root_proofs.values()),
                before=sum(p["before"] for p in root_proofs.values()))


def run(folder, result, clock):
    inputs, cases = material(folder)
    base = json.loads((HERE/"peer_counts.json").read_bytes())["schedules"]["27"]
    views_by_owner = views(inputs, cases)
    records, times = {k: {} for k in ROUTES}, {k: [] for k in ROUTES}
    jobs = 0
    with hosts(participate, inputs, views_by_owner) as drivers:
        for repeat in range(4):
            for j, label in enumerate(sorted(cases, reverse=bool(repeat % 2))):
                order, graph, mu, *_ = case = cases[label]
                for start in range(len(order)):
                    rot = (start+repeat) % len(order)
                    key = label+"_"+str(rot)
                    for route in ROUTES[::1 if (repeat+j+rot)%2 else -1]:
                        jobs += 1
                        job = jobs, order, graph, mu, rot, route
                        values, elapsed = dispatch(drivers, label, job)
                        record = check(values, case, job, views_by_owner)
                        require(record["actions"] == base[key]["actions"]
                                and records[route].setdefault(key, record) == record, "repeat")
                        if repeat:
                            times[route].append(elapsed)
    summary = {}
    for route, rows in records.items():
        require(rows.keys() == base.keys(), "coverage")
        counts = {k: sum(row[k] for row in rows.values()) for k in
                  ("bytes", "q24_diff", "missing", "before", "changed", "actions")}
        counts["stages"] = [sum(r["stages"][i] for r in rows.values()) for i in range(3)]
        counts["peak"] = max(r["peak"] for r in rows.values())
        counts["smaller_than_peer"] = sum(r["bytes"] < base[k]["bytes"] for k, r in rows.items())
        summary[route] = counts
    files = ("root_round.py", "gather.py", "local_workers.py", "gather_trial.py", "GATHER_PLAN.md",
             "peer_counts.json", "laplace_lock.json")
    report = dict(jobs=jobs, details=records, summary=summary,
                  files={k: sha256((HERE/k).read_bytes()).hexdigest() for k in files})
    for name, obj in ((result, report), (clock, times)):
        with name.open("x") as f:
            json.dump(obj, f, separators=(",", ":"), sort_keys=True)
            f.write("\n")


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
