"""Serial timing replay. Single CPU process, no competing experiment from this suite."""

import json
import random
from time import perf_counter, process_time

import torch

from holdout import arrays, geometry, features, solve, kernel, DEFAULT, DIRECT, BP
from balance import Innovations, basis
from fusion import fit, model, predict
from review import SEEDS, rows
from cohort_fit import digest


def clock():
    return process_time(), perf_counter()


def elapsed(t):
    cpu, wall = clock()
    return dict(cpu=cpu - t[0], wall=wall - t[1])


@torch.no_grad()
def fixed(r, mode):
    t = clock()
    encoder = Innovations(mode.removeprefix("white_"), 8) if mode.startswith("white_") else None
    c = []
    for x, _, _ in r["views"].values():
        a = features(encoder, mode, x)
        mu = a.mean(0)
        scale = (a - mu).square().sum(1).mean().sqrt()
        c.append(((a - mu) / scale, mu, scale))
    i, j, l = DEFAULT
    K = kernel([geometry(v, v) for v, _, _ in c], i, j)
    b = solve(K, r["y"], l)
    cost = elapsed(t)
    t = clock()
    geom = [
        geometry((features(encoder, mode, x) - m) / s, v)
        for (_, _, x), (v, m, s) in zip(r["views"].values(), c)
    ]
    p = (kernel(geom, i, j) @ b).argmax(1)
    return p, cost, elapsed(t)


def run():
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    observed = rows("holdout")
    r = arrays()
    old = {v["seed"]: v["arms"] for v in observed if "seed" in v}
    targets = {v["mode"]: v["fixed"] for v in observed if "mode" in v}
    warm = torch.nn.Linear(2, 2)
    warm(torch.ones(2, 2)).sum().backward()
    torch.optim.AdamW(warm.parameters()).step()
    t = clock()
    basis("dual")
    basis("fresh")
    setup = elapsed(t)
    sequence = []
    # Warm both the linear algebra and the common kernels without choosing a model.
    fixed(r, "raw")
    for seed in SEEDS:
        group = [("fit", m) for m in BP] + [("write", m) for m in DIRECT]
        random.Random(123 + seed).shuffle(group)
        gen = torch.Generator().manual_seed(seed + 333)
        orders = [torch.randperm(1008, generator=gen).split(256) for _ in range(18)]
        for kind, mode in group:
            if kind == "write":
                p, cost, query = fixed(r, mode)
                want = targets[mode]
            else:
                t = clock()
                net = fit(model(mode, seed), r["tr"], r["y"], orders)
                cost = elapsed(t)
                t = clock()
                p = predict(net, r["new"])
                query = elapsed(t)
                want = old[seed][mode]
            if digest(p) != want["pred"]:
                raise ArithmeticError((seed, kind, mode, "prediction mismatch"))
            sequence.append(
                dict(seed=seed, kind=kind, mode=mode, fit=cost, query=query, pred=digest(p))
            )
            print(seed, kind, mode, "replayed", flush=True, file=__import__("sys").stderr)
    return dict(setup=setup, sequence=sequence)


if __name__ == "__main__":
    print(json.dumps(run(), indent=2, allow_nan=False))
