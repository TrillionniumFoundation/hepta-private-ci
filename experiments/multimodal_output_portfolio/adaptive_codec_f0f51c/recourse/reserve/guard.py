"""Differentiable availability risk and constrained reserve updates for a single initial generator."""

import time

import numpy as np
import torch
from adjoint import CHUNK, forward_table, replay
from generator import ancestors
from losses import continuous
from nine_data import piece
from policy_tree import PRICE, Tree
from recursive_value import adjoint, branch, estimate, solve
from train_nine import RATE, STEPS, optimizer, update

STOP = (Tree(0),) * 4
PROB = 0.25
METHODS = ("M", "P", "G")
TOL = 2e-14
STEPSIZES = (1.0, 0.5, 0.25, 0.125, 0.0625)


def mix(law, u, p, old=None):
    if not 0 <= p <= 1:
        raise ValueError("probability outside [0,1]")
    q = (1 - p) * u + p * u[:, :1]
    price = PRICE * (1 - p)
    tab = estimate(law, q)
    if old is None:
        _, old = solve(tab, price=price)
    val, wt = adjoint(law, tab, old, price=price)
    deriv = (1 - p) * wt
    deriv[:, 0] += p * wt.sum(1)
    return val, deriv, old


def project(a, b):
    if (
        a.ndim != 1
        or a.shape != b.shape
        or a.dtype != torch.float64
        or b.dtype != a.dtype
    ):
        raise ValueError("invalid gradients")
    d = a @ b
    if d >= 0:
        return a, 0.0
    step = d / (b @ b)
    v = a - step * b
    if not v.isfinite().all() or v @ b < -1e-12 * torch.linalg.norm(
        a
    ) * torch.linalg.norm(b):
        raise ValueError("infeasible projected direction")
    return v, float(-step)


def grad(model, batch, w, u):
    model.zero_grad(set_to_none=True)
    record = replay(model, batch, "E", w, u)
    g = torch.cat([a.grad.flatten() for a in model.parameters()])
    if not torch.isfinite(g).all():
        raise ArithmeticError("invalid adjoint")
    return g, record["states_by_path"]


def install(model, v):
    cursor = 0
    for par in model.parameters():
        end = cursor + par.numel()
        par.grad = v[cursor:end].view_as(par).clone()
        cursor = end
    if cursor != len(v):
        raise ValueError("parameter layout")


@torch.no_grad()
def restricted(model, batch, active):
    n = len(batch["x"])
    out = np.empty((n, 99))
    if not active[:, 0].all():
        raise ValueError("root not preserved")
    for t in range(0, n, CHUNK):
        row = slice(t, t + CHUNK)
        block = piece(batch, row)
        out[row] = continuous(model, block, active[row])[0].numpy()
    return out


@torch.no_grad()
def protect(model, batch, law, old, plan, reference, stop, w):
    params = list(model.parameters())
    step = [p.detach() - a for p, a in zip(params, old, strict=True)]
    use = ancestors(w)
    checks = []
    for alpha in STEPSIZES:
        if alpha < 1:
            for p, a, v in zip(params, old, step, strict=True):
                p.copy_(a + alpha * v)
        test = restricted(model, batch, use)
        table = estimate(law, test)
        normal = branch(table, plan)[0]
        fallback = branch(table, STOP)[0]
        checks.append([alpha, normal, fallback])
        if normal >= reference - TOL and fallback >= stop - TOL:
            return alpha, checks
    for p, a in zip(params, old, strict=True):
        p.copy_(a)
    return 0.0, checks


def learn(model, batch, law, method, steps=STEPS):
    if method not in METHODS or not 1 <= steps <= STEPS:
        raise ValueError("arm")
    start = time.perf_counter()
    cpu = time.process_time()
    opt = optimizer(model, RATE)
    history = []
    for t in range(steps + 1):
        u, supervised = forward_table(model, batch)
        online, g, plan = mix(law, u, 0)
        offline, f, _ = mix(law, u, 1, STOP)
        stress, h, adaptive = mix(law, u, PROB)
        record = {
            "index": t,
            "online": online,
            "offline": offline,
            "stress": stress,
            "supervised": supervised,
            "normal_plan": [p.record() for p in plan],
            "stress_plan": [p.record() for p in adaptive],
        }
        if method == "G" and t:
            prev = history[-1]
            if min(online - prev["online"], offline - prev["offline"]) < -1.2e-12:
                raise ArithmeticError("guard failure")
        history.append(record)
        if t == steps:
            break
        if method == "M":
            direction, states = grad(model, batch, h, u)
            record["replay"] = [states]
        else:
            dw, states = grad(model, batch, g, u)
            df, first = grad(model, batch, f, u)
            direction, scalar = project(dw, df)
            record.update(
                replay=[states, first],
                projection=scalar,
                online_dot=float(dw @ direction),
                offline_dot=float(df @ direction),
                initial_dot=float(dw @ df),
            )
        old = (
            [p.detach().clone() for p in model.parameters()] if method == "G" else None
        )
        install(model, direction)
        record["norm"] = update(model, opt)
        if method == "G":
            alpha, checks = protect(model, batch, law, old, plan, online, offline, g)
            record.update(scale=alpha, acceptance=checks)
    return {
        "history": history,
        "wall": time.perf_counter() - start,
        "cpu": time.process_time() - cpu,
    }
