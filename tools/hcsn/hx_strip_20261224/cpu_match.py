"""Reproduce the accelerator training loop on CPU, retaining the local data checks."""

import json
import random
import time

import torch
import scipy
import sklearn
import numpy as np

from balance import basis
from cuda_task import trial
from datasets import load
from quality import SEEDS


def run():
    torch.set_num_threads(1)
    x, y, e, z, key = load("digits")
    t = time.perf_counter()
    basis("dual")
    basis("fresh")
    warm = torch.nn.Linear(8, 8)
    warm(x[:10]).sum().backward()
    torch.optim.AdamW(warm.parameters()).step()
    setup = time.perf_counter() - t
    records = []
    for seed in SEEDS:
        gen = torch.Generator().manual_seed(seed + 333)
        orders = [torch.randperm(len(x), generator=gen).split(256) for _ in range(18)]
        modes = [
            "white_dual",
            "dual",
            "white_fresh",
            "lif",
            "attention",
            "tanh",
            "white_dual_ridge",
        ]
        random.Random(seed).shuffle(modes)
        for mode in modes:
            records.append(trial("cpu", seed, mode, x, y, e, z, orders))
    return dict(
        dataset=key,
        train=len(y),
        eval=len(z),
        epochs=18,
        steps=18 * len(orders[0]),
        torch=str(torch.__version__),
        numpy=np.__version__,
        scipy=scipy.__version__,
        sklearn=sklearn.__version__,
        accelerator="cpu",
        setup=setup,
        results=records,
    )


if __name__ == "__main__":
    print(json.dumps(run(), indent=2, allow_nan=False))
