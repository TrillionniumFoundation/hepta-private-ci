"""Matched endpoints and independently timed nonlinear edits and gradients."""
from fractions import Fraction as Q
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns

import numpy as np

from edit_pack import Batch, Compiled
from hidden_edit import adam, edit, lbfgs, loss, reverse, scores, start, vector
from hidden_trial import evaluate, matrix
from teachers import HERE, NAMES, prepare, require

BASE = ("head", "direct1", "direct3", "adam32", "adam96", "lbfgs")
METHODS = tuple(t+"/"+k for t in ("full", "packed") for k in BASE)+(
    "prior/direct3", "prior/adam32", "prior/adam96", "prior/lbfgs")
ORIGINAL = "70ac34d9e5b7dd5ca48df1501aaf487ac6e7874f38c8db7605617d23c1032ac8"


def digest(net):
    return sha256(vector(net).astype("<f8").tobytes()).hexdigest()


def dump(path, data):
    with path.open("x") as f:
        json.dump(data, f, default=str, sort_keys=True, separators=(",", ":"), allow_nan=False)
        f.write("\n")


def update(arm, x, y, parent, compiler):
    mode, method = arm.split("/")
    if mode != "prior":
        batch = Batch.from_rows(x, y, mode == "packed")
        return batch.fit(method, parent, compiler)
    if method == "lbfgs":
        return lbfgs(x, y, parent)
    if method == "direct3":
        return edit(x, y, parent, 3), dict(steps=3)
    count = int(method[4:])
    return adam(x, y, parent, count), dict(steps=count)


def fit(study, name, previous, compiler, offset):
    _, a, b = matrix(study, [other for other in NAMES if other != name], 0)
    _, x, y = matrix(study, [name], 0)
    t = perf_counter_ns()
    parent = edit(a, b, start(65, study.actions), 1)
    times = dict(parent=perf_counter_ns()-t)
    require(digest(parent) == previous["parent"]["digest"], "parent drift")
    nets, records = {"parent": parent}, {}
    order = METHODS[offset:]+METHODS[:offset]
    for arm in order:
        t = perf_counter_ns()
        net, detail = update(arm, x, y, parent, compiler)
        times[arm] = perf_counter_ns()-t
        nets[arm] = net
        records[arm] = detail
    compressed = Batch.from_rows(x, y, True)
    for arm, row in records.items():
        mode, method = arm.split("/")
        net = nets[arm]
        score = loss(x, y, net, parent)
        expanded, grad = reverse(x, y, net, parent)
        folded, check = compressed.reverse(net, parent)
        drift = float(abs(vector(grad)-vector(check)).max())
        require(max(abs(2*folded-score), abs(2*expanded-score)) < 1e-8 and drift < 1e-8, "fold")
        if mode == "prior":
            require(digest(net) == previous[method]["digest"], "original implementation")
        row.update(loss=score, digest=digest(net), gradient_difference=drift,
                   train_hits=int((scores(x, net).argmax(1) == y.argmax(1)).sum()),
                   distance_from_original=score-previous[method]["loss"])
    for mode in ("full", "packed"):
        batch = Batch.from_rows(x, y, mode == "packed")
        net = batch.read(*parent)
        previous_val = loss(x, y, net, parent)
        require(previous_val <= loss(x, y, parent, parent)+1e-8, "readout")
        for j in range(1, 4):
            net = compiler.sweep(batch, net, parent)
            current = loss(x, y, net, parent)
            require(current <= previous_val+1e-8, "coordinate progression")
            previous_val = current
            if j in (1, 3):
                require(digest(net) == records[f"{mode}/direct{j}"]["digest"], "sweep replay")
    return nets, dict(parent=digest(parent), n=len(x), unique=len(compressed.x), updates=records), times


def rates(rows, method):
    result = {}
    for group in ("new", "old"):
        for label in ("full", "tool"):
            column = [Q(r[method][group][label]) for r in rows.values()]
            result[group+"_"+label] = sum(column)/len(column)
    return result


def score(bundle, lock):
    reference = json.loads((HERE/"hidden_score.json").read_bytes())
    require(reference["lock"] == ORIGINAL, "old score")
    rows = {k: evaluate(*v) for k, v in bundle.items()}
    means = {method: rates(rows, method) for method in ("parent", *METHODS)}
    gates = {}
    for baseline in ("direct1", "direct3", "adam96"):
        target = rates(reference["trials"], baseline)
        admitted = [method for method in METHODS if all(means[method][g] >= target[g]
                                                       for g in ("new_full", "old_full"))]
        gates[baseline] = dict(target=target, qualified=admitted)
    for method in ("direct3", "adam32", "adam96", "lbfgs"):
        require(means["prior/"+method] == rates(reference["trials"], method), "score replication")
    return dict(trials=rows, means=means, gates=gates, lock=sha256(lock.read_bytes()).hexdigest())


def main(folder, lock, timing, repeat, output=None):
    original = (HERE/"hidden_lock.json").read_bytes()
    require(sha256(original).hexdigest() == ORIGINAL, "reference")
    old = json.loads(original)
    for file, pin in old["files"].items():
        require(sha256((HERE/file).read_bytes()).hexdigest() == pin, "source mismatch")
    files = ("edit_pass.cc", "edit_pack.py", "speed_trial.py", "SPEED_PLAN.md", "hidden_lock.json",
             "hidden_score.json")
    bound = {f: sha256((HERE/f).read_bytes()).hexdigest() for f in files}
    models, records, clocks = {}, {}, {}
    with TemporaryDirectory() as tmp:
        compiler = Compiled(tmp)
        for domain in ("airline", "retail"):
            study = prepare(folder, domain)
            for name in NAMES:
                key = domain+"_"+name
                offset = (3*len(models)+5*int(repeat)) % len(METHODS)
                nets, records[key], clocks[key] = fit(study, name, old["trials"][key]["details"],
                                                       compiler, offset)
                models[key] = (study, name, nets)
    body = dict(trials=records, flags=compiler.flags, compiler=compiler.version, inputs=bound)
    dump(timing, dict(compile_ns=compiler.elapsed, trials=clocks, rotation=int(repeat)))
    if output is not None:
        require(json.loads(lock.read_bytes()) == body, "timing changed a result")
        dump(output, score(models, lock))
    else:
        dump(lock, body)


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:4]), int(sys.argv[4]), *map(Path, sys.argv[5:]))
