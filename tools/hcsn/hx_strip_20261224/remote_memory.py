"""Compare early-input to later-output singular values on a 4,096-frame stream."""

import json
import numpy as np
from long_grad import forward, vjp


def analyze(J):
    U, s, V = np.linalg.svd(J, full_matrices=False)
    energy = s**2 / (s @ s)
    return dict(
        peak=float(s[0]),
        stable_rank=float(1 / energy[0]),
        first_share=float(energy[0]),
        first_8=s[:8].tolist(),
        above={str(p): int((s > s[0] * p).sum()) for p in (0.1, 0.01, 0.001, 1e-6)},
        # Worst-case Euclidean rounding of these scalar boundary observations.
        # Sufficient amplitude for the linear response to exceed twice the error ball.
        rounded={
            str(b): int((0.1 * s > np.sqrt(len(J)) * 0.135 / (2 ** (b - 1) - 1)).sum())
            for b in (16, 24, 30)
        },
    )


def run():
    n = 4096
    cut = 2048
    d = np.random.default_rng(7331).normal(0, 0.6, n)
    tape = forward(d)
    ids = np.r_[np.arange(n - 32, n), np.arange(cut + 63, n, 64), np.arange(cut, cut + 32)]
    q = np.zeros((n, len(ids)))
    q[ids, np.arange(len(ids))] = 1.0
    derivatives = vjp(tape, q)
    J = derivatives[:cut].T
    out = {}
    for i, name in enumerate(("last", "spread", "early")):
        out[name] = analyze(J[32 * i : 32 * i + 32])
    out["recent"] = analyze(derivatives[cut:, :32].T)
    # Unit directions at two far-history singular modes; independent perturbation
    # of the complete nonlinear recurrence, including all projection transitions.
    matrix = J[:32]
    _, s, V = np.linalg.svd(matrix, full_matrices=False)
    tests = []
    for i in (0, 1, 4):
        axis = np.r_[V[i], np.zeros(n - cut)]
        y = forward(d + 1j * 1e-20 * axis).boundary[-32:].imag / 1e-20
        err = float(abs(y - matrix @ V[i]).max())
        trial = forward(d + 0.1 * axis).boundary[-32:] - tape.boundary[-32:]
        if err > 1e-12:
            raise ArithmeticError(err)
        tests.append(
            dict(
                mode=i + 1,
                error=err,
                expected=float(0.1 * s[i]),
                observed=float(np.linalg.norm(trial)),
            )
        )
    return dict(rows=out, checks=tests)


if __name__ == "__main__":
    print(json.dumps(run(), indent=2, allow_nan=False))
