"""Interval normal form for the first loss of stability of the absolute-boundary cell."""

from dataclasses import dataclass
import json
import argparse
from pathlib import Path
from restart_box import Contract, Q, ZERO, ONE, REST, LEAK, bounds
from curve_box import Box, K


@dataclass(frozen=True)
class C:
    u: Box
    v: Box = ZERO

    def __add__(self, k):
        if isinstance(k, C):
            return C(self.u + k.u, self.v + k.v)
        return C(self.u + k, self.v)

    __radd__ = __add__

    def __neg__(self):
        return C(-self.u, -self.v)

    def __sub__(self, k):
        return self + (-k)

    def __rsub__(self, k):
        return -self + k

    def conj(self):
        return C(self.u, -self.v)

    def __mul__(self, k):
        if not isinstance(k, C):
            return C(self.u * k, self.v * k)
        return C(self.u * k.u - self.v * k.v, self.u * k.v + self.v * k.u)

    __rmul__ = __mul__

    def __truediv__(self, k):
        if isinstance(k, C):
            return (self * k.conj()) / (k.u * k.u + k.v * k.v)
        return C(self.u / k, self.v / k)


def run():
    h, p = Contract().channel(ZERO)
    _, c, cc, ccc = h.v
    _, j, jj, jjj = p.v
    rho, k = LEAK, REST
    a = 1 / rho
    g = a / j
    tr = a + rho - (1 - rho) * k * c
    assert (1 + k * c - a).l > 0 and K < tr.l and tr.h < 2 * K
    # The linearized state is (previous z, previous filtered recovery).
    m = (a, -k, (1 - rho) * c * a, rho - (1 - rho) * c * k)
    l = C(tr / 2, (1 - tr * tr / 4).sqrt())
    z = C(ONE), (a - l) / k
    y = tuple(t.conj() for t in z)

    def proj(x):
        return ((a - l.conj()) * x[0] - k * x[1]) / (l - l.conj())

    def solve(v, u):
        det = (v - m[0]) * (v - m[3]) - m[1] * m[2]
        return (((v - m[3]) * u[0] + m[1] * u[1]) / det, ((v - m[0]) * u[1] + m[2] * u[0]) / det)

    def lin(x):
        return a * x[0] - k * x[1]

    def second(x, y):
        u = g * jj * x[0] * y[0]
        return u, (1 - rho) * (cc * lin(x) * lin(y) + c * u)

    def third(x, y, z):
        prod = lin(x) * lin(y) * lin(z)
        u = g * jjj * x[0] * y[0] * z[0] - 2 * prod
        pair = second(x, y)[0] * lin(z) + second(y, z)[0] * lin(x) + second(x, z)[0] * lin(y)
        return u, (1 - rho) * (ccc * prod + cc * pair + c * u)

    def null(q):
        assert q.u.l <= 0 <= q.u.h and q.v.l <= 0 <= q.v.h
        assert max(q.u.norm(), q.v.norm()) < K // (10**21)

    null(proj(z) - 1)
    null(proj(y))
    null(lin(z) - l)
    null(m[2] * z[0] + m[3] * z[1] - l * z[1])
    h20 = solve(l * l, second(z, z))
    h11 = solve(C(ONE), second(z, y))
    b = proj(third(z, z, y)) / 2 + proj(second(z, h11)) + proj(second(y, h20)) / 2
    beta = l.conj() * b
    # Complex multiplier crosses outwards as the Put gain increases.
    speed = rho * j / 2
    assert speed.l > 0
    out = dict(
        critical=g,
        real=l.u,
        imag=l.v,
        speed=speed,
        real_cubic=b.u,
        imag_cubic=b.v,
        radial=beta.u,
        angular=beta.v,
        signed_peak_slope=-4 * speed / beta.u,
        positive_root=(1 + k * c) / j,
    )

    def enclose(x):
        return [x.l, x.h]

    return dict(
        bits=128,
        integer={k: enclose(v) for k, v in out.items()},
        values={k: bounds(v) for k, v in out.items()},
    )


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("--save", action="store_true")
    d = run()
    print(d["values"])
    path = Path("restart_phase_box.json")
    if a.parse_args().save:
        path.write_text(json.dumps(d, allow_nan=False, indent=2) + "\n")
    else:
        assert json.loads(path.read_text()) == d
