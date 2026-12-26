"""What speech or motion information is accessible to a simple held-speaker classifier?"""

import argparse
import hashlib
import json
import os
from pathlib import Path

import numpy as np
from scipy.linalg import solve

import catalogue as c
import features as ft
import roster_grid as rg

HERE = Path(__file__).resolve().parent


def cosine(x):
    x = x.reshape(len(x), -1)
    return x / np.linalg.norm(x, axis=1, keepdims=True).clip(1e-10)


def blocks(x):
    # Every feature summarizes its own 100 ms. No fitted alignment or future endpoint.
    return np.concatenate((x.mean(2), x.std(2), x.max(2)), 2)


def views(raw):
    a = raw["audio"]
    v = raw["video"]
    e = np.concatenate((ft.sound(a[:, :4]), ft.sound(a[:, 4:7])), 1)
    f = np.concatenate((ft.frames(v[:, :4]), ft.frames(v[:, 4:7])), 1)
    speech = blocks(e.reshape(len(e), 14, 5, 32))
    lips = blocks(f.reshape(len(f), 7, 5, 64))
    for name, xx, end, limit in (("audio", speech, 8, 14), ("video", lips, 4, 7)):
        for tag, s, t in (("first", 0, end), ("extra", end, limit), ("both", 0, limit)):
            y = xx[:, s:t]
            yield name + "_" + tag, y - y.mean(1, keepdims=True)


def decide(X, y, held):
    a = X[~held].copy()
    b = X[held].copy()
    mean = a.mean(0)
    std = a.std(0).clip(0.005)
    u = cosine((a - mean) / std)
    v = cosine((b - mean) / std)
    K = u @ u.T
    C = v @ u.T
    # A fixed linear plus second-order kernel. Normalize, then ridge-shrink dual weights.
    K += K * K
    C += C * C
    K.flat[:: len(K) + 1] += 0.2
    z = np.eye(4)[y[~held]].reshape(len(a), 8) - 0.25
    beta = solve(K, z, assume_a="pos", check_finite=False)
    return (C @ beta).reshape(-1, 2, 4).argmax(-1)


def assess(raw):
    result = {}
    folds = np.array_split(c.GROUPS["train"], 4)
    for name, x in views(raw):
        y = raw["labels"]
        acc = np.zeros_like(y)
        cover = np.zeros(len(y), dtype=int)
        fold_results = []
        for group in folds:
            held = np.isin(raw["actor"], group)
            pred = decide(x, y, held)
            acc[held] = pred == y[held]
            cover[held] += 1
            fold_results.append(
                {
                    "people": len(group),
                    "clips": len(pred),
                    "correct": acc[held].sum(0).tolist(),
                }
            )
        if not np.all(cover == 1):
            raise ValueError("omitted recordings")
        result[name] = {"accuracy": acc.mean(0).tolist(), "folds": fold_results}
        print(name, result[name]["accuracy"], flush=True)
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("home", type=Path)
    p.add_argument("work", type=Path)
    args = p.parse_args()
    os.umask(0o077)
    d, info, _ = rg.roster(args.home, args.work, c.GROUPS["train"])
    lock = HERE.parent / "warm_v1.json"
    if info["sources"] != json.loads(lock.read_text())["panel"]["sources"]:
        raise ValueError("wrong people")
    rows = assess(d)
    with (HERE / "signal_v1.json").open("x") as f:
        print(
            json.dumps(
                {
                    "rows": rows,
                    "code": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                    "parent": rg.sha(lock),
                },
                sort_keys=True,
                indent=2,
            ),
            file=f,
        )
