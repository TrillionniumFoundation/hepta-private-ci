"""Dyadic enclosures for the analytic restart feedback with derivatives through third order."""

from functools import lru_cache
import argparse
import json
from pathlib import Path
from curve_box import Box, K, Q, Jet, Curve, span, exp, cdf, phi, gaussian, power

ZERO = Q(0)
ONE = Q(1)
D = Q(".2")
PROB = Q(".45")
DELAY = Q(".25")
WIDTH = Q(".012")
CENTER = Q(".011")
SPAN = Q(".010")
GAIN = Q(".24")
REST = Q(".25")
LEAK = Q(".875")
CALL = Q(".0041")
PUT = Q(".0081")


def jet(x):
    return Jet(x, ONE, ZERO, ZERO)


def fixed(y):
    return Jet(y, ZERO, ZERO, ZERO)


def inv(t):
    x, a, b, c = t.v
    h = 1 / x
    u = -a * h * h
    v = -(b * h + 2 * a * u) * h
    z = -(c * h + 3 * b * u + 3 * a * v) * h
    return Jet(h, u, v, z)


def composition(t, g):
    _, a, b, c = t.v
    v, i, j, k = g.v
    return Jet(v, i * a, j * a * a + i * b, k * a * a * a + 3 * j * a * b + i * c)


def log_ratio(t):
    x = t.v[0]
    k = (x - 1) / (x + 1)
    assert k.norm() * 100 < K and 3 * K < 100**21
    v = 2 * sum((product / (2 * i + 1) for i, product in enumerate(odd(k, 10))), ZERO) + Box(-1, 1)
    a = 1 / x
    return composition(t, Jet(v, a, -a * a, 2 * a * a * a))


def odd(x, n):
    u = x
    for _ in range(n):
        yield u
        u = u * x * x


class Contract:
    def __init__(self):
        t = Curve()
        self.original = t
        self.alpha = Q(".8")
        self.a = a = t.mu / t.var
        self.s = s = (t.var * t.m).sqrt()
        self.z = z = (a * a + 2 * t.r / t.var).sqrt()
        self.gamma = z + a
        self.eta = z - a
        self.zq = zq = (a * a + 2 * t.q / t.var).sqrt()
        self.A = Q(".47")

        def b(y):
            return (cdf(y * s) - exp((z * z - y * y) * s * s / 2) * cdf(-z * s)) / (z + y)

        self.response = (
            t.r / self.eta / (t.delta / (self.eta - 1) + self.alpha / t.m * (b(zq) + b(-zq)))
        )
        self.fx = -2 * phi(a * s) / s - 2 * a * cdf(a * s)
        self.gx = -a + zq * (1 - 2 * cdf(zq * s)) - 2 * phi(zq * s) / s
        self.jx = (2 * cdf(zq * s) - 1) / (t.var * zq)
        self.asset = t.B * exp(D)
        v, g = self.evaluate(fixed(ZERO))
        self.release = v.v[0] * t.B
        q = PROB * exp(-t.r * DELAY)
        h = exp(-self.gamma * D)
        self.k = q * (h + self.response * (exp(D) - h + self.alpha * self.tq / t.m))
        assert 0 < self.k.l <= self.k.h < K and (q * self.release - CENTER - SPAN).l > 0
        edge = WIDTH * (1 - self.k / 2)
        assert (CENTER - edge).l > 0
        self.scale = SPAN / (1 - self.k)
        # CENTER-WIDTH/2=.005=SPAN/2 exactly as rational inputs.
        self.center = self.scale / 2
        amin = CENTER - SPAN
        y = 2 * amin / (1 + (1 - 2 * self.k * amin / WIDTH).sqrt())
        self.minimum = y * y / (2 * WIDTH)
        self.maximum = self.center + self.scale
        assert self.minimum.l > 0 and (self.maximum - Q(".027")).h < 0
        self.c0, self.p0 = [f.v[0] for f in self.evaluate(fixed(self.center))]

    def hit(self, x, k):
        o = self.original
        z = (self.a * self.a + 2 * k / o.var).sqrt()
        v = x.v[0]
        h = -1 / self.s
        u = power(v, z - self.a) * gaussian(h * v - z * self.s, h)
        w = power(v, -z - self.a) * gaussian(h * v + z * self.s, h)
        return composition(x, u + w), composition(x, w - u)

    def evaluate(self, r):
        t = self.original
        B = t.B + self.response * r
        coeff = t.coeff + self.alpha * r * (self.response / t.m)
        cost = t.cost + t.r * r
        x = D - log_ratio(B / t.B)
        assert x.v[0].l > 0
        death = composition(x, power(x.v[0], -self.gamma))
        f = self.hit(x, ZERO)[0]
        g, j = self.hit(x, t.q)
        j = x * j / (t.var * self.zq)
        tail = death - self.hit(x, t.r)[0]
        tf = (f + exp(t.r * t.m) * tail - death) / t.r
        tq = (g + exp((t.r - t.q) * t.m) * tail - death) / (t.r - t.q)
        self.tq = tq.v[0]
        excess = (self.asset - B * death) - cost * ((1 - death) / t.r) - t.D * tf + coeff * tq
        left = t.D * self.fx - coeff * self.gx

        def book(f, g, j):
            return (self.A * (g - exp(-t.q * t.m) * f) / t.q + coeff * (j - t.m * g)) / t.m

        right = book(self.fx, self.gx, self.jx)
        w = left * inv(left - right)
        cap = t.q * coeff * inv(t.q * coeff + (self.A - coeff) / t.m)
        den = (1 - w) * (t.D - coeff) + w * book(ONE, ONE, ZERO)
        assert coeff.v[0].l > 0 and (coeff - t.D).v[0].h < 0
        assert (t.delta * B - cost - t.D + coeff).v[0].h < 0
        assert right.v[0].h < 0 and left.v[0].l > 0 and (left - t.delta * B).v[0].h < 0
        assert den.v[0].l > 0 and 0 < w.v[0].l and (w - cap).v[0].h < 0 and cap.v[0].h < K
        price = (1 - w) * (t.D * f - coeff * g) + w * book(f, g, j)
        return excess * inv(B), price * inv(den)

    def channel(self, z):
        c, p = self.evaluate(self.center + self.scale * jet(z))
        return (self.c0 - c) / CALL, (p - self.p0) / PUT


def bounds(t):
    return [t.l / K, t.h / K]


@lru_cache(None)
def hull(n):
    op = Contract()
    v = []
    for i in range(n):
        lo = Q(-1, 2) + Q(3 * i, 2 * n)
        hi = Q(-1, 2) + Q(3 * (i + 1), 2 * n)
        v.append(op.channel(span(lo, hi)))
    return [
        tuple(Box(min(r[k].v[j].l for r in v), max(r[k].v[j].h for r in v)) for j in range(4))
        for k in (0, 1)
    ]


def run(n):
    op = Contract()
    c, p = hull(n)
    print(n, c, p, flush=True)
    assert (op.center - op.scale / 2).l <= 0 <= (op.center - op.scale / 2).h and (
        op.minimum - op.center + op.scale / 2
    ).l > 0
    # Sup-norm small-gain bound uses both slopes. The inverse receives all messages.
    assert c[1].l > 0 and p[1].l > 0
    gain = GAIN * p[1] + REST * c[1]
    assert gain.h < K
    alpha = ONE / (1 - gain)
    min_participation = (2 * op.minimum / WIDTH).sqrt()
    inverse = 1 / ((1 - op.k) * min_participation)
    result = dict(
        n=n,
        release=bounds(op.release),
        response=bounds(op.response),
        feedback=bounds(op.k),
        lower=bounds(op.minimum),
        upper=bounds(op.maximum),
        center=bounds(op.center),
        scale=bounds(op.scale),
        channel=[[bounds(a) for a in group] for group in (c, p)],
        lipschitz=bounds(gain),
        forward=bounds(alpha),
        inverse_prefactor=bounds(inverse),
        local=[[bounds(a) for a in group.v] for group in op.channel(ZERO)],
    )
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("-n", type=int, default=128)
    parser.add_argument("--save", action="store_true")
    args = parser.parse_args()
    d = run(args.n)
    if args.save:
        Path("restart_box.json").write_text(json.dumps(d, allow_nan=False, indent=2) + "\n")
