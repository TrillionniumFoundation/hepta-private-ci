"""Locate lost training information from input stream through physical readout."""

import argparse
import json
import os
from pathlib import Path

import numpy as np
import torch
from scipy.linalg import solve

import catalogue as c
import forward_grid as fg
import frozen_grid as frozen
import warm as w

HERE = Path(__file__).resolve().parent


@torch.no_grad()
def extract(m, d):
    out = []
    for start in range(0, len(d["x"]), 160):
        sl = slice(start, start + 160)
        x = d["x"][sl]
        y = d["y"][sl]
        q = torch.ones(len(x), dtype=torch.long)
        s = torch.ones_like(q)
        xa, yv = fg.restrict(x, y, s)
        audio = m.voice(xa)
        video = m.vision(yv)
        b = m.begin(x, y, q, s)
        last = m.core.advance(b, 3)[-1]
        logits = m.emit(b, q).logits
        out.append([z.numpy() for z in (audio, video, b, last, logits)])
    return [np.concatenate(r) for r in zip(*out, strict=True)]


def classify(x, labels, group):
    train = ~group
    z = (x - x[train].mean(0)) / x[train].std(0).clip(1e-8)
    A = z[train]
    y = np.eye(4)[labels[train]] - 0.25
    weights = solve(
        A.T @ A + len(A) * 1e-3 * np.eye(A.shape[1]), A.T @ y, assume_a="pos"
    )
    return (z @ weights).argmax(1) == labels


def linear(x, d):
    per = []
    for cue in (0, 1):
        train = classify(x, d["labels"][:, cue], np.zeros(len(x), dtype=bool))
        held = []
        for group in np.array_split(c.GROUPS["train"], 4):
            mask = np.isin(d["actor"], group)
            held.extend(classify(x, d["labels"][:, cue], mask)[mask])
        per.append([int(train.sum()), int(sum(held))])
    return per


def run(home, work, folder):
    lock = frozen.heads()
    data, info = w.training(home, work)
    if info != lock["panel"]:
        raise ValueError("panel")
    labels = {
        "actor": np.repeat(c.GROUPS["train"], 128),
        "labels": data["labels"].numpy(),
    }
    results = {}
    prior = json.loads((HERE.parent / "parent_fit_v1.json").read_text())
    for seed in w.SEEDS:
        name = str(seed) + "H"
        model = frozen.parent(lock, folder, name)
        states = extract(model, data)
        acc = np.mean(states[-1].argmax(1) == labels["labels"][:, 1])
        if abs(acc - prior["models"][name]["means"][1][1][0]) > 1e-13:
            raise ArithmeticError("logits")
        result = {
            k: linear(v, labels)
            for k, v in zip(
                ("sound", "visual", "initial", "last", "logit"), states, strict=True
            )
        }
        result["saturation"] = float((np.abs((states[2] + 0.25) / 0.2) > 0.99).mean())
        results[name] = result
        print(name, result, flush=True)
    with (HERE / "hidden_v1.json").open("x") as f:
        f.write(
            w.dump(
                {
                    "rows": results,
                    "code": w.rg.sha(Path(__file__)),
                    "parent": w.rg.sha(frozen.LOCK),
                }
            )
        )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for key in ("home", "work", "folder"):
        p.add_argument(key, type=Path)
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    os.umask(0o077)
    run(**vars(p.parse_args()))
