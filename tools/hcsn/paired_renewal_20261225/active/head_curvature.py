"""Global comparison step for fixed-feature L-BFGS with two initial metrics."""

from time import process_time, perf_counter
import math
import numpy as np
import torch
from torch.nn import functional as F
from ce_head import LAMBDA, TOLERANCE, MAX_STEPS, data, values, residual, metric, update
from soft_record import encode

SOLVERS = ["momentum", "identity", "centered"]


def factor(A, C):
    H = (A.T @ A) / (len(A) * C)
    H.diagonal().add_(LAMBDA)
    return torch.linalg.cholesky(H)


def inner(x, y):
    return float((x * y).sum())


def direction(g, history, init):
    alphas = []
    q = g.clone()
    for s, y, den in reversed(history):
        alpha = inner(q, s) / den
        q.add_(y, alpha=-alpha)
        alphas.append(alpha)
    solve = lambda v: v if init is None else torch.cholesky_solve(v, init)
    z = solve(q)
    if history:
        _, y, den = history[-1]
        z.mul_(den / inner(y, solve(y)))
    for s, y, den in history:
        z.add_(s, alpha=alphas.pop() - inner(z, y) / den)
    return z


@torch.no_grad()
def solve(x, y, name):
    assert name in SOLVERS
    cpu, wall = process_time(), perf_counter()
    A, Y = data(x, y)
    L, kappa = metric(A)
    beta = (math.sqrt(kappa) - 1) / (math.sqrt(kappa) + 1)
    init = factor(A, Y.size(1)) if name == "centered" else None
    W = x.new_zeros((A.size(1), Y.size(1)))
    last = W
    f, g = values(A, Y, W)
    calls = 1
    history = []
    trace = []
    for i in range(1, MAX_STEPS + 1):
        fallback = False
        d = torch.cholesky_solve(g, L)
        guaranteed = inner(g, d) / 2
        step = 1.0
        if name == "momentum":
            if i > 1:
                candidate, pred = update(A, Y, L, W + beta * (W - last))
                nf, ng = values(A, Y, candidate)
                calls += 2
                assert nf <= pred + 1e-10
                fallback = bool(nf > f)
            use_plain = fallback or i == 1
        else:
            q = direction(g, history, init)
            slope = inner(q, g)
            assert slope > 0
            for trial in range(12):
                candidate = W - step * q
                nf, ng = values(A, Y, candidate)
                calls += 1
                if nf <= f - max(0.0001 * step * slope, guaranteed * 0.5):
                    break
                step *= 0.5
            else:
                fallback = True
            use_plain = fallback
        if use_plain:
            step = 1.0
            candidate = W - d
            nf, ng = values(A, Y, candidate)
            calls += 1
            assert nf <= f - guaranteed + 1e-10
        decrease = float(f - nf)
        assert decrease >= -1e-12
        if name != "momentum":
            assert decrease >= 0.5 * guaranteed - 1e-12
            s = candidate - W
            z = ng - g
            den = inner(z, s)
            assert den >= LAMBDA * inner(s, s) - 1e-12 and den > 0.0
            history.append((s, z, den))
            history = history[-10:]
        last, W, f, g = W, candidate, nf, ng
        gap = residual(g)
        trace.append(
            [
                float(f),
                gap,
                process_time() - cpu,
                perf_counter() - wall,
                int(fallback),
                calls,
                step,
                decrease,
                guaranteed,
            ]
        )
        if gap <= TOLERANCE:
            break
    return (W[:-1], W[-1]), dict(
        steps=i,
        gap=gap,
        converged=gap <= TOLERANCE,
        history=encode(np.array(trace, dtype="<f8")),
        calls=calls,
    )


def check_small():
    from scipy.optimize import minimize

    rng = torch.Generator().manual_seed(74991)
    tests = []
    for n, d in [(56, 3), (125, 9), (100, 13)]:
        x = torch.randn(n, d, generator=rng)
        y = torch.randint(20, (n,), generator=rng)
        A, Y = data(x, y)
        z = torch.zeros(d + 1, 20, requires_grad=True)
        v = torch.randn(z.shape, generator=rng)
        v -= v.mean(1, keepdim=True)

        def loss(w):
            return F.cross_entropy(A @ w, y) + 0.5 * LAMBDA * w.square().sum()

        L = factor(A, 20)
        exact = torch.autograd.functional.hvp(loss, z, v)[1]
        error = float((L @ (L.T @ v) - exact).abs().max())
        assert error < 1.0e-11

        def ref(a):
            w = torch.tensor(a.reshape(d + 1, 20), requires_grad=True)
            f = loss(w)
            return float(f.detach()), torch.autograd.grad(f, w)[0].numpy().ravel()

        opt = minimize(
            ref,
            z.detach().numpy().ravel(),
            method="L-BFGS-B",
            jac=True,
            options={"ftol": 1.0e-15, "gtol": 1.0e-11, "maxiter": 600},
        )
        assert opt.success
        items = {}
        for name in SOLVERS:
            (w, b), detail = solve(x, y, name)
            diff = float(loss(torch.cat([w, b[None]])) - opt.fun)
            assert -1.0e-10 <= diff <= detail["gap"] + 1.0e-10 and detail["converged"]
            items[name] = [diff, detail["gap"], detail["steps"]]
        tests.append(dict(n=n, d=d, hvp=error, items=items))
    return tests


if __name__ == "__main__":
    torch.set_default_dtype(torch.float64)
    torch.set_num_threads(1)
    print(check_small())
