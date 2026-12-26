"""Paired local controls and hard-vote distillation from device replies."""
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

import device_math as dm
from grow_trial import average, dump
from probe_build import studies, plan, responses
from teachers import HERE, NAMES, mean, metric, prefix, require, summarize, weights

ARMS = ("reference", "self", "two", "agree", "first", "second", "pool")


def fit(gram, rhs):
    x = np.linalg.solve(gram+8*np.eye(65), rhs)
    require(np.isfinite(x).all() and np.max(abs(x)) <= 8
            and np.max(abs((gram+8*np.eye(65))@x-rhs)) < 1e-7, "normal equations")
    return np.rint(x*prefix.Q).astype(np.int64)


def learn(base, panel, own, a, b):
    c = base.h.shape[1]
    require(len(panel) == len(own) == len(a) == len(b) > 0
            and len(np.unique(panel, axis=0)) == len(panel) and
            np.isin(panel, (0, 1)).all() and (panel[:, -1] == 1).all(), "probe rows")
    classes = np.eye(c, dtype=np.int64)
    def labels(v):
        require(v.shape == (len(panel),) and ((0 <= v) & (v < c)).all(), "probe label")
        return panel.T@classes[v]
    gram, rhs = 2*base.g, 2*base.h
    aug = panel.T@panel
    full = gram+2*aug
    u, ha, hb = labels(own), labels(a), labels(b)
    consensus = labels(np.where(a == b, a, own))
    received = rhs+ha+hb
    models = dict(reference=fit(gram, rhs), self=fit(full, rhs+2*u), two=fit(full, received),
                  agree=fit(full, rhs+2*consensus), first=fit(full-aug, received-hb),
                  second=fit(full-aug, received-ha))
    require(np.array_equal(models["reference"], weights(base)), "pilot")
    for name, signal in (("first", a), ("second", b)):
        fresh = fit(gram+panel.T@panel, rhs+panel.T@classes[signal])
        require(np.array_equal(models[name], fresh), "removal")
    return models


def task(study, key, probes, votes, held, pilot):
    require(held != pilot, "target in pilot")
    peers = sorted(set(range(4))-{held, pilot})
    subset = sorted(set(range(4))-{held})
    own = summarize(study.collect(NAMES[pilot], 0, True), study.actions)
    xs, masks, _ = probes[key]
    take = masks[pilot]
    x = xs[take]
    u, a, b = [votes[j][key][take] for j in (pilot, *peers)]
    require(np.array_equal(u, (x@weights(own)).argmax(1)), "public self")
    models = learn(own, x, u, a, b)
    pool = summarize([r for i in subset for r in study.collect(NAMES[i], 0, True)], study.actions)
    models["pool"] = weights(pool)
    fingerprints = {method: sha256(w.astype("<i8").tobytes()).hexdigest() for method, w in models.items()}
    row = dict(held=held, pilot=pilot, teachers=peers, n=len(x), reference_samples=len(own.samples),
               peer_disagreement=int((a != b).sum()), switched=int(((a == b) & (a != u)).sum()),
               models=fingerprints, removed=2)
    return models, row


def score(study, target, models):
    examples = study.collect(NAMES[target], 2)
    x = np.array([(*r.x, 1) for r in examples], np.int64)
    y = np.array([r.y for r in examples])
    result = {}
    for method in ARMS:
        pred = (x@models[method]).argmax(1)
        result[method] = dict(full=mean(metric(study, examples, pred)),
                              tools=mean(metric(study, examples, pred, tools=True)),
                              hits=int((y == pred).sum()))
    return result, len(examples)


def evaluate(material, bank, lock):
    folds = {}
    for (key, held), entries in bank.items():
        values = {}
        for pilot, models in entries.items():
            values[pilot], positions = score(material[key], held, models)
        means = {k: average([v[k] for v in values.values()]) for k in ARMS}
        require(len(values) == 3 and all(v["pool"] == means["pool"] for v in values.values()), "pool")
        flags = {k: means["two"]["full"] > means[k]["full"] for k in ("reference", "self", "pool")}
        flags["primary"] = flags["reference"] and flags["self"]
        folds[key+"_"+str(held)] = dict(means=means, n=positions, flags=flags,
            by_pilot={i: {k: [v["full"], v["hits"]] for k, v in row.items()} for i, row in values.items()})
    means = {k: average([v["means"][k] for v in folds.values()]) for k in ARMS}
    wins = {k: sum(v["flags"][k] for v in folds.values()) for k in ("reference", "self", "pool", "primary")}
    return dict(folds=folds, means=means, wins=wins, passed=wins["primary"] == len(folds),
                positions=sum(v["n"] for v in folds.values()), lock=sha256(lock).hexdigest())


def run(folder, tele, inputs, lock, output=None):
    material = studies(folder, tele)
    probes, jobs = plan(material)
    votes = responses(material, probes, jobs, None if str(inputs) == "local" else inputs)
    traces, bank = {}, {}
    for key, study in material.items():
        for held in range(4):
            rows = {}
            for pilot in range(4):
                if held == pilot:
                    continue
                models, receipt = task(study, key, probes, votes, held, pilot)
                rows[pilot] = models
                traces[f"{key}_{held}_{pilot}"] = receipt
            bank[key, held] = rows
    files = ("PROBE_PLAN.md", "probe_worker.py", "probe_build.py", "probe_trial.py", "device_math.py",
             "tele_data.py", "fleet_frames.py", "teachers.py", "sources.json", "tele_sources.json",
             "../prefix.py", "../moments.py", "grow_trial.py")
    inputs = {p: sha256((HERE/p).read_bytes()).hexdigest() for p in files}
    doc = dump(dict(probes={k: len(p[0]) for k, p in probes.items()}, requests=[dm.identifier(r) for r in jobs],
                    votes=[dm.identifier({k: v.tolist() for k, v in bundle.items()}) for bundle in votes],
                    traces=traces, files=inputs))
    if not output:
        with lock.open("xb") as f:
            f.write(doc)
        return
    require(lock.read_bytes() == doc, "pre-scoring record changed")
    result = evaluate(material, bank, doc)
    with output.open("xb") as f:
        f.write(dump(result))


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
