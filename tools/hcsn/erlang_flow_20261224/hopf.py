"""Interval evaluation of the first Lyapunov coefficient of the physical-time cell."""

import json
from mpmath import iv

iv.dps = 55


def local(margin, control="rate"):
    x = iv.mpf(margin)
    g = iv.mpf(3)
    s = iv.mpf(3) / 4
    K = iv.mpf(185) / 81
    B = iv.mpf(1237) / 3150
    A = iv.mpf(67) / 900
    U = iv.mpf(1472) / 14175
    W = iv.mpf(64) / 945

    def term(a, b, k, n):
        # d^n [(a+b x) exp(-k x)]
        extra = 0 if n == 0 else n * b * (-k) ** (n - 1)
        return ((a + b * x) * (-k) ** n + extra) * iv.exp(-k * x)

    def prices(n):
        c = (term(-K / 4, 0, 1, n) + term(A, 0, 3, n) + term(U, W, 4, n)) / B + int(
            n == 0
        )
        return c, term(1, 3, 3, n), term(iv.mpf(5) / 8, iv.mpf(1) / 2, 2, n)

    c, p, f = prices(0)
    ell = iv.mpf(".5") + f
    a = iv.mpf(".5") / ell
    b = (3 * c + 9 * p + 4 * a * f) / 16
    dc, dp, df = prices(1)
    Q = -s * g * (3 * dc + 9 * dp + 4 * a * df) / 16
    P = s * f / 4
    R = -g * a * df
    kg = pg = iv.mpf(1)
    if control in ("call", "put"):
        eps = iv.mpf(".3" if control == "put" else ".6")
        a_base = s + ell + eps
        b_base = s * ell + eps * (s + ell) + P * R
        cross = s * ell * eps
        critical_q = (
            a_base * ell
            + b_base
            - iv.sqrt((a_base * ell - b_base) ** 2 + 4 * ell * cross)
        ) / (2 * ell)
        q_slope = -s * g * (9 * dp if control == "put" else 3 * dc) / 16
        gain = 1 + (critical_q - Q) / q_slope
        assert 0 < gain and gain < 1
        if control == "put":
            pg = gain
        else:
            kg = gain
        Q = -s * g * (3 * kg * dc + 9 * pg * dp + 4 * a * df) / 16
    a0 = s + ell - Q
    b0 = s * ell - Q * ell + P * R
    if control == "rate":
        assert a0 > 0 and b0 < 0
        middle = a0 * (s + ell) + b0 - s * ell
        eps = (-middle + iv.sqrt(middle**2 - 4 * (s + ell) * a0 * b0)) / (2 * (s + ell))
    alpha = a0 + eps
    omega = iv.sqrt(b0 + eps * (s + ell))
    if control == "rate":
        derivative = -(2 * eps * (s + ell) + middle) / (2 * (omega**2 + alpha**2))
    else:
        derivative = q_slope * (omega**2 + alpha * ell) / (2 * (omega**2 + alpha**2))
    assert (
        (derivative > 0 if control == "put" else derivative < 0)
        and alpha > 0
        and omega > 0
    )
    lam = iv.mpc(0, omega)
    zero = iv.mpc(0)
    one = iv.mpc(1)

    def dot(u, v):
        return sum((a * b for a, b in zip(u, v, strict=True)), zero)

    h = eps / (lam + eps)
    right = (one, -R * (one - h) / (lam + ell), h)
    adj = (one, P / (lam + ell), (-Q + R * P / (lam + ell)) / (lam + eps))
    norm = dot(adj, right)
    left = tuple(v / norm for v in adj)
    conjugate = tuple(iv.mpc(v.real, -v.imag) for v in right)

    def solve(z, y):
        # (zI-J)^-1 y, with y_3 = 0.
        gap = z / (z + eps)
        u = (y[0] + P * y[1] / (z + ell)) / (z + s - Q * gap + P * R * gap / (z + ell))
        v = (y[1] - R * gap * u) / (z + ell)
        return u, v, eps * u / (z + eps)

    def differential(*vectors):
        # Only x and a occur in the nonlinear part. The field is affine in a.
        n = len(vectors)
        c, p, f = prices(n)
        ds = [g * (v[2] - v[0]) for v in vectors]

        def product(exclude=None):
            z = one
            for j, d in enumerate(ds):
                if j != exclude:
                    z *= d
            return z

        event = a * f * product() + prices(n - 1)[2] * sum(
            (v[1] * product(j) for j, v in enumerate(vectors)), zero
        )
        return (
            s * ((3 * kg * c + 9 * pg * p) * product() + 4 * event) / 16,
            -event,
            zero,
        )

    cubic = differential(right, right, conjugate)
    mean = differential(right, solve(zero, differential(right, conjugate)))
    second = differential(conjugate, solve(2 * lam, differential(right, right)))
    total = tuple(u + 2 * v + w for u, v, w in zip(cubic, mean, second, strict=True))
    lyapunov = dot(left, total).real / (2 * omega)
    return dict(
        margin=x,
        b=b,
        a=a,
        a0=a0,
        b0=b0,
        critical=eps if control == "rate" else gain,
        rate=eps,
        call_weight=kg,
        put_weight=pg,
        omega=omega,
        alpha=alpha,
        slope=derivative,
        l1=lyapunov,
    )


def enclose(x):
    # Expand to a compact decimal interval. Check both endpoints by interval comparison.
    k = 10**10
    mid = int(float(x.mid) * k)
    lower, upper = mid - 2, mid + 2
    assert iv.mpf(lower) / k < x and x < iv.mpf(upper) / k
    return [lower / k, upper / k]


def check():
    rows = []
    for margin, control in (
        (".36", "rate"),
        (".65", "rate"),
        (".36", "put"),
        (".36", "call"),
    ):
        r = local(margin, control)
        assert r["l1"] < 0 if margin == ".36" else r["l1"] > 0
        rows.append(dict(control=control, bounds={k: enclose(x) for k, x in r.items()}))
    return rows


if __name__ == "__main__":
    print(json.dumps(check(), indent=2))
