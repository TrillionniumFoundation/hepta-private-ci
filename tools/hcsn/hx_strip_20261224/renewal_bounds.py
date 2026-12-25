"""Conservative real-arithmetic bounds for the two-stage Q30 evaluator."""

from fractions import Fraction as F
from renewal_fixed import B, K, A, U, W, Q


def bounds():
    # X is rounded. All the reported numbers cover both active and stopped regimes.
    eps = F(1, 2 * Q)
    X = F(24826, 1000)
    D = F(194, 1000)
    assert (X / 128 + eps) < D
    dz = 128 * (D**8 / 40320 + eps * (1 + 1 / (1 - D))) + 127 * eps
    # Multiplication roundoff is separate from the initial exponential error.
    z = {k: k * dz + (k - 1) * eps for k in [1, 2, 3, 4]}
    # Use x exp(-(k-1)x) <= 1/((k-1)e) and e>2.71.
    d = {
        k: k * dz * (F(100, 271 * (k - 1)) + X * ((1 + dz) ** (k - 1) - 1))
        + X * (k - 1) * eps
        + eps
        for k in [2, 3, 4]
    }
    for k in d:
        assert F(100, 271 * k) + d[k] < F(1, 5)
    equity = (K * z[1] / 4 + A * z[3] + U * z[4] + W * d[4]) / B + 8 * eps
    put = z[3] + 3 * d[3]
    ds = (9 * equity + 27 * put) / 64 + eps
    df = (5 * z[2] + 4 * d[2]) / 8 + eps
    assert df > 3 * z[2] / 8 + eps
    # price domain clipping to |u|<=24, when active x>=24.475
    # e^-24 < 4e-11. On the other side f differs from 1 by less than 1e-19.
    assert F(100, 271) ** 24 < F(5, 10**11)
    # Rounding of CENTER, shifted u, boundary and feedback product.
    # Allow one additional epsilon for finite input formatting.
    dx = 5 * eps
    ds += F(466, 1000) * dx + F(3, 10**11)
    df += F(75, 100) * dx + F(1, 10**18)
    db = ds + F(3, 16) * (df + eps) + eps
    da = df + 2 * eps
    step = max(db, da)
    whole = step / (1 - F(7625, 10000))
    same = (ds + 2 * eps) / (1 - F(25, 100) - F(35, 100) * F(466, 1000))
    return {
        k: float(v)
        for k, v in dict(
            z=dz,
            equity=equity,
            put=put,
            price=ds,
            hit=df,
            b=db,
            a=da,
            step=step,
            whole=whole,
            same=same,
        ).items()
    }


if __name__ == "__main__":
    print(bounds())
