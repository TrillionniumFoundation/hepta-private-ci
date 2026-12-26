"""Train on observed phases and earlier method classes. Verify the old 321-dimensional paths."""
from hashlib import sha256
import json
from pathlib import Path
import sys
from time import perf_counter

import numpy as np

from prefix import root
from transfer_domain.dialogue import events
from transfer_domain.freeze import category
from ..hierarchy.panels import documents
from ..residual.fit import HERE as RESIDUAL, cross, fit, program as old_program
from ..residual.records import K, SEED, adjust, load
from ..samples import check
from ..support.fit import stamp

HERE = Path(__file__).resolve().parent
FAMILIES = ("x", "m", "s")
EPS = 1e-9


def program():
    paths = ("PLAN.md", "fit.py", "scoring.py", "../residual/training.json", "../residual/results.json",
             "../residual/records.py", "../residual/scoring.py", "../../../transfer_domain/freeze.py")
    return {k: sha256((HERE/k).read_bytes()).hexdigest() for k in paths}


def method_history(row):
    """Append the last completed call before looking at any call in the current response."""
    service, code, user = None, None, False
    history = []
    for t in row["turns"]:
        if t["speaker"] == "USER":
            user = True
            continue
        if user and service is not None:
            history.append((service, code))
        for f in t["frames"]:
            if f.get("service_call") is not None:
                service = f["service"]
                code = category(f["service_call"]["method"])
                check(1 <= code <= 7, "method class")
        user = False
    return history


def methods(repo, split, batch):
    iterator = events.data(repo, split) if split == "train" else documents(repo, split)
    files, output = {}, []
    i = 0
    code = {k: j for j, k in enumerate(batch.names)}
    for name, digest, rows in iterator:
        files[name] = digest
        for row in rows:
            for known, c in method_history(row):
                j = len(output)
                check(batch.service[j] == code[known] and batch.group[j] == i, "method alignment")
                output.append(c-1)
            i += 1
    check(len(output) == len(batch.phase) and root(files) == batch.info["files"], "role coverage")
    return np.array(output)


def features(batch, method, name):
    if name == "x":
        return batch.x
    z = np.eye(7)[method]
    if name == "m":
        return np.column_stack([batch.x, z])
    check(name == "s", "input")
    tag = np.eye(K+1)[np.minimum(K, batch.service), :K]
    return np.column_stack([batch.x, z, tag])


def corrections(x, error, w, group, size, parent):
    children = []
    for j in range(size):
        loc = group == j
        children.append(fit(x[loc], error[loc], w[loc], 8., parent) if loc.any() else parent)
    return np.stack([*children, parent])


def family(x, labels, error, w, service, method, phase, by_method):
    weights = []
    for mask in (np.ones(len(x), bool), phase == 0, phase == 1):
        z = x[mask]
        loss, coeff = error[mask], w[mask]
        direct = fit(z, labels[mask], coeff, .5)
        shared = fit(z, loss, coeff, 8.)
        units = corrections(z, loss, coeff, service[mask], K, shared)
        rows = [units, direct[None]]
        if by_method:
            rows.append(corrections(z, loss, coeff, method[mask], 7, shared)[:7])
        weights.append(np.vstack(rows))
    return np.stack(weights)


def learn(batch, method, baseline):
    f = np.array([int(root([SEED, str(k)])[:12], 16) % 5 for k in batch.keys])
    check(np.array_equal(baseline["keys"], batch.keys), "train histories")
    out = cross(batch.x, batch.real, batch.w, f[batch.group])
    calibrated = adjust(out[:, None], batch.real[:, None], batch.reset)[:, 0]
    err = batch.real-calibrated
    weights = {k: family(features(batch, method, k), batch.real, err, batch.w,
                         batch.service, method, batch.phase, k != "x") for k in FAMILIES}
    old_head = baseline["global_head"][:, 0]
    drift = max(np.max(np.abs(weights["x"][0, :K+1]-baseline["full"][:, :, 0])),
                np.max(np.abs(weights["x"][0, K+1]-old_head)))
    check(drift < EPS, "previous fit")
    weights.update(global_head=old_head, router=baseline["router"], names=batch.names, keys=batch.keys)
    return weights, float(drift)


def initialize(repo, prior, work):
    path = Path(work)
    path.mkdir(exist_ok=True, parents=True)
    start = perf_counter()
    old = json.loads((RESIDUAL/"training.json").read_text())
    check(old_program() == old["program"], "previous program")
    with np.load(Path(prior)/"model.npz", allow_pickle=False) as f:
        baseline = {k: f[k] for k in f.files}
    check(stamp(baseline) == old["archive"], "prior")
    batch = load(repo, "train", set())
    check(batch.info == old["metadata"], "training data")
    codes = methods(repo, "train", batch)
    prepared = perf_counter()
    model, drift = learn(batch, codes, baseline)
    done = perf_counter()
    np.savez(path/"model.npz", **model)
    (path/"prepare.json").write_text(json.dumps(dict(load_s=prepared-start, train_s=done-prepared)))
    sizes = {k: np.bincount(codes[batch.phase == j], minlength=7).tolist()
             for j, k in ((0, "stable"), (1, "switch"))}
    return dict(program=program(), archive=stamp(model), prior=old["archive"], metadata=batch.info,
                method_count=sizes, training_error=drift, assignment=root(codes.tolist()))


if __name__ == "__main__":
    print(json.dumps(initialize(*sys.argv[1:]), sort_keys=True, indent=1, allow_nan=False))
