"""Read only the frozen two-layer inputs and models. One policy per fixed rule."""
from fractions import Fraction as Q
from hashlib import sha256
from pathlib import Path
import json
import sys

import numpy as np

from hidden_edit import loss, scores, vector
from hidden_trial import fit, matrix
from margin import SOFT, T, cap, gentle, keys, predict, quantized, routed
from teachers import HERE, NAMES, mean, metric, prepare, require

METHODS = ("head", "direct3", "adam96", "lbfgs")


def write(path, data):
    with path.open("x") as f:
        json.dump(data, f, sort_keys=True, default=str, separators=(",", ":"))
        f.write("\n")


def build(study, target, offset, record):
    older = [k for k in NAMES if k != target]
    models, obs, _ = fit(study, target, offset)
    require(obs == record, "changed model")
    _, ox, _ = matrix(study, older, 0)
    _, x, y = matrix(study, [target], 0)
    memory = np.unique(keys(ox))
    members = np.isin(keys(ox), memory)
    require(members.all(), "index")
    frozen = dict(n=len(ox), states=len(memory), bytes=memory.nbytes, control={}, penalty={})
    parent = models["parent"]
    a = quantized(parent, ox)
    ref = a.argmax(axis=1)
    frozen["parent_q24_flips"] = int((scores(ox, parent).argmax(axis=1) != ref).sum())
    caps = {}
    for key in METHODS:
        b = quantized(models[key], ox)
        caps[key] = (cap(a, b), cap(a[:8], b[:8]))
        choices = routed(a, b, members, False, *caps[key])
        flips = {k: int((v != ref).sum()) for k, v in choices.items()}
        require(all(flips[k] == 0 for k in ("parent", "unknown", "known", "novel", "capped")), "old")
        frozen["control"][key] = dict(k=caps[key][0], k8=caps[key][1], flips=flips)
    last_drift, last_loss = np.inf, -np.inf
    for weight in SOFT:
        fitted, drift, nbytes = gentle(x, y, ox, parent, weight)
        value = loss(x, y, fitted, parent)
        require(drift <= last_drift+1e-7 and last_loss <= value+1e-7, "monotone tradeoff")
        last_drift, last_loss = drift, value
        key = "soft"+str(weight)
        models[key] = fitted
        b = quantized(fitted, ox)
        frozen["penalty"][key] = dict(new_loss=value, drift=drift, old_bytes=nbytes,
                                      flips=int((b.argmax(1) != ref).sum()),
                                      model=sha256(vector(fitted).astype("<f8").tobytes()).hexdigest())
    return frozen, (study, target, memory, models, caps)


def assess(study, target, memory, models, caps):
    score, bounds = {}, {}
    for name in NAMES:
        rows, x, y = matrix(study, [name], 2)
        truth = y.argmax(1)
        seen = np.isin(keys(x), memory)
        a = quantized(models["parent"], x)
        base = a.argmax(1)
        right = base == truth
        candidates = {"parent": base}
        for k in METHODS:
            b = quantized(models[k], x)
            predictions = routed(a, b, seen, name == target, *caps[k])
            require(np.array_equal(predictions["unknown"], base), "unknown")
            for rule, v in predictions.items():
                if rule in ("novel", "capped"):
                    require(np.array_equal(v[seen], base[seen]), "old key")
                if rule not in ("parent", "unknown"):
                    candidates[k+"/"+rule] = v
        for penalty in SOFT:
            k = "soft"+str(penalty)
            candidates[k] = quantized(models[k], x).argmax(1)
        if name == target:
            optimistic = np.where(seen, base, truth)
            bounds = dict(n=len(rows), seen=int(seen.sum()), correct=int(right.sum()),
                          repairable=int((~seen & ~right).sum()),
                          q24_flips=int((base != scores(x, models["parent"]).argmax(1)).sum()),
                          ceiling=mean(metric(study, rows, optimistic)))
        for k, pred in candidates.items():
            group = score.setdefault(k, {})
            group[name] = (mean(metric(study, rows, pred)), mean(metric(study, rows, pred, tools=True)),
                           int((pred == truth).sum()), int((pred != base).sum()))
    out = {}
    for k, stats in score.items():
        old = [v for n, v in stats.items() if n != target]
        row = stats[target] + tuple(sum(r[i] for r in old)/(3 if i < 2 else 1) for i in range(4))
        if k.endswith("/known"):
            require(row[7] == 0, "wrong source")
        if k.endswith(("/novel", "/capped")):
            require(row[0] <= bounds["ceiling"] and row[2] <= bounds["correct"]+bounds["repairable"],
                    "coverage bound")
        out[k] = row
    return bounds, out


def aggregate(tables):
    totals = {}
    for label in next(iter(tables.values())):
        z = [v[label] for v in tables.values()]
        p = [v["parent"] for v in tables.values()]
        totals[label] = dict(new=float(sum(r[0] for r in z)/8), old=float(sum(r[4] for r in z)/8),
                             new_tool=float(sum(r[1] for r in z)/8), old_tool=float(sum(r[5] for r in z)/8),
                             new_delta=int(sum(a[2]-b[2] for a, b in zip(z, p))),
                             old_delta=int(sum(a[6]-b[6] for a, b in zip(z, p))),
                             new_wins=sum(a[0] > b[0] for a, b in zip(z, p)),
                             old_losses=sum(a[4] < b[4] for a, b in zip(z, p)),
                             old_changed=int(sum(r[7] for r in z)))
    return totals


def run(folder, lockfile, result=None):
    raw = (HERE/"hidden_lock.json").read_bytes()
    parent = json.loads(raw)
    for k, digest in parent["files"].items():
        require(sha256((HERE/k).read_bytes()).hexdigest() == digest, "parent file")
    files = ("MARGIN_PLAN.md", "margin.py", "margin_trial.py")
    lock = dict(parent=sha256(raw).hexdigest(), trials={}, steps=T,
                files={p: sha256((HERE/p).read_bytes()).hexdigest() for p in files})
    states = {}
    for domain in ("airline", "retail"):
        study = prepare(folder, domain)
        for name in NAMES:
            k = domain+"_"+name
            lock["trials"][k], states[k] = build(study, name, len(states), parent["trials"][k])
    if not result:
        write(lockfile, lock)
        return
    require(lock == json.loads(lockfile.read_bytes()), "changed edit")
    bounds, tables = {}, {}
    for k, data in states.items():
        bounds[k], tables[k] = assess(*data)
    out = dict(lock=sha256(lockfile.read_bytes()).hexdigest(), bounds=bounds, trials=tables,
               columns=["new_full", "new_tool", "new_hits", "new_changes", "old_full", "old_tool",
                        "old_hits", "old_changes"], means=aggregate(tables))
    write(result, out)


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
