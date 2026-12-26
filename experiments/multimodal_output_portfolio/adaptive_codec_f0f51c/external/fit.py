"""Train the prespecified content models only on eligible CREMA-D training clips."""

import argparse
import json
import os
from pathlib import Path

import learn
import numpy as np
import panel
import torch
from joint import T
from portfolio import ARMS, SEEDS

from segments import load


def prepare(root):
    path = root / "training.npz"
    data, review = load(root / "bins", "train")
    prec = panel.preprocessing(data)
    x = panel.normalize(panel.design(data), **prec)
    terms = panel.training_terms(data)
    bundle = {
        "x": panel.paired(x, terms["label"]),
        **prec,
        **terms,
        "source": np.asarray(review["panel_sha256"]),
    }
    if not path.exists():
        with path.open("xb") as f:
            np.savez(f, **bundle)
    with np.load(path, allow_pickle=False) as pack:
        for key, expected in bundle.items():
            np.testing.assert_array_equal(pack[key], expected)
    print("screen", review, flush=True)
    n = review["screen"]["included"]
    if (
        len(terms["label"]) != n
        or bundle["x"].shape != (2 * n, 3, 257)
        or not all(np.isfinite(bundle[k]).all() for k in ("x", *terms))
    ):
        raise ValueError("invalid features")
    return {k: torch.as_tensor(bundle[k], dtype=T) for k in ("x", *terms)}, learn.sha(
        path
    )


def recover(root, arm, seed):
    if arm not in ARMS or seed not in SEEDS:
        raise ValueError("unexpected comparison")
    key = f"{arm}-{seed}"
    record = json.loads((root / (key + ".json")).read_bytes())
    if (record["arm"], record["seed"], record["steps"], record["panel"]) != (
        arm,
        seed,
        learn.STEPS,
        learn.sha(root / "training.npz"),
    ):
        raise ValueError("wrong model")
    return record, learn.restore(root / (key + ".pt"), arm, seed, record["weight"])


def run(root, arms):
    torch.set_num_threads(1)
    data, digest = prepare(root)
    for seed in SEEDS:
        for arm in arms:
            if not (root / f"{arm}-{seed}.json").exists():
                learn.train(arm, seed, data, digest, root)
            recover(root, arm, seed)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    p.add_argument("arms", nargs="+", choices=ARMS)
    args = p.parse_args()
    os.umask(0o077)
    run(args.root, args.arms)
