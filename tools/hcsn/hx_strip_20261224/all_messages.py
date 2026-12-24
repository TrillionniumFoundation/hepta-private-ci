"""Exhaust the eight-bit messages with a single shared tail and exact projected moments."""

import itertools
import json
from pathlib import Path
import time
import numpy as np
from scipy.linalg import hadamard

from spectrum import Modes, WINDOW
from long_grad import reference


def batched(messages, tail, amplitude):
    nlate = len(tail)
    n = 2 * nlate
    m = Modes(12)
    rest = reference(n, True)
    batch = len(messages)
    q = np.zeros((batch, 2))
    b = np.zeros(batch)
    ages = np.zeros((batch, 1))
    prev = weights = np.ones_like(ages)
    starts = prev * 0.2
    modes = np.zeros((batch, len(m.k)))
    equity = np.zeros_like(modes)
    pole = np.zeros_like(b)
    error = 0.0
    for t in range(n):
        value = messages[:, t // 256] * amplitude if t < nlate else tail[t - nlate]
        step = 0.1 * (1 + 0.7 * np.tanh(value + 4 * b))
        ages += step[:, None]
        a, c, p = np.moveaxis(m.op.fields(ages, starts), -1, 0)
        factor = np.exp(-m.lam * step[:, None])
        fire = (weights * (prev - a)).sum(1) + (modes * (1 - factor)).sum(1)
        modes *= factor
        equity *= factor * np.exp(-m.rate * step[:, None])
        pole *= np.exp((m.growth - m.rate) * step)
        R = q.sum(1) + fire
        active = (weights * a).sum(1) + modes.sum(1)
        error = max(error, float(abs(R + active - 1).max()))
        call = (weights * np.exp(-m.rate * ages) * c).sum(1) + equity @ m.call + pole
        put = (weights * p).sum(1) + modes @ m.put + R
        C, P = rest[t]
        b = 0.35 * b + 0.08775 * np.tanh(8 * (call - C) + 6 * (put - P))
        release = q[:, 0].copy()
        q[:, 0] = q[:, 1]
        q[:, 1] = fire
        k = 0
        if ages.shape[1] == WINDOW:
            age = ages[:, 0]
            v, w = m.start(age, starts[:, 0])
            v *= (weights[:, 0] * a[:, 0] / v.sum(1))[:, None]
            modes += v
            equity += v * np.exp(-m.rate * age[:, None])
            pole += weights[:, 0] * np.exp(-m.rate * age) * w
            k = 1

        def advance(old, new):
            return np.column_stack((old[:, k:], new))

        ages = advance(ages, np.zeros_like(b))
        weights = advance(weights, release)
        starts = advance(starts, 0.2 - b)
        prev = advance(a, np.ones_like(b))
        if t % 512 == 511:
            print("completed", t + 1, flush=True)
    if not np.isfinite(b).all() or error > 1e-9:
        raise ArithmeticError("invalid mass")
    return b, error


def run():
    ref = json.loads(Path("carriers.json").read_text())
    H = hadamard(16).astype(float)[:, 1:9]
    response = np.array(ref["response"])
    rng = np.random.default_rng(1517)
    first = rng.choice([-1, 1], 8)
    assert list(first) == ref["bits"]
    tail = rng.normal(0, 0.35, 2048)
    words = np.array(list(itertools.product([-1, 1], repeat=8)))
    t = time.process_time()
    y, err = batched(words, tail, 0.025)
    cpu = time.process_time() - t
    # Elementwise multiplication by a sign mask permutes the full dictionary.
    idx = ((words[:, None, :] * H[None, :, :] > 0) @ (2 ** np.arange(7, -1, -1))).astype(int)
    assert all(len(np.unique(a)) == 256 for a in idx.T)
    coded = y[idx]
    expected = np.array(ref["trials"][1]["output"])
    delta = float(abs(coded[np.all(words == first, 1)][0] - expected).max())
    if delta > 1e-11:
        raise ArithmeticError(delta)
    rows = []
    for bits in [0, 6, 8, 10, 12, 16, 24]:
        levels = coded
        if bits:
            quant = 0.135 / (2 ** (bits - 1) - 1)
            levels = np.rint(coded / quant) * quant
        z = levels @ H / (16 * response)
        ok = np.sign(z) == words
        # For uniformly distributed messages, one correct decoding per distinct
        # received vector is the optimal possible number using a full lookup table.
        rows.append(
            dict(
                bits=bits,
                exact=int(ok.all(1).sum()),
                bit_errors=int((~ok).sum()),
                unique_codes=len(np.unique(levels, axis=0)),
                identical_cells_upper=len(np.unique(levels[:, 0])),
                max_error=float(abs(z - 0.025 * words).max()),
            )
        )
    return dict(cpu=cpu, mass_error=err, reference_error=delta, rows=rows, outputs=y.tolist())


if __name__ == "__main__":
    import sys

    Path(sys.argv[1]).write_text(json.dumps(run(), indent=2, allow_nan=False) + "\n")
