"""Eleven cells on new examples. Reuse the nine earlier cells on old examples."""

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
import analog_paths as old
import gain_paths as more


def samples(case):
    if case == 0:
        x, _, t = old.samples()
        return x, t
    if case in (1, 2):
        return more.samples(case - 1)
    assert case in (3, 4)
    rng = np.random.default_rng(910231 + case)
    x = rng.uniform(-0.2, 0.2, (64, 8))
    c = rng.uniform(-1.5, 1.5, (64, 4))
    noise = rng.normal(0, 0.55, (64, 2048))
    if case == 3:
        drift = c.repeat(512, axis=1)
    else:
        drift = c[:, :1].repeat(2048, axis=1)
        drift[:, 1792:] *= -1
    return x, drift + noise


def inputs(index):
    case = (0, 1, 2, 3, 3, 4, 4)[index]
    x, t = samples(case)
    if case >= 3:
        j = (index - 3) % 2
        sl = slice(j * 32, (j + 1) * 32)
        x, t = x[sl], t[sl]
    probes = np.broadcast_to(np.array([0.1, -0.1])[None, :, None], (len(x), 2, 8))
    raw = probes if case < 3 else np.concatenate([x[:, None, :] * FLIPS[None], probes], axis=1)
    return raw, t


def compute(index):
    raw, t = inputs(index)
    blocks = raw.reshape(-1, 8)
    suffix = np.repeat(t, raw.shape[1], axis=0)
    start = time.process_time()
    y, err = batched(blocks, suffix.T, 1.0)
    elapsed = time.process_time() - start
    compare = []
    for i in (0, 11, len(blocks) - 1):
        d = np.r_[np.repeat(blocks[i], BLOCK), suffix[i]]
        compare.append(float(abs(y[i] - forward(d).boundary[-1])))
    assert max(compare) < 1e-11 and err < 1e-9 and np.max(abs(y)) <= 0.135
    return dict(
        index=index,
        compare=compare,
        error=err,
        cpu=elapsed,
        inputs=[sha256(z.tobytes()).hexdigest() for z in (raw, t)],
        values=y.reshape(raw.shape[:2]).tolist(),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("index", type=int, choices=range(7))
    p.add_argument("folder", type=Path)
    a = p.parse_args()
    result = compute(a.index)
    with (a.folder / f"pilot_{a.index}.json").open("x") as f:
        print(json.dumps(result, allow_nan=False, separators=(",", ":")), file=f)
