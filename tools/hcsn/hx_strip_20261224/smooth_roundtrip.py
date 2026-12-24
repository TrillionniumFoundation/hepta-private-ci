"""Recover drives from independently evaluated quadratic B-spline boundary messages."""

import itertools
import json
import numpy as np
import torch

from cohort import SmoothTable, evolve
from inverse import Inverse, stats
from invert_proof import verify


def run():
    torch.set_num_threads(1)
    bounds = verify(True)
    rng = np.random.default_rng(1741)
    f = SmoothTable()
    inv = Inverse(quadratic=True)
    rows = []
    for p in [1, 2, 4, 6]:
        d = p * np.concatenate(
            (rng.uniform(-1, 1, (768, 8)), np.array(list(itertools.product([-1.0, 1.0], repeat=8))))
        )
        b = evolve(f, torch.tensor(d)[:, :, None])[0].squeeze(2).numpy()
        v, ok = inv.decode(b)
        record = stats(d, v, ok)
        if not ok.all() or record["max"] > 2e-5:
            raise ArithmeticError(record)
        recoded = evolve(f, torch.tensor(v)[:, :, None])[0].squeeze(2).numpy()
        rows.append(dict(limit=p, forward_max=float(abs(b - recoded).max()), **record))
    return dict(table=bounds["table"], rows=rows)


if __name__ == "__main__":
    print(json.dumps(run(), indent=2, allow_nan=False))
