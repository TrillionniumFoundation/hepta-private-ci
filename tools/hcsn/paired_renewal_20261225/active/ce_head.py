"""Multinomial fixed-design majorization, explicit gradient and strong convexity gap."""

import math
import torch
from torch.nn import functional as F

LAMBDA = 0.01
TOLERANCE = 1e-6
MAX_STEPS = 192


def data(x, y):
    return F.pad(x, (0, 1), value=1.0), F.one_hot(y, 20).to(x)


def values(A, Y, W):
    lp = (A @ W).log_softmax(1)
    f = -(Y * lp).sum() / len(A) + 0.5 * LAMBDA * W.square().sum()
    g = A.T @ (lp.exp() - Y) / len(A) + LAMBDA * W
    return f, g


def residual(g):
    return 0.5 * float(g.square().sum()) / LAMBDA


def metric(A):
    H = 0.5 * A.T @ A / len(A)
    H.diagonal().add_(LAMBDA)
    kappa = float(torch.linalg.eigvalsh(H)[-1]) / LAMBDA
    return torch.linalg.cholesky(H), kappa


def update(A, Y, L, X):
    f, g = values(A, Y, X)
    d = torch.cholesky_solve(g, L)
    nxt = X - d
    pred = f - 0.5 * (g * d).sum()
    return nxt, pred


@torch.no_grad()
def solve(x, y, accelerated):
    from time import process_time, perf_counter

    cpu = process_time()
    wall = perf_counter()
    A, Y = data(x, y)
    L, kappa = metric(A)
    beta = (math.sqrt(kappa) - 1) / (math.sqrt(kappa) + 1) if accelerated else 0.0
    W = x.new_zeros((A.size(1), Y.size(1)))
    prev = W
    f, g = values(A, Y, W)
    info = []
    maxerr = 0.0
    rejected = 0
    for i in range(1, MAX_STEPS + 1):
        restart = False
        if accelerated and i > 1:
            step, pred = update(A, Y, L, W + beta * (W - prev))
            next_f, next_g = values(A, Y, step)
            err = float(next_f - pred)
            maxerr = max(maxerr, err)
            restart = next_f > f
        if not accelerated or i == 1 or restart:
            rejected += int(restart)
            d = torch.cholesky_solve(g, L)
            step = W - d
            pred = f - 0.5 * (g * d).sum()
            next_f, next_g = values(A, Y, step)
        maxerr = max(maxerr, float(next_f - pred))
        assert next_f <= f + 1.0e-12 and maxerr < 1.0e-10
        prev, W, f, g = W, step, next_f, next_g
        gap = residual(g)
        cost = process_time() - cpu
        elapsed = perf_counter() - wall
        info.append([float(f), gap, cost, elapsed, int(restart)])
        if i % 8 == 0 and gap <= TOLERANCE:
            break
    return (W[:-1], W[-1]), dict(
        kappa=kappa,
        beta=beta,
        steps=i,
        gap=gap,
        converged=gap <= TOLERANCE,
        restarts=rejected,
        excess=maxerr,
        history=info,
    )


def adam(x, y, seed):
    W = x.new_zeros((x.size(1), 20), requires_grad=True)
    b = x.new_zeros(20, requires_grad=True)
    opt = torch.optim.Adam([W, b], lr=0.03)
    for i in torch.randint(
        len(y), (40, 256), generator=torch.Generator().manual_seed(seed + 2017)
    ):
        opt.zero_grad(set_to_none=True)
        loss = F.cross_entropy(x[i] @ W + b, y[i]) + 0.5 * LAMBDA * (
            W.square().sum() + b.square().sum()
        )
        loss.backward()
        opt.step()
    return W.detach(), b.detach()


def check_small():
    from scipy.optimize import minimize
    import numpy as np

    tested = []
    rng = torch.Generator().manual_seed(74991)
    for n, d in [(56, 3), (125, 9), (100, 13)]:
        x = torch.randn(n, d, generator=rng)
        y = torch.randint(20, (n,), generator=rng)
        A, Y = data(x, y)
        seed = torch.randn(d + 1, 20, generator=rng, requires_grad=True)
        val = F.cross_entropy(A @ seed, y) + 0.5 * LAMBDA * seed.square().sum()
        g = torch.autograd.grad(val, seed)[0]
        manual, q = values(A, Y, seed.detach())
        err = float((g - q).abs().max())
        assert err < 1.0e-10 and abs(float(manual - val.detach())) < 1.0e-10

        def ref(a):
            w = torch.tensor(a.reshape(d + 1, 20), requires_grad=True)
            obj = F.cross_entropy(A @ w, y) + 0.5 * LAMBDA * w.square().sum()
            return float(obj.detach()), torch.autograd.grad(obj, w)[0].numpy().ravel()

        res = minimize(
            ref,
            np.zeros((d + 1) * 20),
            method="L-BFGS-B",
            jac=True,
            options={"ftol": 1.0e-15, "gtol": 1.0e-11, "maxiter": 600},
        )
        assert res.success
        rows = []
        for flag in (False, True):
            w, info = solve(x, y, flag)
            u, b = w
            delta = ref(torch.cat([u, b[None]]).numpy().ravel())[0] - float(res.fun)
            assert -1.0e-10 < delta <= info["gap"] + 1.0e-10
            rows.append([delta, info["gap"], info["steps"]])
        tested.append(dict(n=n, d=d, gradient=err, solutions=rows))
    return tested


if __name__ == "__main__":
    torch.set_default_dtype(torch.float64)
    torch.set_num_threads(1)
    print(check_small())
