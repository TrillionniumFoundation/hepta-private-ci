"""Two new frozen trials with unseen constant and sign-reversed nuisance drifts."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import time
import numpy as np
from all_messages import batched
from long_grad import forward
from flip_eval import FLIPS
from carrier_paths import BLOCK


def samples(case):
    assert case in (0, 1)
    rng = np.random.default_rng(910232 + case)
    x = rng.uniform(-0.2, 0.2, (64, 8))
    offset = rng.uniform(-1.5, 1.5, 64)
    noise = rng.normal(0, 0.55, (64, 2048))
    direction = np.ones(2048)
    if case:
        direction[1024:] = -1
    return x, noise + offset[:, None] * direction


def compute(index):
    case, grp = divmod(index, 2)
    sl = slice(grp * 32, (grp + 1) * 32)
    x, t = samples(case)
    blocks = (x[sl, None] * FLIPS[None]).reshape(-1, 8)
    suffix = np.repeat(t[sl], len(FLIPS), 0)
    start = time.process_time()
    y, err = batched(blocks, suffix.T, 1.0)
    elapsed = time.process_time() - start
    compare = []
    for i in (0, 10, 287):
        d = np.r_[np.repeat(blocks[i], BLOCK), suffix[i]]
        compare.append(float(abs(y[i] - forward(d).boundary[-1])))
    assert max(compare) < 1e-11 and err < 1e-9 and np.max(abs(y)) <= 0.135
    return dict(
        index=index,
        compare=compare,
        error=err,
        cpu=elapsed,
        inputs=[sha256(z[sl].tobytes()).hexdigest() for z in (x, t)],
        values=y.reshape(32, len(FLIPS)).tolist(),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("index", type=int, choices=range(4))
    p.add_argument("folder", type=Path)
    a = p.parse_args()
    result = compute(a.index)
    with (a.folder / f"gain_{a.index}.json").open("x") as f:
        print(json.dumps(result, allow_nan=False, separators=(",", ":")), file=f)
