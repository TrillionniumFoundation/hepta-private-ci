"""Separate the contribution of orthogonal time masks from scalar delayed memory."""

import json
from pathlib import Path
import numpy as np
from scipy.linalg import hadamard
from scipy.spatial.distance import pdist
from carrier_paths import WORDS, ALL, SIZE, BLOCK, DELAYS

H = hadamard(8).astype(float)
BITS = (0, 8, 12, 16, 24)


def positions(masks):
    ix = (WORDS[:, None, :] * masks[None, :, :] < 0) @ (1 << np.arange(8))
    assert np.all(np.sort(ix, axis=0) == ALL[:, None])
    return ix


def fmt(A):
    singular = np.linalg.svd(A, compute_uv=False)
    return dict(
        values=singular.tolist(),
        stable=float(singular @ singular / singular[0] ** 2),
        effective=int((singular > singular[0] * 1e-6).sum()),
    )


def confidence(values, linear, amplitude):
    """Use exact column conventions. No target labels enter the Jacobian inversion."""
    assert np.max(abs(values)) <= 0.135
    keep = np.prod(WORDS, axis=1) == 1
    sign = WORDS[keep]
    result = []
    inverse = np.linalg.pinv(linear, rcond=1e-12)
    for bits in BITS:
        y = values
        if bits:
            unit = 0.135 / (2 ** (bits - 1) - 1)
            y = unit * np.rint(values / unit)
        fit = y[keep]
        center = fit.mean(0)
        sd = max(float(fit.std()), 1e-50)
        z = (fit - center) / sd
        learned = np.linalg.solve(
            z.T @ z / len(fit) + 0.005 * np.eye(z.shape[1]), z.T @ sign / len(fit)
        )
        pred = ((y[~keep] - center) / sd) @ learned

        # Treat numerical near-zeros as ties for both decoders.
        def report(e, w):
            correct = e * w > 1e-12
            return [int(correct.all(1).sum()), int(correct.sum())]

        raw = y @ inverse.T / amplitude
        result.append(
            dict(
                bits=bits,
                unique=len(np.unique(y, axis=0)),
                distance=float(pdist(y).min()),
                inverse=report(raw, WORDS),
                held=report(pred, WORDS[~keep]),
            )
        )
    return dict(jacobian=fmt(linear), rows=result)


def elementary(rho, a):
    t = np.arange(2048)
    weight = 0.135 / 2048 if rho == 1 else 0.135 * (1 - rho) * rho ** (SIZE - 1 - t)
    coeff = np.broadcast_to(weight, (2048,)).reshape(8, BLOCK).sum(1)
    return np.tanh(a * WORDS) @ coeff, coeff


def analyze(results, jac, amp):
    rows = [v for v in results if v["amplitude"] == amp]
    assert [v["i"] for v in rows] == ALL.tolist()
    assert all(0 < v["activity"] < SIZE for v in rows)
    idx = positions(H)
    out = {}
    for key in ("last", "spread"):
        y = np.asarray([v[key] for v in rows])
        J = np.asarray(jac[key])
        assert np.isfinite(y).all()
        out[key] = confidence(y, J, amp)
    f = y[:, -1]
    g = J[-1]
    out["same"] = confidence(np.repeat(f[:, None], 8, axis=1), np.tile(g, (8, 1)), amp)
    out["coded"] = confidence(f[idx], H * g, amp)
    s = np.array(out["coded"]["jacobian"]["values"])
    assert np.max(abs(s - np.sort(np.sqrt(8) * abs(g))[::-1])) < 1e-13
    for kind, rho in (("integral", 1), ("slow", np.exp(-1 / SIZE)), ("fast", 0.99)):
        v, d = elementary(rho, amp)
        out[kind] = confidence(v[idx], H * d, amp)
    return out


def load():
    table = json.loads(Path("carrier_data.json").read_bytes())
    jac = json.loads(Path("carrier_deriv.json").read_bytes())
    assert max(jac["error"]) < 1e-10
    assert len(table) == 512
    return table, jac


if __name__ == "__main__":
    table, jac = load()
    results = [analyze(table, jac, a) for a in (0.2, 0.7)]
    print(json.dumps(results, separators=(",", ":"), allow_nan=False))
