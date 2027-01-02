"""Software binary32 operations and a separate exact dyadic polynomial reference."""
from fractions import Fraction
import struct

PAIRS = tuple((i, j) for i in range(11) for j in range(i, 11))


def f32(value):
    return struct.unpack("<f", struct.pack("<f", float(value)))[0]


def bits(value):
    return struct.pack("<f", float(value))


def two_sum(a, b):
    s = f32(a + b)
    z = f32(s - a)
    return s, f32(f32(a - f32(s - z)) + f32(b - z))


def two_product(a, b):
    p = f32(a * b)
    ca, cb = f32(4097 * a), f32(4097 * b)
    ah, bh = f32(ca - f32(ca - a)), f32(cb - f32(cb - b))
    al, bl = f32(a - ah), f32(b - bh)
    e = f32(f32(f32(ah * bh) - p) + f32(ah * bl))
    e = f32(e + f32(al * bh))
    return p, f32(e + f32(al * bl))


def add_pair(a, b):
    s = two_sum(a[0], b[0])
    return two_sum(s[0], f32(s[1] + f32(a[1] + b[1])))


def multiply_pair(a, b):
    p = two_product(a[0], b[0])
    for i, j in ((0, 1), (1, 0), (1, 1)):
        p = add_pair(p, two_product(a[i], b[j]))
    return p


def software_scores(h, whi, wlo):
    high = [f32(x) for x in h]
    low = [f32(float(x) - y) for x, y in zip(h, high)]
    single = high + [f32(high[i] * high[j]) for i, j in PAIRS]
    s = 0.0
    for w, x in zip(whi, single):
        s = f32(s + f32(float(w) * x))
    paired = list(zip(high, low))
    phi = paired + [multiply_pair(paired[i], paired[j]) for i, j in PAIRS]
    p = (0.0, 0.0)
    for hi, lo, x in zip(whi, wlo, phi):
        p = add_pair(p, multiply_pair((float(hi), float(lo)), x))
    return s, f32(p[0] + p[1])


def exact_score(h, coefficients):
    q = [Fraction(float(x)) for x in h]
    phi = q + [q[i] * q[j] for i, j in PAIRS]
    return sum((Fraction(float(w)) * x for w, x in zip(coefficients, phi)),
               Fraction(0))


def rational(value):
    return {"numerator": str(value.numerator), "denominator": str(value.denominator)}
