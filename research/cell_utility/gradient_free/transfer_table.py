"""Separate fixed CoreTab experiment. No processing of original program or other folds as tests."""
import hashlib
import io
import json
from pathlib import Path
import subprocess

import numpy as np
import pyarrow.parquet as pq
from sklearn.metrics import balanced_accuracy_score, roc_auc_score
from threadpoolctl import threadpool_limits

import hybrid as h
from . import g1

BASE = "research/hepta-wsp-coretab-churn-fixture-compatible-20261221-0b80-r1/inputs/fixture/"
PINS = {
    "X.parquet": "db71d2b7b00db89c8d8fa8f0d529e816a2705721289d0e84a052ef27e0891416",
    "folds.npy": "66533908896f909aa3a4acf894d5e7b8164367a48a54e4ed8a01d6e3d5825e77",
    "y.npy": "b1229972fc3bddde411b77a625b2c2a0f85fc73c2faf28eb5bdbb6a4549eb7df",
}


def source(name):
    blob = subprocess.check_output(["git", "show", "HEAD:"+BASE+name])
    if hashlib.sha256(blob).hexdigest() != PINS[name]:
        raise ValueError("unexpected fixture")
    return io.BytesIO(blob)


def data():
    folds = np.load(source("folds.npy"), allow_pickle=False)
    y = np.load(source("y.npy"), allow_pickle=False)
    columns = pq.read_table(source("X.parquet")).to_pydict()
    train = folds != 0
    parts = []
    for values in columns.values():
        a = np.asarray(values)
        if np.issubdtype(a.dtype, np.number):
            sd = a[train].std()
            parts.append((a-a[train].mean()) / (sd if sd > 0 else 1.))
        else:
            parts.extend((a == label).astype(float) for label in np.unique(a[train]))
    x = h.augment(np.column_stack(parts))
    if len(y) != 3333 or not np.isfinite(x).all():
        raise ValueError("churn inputs")
    return x[train], np.eye(2)[y[train]], x[~train], y[~train]


def train(values, seed, method):
    x, y, dev, truth = values
    rng, b, w = g1.init(x, y, seed)
    hidden = h.hidden(x, b)
    gram = x.T @ x + h.RIDGE*np.eye(x.shape[1])
    if method != "bp":
        w = h.readout(hidden, y)
    profile = method == "variable_projection"
    parameters = (b,) if profile else (b, w)
    state = [(np.zeros_like(a), np.zeros_like(a)) for a in parameters]
    for step in range(1, max(h.CHECKPOINTS)+1):
        if method == "g1":
            g1.replace(x, y, b, hidden, gram, rng, step)
        elif method == "column_search":
            h.replace_column(x, y, b, hidden, rng, step)
        elif method == "bp" or profile:
            grad = h.gradients(x, hidden, y, b, w, body_only=profile)
            h.adam(parameters, grad, state, step)
            hidden = h.hidden(x, b)
            if profile:
                w = h.readout(hidden, y)
        else:
            raise ValueError(method)
    if method in ("column_search", "g1"):
        w = h.readout(hidden, y)
    predictions = h.hidden(dev, b) @ w
    labels = predictions.argmax(axis=1)
    return dict(auc=float(roc_auc_score(truth, predictions[:, 1]-predictions[:, 0])),
                accuracy=float(np.mean(labels == truth)),
                balanced=float(balanced_accuracy_score(truth, labels)),
                fit=h.loss(hidden, y, b, w))


def run():
    values = data()
    results = {name: [train(values, s, name) for s in h.SEEDS]
               for name in ("bp", "column_search", "variable_projection", "g1")}
    means = {name: {k: float(np.mean([obs[k] for obs in rows])) for k in rows[0]}
             for name, rows in results.items()}
    return dict(seeds=h.SEEDS, fit=len(values[0]), held_out=len(values[2]), width=values[0].shape[1]-1,
                positive=int(values[3].sum()), inputs=PINS, results=results, means=means,
                sources={p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                         for p in (Path(h.__file__), Path(g1.__file__), Path(__file__))})


if __name__ == "__main__":
    with threadpool_limits(limits=1):
        print(json.dumps(run(), allow_nan=False, indent=2))
