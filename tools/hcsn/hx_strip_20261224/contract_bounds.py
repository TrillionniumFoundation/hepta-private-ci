"""Uniform eight-frame proof for a rectangle of contract parameters, not a point sample."""

from fractions import Fraction as F
from hashlib import sha256
import json

from mpmath import iv
import numpy as np

from contracts import constants, fields, nominal, terms

K = 2**27
M = 2**20


def ceil(n):
    return -(-n.numerator // n.denominator)


def bracket():
    iv.dps = 50
    z = iv.mpf
    r, delta, q, sigma, tax = [z(v) for v in [".08", ".04", ".11", ".30", ".27"]]
    m = z(2)
    var = sigma**2
    a = (r - delta) / var - z(".5")
    root = iv.sqrt(a * a + 2 * r / var)
    eta = root - a
    zq = iv.sqrt(a * a + 2 * q / var)
    s = sigma * iv.sqrt(m)
    e = iv.exp(m * q)

    def phi(x):
        return iv.exp(-x * x / 2) / iv.sqrt(2 * iv.pi)

    def cdf(x):
        # Integrated alternating series for exp(-x^2/2). |x|<=1 throughout.
        assert abs(x) < 1
        y = x
        answer = x
        for n in range(1, 25):
            y *= (-x * x) / (2 * n)
            answer += y / (2 * n + 1)
        return z(".5") + answer / iv.sqrt(2 * iv.pi) + z(["-1e-30", "1e-30"])

    def b(y):
        return (cdf(y * s) - iv.exp((root * root - y * y) * s * s / 2) * cdf(-root * s)) / (
            root + y
        )

    sa = b(a) + b(-a)
    sq = b(zq) + b(-zq)
    f = -2 * phi(a * s) / s - 2 * a * cdf(a * s)
    g = -a + zq * (1 - 2 * cdf(zq * s)) - 2 * phi(zq * s) / s
    j = (2 * cdf(zq * s) - 1) / (var * zq)
    for v, w in zip([sa, sq, f, g, j], constants()[1:], strict=True):
        assert abs(v - float(w)) < z("1e-12")
    assert abs(eta - float(constants()[0].eta)) < z("1e-12")
    assert 1 < eta and zq > root and f > g and j > 0
    for lam in (z(".001"), z(".100")):
        for rho in (z(".823"), z(".854")):
            den = e - 1 + (1 - tax) * lam + eta * (sa - rho * sq)
            assert den > 0
            k = eta * delta / (eta - 1) / den
            alpha = k * (m * rho + lam / q)
            g0 = delta - k * (e - 1 + (1 - tax) * lam + 1 - rho)
            s0 = f - rho * g
            s1 = -f / (q * m) + (e / (q * m) - rho) * g + rho * j / m
            w = s0 / (s0 - s1)
            cap = q * m * rho / (e - rho + q * m * rho)
            assert z(".359") < k < z(".455") and z(".72") < alpha < z(".97")
            assert g0 < z("-.13") and 0 < k * s0 < z(".034") and k * s1 < z("-.33")
            assert z(".005") < w < z(".076") and z(".299") < cap < z(".325")
    return True


def bounds(l0, l1, r0, r1):
    # All arguments in thousandths. The extrema of linear fractional
    # terms lie at corners. Bound beta also at mixed w/rho endpoints.
    s = constants()[0]
    e = np.exp(s.p.m * s.p.q)
    k0, _, b0, _ = terms(*nominal())
    combos = [(l / 1000, r / 1000) for l in (l0, l1) for r in (r0, r1)]
    ks = [terms(l, r)[0] for l, r in combos]
    ws = [terms(l, r)[3] for l, r in combos]
    coeff = [
        (
            k - k0,
            k * (r - nominal()[1]),
            (w * e / 0.22 - r) / (1 - r + w * ((e - 1) / 0.22 - 1)) - b0,
        )
        for (_, r), k in zip(combos, ks)
        for w in ws
    ]
    # Containment is independently checked without trusting these estimates.
    a = np.array(coeff) * M
    return np.floor(a.min(0)).astype(int) - 2, np.ceil(a.max(0)).astype(int) + 2


def check_coefficients(l0, l1, r0, r1, lo, hi):
    z = iv.mpf
    c, sa, sq, f, g, j = constants()
    eta = z(float(c.eta)) + z(["-1e-12", "1e-12"])
    k0, _, b0, _ = terms(*nominal())
    e = iv.exp(z(".22"))
    for l in [l0, l1]:
        for r in [r0, r1]:
            rho = z(r) / 1000
            den = (
                e
                - 1
                + z(".73") * l / 1000
                + eta * (float(sa) - rho * float(sq) + z(["-2e-12", "2e-12"]))
            )
            assert den > 0
            k = eta * z(".04") / (eta - 1) / den
            for r2 in [r0, r1]:
                p = z(r2) / 1000
                f1, g1, j1 = [z(float(v)) + z(["-1e-12", "1e-12"]) for v in [f, g, j]]
                slope = f1 - p * g1
                book = -f1 / z(".22") + (e / z(".22") - p) * g1 + p * j1 / 2
                w = slope / (slope - book)
                beta = (w * e / z(".22") - rho) / (1 - rho + w * ((e - 1) / z(".22") - 1))
                for i, v in enumerate(
                    [k - float(k0), k * (rho - float(nominal()[1])), beta - float(b0)]
                ):
                    assert int(lo[i]) < M * v < int(hi[i])


def enclosure(left, right, lo, hi):
    a = left[..., 0] * M
    b = right[..., 0] * M
    for i in range(3):
        u, v = left[..., i + 1], right[..., i + 1]
        a = a + np.minimum(np.minimum(u * lo[i], u * hi[i]), np.minimum(v * lo[i], v * hi[i]))
        b = b + np.maximum(np.maximum(u * lo[i], u * hi[i]), np.maximum(v * lo[i], v * hi[i]))
    return a, b


def prove(grid, anchor, region):
    lo, hi = bounds(*region)
    assert max(abs(lo).max(), abs(hi).max()) < 4 * M
    check_coefficients(*region, lo, hi)
    s = grid[:, :, 0]
    h = grid[:, :, 1:]
    low, high = enclosure(h, h + 1, lo, hi)
    first = enclosure(h - anchor - 1, h - anchor + 1, lo, hi)
    diff = np.diff(h, axis=0)
    slope = enclosure(diff - 1, diff + 1, lo, hi)[0]
    mass = [1000, 0, 0]
    cap = [0]
    rows = []
    for t in range(1, 9):
        vmin = vmax = d = drop = 0
        for r in [0] + list(range(3, t)):
            w = mass[r]
            n = t - r
            x = slice((150 - cap[r]) * 640 // 1000 - 1, 185) if r else slice(95, 98)
            assert 1 <= x.start and x.stop <= 192
            i = 3 * n * 256 // 100 - 1
            j = (17 * n * 256 + 99) // 100 + 1
            y = slice(i, j + 1)
            l, u = (low, high) if r else first
            lower = int(l[y, x].min())
            upper = int(u[y, x].max())
            rate = int(slope[i:j, x].min()) * 256
            vmin += w * (min(0, lower) if r else lower)
            vmax += w * (max(0, upper) if r else upper)
            d += w * (min(0, rate) if r else rate)
            if n == 1:
                hit = K - int(s[45, x].min())
            else:
                start = 3 * (n - 1) * 256 // 100 - 1
                end = (17 * (n - 1) * 256 + 99) // 100 + 2
                hit = int((s[start:end, x] + 1 - s[start + 44 : end + 44, x]).max())
            drop += w * hit
        lower, upper, rate = [F(v, 1000 * K * M) for v in (vmin, vmax, d)]
        cap.append(ceil(F(35, 100) * cap[-1] + F(8775, 100) * max(0, upper)))
        mass.append(ceil(F(drop, K)))
        assert 0 < cap[-1] < 135 and -2 < lower <= upper < 2
        rows.append([cap[-1], mass[-1], int((rate * 10**6) // 1)])
    return dict(limits=region, low=lo.tolist(), high=hi.tolist(), rows=rows)


def proof(width=16):
    assert bracket()
    tensor = fields(np.linspace(0, 3, 769)[:, None], np.linspace(0.05, 0.35, 193)[None, :])
    a = fields(0, 0.2)
    anchor = a[1:]
    assert a[0] == 1
    digest = sha256(tensor.tobytes() + a[2:].tobytes() + np.float64(-a[1]).tobytes()).hexdigest()
    tensor = tensor[:355]
    assert np.isfinite(tensor).all() and np.abs(tensor).max() < 8 and np.abs(anchor).max() < 8
    assert (
        tensor[:, :, 0].min() >= 0
        and (tensor[0, :, 0] == 1).all()
        and (np.diff(tensor[:, :, 0], axis=0) <= 0).all()
    )
    grid, rest = [np.floor(a * K).astype(np.int64) for a in (tensor, anchor)]
    regions = []
    for l in range(1, 100, width):
        for r in range(823, 854, width):
            regions.append(prove(grid, rest, [l, min(100, l + width), r, min(854, r + width)]))
    floor = min(t[2] for v in regions for t in v["rows"])
    assert floor > 45000
    return dict(digest=digest, floor=floor, width=width, regions=regions)


if __name__ == "__main__":
    print(json.dumps(proof(), indent=2, allow_nan=False))
