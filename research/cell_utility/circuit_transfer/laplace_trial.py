"""Freeze graph selection before evaluation. No central deployment action."""
from concurrent.futures import ProcessPoolExecutor
from fractions import Fraction as Q
from hashlib import sha256
import json
import multiprocessing
from pathlib import Path
import sys

import numpy as np

from laplace import Assessment, NAMES, PAIRS, coupled, describe, key, q24, search, training
from teachers import HERE, prepare, require

DOMAINS = ("airline", "retail")


def dump(data):
    return (json.dumps(data, default=str, sort_keys=True, indent=1)+"\n").encode()


def stage(study, wave):
    raw, groups = training(study, wave)
    active = tuple(sorted(raw))
    bank, record = search(raw, Assessment(study, 1, active))
    record.update(groups=groups, samples=[int(a[-1, -1]) for a, b in raw.values()])
    require(record["count"] == 316, "graph coverage")
    if wave == 3:
        dropped = {}
        for i in active:
            reduced = {j: raw[j] for j in active if j != i}
            remaining = tuple(sorted(reduced))
            _, lock = search(reduced, Assessment(study, 1, remaining))
            s = lock["selected"]["sparse"]
            require(lock["count"] == 36 and all(i not in e for e in describe(s["code"], remaining)[0]),
                    "withdrawal")
            dropped[NAMES[i]] = dict(search=lock["hash"], selected=s, digest=lock["weights"]["sparse"])
        record["leave_out"] = dropped
    return record


def evaluate(study, wave, lock):
    raw, _ = training(study, wave)
    evaluator = Assessment(study, 2, tuple(raw))
    code = lock["selected"]["sparse"]["code"]
    strength = lock["selected"]["sparse"]["strength"]
    from laplace import pooled
    bank = {"pooled": pooled(raw)}
    for kind, m in lock["selected"].items():
        bank[kind] = q24(coupled(raw, m["code"], m["strength"])[0])
    for c in lock["same_edges"]:
        bank["alternative"+str(c)] = q24(coupled(raw, c, strength)[0])
    require({name: key(v) for name, v in bank.items()} == lock["weights"], "consumer weights")
    detailed = {k: evaluator.measure(v, True) for k, v in bank.items()}
    controls = {}
    for group in ("same_degree", "same_edges"):
        arms = [detailed["alternative"+str(i)] for i in lock[group]]
        controls[group] = dict(n=len(arms))
        if arms:
            for k in ("full", "tool", "hits"):
                vals = [v[k] for v in arms]
                controls[group][k] = dict(average=sum(vals, Q())/len(vals), best=max(vals),
                                          better=sum(v > detailed["sparse"][k] for v in vals))
    degree = controls["same_degree"]
    z = detailed["sparse"]["full"]
    success = bool(degree["n"] and z > degree["full"]["average"]
                   and all(z > detailed[k]["full"] for k in ("separate", "pooled", "complete")))
    return dict(sparse=code, scores={k: v for k, v in detailed.items() if not k.startswith("alternative")},
                alternatives={k: v["full"] for k, v in detailed.items() if k.startswith("alternative")},
                controls=controls, passed=success)


def domain_lock(folder, domain):
    study = prepare(folder, domain)
    records = [stage(study, phase) for phase in range(4)]
    sequence = [v["selected"]["sparse"]["code"] for v in records]
    return dict(waves=records, changes=[(x^y).bit_count() for x, y in zip(sequence, sequence[1:])],
                active_edges=[[list(p) for p in describe(c, tuple(range(4)))[0]] for c in sequence])


def score(folder, domain, records):
    study = prepare(folder, domain)
    return [evaluate(study, wave, lock) for wave, lock in enumerate(records["waves"])]


def main(folder, lockpath, result=None):
    files = ("laplace.py", "laplace_trial.py", "LAPLACE_PLAN.md", "teachers.py", "sources.json",
             "../moments.py", "../prefix.py", "../overlap.py")
    lock = dict(owners=NAMES, edges=PAIRS, files={p: sha256((HERE/p).read_bytes()).hexdigest()
                                              for p in files})
    with ProcessPoolExecutor(max_workers=2, mp_context=multiprocessing.get_context("spawn")) as pool:
        jobs = {k: pool.submit(domain_lock, folder, k) for k in DOMAINS}
        lock["domains"] = {k: v.result() for k, v in jobs.items()}
        if result:
            require(dump(lock) == lockpath.read_bytes(), "topology lock mismatch")
            test = {k: pool.submit(score, folder, k, lock["domains"][k]) for k in DOMAINS}
            data = {k: v.result() for k, v in test.items()}
            data.update(passed=all(data[d][-1]["passed"] for d in DOMAINS),
                        digest=sha256(dump(lock)).hexdigest())
        else:
            data = lock
    with (result or lockpath).open("xb") as f:
        f.write(dump(data))


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:]))
