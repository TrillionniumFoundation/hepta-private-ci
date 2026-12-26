"""Freeze two restricted Cell circuits. Training and development tasks only."""
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

from compact import D, RIDGE, moments, q24, solve
from evaluate_compact import locked
from head_eval import register
from head_fit import heads, panel
from head_profile import Head, Q, verify_sources
from prefix import DOMAINS, HERE, require

ROUTES = {"source": ("pool", "claude", "gpt", "mini"), "role": ("reply", "tool")}
REF = {
    "hepta-intelligence/src/cell_circuit_route.rs":
        "2006fc82c39ab3c3c0359b5eb96217630d3b06698c4a9cb5705056f2e8d2befe",
    "hepta-intelligence/tests/cell_circuit_route.rs":
        "719b817ff06b58b85bdfd5d975787e08ef52819ccd4c91f046331a7fd018eff0",
    "hepta-automation/src/circuit_v2.rs":
        "9cbf1ec5530371d7f9d561a753ec5f65748c089c8cd921eb62b8f165ed92945e",
    "hepta-contracts/src/receipt.rs":
        "06d7bef52524048e0f9e2577dcc4a0d80b5043bcc780dacadca792e7d5f561eb",
}


def branch(name, base, m):
    require(m.shape == (len(m), D) and m.dtype == np.int64, "matrix")
    return Head("cell:" + name, 1, bytes.fromhex(base), 64, len(m)-2,
                tuple(map(int, m[:, :-1].flat)), tuple(map(int, m[:, -1])), Q).sealed()


def classification(x, y, actions):
    return q24(solve(moments(x, y, actions))).T


def sources(p, x, keep):
    out = {}
    for i, name in enumerate(ROUTES["source"]):
        idx = p.success & keep & ((p.source == i-1) if i else True)
        out[name] = classification(x[idx], p.y[idx], p.actions)
    return out


def predict(x, w):
    scores = x.astype(np.int64) @ w.T
    require(np.abs(scores).max() <= 8*Q, "output")
    return scores.argmax(axis=1)


def learn(p, x):
    require((p.source < 3).all() and (p.phase == "train").all(), "training only")
    w = sources(p, x, np.ones(len(x), bool))
    out = np.full((len(x), 4), -1, dtype=np.int64)
    for fold in range(5):
        idx = (p.group % 5) == fold
        experts = sources(p, x, ~idx)
        for j, a in enumerate(experts.values()):
            out[idx, j] = predict(x[idx], a) == p.y[idx]
    require((out >= 0).all(), "crossfit coverage")
    z = x.astype(float)
    w["source"] = q24(np.linalg.solve(z.T @ z + RIDGE*np.eye(D), z.T @ out)).T
    pos = p.success
    w["role"] = classification(x[pos], (p.y[pos] > 0).astype(int), 2)
    w["reply"] = np.zeros((p.actions, D), dtype=np.int64)
    w["reply"][0, -1] = Q
    calls = pos & (p.y > 0)
    w["tool"] = classification(x[calls], p.y[calls], p.actions)
    w["tool"][0, -1] = -Q
    return w, out.sum(axis=0).tolist()


def freeze(root, previous, folder, d):
    old = register()[d]
    meta = locked()[d]
    base = meta["manifest"]
    require(old["profile"] == base, "encoder")
    m = np.load(previous / (d + ".npy"), allow_pickle=False)
    require(heads(d, base, m, old["thresholds"]["50"][0]).key.hex() ==
            old["heads"]["50"], "auxiliary heads")
    p, x = panel(root, d, meta["columns"], "train")
    q, dev = panel(root, d, meta["columns"], "dev")
    require(not set(p.group).intersection(q.group), "overlap")
    w, oof = learn(p, x)
    require(np.array_equal(w["pool"], m[:-2]), "shared comparator")
    n = [int((predict(dev, w[k]) == q.y).sum()) for k in ROUTES["source"]]
    models = {k: np.vstack([a, m[-2:]]) for k, a in w.items()}
    ids = {k: branch(k, base, a).key.hex() for k, a in models.items()}
    np.savez(folder / (d + ".npz"), **models)
    return dict(encoder=base, heads=ids, train=len(x), crossfit_correct=oof,
                dev=len(dev), dev_correct=n, best=ROUTES["source"][int(np.argmax(n))])


def main(root, previous, rust, folder):
    verify_sources(rust)
    for name, digest in REF.items():
        require(sha256((rust / name).read_bytes()).hexdigest() == digest, "reference")
    folder.mkdir(exist_ok=False)
    report = {d: freeze(root, previous, folder, d) for d in DOMAINS}
    files = ("DISPATCH_PLAN.md", "dispatch_fit.py", "head_eval.py", "head_fit.py",
             "head_profile.py", "evaluate_compact.py", "compact.py", "prefix.py")
    report.update(rust=REF, code={f: sha256((HERE/f).read_bytes()).hexdigest() for f in files})
    print(json.dumps(report, sort_keys=True, indent=2))


if __name__ == "__main__":
    main(*(Path(a) for a in sys.argv[1:]))
