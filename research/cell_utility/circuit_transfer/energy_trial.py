"""Reconstruct all lossy message endpoints and compare action guarantees."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

from codec_trial import hosts
from energy import check, leverage, partition
from laplace import NAMES, q24
from teachers import HERE, require
from tree_trial import material, recv


def prepare(cases):
    samples, bounds = {}, {}
    for label, (ids, _, _, _, data, study) in cases.items():
        for i in ids:
            key = (study.domain, i)
            if key not in samples:
                samples[key] = np.array([(*v.x, 1) for v in study.collect(NAMES[i], 2)], np.int64)
            bounds[label, i] = leverage(data[i][0], samples[key])
    return samples, bounds


def recover(clients, mode, label, job, old, ref):
    for i in job[1]:
        clients[i].send((mode, label, job))
    rows = [recv(clients[i]) for i in job[1]]
    require(all(r[0] == job[0] for r in rows) and
            sum(r[2] for r in rows) == sum(r[3] for r in rows) == old["bytes"], "wire replay")
    weights = np.stack([r[1] for r in rows])
    require(float(abs(ref-weights).max()) == old["drift"], "numeric replay")
    return weights


def run(folder, path):
    inputs, cases = material(folder)
    parent = json.loads((HERE/"codec_counts.json").read_bytes())
    for k, digest in parent["files"].items():
        require(sha256((HERE/k).read_bytes()).hexdigest() == digest, "changed method")
    samples, bounds = prepare(cases)
    count = 0
    summaries, logs = {}, {}
    with hosts(inputs) as workers:
        for mode in ("single", "short", "half"):
            logs[mode] = log = {}
            totals = Counter()
            for label, (order, code, mu, ref, data, study) in cases.items():
                dense = q24(ref)
                for rotation in range(len(order)):
                    count += 1
                    name = label+"_"+str(rotation)
                    old = parent["cases"][mode][name]
                    job = count, order, code, mu, rotation
                    weights = recover(workers, mode, label, job, old, ref)
                    q, t, r2, blanket, pairs = partition(data, code, mu, weights)
                    require(str(r2) == old["residual_squared"] and
                            int((q != dense).sum()) == old["q24_changed"], "residual replay")
                    result = Counter()
                    for row, i in enumerate(order):
                        result.update(check(samples[study.domain, i], q[row], t[row], r2, blanket,
                                            pairs, bounds[label, i], dense[row]))
                    require(result["coarse"] == old["proved"] and result["changed"] == old["changed"]
                            and result["actions"] == old["actions"], "coverage")
                    log[name] = dict(result)
                    totals.update(result)
            summaries[mode] = dict(totals, full_common=sum(v["actions"] == v["blanket"] for v in log.values()),
                                   full_paired=sum(v["actions"] == v["paired"] for v in log.values()))
    files = ("codec_counts.json", "energy.py", "energy_trial.py", "ENERGY_PLAN.md")
    with path.open("x") as f:
        json.dump(dict(summary=summaries, detail=logs, jobs=count,
                       files={k: sha256((HERE/k).read_bytes()).hexdigest() for k in files}),
                  f, sort_keys=True, separators=(",", ":"))
        f.write("\n")


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
