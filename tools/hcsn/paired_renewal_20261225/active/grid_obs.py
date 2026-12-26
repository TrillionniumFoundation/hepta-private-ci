"""Observe an ordered renewal mass with He-Xiong equity and abandonment prices."""

import torch
from quotes import Q0, DQ, DELTA, D, ALPHA, boundary
from abandonment import contract, put_level, K
from quote_inverse import invert_quotes


def panel(n, shift):
    if not (n >= 2 and shift in (0, 0.5)):
        raise ValueError("ordered finite grid and offset required")
    ends = torch.tensor([Q0 - DQ, Q0 + DQ], dtype=torch.float64)
    left, right = boundary(ends).log()
    dx = (right - left) / n
    nodes = torch.arange(n + 1, dtype=torch.float64)
    j = nodes[:-1, None] + shift
    intended = (left + j * dx).exp()
    q = Q0 + DQ * invert_quotes(intended)
    x = (nodes[None, :] - j) * dx
    E, P, _, b = contract(x, q)
    assert (b - intended).abs().max() < 1e-11
    A = (K / b - DELTA - ALPHA) / (2 * D)
    C = E / b
    assert (A > 0).all() and C.tril().abs().max() == 0 and (C.diagonal(1) > 0).all()
    return C, P / put_level(b)[0], C / (dx.square() * A)


def third(M):
    t = torch.cat([M, M.new_zeros(3, M.size(1))])
    return t[:-3] - 3 * t[1:-2] + 3 * t[2:-1] - t[3:]


def catalog(n):
    a, p, m = panel(n, 0)
    b, q, h = panel(n, 0.5)
    d = third(m)
    f = third(h)
    return dict(
        aligned=a,
        midpoint=b,
        put=p,
        dual=torch.cat([a, p]),
        dual_mid=torch.cat([b, q]),
        stagger=torch.cat([a, b]),
        third=d,
        third_mid=f,
        blend=d - (2 / 3) * f,
    )


class Wire:
    """Known sensor matrix, a fixed scalar quote map, and a mass-constrained decoder."""

    def __init__(self, matrix):
        if matrix.dtype != torch.float64 or not torch.isfinite(matrix).all():
            raise ValueError("finite doubles only")
        self.signals = matrix
        low = matrix.amin(1)
        high = matrix.amax(1)
        if not (high > low).all():
            raise ValueError("constant sensor")
        self.a = (low + high) * 0.5
        self.s = (high - low) * 0.5 / 0.95
        self.core = (matrix[:, 1:] - matrix[:, :1]) / self.s[:, None]

    def send(self, mass, bits=None):
        if (
            not torch.isfinite(mass).all()
            or (mass < -1e-12).any()
            or (mass.sum(-1) - 1).abs().max() > 1e-11
        ):
            raise ValueError("probability required")
        z = (mass @ self.signals.T - self.a) / self.s
        if z.abs().max() > 0.950000001:
            raise ArithmeticError("signal exceeded envelope")
        price = boundary(Q0 + DQ * z)
        if bits is None:
            return price
        if not isinstance(bits, int) or bits not in (16, 24, 32, 40):
            raise ValueError("unknown precision")
        return torch.round(price * 2**bits) / (2**bits)

    def inverse(self):
        u, d, vh = torch.linalg.svd(self.core, full_matrices=False)
        keep = d > torch.finfo(d.dtype).eps * max(self.core.shape) * d[0]
        return (vh.T[:, keep] / d[keep]) @ u[:, keep].T

    def receive(self, price, inv=None):
        if price.size(-1) != self.core.size(0):
            raise ValueError("wrong channel count")
        if inv is None:
            inv = self.inverse()
        z = invert_quotes(price) + (self.a - self.signals[:, 0]) / self.s
        rest = z @ inv.T
        return torch.cat([1 - rest.sum(-1, keepdim=True), rest], -1)
