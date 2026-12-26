"""Directed ball arithmetic for analytic contract matrices. No torch inputs."""

from hashlib import sha256
from pathlib import Path
import json, sys
import flint
from flint import arb, arb_series, ctx

ctx.prec = 192
R, DELTA, SIG, ALPHA, TAX, C = [arb(v) / 100 for v in (8, 2, 23, 60, 27, 9)]
K = 1 + (1 - TAX) * C
D = SIG**2 / 2
A = (R - DELTA - D) / (2 * D)
Z = (A * A + R / D).sqrt()
ETA, GAMMA = Z - A, Z + A
SQ = arb(2).sqrt()
Q1, Q2 = arb(81) / 1000, arb(99) / 1000


def normtail(t):
    return (t / SQ).erfc() / 2


def lap(q):
    w = (A * A + q / D).sqrt()
    s = (R - q).exp() * normtail(SIG * Z)
    return sum((normtail(v * SIG) - s) / (Z - v) for v in (w, -w))


F0 = lap(arb(0))


def boundary(q):
    f = lap(q)
    g = 1 - C / q
    disc = (-q).exp()
    h = (1 - TAX) * C + g * (1 - disc)
    return (h / ETA + g * disc * F0 + C * f / q) / (DELTA / (ETA - 1) + ALPHA * f)


def slope(N):
    lo, hi = arb(10), arb(0)

    def node(j):
        return R + 1 / ((N - j) / (Q1 - R) / N + j / (Q2 - R) / N)

    for j in range(N):
        a, b = node(j), node(j + 1)
        qr = arb((a + b) / 2, (b - a) / 2)
        s = boundary(arb_series([qr, arb(1)], 2))[1]
        if not s.is_finite() or not s > 0:
            raise ArithmeticError("uncertain slope")
        lo = lo.min(s)
        hi = hi.max(s)
    assert lo > arb(379) / 100 and hi < arb(39) / 10
    return [float(lo.lower()), float(hi.upper())]


def inv(b):
    l, h = Q1, Q2
    for _ in range(110):
        m = (l + h) / 2
        c = boundary(m)
        if c > b:
            h = m
        elif c < b:
            l = m
        else:
            raise ArithmeticError("uncertain price order")
    return arb((h + l) / 2, (h - l) / 2)


def intg(q, x, p):
    root = (A * A + q / D).sqrt()
    z = p + A
    tail = (R - q).exp() * (normtail(SIG * z) - normtail(x / SIG + SIG * z))
    return sum(
        (normtail(SIG * w) - ((w - z) * x).exp() * normtail(x / SIG + SIG * w) - tail)
        / (z - w)
        for w in (root, -root)
    )


def quote(q, b, x):
    if not x > 0:
        raise ArithmeticError("separated positive arguments required")
    g = 1 - C / q
    d = (-q).exp()
    cost = K - 1 + g * (1 - d)

    def source(p):
        def h(t):
            return (1 - (-t * x).exp()) / t

        return (
            DELTA * b * h(p - 1)
            - cost * h(p)
            - g * d * intg(arb(0), x, p)
            - (C / q - ALPHA * b) * intg(q, x, p)
        )

    return ((-GAMMA * x).exp() * source(-GAMMA) - (ETA * x).exp() * source(ETA)) / (
        D * (ETA + GAMMA) * b
    )


def panel(n, offset):
    x0 = boundary(Q1).log()
    dx = (boundary(Q2).log() - x0) / n
    mat = []
    for j in range(n):
        y = j + arb(offset) / 2
        b = (x0 + y * dx).exp()
        q = Q1 if j == offset == 0 else inv(b)
        scale = (K / b - DELTA - ALPHA) * dx * dx / (2 * D)
        assert scale > 0 and b.overlaps(boundary(q))
        row = [arb(0)] * j
        for i in range(j + 1, n + 1):
            val = quote(q, b, (i - y) * dx)
            assert val > 0
            row.append(val / scale)
        mat.append(row)
    return mat


def blend(n):
    a = panel(n, 0)
    b = panel(n, 1)
    c = [
        [x - 2 * y / 3 for x, y in zip(u, v, strict=True)]
        for u, v in zip(a, b, strict=True)
    ]
    t = c + [[arb(0)] * n] * 3
    return [
        [t[j][i] - 3 * t[j + 1][i] + 3 * t[j + 2][i] - t[j + 3][i] for i in range(n)]
        for j in range(n)
    ]


def certify(n):
    m = blend(n)
    gap = arb(10)
    amp = arb(0)
    r = arb(0)
    for i, row in enumerate(m):
        assert row[i] > 0
        off = sum(abs(z) for j, z in enumerate(row) if j != i)
        # Include a hypothetical zero response for the eliminated first state.
        hi, lo = arb(0), arb(0)
        for z in row:
            hi = hi.max(z)
            lo = lo.min(z)
            r = r.max(z.rad())
        g = row[i] - off
        spread = hi - lo
        assert g > arb(44) / 100 and spread < arb(11) / 10
        gap = gap.min(g)
        amp = amp.max(spread)
    assert r < arb("1e-13")
    return dict(
        grid=n,
        entries=n * n,
        gap_lower=float(gap.lower()),
        spread_upper=float(amp.upper()),
        radius=float(r.upper()),
    )


def main():
    N = 65536
    bounds = slope(N)
    rows = [certify(int(n)) for n in sys.argv[1:]]
    print(
        json.dumps(
            dict(
                source=sha256(Path(__file__).read_bytes()).hexdigest(),
                flint=flint.__version__,
                prec=ctx.prec,
                segments=N,
                slopes=bounds,
                rows=rows,
            ),
            separators=(",", ":"),
            allow_nan=False,
        )
    )


if __name__ == "__main__":
    main()
