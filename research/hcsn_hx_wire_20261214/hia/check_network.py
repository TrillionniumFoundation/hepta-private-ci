"""Measure gate-only Q24 perturbations on fixed checkpoints via NumPy emulation.

Use python3 -m hia.check_network --checkpoints ../ckpts --audio ../audio
after running the experiment.py comparisons with --checkpoints ../ckpts.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path

import numpy as np
from scipy.special import softmax

import experiment
import flow
from .gate import Q


def integer_pair(x, scale=Q):
    radix = 2 * scale + 1
    equity, f, _ = flow.HX0.channels(x)
    ex, fx, _ = flow.HX0.channels_dx(x)
    q = np.rint(scale * f).astype(np.int64).clip(0, scale)
    r = scale - q
    pair = ((q * (scale + r) + scale // 2) // scale) * radix + 2 * r
    v, d = divmod(pair, radix)
    return equity / (1 + equity), v / scale, ex / (1 + equity)**2, (d / scale) * fx


def evaluate(kind, params, x, y, kernel):
    def forward(dy=None):
        return flow.run(kind, params, x, dy=dy, kernel=kernel)
    pred = forward()[0]
    dy = softmax(pred, axis=1)
    dy[np.arange(len(y)), y] -= 1
    _, _, grads, stats = forward(dy / len(y))
    g = np.concatenate([grads[k].reshape(-1) for k in sorted(grads)])
    return pred, g, stats["wire"]


def compare(path, kind, x, y):
    with np.load(path, allow_pickle=False) as data:
        weights = dict(data)
    digest = sha256()
    for k in sorted(weights):
        digest.update(k.encode() + b"\0")
        digest.update(weights[k].astype("<f8").tobytes())
    a, ga, wa = evaluate(kind, weights, x, y, flow.exact)
    b, gb, wb = evaluate(kind, weights, x, y, integer_pair)
    return dict(checkpoint=path.name, weights_sha256=digest.hexdigest(), samples=len(y),
                changes=int((a.argmax(1) != b.argmax(1)).sum()),
                max_logit_error=float(np.max(abs(a - b))),
                max_wire_error=float(np.max(abs(wa - wb))),
                relative_gradient_error=float(np.linalg.norm(gb-ga) / np.linalg.norm(ga)),
                max_gradient_error=float(np.max(abs(gb-ga))))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--checkpoints", type=Path, default=Path("../ckpts"))
    p.add_argument("--audio", default="../audio")
    args = p.parse_args()
    records = []
    for dataset in ("audio", "digits"):
        x, y, _ = experiment.load_data(dataset, args.audio)[-1]
        for kind in ("hx", "excitable"):
            for seed in experiment.SEEDS:
                path = args.checkpoints / f"{dataset}_{seed}_{kind}.npz"
                records.append(compare(path, kind, x, y))
    summary = {k: max(row[k] for row in records)
               for k in ("max_logit_error", "max_wire_error", "relative_gradient_error",
                         "max_gradient_error")}
    for k in ("changes", "samples"):
        summary[k] = sum(row[k] for row in records)
    print(json.dumps({"method": "numpy_integer_emulation", "summary": summary,
                      "records": records}, allow_nan=False, indent=2))


if __name__ == "__main__":
    main()
