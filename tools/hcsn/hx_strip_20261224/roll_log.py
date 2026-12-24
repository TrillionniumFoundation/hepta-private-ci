"""Same training and splits as roll_har. Only the final scale statistic changes."""

import argparse
import json
from pathlib import Path
import random
import torch

from roll_har import Encoder, SEEDS, load, trial
from roll_native import binary, parameters

ARMS = ("roll", "tanh", "lif", "transformer")


def log_pool(x):
    z = x.unflatten(1, (4, 32))
    return torch.cat((z.mean(2), 0.5 * (z.var(2, correction=0) + 1e-6).log()), -1).flatten(1)


class LogEncoder(Encoder):
    reduce = staticmethod(log_pool)


def repeat(seed):
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    train, val, test, key = load()
    binary()
    for mode in ARMS[:-1]:
        parameters(mode)
    warm = LogEncoder("transformer")
    warm(train[0][:16]).sum().backward()
    torch.optim.AdamW(warm.parameters()).step()
    arms = list(ARMS)
    random.Random(seed).shuffle(arms)
    result = {arm: trial(seed, arm, (train, val, test), LogEncoder) for arm in arms}
    return dict(seed=seed, source=key, arms=result)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("seed", type=int, choices=SEEDS)
    args = p.parse_args()
    Path(f"roll_log_{args.seed}.json").write_text(
        json.dumps(repeat(args.seed), allow_nan=False) + "\n"
    )
