"""Evaluate the fixed validation-selected Fisher fit; repetitions vary only timings."""

import json
import random
import sys
from pathlib import Path

import torch
from torch.nn import functional as F

from bench import build, PENALTIES, sync, assess, SEEDS
from sensors import data
from write import set_weights, normalized_solve
from fisher import fisher_body


@torch.no_grad()
def fit_fisher(model, train, valid, gain=1.4, ridge=0.001):
    x, y = train
    start = sync(x.device)
    codes = F.one_hot(y, 6).to(x)
    z = fisher_body(model, x, y, gain, ridge)
    history = []
    best, chosen = -1.0, None
    for penalty in PENALTIES:
        w = normalized_solve(z, codes, penalty)
        set_weights(model.head, w)
        a = float((model(valid[0]).argmax(1) == valid[1]).float().mean())
        if a > best:
            best, chosen = a, w
        history.append([a, sync(x.device) - start])
    set_weights(model.head, chosen)
    return dict(validation=best, history=history, seconds=sync(x.device) - start)


if __name__ == "__main__":
    torch.set_num_threads(1)
    train, valid, test, groups = data("cpu", Path(sys.argv[1]).read_bytes())
    records = []
    methods = ["hx_write", "flat_write", "sigmoid_write"]
    for mode in methods:
        fit_fisher(build(mode, 53, "cpu"), train, valid)
    for seed in SEEDS:
        order = methods.copy()
        random.Random(seed).shuffle(order)
        for arm in order:
            model = build(arm, seed, "cpu")
            outcome = fit_fisher(model, train, valid)
            outcome.update(assess(model, test, groups))
            records.append(dict(arm=arm, seed=seed, **outcome))
    print(
        json.dumps(dict(gain=1.4, ridge=0.001, records=records), separators=(",", ":"))
    )
