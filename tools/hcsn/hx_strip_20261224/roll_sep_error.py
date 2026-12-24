"""Measure the separable covariance approximation independently of model fitting time."""

import numpy as np
import torch
from roll_fast_bits import Clock
import roll_fisher as field
import roll_bits as rb
import roll_weak as wk
from write_bipolar import features
from roll_decision import save


def assess(a, truth, path):
    pair = [v[:168] for v in a]
    if path == "bipolar":
        pair = features(pair)
    (u, v), _ = field.prepare(*pair)
    op = Clock(u, v)
    z = field.design(u, v)
    f, _ = field.stats(z)
    x, y = wk.labels(truth, rb.SEEDS[0])
    l, r, c = op.sep(x, y)
    k = op.n**2 / ((op.n - 1) * op.t)
    approx = k * np.kron(l, r)
    assert abs(np.trace(f) - op.trace()) < 1e-9
    fro = float(np.linalg.norm(approx - f) / np.linalg.norm(f))
    cos = float((f * approx).sum() / (np.linalg.norm(f) * np.linalg.norm(approx)))
    # Separate cross-time terms from same-time, within-group heterogeneity.
    same = np.zeros_like(f)
    block = len(u)
    for j in range(op.t):
        m = field.design(u[:, :, j : j + 1], v[:, :, j : j + 1])
        dim = m.shape[-1]
        q = m.reshape(-1, dim)
        same += q.T @ q / ((op.n - 1) * block * op.t**2)
    assert np.isfinite(same).all()

    def relative(mat):
        return float(np.linalg.norm(mat) / np.linalg.norm(f))

    info = dict(
        trace=float(np.trace(f)),
        approx=float(np.trace(approx)),
        relative=fro,
        cosine=cos,
        temporal=relative(f - same),
        within=relative(same - approx),
        norm_optimal=float((f * approx).sum() / (approx**2).sum()),
    )
    # Solve with an identical scalar ridge to isolate the different quadratic metrics.
    rows = []
    for seed in rb.SEEDS:
        x, y = wk.labels(truth, seed)
        c = op.marginal(x, y)
        for scale in (0.3, 3.0, 30.0):
            lam = scale * f.trace() / len(c)
            a0, _ = field.quadratic(f, c, lam)
            a1, _ = field.quadratic(approx, c, lam)
            e = a0 - a1
            # Extra objective cost in units of the exact quadratic improvement.
            ratio = float((e @ (f @ e) + lam * (e @ e)) / (a0 @ c))
            assert ratio >= 0
            rows.append(
                dict(
                    seed=seed,
                    scale=scale,
                    relative=ratio,
                    cosine=float((a0 @ a1) / (np.linalg.norm(a0) * np.linalg.norm(a1))),
                )
            )
    print(
        path,
        info,
        [
            (s, float(np.mean([z["relative"] for z in rows if z["scale"] == s])))
            for s in (0.3, 3.0, 30.0)
        ],
        flush=True,
    )
    return dict(info=info, rows=rows)


if __name__ == "__main__":
    torch.set_num_threads(1)
    x, y, _, _ = rb.material()
    save("sep_error", {name: assess(x, y[:168], name) for name in wk.PATHS})
