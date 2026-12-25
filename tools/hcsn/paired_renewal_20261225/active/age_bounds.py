"""A physical-stream oracle, adjoint and phase-lifetime controls for the revised receivers."""

import json, math
from pathlib import Path
import torch
from paired import kernel, RHO, speed, CURVE
from quotes import boundary, DQ, Q0, velocity
from maturity import ages, lag, packet, receiver, EXTRA


def inverse(p):
    a = p.new_full(p.shape, Q0 - DQ)
    b = p.new_full(p.shape, Q0 + DQ)
    for _ in range(44):
        q = (a + b) * 0.5
        take = boundary(q) < p
        a, b = torch.where(take, q, a), torch.where(take, b, q)
    return ((a + b) * 0.5 - Q0) / DQ


def direct(x, state=None, mode="hybrid", physical=False):
    if state is None:
        empty = x[:, 0] * 0
        state = (empty, empty, empty, empty, empty)
    prev, older, s, a, b = state
    left = []
    right = []
    for v in x.unbind(1):
        if mode in ["hybrid", "maturity"]:

            def flux(offset):
                return (
                    (RHO / math.pi)
                    * torch.sin(math.pi * v)
                    * torch.cos(math.pi * (2 * offset + v))
                )

            d = (flux(0) + flux(prev) + flux(prev + older)) / 3
        elif mode == "history":
            d = (
                (RHO / math.pi)
                * torch.sin(math.pi * v)
                * torch.cos(math.pi * (2 * s + v))
            )
        else:
            d = 0
        a = 0.5 * a + v + d - 0.5
        b = 0.5 * b + v - d - 0.5
        left.append(a)
        right.append(b)
        s = (s + v).remainder(1)
        older, prev = prev, v
    w = torch.cat([torch.stack(items, 1) for items in [left, right]], -1)
    if physical:
        w = boundary(Q0 + DQ * w)
    return w, (prev, older, s, a, b)


def stream(w, prev=None, mode="hybrid", physical=False):
    if physical:
        w = inverse(w)
    if prev is None:
        prev = torch.zeros_like(w[:, 0])
    current = 2 * w - torch.cat((prev[:, None], w[:, :-1]), 1)
    p, q = current.chunk(2, -1)
    c = (p + q) * 0.5
    a = (p - q) * 0.5
    z0, z1 = torch.cat((prev[:, None], w[:, :-1]), 1).chunk(2, -1)
    context = (z0 + z1) * 0.5
    if mode in ["cross", "hybrid", "sigcross"]:
        context = context * (1 + c)
    if mode in ["hybrid", "history", "maturity"]:
        context = context + a
    return torch.cat([c, context], -1), w[:, -1]


def network(x, w1, w2):
    y = x
    for w in [w1, w2]:
        v = speed(y @ w, torch.tensor(CURVE["pieces"], dtype=x.dtype))
        y = receiver(packet(v, "hybrid", kernel(len(y[0]), v)), "hybrid")
    return y


def physical_layers(x, w1, w2):
    q = x
    for w in [w1, w2]:
        v = velocity(q @ w, x.new_tensor(Q0))
        out, _ = direct(v, physical=True)
        q, _ = stream(out, physical=True)
    return q


def control():
    out = []
    for n in [1, 2, 3, 8, 64, 512, 2048, 8192]:
        p = torch.full((1, n, 1), 0.5, dtype=torch.float64, requires_grad=True)
        total = 2 * math.pi * p.cumsum(1)
        histories = RHO / math.pi * (total.sin() - lag(total).sin())
        v = ages(p)
        g = torch.autograd.grad(v[0, -1, 0], p)[0][0, :, 0]
        h = torch.autograd.grad(histories[0, -1, 0], p)[0][0, :, 0]
        err = abs(float(h.abs().sum()) - RHO * (4 * n - 2))
        assert err < 2.0e-8 and float(g.abs().sum()) <= 6 * RHO + 1e-10
        out.append(
            dict(
                n=n,
                history=float(h.abs().sum()),
                finite=float(g.abs().sum()),
                nonzero=int((g.abs() > 1e-9).sum()),
            )
        )
    return out


def run():
    torch.set_num_threads(1)
    torch.manual_seed(24522)
    result = dict(half_speed=control(), modes={})
    for mode in EXTRA:
        v = torch.rand((2, 64, 5), dtype=torch.float64)
        v[:, 0, 0] = 0
        v[:, 1, 0] = 1
        y = packet(v, mode, kernel(64, v))
        if y.abs().max() > 1 + 1.0e-12:
            raise ArithmeticError("pressure")
        ref = receiver(y, mode)
        errors = {}
        for physical in [False, True]:
            s = t = None
            out = []
            for c in v.split([1, 3, 2, 17, 1, 27, 13], 1):
                packets, s = direct(c, s, mode, physical)
                block, t = stream(packets, t, mode, physical)
                out.append(block)
            err = float((torch.cat(out, 1) - ref).abs().max())
            if err > 1.0e-9:
                raise ArithmeticError((mode, err))
            errors[str(physical)] = err
        result["modes"][mode] = errors
    g = torch.rand((2, 80, 4), dtype=torch.float64)
    d = 2 * torch.rand_like(g) - 1
    h = torch.autograd.functional.jvp(ages, g, d)[1]
    assert h.abs().max() <= 6 * RHO
    result["jvp"] = float(h.abs().max())
    x = torch.randn((2, 23, 7), dtype=torch.float64) * 0.31
    w1 = torch.randn((7, 5), dtype=x.dtype) / 3
    w2 = torch.randn((10, 6), dtype=x.dtype) / 4
    z = torch.randn((2, 23, 12), dtype=x.dtype)
    a = tuple(t.detach().requires_grad_() for t in (x, w1, w2))
    p = network(*a)
    grad = torch.autograd.grad((p * z).sum(), a)
    exact = physical_layers(x, w1, w2)
    result["max_output"] = float((p.detach() - exact).abs().max())
    result["derivatives"] = []
    for i in range(3):
        e = 2.0e-5
        t = [x, w1, w2]
        v = torch.randn_like(t[i])
        v /= v.norm()
        delta = float((grad[i] * v).sum())
        t[i] = t[i] + e * v
        p1 = physical_layers(*t)
        t[i] = t[i] - 2 * e * v
        p2 = physical_layers(*t)
        fd = float(((p1 - p2) * z).sum() / (2 * e))
        if abs(fd - delta) > 5.0e-5 * (1 + abs(fd)):
            raise ArithmeticError((delta, fd))
        result["derivatives"].append(
            dict(backward=delta, diff=fd, error=abs(delta - fd))
        )
    if result["max_output"] > 1.0e-6:
        raise ArithmeticError(result["max_output"])
    return result


if __name__ == "__main__":
    records = run()
    Path("age_bounds.json").write_text(
        json.dumps(records, indent=2, allow_nan=False) + "\n"
    )
