"""Bivariate value/derivative table for 45-center local message models."""

import hashlib
import json
import torch
from amount_pair import gain, signed
from quotes import Q0, DQ, GAMMA, boundary

START = -1.25
CELLS = 1024
DENSITY = 32
END = START + CELLS / DENSITY
NODES = 5


def physical(u, t):
    q = Q0 - DQ * t
    return signed(-u / GAMMA, q), gain(boundary(q), 8)


def coefficients():
    s = torch.linspace(-1, 1, NODES, dtype=torch.float64)
    u = torch.linspace(START, END, CELLS + 1, dtype=torch.float64)[:, None].repeat(
        1, NODES
    )
    u.requires_grad_()
    h, m = physical(u, s)
    grad = torch.autograd.grad(h.sum(), u)[0] / DENSITY
    h = h.detach()
    diff = h[1:] - h[:-1]
    proto = torch.stack(
        [
            h[:-1],
            grad[:-1],
            3 * diff - 2 * grad[:-1] - grad[1:],
            grad[:-1] + grad[1:] - 2 * diff,
        ],
        1,
    )
    system = s[:, None] ** torch.arange(NODES)
    inverse = torch.linalg.inv(system)
    pieces = (proto @ inverse.T).transpose(1, 2).contiguous()
    amount = inverse @ m
    assert h[0].max() < 0 and m.min() > 0.78 and m.max() < 1.22
    return pieces.float(), amount.float()


def fast(u, t, co, amt):
    z = (u - START).clamp(0.0, END - START) * DENSITY
    i = z.long().clamp(0, CELLS - 1)
    a, b, c, d, e = co[i].unbind(-2)
    r = t.unsqueeze(-1)
    x, y, w, k = (a + r * (b + r * (c + r * (d + r * e)))).unbind(-1)
    s = z - i
    h = x + s * (y + s * (w + k * s))
    return h, multiple(t, amt)


def multiple(t, amt):
    j0, j1, j2, j3, j4 = amt.unbind(0)
    return j0 + t * (j1 + t * (j2 + t * (j3 + t * j4)))


def pair(h, m):
    r = h.relu().square()
    z = m.square() * r
    return r / (1 + r), z / (1 + z)


def digest(y):
    return hashlib.sha256(y.contiguous().numpy().tobytes()).hexdigest()


def validate():
    torch.set_num_threads(1)
    co, amt = coefficients()
    z = torch.linspace(-1.5, 3.0, 937, dtype=torch.float64)
    x = torch.cat(
        [
            z,
            torch.linspace(3.0, 36.0, 401, dtype=z.dtype),
            z.new_tensor([-50.0, -1e-5, 0, 1e-5, 200.0]),
        ]
    )
    u, s = torch.meshgrid(x, torch.linspace(-1, 1, 41, dtype=z.dtype), indexing="ij")
    u = u.clone().requires_grad_()
    s = s.clone().requires_grad_()
    ref = physical(u, s)
    a = u.detach().float().requires_grad_()
    b = s.detach().float().requires_grad_()
    prediction = fast(a, b, co, amt)
    checks = {}
    for name, v, w in zip(
        ["risk", "amount", "first", "second"],
        [*ref, *pair(*ref)],
        [*prediction, *pair(*prediction)],
        strict=True,
    ):

        def compare(l, r):
            if l is None and r is None:
                return 0.0
            return float((l - r).abs().max().detach())

        du, ds = torch.autograd.grad(
            v.sum(), [u, s], retain_graph=True, allow_unused=True
        )
        da, db = torch.autograd.grad(
            w.sum(), [a, b], retain_graph=True, allow_unused=True
        )
        # The far negative input clips a signed value that maps identically to zero.
        if name == "risk":
            mask = u.detach() >= START
            v, w, du, ds, da, db = [v0[mask] for v0 in (v, w, du, ds, da, db)]
        checks[name] = dict(value=compare(v, w), du=compare(du, da), ds=compare(ds, db))
    return dict(
        mesh=u.numel(),
        near_stop=physical(
            torch.tensor(START, dtype=z.dtype), torch.tensor(-1.0, dtype=z.dtype)
        )[0].item(),
        bytes=4 * (co.numel() + amt.numel()),
        co=digest(co),
        amt=digest(amt),
        polynomial=amt.tolist(),
        stats=checks,
    )


if __name__ == "__main__":
    print(json.dumps(validate(), allow_nan=False, indent=1))
