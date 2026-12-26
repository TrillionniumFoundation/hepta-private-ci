"""KL(P || Q) minimizer under a prescribed top-one log probability margin."""

import math
import json
import numpy as np
import torch

MARGIN = 0.251


def project(z, y, m=MARGIN, *, full=False):
    """Rows share a target column. Use max-shifted weights, without taking log of p_y."""
    if z.ndim != 2 or z.shape[1] < 2 or not (0 <= y < z.shape[1]) or not (0 <= m <= 50):
        raise ValueError("invalid target or margin")
    if z.dtype != torch.float64 or not torch.isfinite(z).all():
        raise ValueError("expected finite double precision scores")
    c = math.exp(m)
    norm = z.amax(1, keepdim=True)
    centered = z - norm
    w = centered.exp()
    target = w[:, y : y + 1].clone()
    w[:, y] = 0.0
    if full:
        top = w.sort(1, descending=True).values[:, :-1]
    else:
        # tau >= (w_y+max_other)/(1+c). Small roundoff cushion includes all ties.
        floor = (w.amax(1, keepdim=True) + target) * (0.999999999 / (1 + c))
        n = max(1, min(z.size(1) - 1, int((w >= floor).sum(1).max())))
        top = w.topk(n, dim=1).values
    ratio = (top.cumsum(1) + target) / (
        torch.arange(1, 1 + top.size(1), device=z.device, dtype=z.dtype) + c
    )
    cutoff = torch.maximum(target / c, ratio.amax(1, keepdim=True))
    cap = cutoff.log()
    out = torch.minimum(centered, cap)
    out[:, y : y + 1] = cap + m
    # Preserve exact logits on an already feasible row.
    other = centered.clone()
    other[:, y] = -torch.inf
    ok = centered[:, y : y + 1] - other.amax(1, keepdim=True) >= m
    return torch.where(ok, z, out + norm), cap + norm, top.size(1)


def one_score(z, y, m=MARGIN):
    out = z.clone()
    out[:, y] = -torch.inf
    out[:, y] = torch.maximum(z[:, y], out.amax(1) + m)
    return out


def compare(z, out, y):
    lp = z.log_softmax(1)
    p = lp.exp()
    lq = out.log_softmax(1)
    q = lq.exp()
    diff = q - p
    other = out.clone()
    other[:, y] = -torch.inf
    return torch.stack(
        [
            (p * (lp - lq)).sum(1),
            diff.abs().amax(1),
            diff.abs().sum(1) / 2,
            out[:, y] - other.amax(1),
            q[:, y],
            diff[:, y],
        ],
        1,
    )


def residual(z, out, y, cap, m=MARGIN):
    # KKT in probability coordinates scaled by tau, no division by tiny tail probabilities.
    other = z.clone()
    other[:, y] = -torch.inf
    log_scale = z.logsumexp(1, keepdim=True)
    mass = (other - log_scale).exp()
    tau = (cap - log_scale).exp()
    loss = (mass - tau).clamp_min(0).sum(1)
    gain = (out[:, y] - log_scale[:, 0]).exp() - (z[:, y] - log_scale[:, 0]).exp()
    expected = torch.minimum(other, cap)
    expected[:, y] = cap[:, 0] + m
    return torch.stack(
        [
            (log_scale - out.logsumexp(1, keepdim=True)).flatten().abs(),
            (gain - loss).abs(),
            (out - expected).abs().amax(1),
        ],
        1,
    )


def reference():
    from scipy.optimize import minimize

    torch.set_num_threads(1)
    rng = np.random.default_rng(1717)
    maxdiff = np.zeros(3)
    count = 0
    for n in [2, 3, 5, 8, 13]:
        for m in [0.0, MARGIN, 1.25]:
            for i in range(5):
                y = (i + 1) % n
                x = rng.uniform(-2, 2, n) if i else np.zeros(n)
                z = torch.tensor(x)[None]
                out, cap, _ = project(z, y, m)
                assert torch.allclose(
                    out, project(z, y, m, full=True)[0], atol=2e-14, rtol=0
                )
                p = z.softmax(1).numpy()[0]
                a = np.delete(-np.eye(n) * math.exp(m), y, axis=0)
                a[:, y] = 1.0
                initial = np.ones(n)
                initial[y] = 2 * math.exp(m)
                initial /= initial.sum()

                def obj(q):
                    return p @ (np.log(p) - np.log(q))

                res = minimize(
                    obj,
                    initial,
                    jac=lambda q: -p / q,
                    method="SLSQP",
                    constraints=[
                        dict(
                            type="eq",
                            fun=lambda q: q.sum() - 1.0,
                            jac=lambda q: np.ones(n),
                        ),
                        dict(type="ineq", fun=lambda q: a @ q, jac=lambda q: a),
                    ],
                    bounds=[(1e-12, 1.0)] * n,
                    options=dict(ftol=1e-13, maxiter=600),
                )
                assert res.success
                q = out.softmax(1).numpy()[0]
                err = [
                    np.max(np.abs(q - res.x)),
                    abs(res.fun - obj(q)),
                    float(residual(z, out, y, cap, m).max()),
                ]
                maxdiff = np.maximum(maxdiff, err)
                count += 1
    assert (maxdiff < [1e-6, 1e-9, 1e-11]).all()
    z = torch.tensor(
        [
            [-10000.0, 1.0, 1.0, 1.0],
            [0.0, -1000.0, -1001.0, -1002.0],
            [-30000.0, -30000.0, -30000.0, -30000.0],
            [0.251, 0.0, -1.0, -1.0],
            [0.0, 500.0, -5000.0, 500.0],
        ],
        dtype=torch.float64,
    )
    out, cap, _ = project(z, 0)
    alt = project(z, 0, full=True)[0]
    errs = residual(z, out, 0, cap)
    assert (errs < 1e-10).all() and torch.equal(alt, out)
    assert torch.equal(z[1], out[1]) and torch.equal(z[3], out[3])
    assert (compare(z, out, 0)[:, 3] >= MARGIN - 1e-10).all()
    return dict(
        scipy_slsqp=count,
        max_probability_error=maxdiff[0],
        max_objective_error=maxdiff[1],
        max_stationarity=maxdiff[2],
        extremes=len(z),
        extreme_residual=float(errs.max()),
    )


if __name__ == "__main__":
    print(json.dumps(reference(), allow_nan=False))
