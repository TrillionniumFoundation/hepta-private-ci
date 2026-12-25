"""Causal four-date experts and fixed binary histories of observable readouts."""
from concurrent.futures import ProcessPoolExecutor
import json
import os
from pathlib import Path

import numpy as np
import scipy.linalg

from av_data import (CUTS, axis, digest, dump, encodings, experts, identity, load,
                     projection, simplex, standardize, weights)
from novel_train import train_rows, unfamiliar
from resource_opt import require

TIMES = (4, 5, 6, 8)
SIG = ("dist", "raw", "hx", "mixed")
SUBSETS = ("ordinary", "script")


def at(w, x, y, u, k):
    a = x[:, :k].reshape(len(x), -1)
    z = standardize(a, w)
    h = z(a)
    m = w @ h
    center = w @ y
    d = h-m
    cross = d.T * (w*len(x))
    p = scipy.linalg.solve(cross @ d + np.eye(d.shape[1]), cross @ (y-center), assume_a="pos")
    guess = center + (z(u[:, :k].reshape(len(u), -1)) - m) @ p
    return np.column_stack([simplex(guess[:, :27]), guess[:, 27:].clip(0., 1.)])


def predict(arg):
    ix, actors, x, y, obs = arg
    w = weights(actors)
    prev = experts(w, x, y, obs)
    p = np.stack([at(w, x, y, obs, k) for k in TIMES], 1)
    p = np.concatenate((p, prev[:, :1]), 1)
    require(abs(p[:, [4, 0, 3]]-prev).max() < 1.e-11, "common predictions")
    return ix, p


def generate(root, subset):
    if subset == "script":
        yield from train_rows(root)
        return
    ids, x, y = load(root, 0)
    for hold in np.array_split(list(dict.fromkeys(ids.tolist())), 7):
        a = np.isin(ids, hold)
        yield np.flatnonzero(a), ids[~a], x[~a], y[~a], x[a]


def geometry(p, y, scale):
    z = p.copy()
    z[:, :4] -= p[:, 4:]
    z[:, 4] -= y
    result = []
    for j, (l, h) in enumerate(zip(CUTS, CUTS[1:])):
        b = z[:, :, l:h]
        result.append((b @ b.transpose(0, 2, 1))/(2. if j == 0 else h-l)/scale[j])
    return np.stack(result, 1)


def observable(q):
    require(q.shape[1:] == (4, 4, 4), "visible block")
    step = np.eye(4) - np.eye(4, k=-1)
    return np.einsum("ti,nmij,tj->nt", step, q, step)


def split(z, history, cutoff):
    if cutoff is None:
        cutoff = [float(np.median(z[history == h])) for h in range(int(history.max())+1)]
        require(np.isfinite(cutoff).all(), "empty subgroup")
    return 2*history + (z > np.array(cutoff)[history]), cutoff


def gates(paths, w, delta, rules):
    scores = dict(dist=delta)
    train = rules is None
    if train:
        rules = dict(axes={}, cuts={})
    for key in ("raw", "hx"):
        axes = []
        arr = []
        for t, k in enumerate(TIMES):
            x = paths[key][:, :k].reshape(len(w), -1)
            v = axis(x, w, 1)[:, 0] if train else np.array(rules["axes"][key][t])
            arr.append(x @ v)
            axes.append(v.tolist())
        if train:
            rules["axes"][key] = axes
        scores[key] = np.stack(arr, 1)
    scores["mixed"] = np.column_stack([scores[k][:, t]
                                       for t, k in enumerate(("dist", "hx", "dist", "hx"))])
    table = {}
    for key in SIG:
        history = np.zeros(len(w), int)
        labels, cut = [], []
        for i, col in enumerate(scores[key].T):
            history, v = split(col, history, None if train else rules["cuts"][key][i])
            if train:
                require(np.min(np.bincount(history, minlength=2**(i+1))) > 0, "group")
            labels.append(history)
            cut.append(v)
        table[key] = np.stack(labels, 1)
        if train:
            rules["cuts"][key] = cut
    return table, rules


def flow(drives):
    import torch
    from hepta_flow import BoundaryFlow
    paths, report = encodings(drives)
    with torch.inference_mode():
        layer = BoundaryFlow(dtype=torch.float64, whiten=False)
        err = 0.
        for start in range(0, len(drives), 48):
            x = torch.tensor(drives[start:start+48])
            state, offset = None, 0
            for k in TIMES:
                y = layer(x[:, offset:k], state=state)
                reference = paths["hx"][start:start+len(x), offset:k]
                err = max(err, float(abs(y.boundary.numpy()-reference).max()))
                state, offset = y.state, k
    require(err < 1.e-12, "causal boundary stream")
    report["chunk_error"] = err
    return paths, report


def build(p, y, ids, paths, scale, rules=None):
    q = geometry(p, y, scale)
    w = weights(ids)
    delta = observable(q[:, :, :4, :4])
    prior = p[:, 4]
    raw = np.diff(np.concatenate((prior[:, None], p[:, :4]), 1), axis=1)
    measured = sum((raw[:, :, a:b]**2).sum(-1)/(2 if i == 0 else b-a)/scale[i]
                   for i, (a, b) in enumerate(zip(CUTS, CUTS[1:])))
    require(abs(measured-delta).max() < 1.e-10, "target-free distance")
    table, rules = gates(paths, w, delta, rules)
    return dict(q=q, w=w, ids=ids, **table), rules


def endpoints(q):
    return q[:, :, [0, 3, 4]][:, :, :, [0, 3, 4]]


def prepare(root):
    lock = json.loads(Path("av-training.json").read_bytes())
    old = json.loads(Path("novel-freeze.json").read_bytes())
    ids, x, y = load(root, 0)
    store = root/"dates"
    store.mkdir(mode=0o700, exist_ok=True)
    proposals = {}
    # Fork the dataset workers before importing Torch and setting its thread pool.
    with ProcessPoolExecutor(max_workers=3) as pool:
        for label in SUBSETS:
            p = np.full((len(ids), 5, 171), np.nan)
            for ix, pred in pool.map(predict, generate(root, label)):
                require(np.isnan(p[ix]).all(), "nonoverlap")
                p[ix] = pred
            require(np.isfinite(p).all(), "coverage")
            proposals[label] = p
    paths, report = flow(projection(x, weights(ids))(x))
    records = {}
    for label in SUBSETS:
        prior = root/"av-train.npz" if label == "ordinary" else root/"novel"/"script.npz"
        expected = lock["train"] if label == "ordinary" else old["inputs"]["training"]
        with np.load(prior, allow_pickle=False) as rows:
            original = dict(rows)
        require(identity(original) == expected, "archive")
        data, rule = build(proposals[label], y, ids, paths, lock["scale"])
        diff = float(abs(original["q"] - endpoints(data["q"])).max())
        require(diff < 1.e-10, "common endpoints")
        np.savez(store/(label+".npz"), **data)
        rulefile = store/(label+".json")
        dump(rulefile, rule)
        records[label] = dict(data=identity(data), rule=digest(rulefile), endpoint_error=diff,
                              bins={k: np.bincount(data[k][:, -1]).tolist() for k in SIG})
    return dict(sets=records, check=report, source=digest("novel-freeze.json"),
                panel=digest("av-training.json"), code=digest(__file__))


def test_data(root, name, info, lock):
    from novel_eval import scenario
    people, x, y = load(root, 0)
    ids, obs, target = scenario(root, name, info)
    require(not set(people) & set(ids), "train/test")
    active = unfamiliar(obs, x)
    require(active.all() or not active.any(), "stratify by support")
    label = "script" if active.all() else "ordinary"
    rule = root/"dates"/(label+".json")
    require(digest(rule) == lock["sets"][label]["rule"], "training rules")
    _, p = predict((None, people, x, y, obs))
    paths, report = flow(projection(x, weights(people))(obs))
    scale = json.loads(Path("av-training.json").read_bytes())["scale"]
    data, _ = build(p, target, ids, paths, scale, json.loads(rule.read_bytes()))
    return label, data, report, p, target


if __name__ == "__main__":
    os.umask(0o077)
    print(dump(Path("dates-data.json"), prepare(Path(os.environ["AV_CACHE"]))))
