"""Orthogonal input modulation across parallel cells. A local memory test, no task labels."""

import json
import numpy as np
from scipy.linalg import hadamard

from long_grad import forward, vjp


def run():
    n = 4096
    cut = n // 2
    m = 8
    q = np.zeros(n)
    q[-1] = 1.0
    base = forward(np.zeros(n))
    g = vjp(base, q)
    # Eight balanced carriers from sixteen streams, with room to remove common late drive.
    H = hadamard(2 * m).astype(float)[:, 1 : m + 1]
    groups = np.repeat(np.arange(m), cut // m)
    channels = H[:, groups] * g[:cut]
    norms = np.linalg.norm(g[:cut].reshape(m, -1), axis=1)
    singular = np.linalg.svd(channels, compute_uv=False)
    expected = np.sort(np.sqrt(2 * m) * norms)[::-1]
    if not np.allclose(singular[:m], expected, rtol=1e-10, atol=1e-13):
        raise ArithmeticError(singular)
    rng = np.random.default_rng(1517)
    # Test block-constant, signed inputs, not aligned with any computed gradient vector.
    bits = rng.choice([-1, 1], m)
    response = g[:cut].reshape(m, -1).sum(1)
    trials = []
    # Nonzero continuation is identical across cells. Only early modulation differs.
    late = rng.normal(0.0, 0.35, n - cut)
    for strength, noise in [(0.025, 0), (0.025, 1), (0.125, 1)]:
        inputs = np.hstack(
            (
                strength * bits[groups] * H[:, groups],
                np.broadcast_to(late * noise, (2 * m, n - cut)),
            )
        )
        y = np.array([forward(a).boundary[-1] for a in inputs])
        rows = []
        for bitsize in [0, 12, 16, 24]:
            obs = y
            if bitsize:
                step = 0.135 / (2 ** (bitsize - 1) - 1)
                obs = np.rint(y / step) * step
            est = (H.T @ obs) / (2 * m * response)
            rows.append(
                dict(
                    precision=bitsize,
                    correct=int((np.sign(est) == bits).sum()),
                    max_error=float(abs(est - strength * bits).max()),
                    est=est.tolist(),
                )
            )
        trials.append(dict(strength=strength, late=bool(noise), output=y.tolist(), rows=rows))
    return dict(
        singular=singular.tolist(),
        norms=norms.tolist(),
        bits=bits.tolist(),
        response=response.tolist(),
        trials=trials,
    )


if __name__ == "__main__":
    print(json.dumps(run(), indent=2, allow_nan=False))
