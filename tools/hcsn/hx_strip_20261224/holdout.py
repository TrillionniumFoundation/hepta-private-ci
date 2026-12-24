"""Frozen 11-actor evaluation. See HOLDOUT.md at 472a226c before evaluation."""

import argparse
from hashlib import sha256
import json
import math
import os
from pathlib import Path
import random
import time

import numpy as np
import torch
from torch.nn.functional import one_hot

from balance import Innovations, basis
from clips import additional
from cohort_fit import digest
from fusion import data, ALL, KEYS, fit, model, join, predict
from media import DEFECTS
from clips import LABELS
from quality import SEEDS

HERE = Path(__file__).resolve().parent
BP = ["white_dual", "fresh", "lif", "diag_ssm", "attention"]
DIRECT = ["raw", "tanh", "white_dual", "white_fresh"]
WEIGHTS = [[1, 1, 1, 1], [1, 0, 1, 0], [12, 1, 7, 0], [4, 1, 4, 1]]
PROFILES = ["linear", "joint", "additive"]
ALPHA = [0.01, 0.1, 1.0]
DEFAULT = (0, 1, 1)


def arrays():
    a, y, _, g, u, key = data()
    second = json.loads((HERE / "followup.json").read_text())
    train, valid = g == 0, g == 1
    with np.load(Path(os.environ["AV_CACHE"]) / "followup.npz", allow_pickle=False) as f:
        for k, h in second["digests"].items():
            if sha256(f[k].tobytes()).hexdigest() != h:
                raise ValueError(k)
        v, z, person = [torch.from_numpy(f[k]) for k in ["group", "target", "actor"]]
        query = {k: torch.from_numpy(f[name]) for k, name in KEYS.items()}
    expected = [
        (g0, i, s, l) for g0, i, s, l in additional() if f"{i}_{s}_{l}_XX.flv" not in DEFECTS
    ]
    if torch.isin(person, u).any() or not torch.equal(
        person, torch.tensor([i for _, i, _, _ in expected])
    ):
        raise ValueError("actor leakage")
    if not torch.equal(v, torch.tensor([2 if tag == "test" else 3 for tag, *_ in expected])):
        raise ValueError("group labels")
    if (
        not torch.equal(z, torch.tensor([LABELS.index(l) for _, _, _, l in expected]))
        or len(z) != 526
    ):
        raise ValueError("unbalanced controls")
    d = {}
    with np.load(Path(os.environ["AV_CACHE"]) / "panel.npz", allow_pickle=False) as f:
        for k, name in KEYS.items():
            raw = torch.from_numpy(f[name])
            ref = raw[train].double()
            scale = ref.std((0, 1), correction=0)
            kept = scale > 1e-6

            def prep(x):
                return ((x - ref.mean((0, 1))) / scale.clamp_min(1e-6)).clamp(-5, 5) * kept

            factor = math.sqrt(34 / int(kept.sum()))
            if not torch.equal((factor * prep(raw)).float(), a[k]):
                raise ArithmeticError("preprocessing drift")
            d[k] = (prep(raw[train]), prep(raw[valid]), prep(query[k]))
            query[k] = (factor * d[k][2]).float()
    return dict(
        tr=xtrain(a, train),
        old=xtrain(a, ~train),
        new=join(query, ALL),
        y=y[train],
        views=d,
        valid=y[valid],
        z=z,
        v=v,
        person=person,
        complete=torch.tensor([not (i == 1076 and s == "MTI") for _, i, s, _ in expected]),
        inputs=[key, second["manifest"]],
    )


def xtrain(inputs, mask):
    return join({k: v[mask] for k, v in inputs.items()}, ALL)


def metrics(p, r):
    ans = dict(pred=digest(p))
    for split, g, n in (("test", 2, 36), ("transfer", 3, 12)):
        hit = p == r["z"]
        mask = r["v"] == g
        counts = [int(hit[mask & (r["person"] == a)].sum()) for a in r["person"].unique()]
        if len(counts) != 11 or mask.sum() != 11 * n - (2 if split == "transfer" else 0):
            raise ValueError("evaluation split")
        ans[split] = dict(
            actors=counts,
            correct=sum(counts),
            planned=11 * n,
            available=int(mask.sum()),
            complete=int((mask & r["complete"]).sum()),
            complete_correct=int(hit[mask & r["complete"]].sum()),
        )
    return ans


def bp(r, seed):
    original = {}
    for stem in ("fusion_fit", "extra_fit"):
        for line in (HERE / (stem + ".jsonl")).read_text().splitlines():
            row = json.loads(line)
            if row["seed"] == seed:
                original.update(row["arms"])
    table = {}
    gen = torch.Generator().manual_seed(seed + 333)
    orders = [torch.randperm(1008, generator=gen).split(256) for _ in range(18)]
    warm = torch.nn.Linear(2, 2)
    warm(torch.ones(2, 2)).sum().backward()
    torch.optim.AdamW(warm.parameters()).step()
    t = time.process_time()
    basis("dual")
    setup = time.process_time() - t
    arms = BP.copy()
    random.Random(seed + 51).shuffle(arms)
    for mode in arms:
        t = time.process_time()
        score = fit(model(mode, seed), r["tr"], r["y"], orders)
        fit_cpu = time.process_time() - t
        h = digest(predict(score, r["old"]))
        if h != original[mode][ALL]["pred"]:
            raise ValueError("first panel mismatch " + mode)
        t = time.process_time()
        p = predict(score, r["new"])
        query_cpu = time.process_time() - t
        table[mode] = dict(cpu_fit=fit_cpu, cpu_query=query_cpu, previous=h, **metrics(p, r))
    return dict(seed=seed, inputs=r["inputs"], warmup_basis=setup, arms=table)


def features(encoder, mode, x):
    if mode == "raw":
        return x.flatten(1)
    a = torch.cat((x, -x), 2) * 0.65
    if mode == "tanh":
        return a.tanh().flatten(1)
    return torch.cat([encoder(q) for q in a.split(128)]).flatten(1)


def geometry(z, x):
    k = z @ x.T
    d = (z.square().sum(1)[:, None] + x.square().sum(1)[None, :] - 2 * k).clamp_min(0)
    return k, d


def kernel(geom, i, j):
    weights = [x / sum(WEIGHTS[i]) for x in WEIGHTS[i]]
    if j == 0:
        return sum(w * k for w, (k, d) in zip(weights, geom))
    if j == 1:
        return torch.exp(-0.5 * sum(w * d for w, (k, d) in zip(weights, geom)))
    return sum(w * torch.exp(-0.5 * d) for w, (k, d) in zip(weights, geom))


def solve(k, y, index):
    a = (k + k.T) * 0.5
    a.diagonal().add_(ALPHA[index])
    rhs = one_hot(y, 6).double() - 1 / 6
    b = torch.cholesky_solve(rhs, torch.linalg.cholesky(a))
    if (a @ b - rhs).abs().max() > 1e-8:
        raise ArithmeticError("linear solve residual")
    return b


@torch.no_grad()
def direct(r, mode):
    t = time.process_time()
    encoder = Innovations(mode.removeprefix("white_"), 8) if mode.startswith("white_") else None
    setup = time.process_time() - t

    def embed(x):
        return features(encoder, mode, x)

    t = time.process_time()
    centers = []
    for x, _, _ in r["views"].values():
        a = embed(x)
        m = a.mean(0)
        s = (a - m).square().sum(1).mean().sqrt()
        centers.append(((a - m) / s, m, s))
    training = [geometry(c, c) for c, _, _ in centers]
    prefix = time.process_time() - t

    def compare(i):
        return [
            geometry((embed(v[i]) - m) / s, c) for v, (c, m, s) in zip(r["views"].values(), centers)
        ]

    t = time.process_time()
    i, j, l = DEFAULT
    fixed = solve(kernel(training, i, j), r["y"], l)
    cpu_fixed = prefix + time.process_time() - t
    t = time.process_time()
    validation = compare(1)
    grid = []
    best = None
    for i in range(4):
        for j in range(3):
            train = kernel(training, i, j)
            valid = kernel(validation, i, j)
            for l in range(3):
                b = solve(train, r["y"], l)
                key = (i, j, l)
                n = int(((valid @ b).argmax(1) == r["valid"]).sum())
                grid.append(n)
                if best is None or n > best[0]:
                    best = (n, key, b)
    selected = prefix + time.process_time() - t
    # Do not access query labels in any choice of weights or readout.
    t = time.process_time()
    query = compare(2)
    query_cpu = time.process_time() - t

    def test(b, key):
        t = time.process_time()
        p = (kernel(query, *key[:2]) @ b).argmax(1)
        return dict(key=key, cpu_query=query_cpu + time.process_time() - t, **metrics(p, r))

    return dict(
        mode=mode,
        inputs=r["inputs"],
        setup=setup,
        centers_bytes=sum(c.numel() * 8 for c, _, _ in centers),
        coeff_bytes=fixed.numel() * 8,
        cpu_fixed=cpu_fixed,
        cpu_selected=selected,
        grid=grid,
        fixed=test(fixed, DEFAULT),
        selected=test(best[2], best[1]),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("run", choices=[str(v) for v in SEEDS] + DIRECT)
    arg = p.parse_args().run
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    r = arrays()
    result = bp(r, int(arg)) if arg.isdigit() else direct(r, arg)
    print(json.dumps(result, allow_nan=False))
