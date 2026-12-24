"""Independent per-example suffixes. Only an example's own cells share future drive."""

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

MASK = np.vstack((FLIPS, np.eye(8), np.zeros(8)))


def samples():
    rng = np.random.default_rng(910231)
    values = rng.uniform(-0.2, 0.2, (128, 8))
    offset = rng.uniform(-1.5, 1.5, 128)
    suffix = offset[:, None] + rng.normal(0, 0.55, (128, 2048))
    return values, offset, suffix


def compute(index):
    X, _, T = samples()
    n = 16
    I = slice(index * n, (index + 1) * n)
    blocks = (X[I, None, :] * MASK[None, :, :]).reshape(-1, 8)
    suffix = np.repeat(T[I], len(MASK), axis=0)
    begin = time.process_time()
    y, err = batched(blocks, suffix.T, 1.0)
    end = time.process_time()
    compare = []
    for i in (0, 10, 35):
        d = np.r_[np.repeat(blocks[i], BLOCK), suffix[i]]
        compare.append(float(abs(y[i] - forward(d).boundary[-1])))
    assert max(compare) < 1e-11 and err < 1e-9 and np.max(abs(y)) <= 0.135
    return dict(
        index=index,
        compare=compare,
        error=err,
        cpu=end - begin,
        inputs=[sha256(v.tobytes()).hexdigest() for v in (X[I], T[I])],
        values=y.reshape(n, len(MASK)).tolist(),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("index", type=int, choices=range(8))
    p.add_argument("folder", type=Path)
    a = p.parse_args()
    result = compute(a.index)
    with (a.folder / f"analog_{a.index}.json").open("x") as f:
        print(json.dumps(result, allow_nan=False, separators=(",", ":")), file=f)
