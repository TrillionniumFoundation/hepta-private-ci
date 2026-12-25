"""An optional restart that enters the value-matching condition itself."""

from dataclasses import dataclass
import numpy as np
from nominal import Nominal


@dataclass
class Start:
    growth: float
    distance: float
    delay: float

    def __post_init__(self):
        if not (0 < self.distance <= 2 and self.delay > 0 and np.isfinite(self.delay)):
            raise ValueError("positive reset distance and refractory time")
        d = self.distance
        op = Nominal(self.growth)
        p = op.p
        self.discount = np.exp(-p.r * self.delay)
        self.base = op.B
        self.slope = op.boundary_response
        self.intercept = float(op.moments(0, d)[1] * op.B)
        death = np.exp(-op.gamma * d)
        tail = death - op.hit(p.m, d, p.r)
        tq = (op.hit(p.m, d, p.q) + np.exp((p.r - p.q) * p.m) * tail - death) / (p.r - p.q)
        self.carry = death + self.slope * (np.exp(d) - death + p.alpha * tq / (p.m * op.face))
        if not self.carry > death > 0 or not self.intercept > 0:
            raise ArithmeticError("degenerate restart")

    def contract(self, reservation):
        return Nominal(self.growth, reservation=reservation)


def utility(v, width):
    """Expectation of (v-U)+ for U uniform on [0,width] after committing to stop."""
    if width < 0 or not np.isfinite(width):
        raise ValueError("nonnegative spread required")
    v = np.asarray(v, float)
    if width == 0:
        return v.clip(min=0)
    inside = v.clip(min=0, max=width)
    return inside**2 / (2 * width) + (v - width).clip(min=0)


def participation(v, width):
    if width < 0 or not np.isfinite(width):
        raise ValueError("nonnegative spread required")
    v = np.asarray(v, float)
    if width == 0:
        if (abs(v) <= 1e-12).any():
            raise ValueError("hard exercise kink")
        return (v > 0).astype(float)
    return (v / width).clip(min=0, max=1)


def scalar(a, b, width):
    """Solve R = utility(a + b R, width). a and b may have different shapes."""
    a, b = np.broadcast_arrays(np.asarray(a, float), np.asarray(b, float))
    if not (
        np.isfinite(a).all() and ((0 <= b) & (b < 1)).all() and width >= 0 and np.isfinite(width)
    ):
        raise ValueError("unsupported option")
    if width == 0:
        return a.clip(min=0) / (1 - b)
    edge = width * (1 - b / 2)
    u = a.clip(min=0, max=edge)
    h = 2 * u / (1 + np.sqrt(1 - 2 * b * u / width))
    return np.where(a <= edge, h * h / (2 * width), (a - width / 2) / (1 - b))


def inverse_fee(r, width):
    """Given a positive reservation, infer its expected benefit before cost dispersion."""
    r = np.asarray(r, float)
    if not (np.isfinite(r).all() and (r > 0).all() and width >= 0 and np.isfinite(width)):
        raise ValueError("outside positive branch")
    return np.where(r < width / 2, np.sqrt(2 * r * width), r + width / 2)


class Renewal:
    def __init__(self, states, transition):
        self.states = tuple(states)
        n = len(states)
        p = np.array(transition, float, copy=True)
        if not (
            n > 0
            and p.shape == (n, n)
            and np.isfinite(p).all()
            and (p >= 0).all()
            and (p.sum(1) <= 1 + 1e-15).all()
        ):
            raise ValueError("transition")
        self.kernel = np.array([v.discount for v in states])[:, None] * p
        self.a = np.array([v.intercept for v in states])
        self.g = np.array([v.carry for v in states])
        self.b0 = np.array([v.base for v in states])
        self.s = np.array([v.slope for v in states])
        self.matrix = self.kernel * self.g
        self.factor = float(self.matrix.sum(1).max())
        if not self.factor < 1:
            raise ValueError("global contraction test failed")

    def fee(self, cost):
        c = np.asarray(cost, float)
        if c.shape != self.a.shape or not np.isfinite(c).all() or not (c >= 0).all():
            raise ValueError("cost vector")
        return c

    def benefit(self, cost, r):
        return self.kernel @ (self.a + self.g * r) - self.fee(cost)

    def forward(self, cost, width=0.0, tol=1e-13):
        """Iterates a small reservation vector. Price checks at the returned solution."""
        a = self.kernel @ self.a - self.fee(cost)
        x = np.zeros_like(a)
        if not (0 < tol < 1):
            raise ValueError("tolerance")
        for count in range(1, 10001):
            y = utility(a + self.matrix @ x, width)
            if np.max(abs(y - x)) <= tol * (1 - self.factor):
                x = y
                break
            x = y
        else:
            raise ArithmeticError("unresolved contraction")
        b = np.array([v.contract(t).B for v, t in zip(self.states, x)])
        return x, b, count

    def sensitivity(self, cost, r, width=0.0):
        """dB/dc. The hard option is nondifferentiable at a change of active set."""
        d = participation(self.benefit(cost, r), width)
        return -(
            self.s[:, None] * np.linalg.solve(np.eye(len(d)) - d[:, None] * self.matrix, np.diag(d))
        )

    def active(self, cost):
        """Exact hard option by monotone active-set expansion, at most n solves."""
        a = self.kernel @ self.a - self.fee(cost)
        x = np.zeros_like(a)
        keep = a > 0
        solves = 0
        while keep.any():
            block = self.matrix[np.ix_(keep, keep)]
            x[keep] = np.linalg.solve(np.eye(len(block)) - block, a[keep])
            solves += 1
            larger = keep | (a + self.matrix @ x > 0)
            if np.array_equal(larger, keep):
                break
            keep = larger
        if np.min(x) < -1e-12:
            raise ArithmeticError("sign")
        b = np.array([v.contract(t).B for v, t in zip(self.states, x)])
        return x, b, solves

    def recover_cost(self, b, width=0.0):
        b = np.asarray(b, float)
        if b.shape != self.a.shape:
            raise ValueError("one observation per type required")
        x = (b - self.b0) / self.s
        return self.kernel @ (self.a + self.g * x) - inverse_fee(x, width)
