"""Round every surviving pressure up/down for first-exit comparison chains.

These use the fast inverse checked against the exact formula. The underlying path
inequalities are analytic. Floating-point evaluation of the bounds is numerical.
"""

import json
import time
from pathlib import Path
import numpy as np
from scipy.special import ndtr
import torch
from first_exit import invert_rows, prepare
from fit_quotes import coefficients
from noise_gpu import GAINS, SIGMAS, CHECKPOINTS, CENTER_DRIVE


def distribution(u, v, side, sigma, ceil):
    # ceil: CDF of the rounded state through edge r is P(z' <= r).
    # floor: CDF of the rounded state through edge r is P(z' < r+h).
    # Saturation creates atoms at v = 0, 1 that must follow the same convention.
    cdf = ndtr(side * (u - CENTER_DRIVE) / sigma)
    if side == 1:
        empty = v < 0 if ceil else v <= 0
        full = v >= 1 if ceil else v > 1
    else:
        empty = v > 1 if ceil else v >= 1
        full = v <= 0 if ceil else v < 0
    cdf = np.where(empty, 0.0, np.where(full, 1.0, cdf))
    if not ceil:
        cdf = np.column_stack([cdf[:, 1:], np.ones(len(v))])
    pmf = np.diff(cdf, axis=1)
    if pmf.min() < -1e-12 or np.max(np.abs(pmf.sum(1) + cdf[:, 0] - 1)) > 1.0e-12:
        raise ArithmeticError("kernel")
    return np.maximum(pmf, 0.0)


def failure(matrix):
    trans = matrix[:-1]
    # f(n) = 1-P^n 1, with nonnegative recurrence to reduce cancellation.
    # Missing mass is first-step exit. Double the time via f(2n)=f(n)+P^n f(n).
    lost = np.maximum(0.0, 1 - matrix.sum(axis=1))
    cur = lost[:-1]
    powers = []
    for j in range((max(CHECKPOINTS) - 1).bit_length()):
        powers.append((trans, cur))
        if 2 ** (j + 1) < max(CHECKPOINTS):
            cur = cur + trans @ cur
            trans = trans @ trans
    results = []
    for n in CHECKPOINTS:
        pi = matrix[-1]
        value = lost[-1]
        for j, (T, f) in enumerate(powers):
            if (n - 1) >> j & 1:
                value += pi @ f
                pi = pi @ T
        results.append(float(value))
    a = np.array(results)
    if np.max(a) > 1 + 1e-10 or min(np.diff(a)) < -1e-10:
        raise ArithmeticError("powers")
    return a.clip(0, 1).tolist()


def run(grids):
    torch.set_num_threads(1)
    start = time.perf_counter()
    C = coefficients()[1].numpy()
    initial = prepare(GAINS)
    res = json.loads(Path("first_exit.json").read_text())
    mid = {
        (r["cells"], r["gain"], r["sigma"], r["side"]): np.array(r["exits"])
        for r in res["records"]
    }
    previous = {}
    out = []
    for count in grids:
        if count & (count - 1):
            raise ValueError("dyadic only")
        edges = np.arange(count + 1) / count
        for i, k in enumerate(GAINS):
            for p, s in enumerate([-1, 1]):
                u, v, err = invert_rows(
                    np.r_[edges[1:], s * initial[i, p]], edges, k, s, C
                )
                for sigma in SIGMAS:
                    low = np.array(failure(distribution(u, v, s, sigma, True)))
                    high = np.array(failure(distribution(u, v, s, sigma, False)))
                    key = (k, sigma, s)
                    prior = previous.get(key, (0, 1))
                    if (high > prior[1] + 1.0e-9).any() or (
                        low < prior[0] - 1.0e-9
                    ).any():
                        raise ArithmeticError("refinement")
                    point = mid.get((count, *key), 0.5 * (low + high))
                    if (low > point + 1.0e-9).any() or (high < point - 1.0e-9).any():
                        raise ArithmeticError("sandwich")
                    previous[key] = low, high
                    out.append(
                        dict(
                            cells=count,
                            gain=k,
                            side=s,
                            sigma=sigma,
                            low=low.tolist(),
                            high=high.tolist(),
                            inverse_error=err,
                        )
                    )
        print(
            count,
            max(max(b - a) for a, b in previous.values()),
            round(time.perf_counter() - start, 3),
            flush=True,
        )
    return dict(frames=CHECKPOINTS, records=out, seconds=time.perf_counter() - start)


if __name__ == "__main__":
    Path("sandwich.json").write_text(
        json.dumps(run([64, 128, 256, 512]), allow_nan=False, separators=(",", ":"))
        + "\n"
    )
