"""Interval arithmetic for pressure stability at u=0 and a rate-pair obstruction."""

import json
import math

from mpmath import iv

iv.dps = 60
I = iv.mpf


class Jet:
    """One interval value and its first derivative with respect to old pressure."""

    def __init__(self, x, dx=0):
        self.x, self.dx = I(x), I(dx)

    def __add__(self, b):
        b = jet(b)
        return Jet(self.x + b.x, self.dx + b.dx)

    __radd__ = __add__

    def __neg__(self):
        return Jet(-self.x, -self.dx)

    def __sub__(self, b):
        return self + (-jet(b))

    def __rsub__(self, b):
        return jet(b) + (-self)

    def __mul__(self, b):
        b = jet(b)
        return Jet(self.x * b.x, self.dx * b.x + self.x * b.dx)

    __rmul__ = __mul__

    def __truediv__(self, b):
        b = jet(b)
        if not (b.x > 0 or b.x < 0):
            raise ValueError("zero divisor")
        v = self.x / b.x
        return Jet(v, (self.dx - v * b.dx) / b.x)

    def __rtruediv__(self, b):
        return jet(b) / self


def jet(x):
    return x if isinstance(x, Jet) else Jet(x)


def exp(x):
    v = iv.exp(x.x)
    return Jet(v, v * x.dx)


def sqrt(x):
    v = iv.sqrt(x.x)
    return Jet(v, x.dx / (2 * v))


def log(x):
    return Jet(iv.log(x.x), x.dx / x.x)


def normal(x):
    z = x.x
    if not abs(z) < 2:
        raise ValueError("normal argument bound")
    # Integrate the exponential series. Bound the remainder by its first omitted term.
    t = -z * z / 2
    s = I(0)
    for n in range(49, -1, -1):
        s = 1 / I(math.factorial(n) * (2 * n + 1)) + t * s
    error = I([-1, 1]) * I(2) ** 50 / (math.factorial(50) * 101)
    scale = iv.sqrt(2 * iv.pi)
    return Jet(I(".5") + z * (s + error) / scale, x.dx * iv.exp(t) / scale)


R, DIV, C, TAX, ALPHA, SIG = map(Jet, [".08", ".02", ".09", ".27", ".6", ".23"])
D = SIG * SIG / 2
A = (R - DIV - D) / (2 * D)
Z = sqrt(A * A + R / D)
ETA, GAMMA = Z - A, Z + A


def hit(q, x):
    w = sqrt(A * A + q / D)
    return sum(exp((s - A) * x) * normal(-x / SIG - s * SIG) for s in (w, -w))


def moment(q):
    w = sqrt(A * A + q / D)
    return sum(
        (normal(-s * SIG) - exp(R - q) * normal(-Z * SIG)) / (Z - s) for s in (w, -w)
    )


def barrier(q):
    gap = 1 - C / q
    cost = (1 - TAX) * C + gap * (1 - exp(-q))
    j = moment(q)
    return (cost / ETA + gap * exp(-q) * moment(Jet(0)) + (C / q) * j) / (
        DIV / (ETA - 1) + ALPHA * j
    )


def integral(p, q, x):
    c = p + A
    w = sqrt(A * A + q / D)
    offset = exp(R - q) * (normal(-c * SIG) - normal(-x / SIG - c * SIG))
    return sum(
        (normal(-s * SIG) - exp((s - c) * x) * normal(-x / SIG - s * SIG) - offset)
        / (c - s)
        for s in (w, -w)
    )


def transport(m):
    e = exp(8 * m)
    q = Jet(".09") + Jet(".009") * (e - 1) / (e + 1)
    b = barrier(q)
    x = Jet(".121") + log(barrier(Jet(".09")) / b)
    if not x.x > 0:
        raise ValueError("outside continuation")

    def src(p):
        gap = 1 - C / q
        cost = (1 - TAX) * C + gap * (1 - exp(-q))
        return (
            DIV * b * (1 - exp((1 - p) * x)) / (p - 1)
            - cost * (1 - exp(-p * x)) / p
            - gap * exp(-q) * integral(p, Jet(0), x)
            - (C / q - ALPHA * b) * integral(p, q, x)
        )

    call = (exp(-GAMMA * x) * src(-GAMMA) - exp(ETA * x) * src(ETA)) / (
        D * (GAMMA + ETA) * b
    )
    g = hit(q, x)
    excess = g * (2 - g) - call
    if not (excess.x > 0 and excess.x < 1):
        raise ValueError("outside open branch")
    return m / 2 + excess * excess - Jet(".5")


def bounds(x):
    return [math.nextafter(float(x.a), -math.inf), math.nextafter(float(x.b), math.inf)]


def stationary():
    rows = []
    for center, stable in [
        ("-.316517407796", True),
        (".000042280900", False),
        (".314698149278", True),
    ]:
        m = I(center) + I(["-1e-10", "1e-10"])
        left = transport(Jet(m.a)).x - m.a
        right = transport(Jet(m.b)).x - m.b
        derivative = transport(Jet(m, 1)).dx
        if stable:
            if not (left > 0 and right < 0 and derivative > 0 and derivative < 1):
                raise ValueError((left, right, derivative))
        elif not (left < 0 and right > 0 and derivative > 1):
            raise ValueError((left, right, derivative))
        rows.append(
            dict(
                pressure=bounds(m),
                rate=bounds((1 + m) / 2),
                left=bounds(left),
                right=bounds(right),
                multiplier=bounds(derivative),
            )
        )
    return rows


def obstruction():
    lo = Jet("1.065")
    hi = Jet("1.135")
    qa, qb = Jet(".081"), Jet(".099")
    b0 = barrier(C)
    xmin, xmax = Jet(".089"), Jet(".155")
    if not (
        barrier(qa).x > lo.x
        and barrier(qb).x < hi.x
        and (Jet(".121") + log(b0 / hi)).x > xmin.x
        and (Jet(".121") + log(b0 / lo)).x < xmax.x
        and (C - qb * ALPHA * hi).x > 0
    ):
        raise ValueError("contract bounds")
    gmin, gmax = hit(qb, xmax), hit(qa, xmin)
    maxcall = (
        (1 + (1 - TAX) * C - (ALPHA + DIV) * lo)
        * ((exp(ETA * xmax) - 1) / ETA + (exp(-GAMMA * xmax) - 1) / GAMMA)
        / (D * (ETA + GAMMA) * lo)
    )
    low = gmin * (2 - gmin) - maxcall
    high = gmax * (2 - gmax)
    if not (low.x > 0 and (low * low).x > I(".267") and (high * high).x < I(".764")):
        raise ValueError("insufficient separation")
    return dict(
        call_upper=bounds(maxcall.x),
        rate_lower=bounds((low * low).x),
        rate_upper=bounds((high * high).x),
    )


if __name__ == "__main__":
    print(
        json.dumps(
            dict(stationary=stationary(), obstruction=obstruction()),
            indent=2,
            allow_nan=False,
        )
    )
