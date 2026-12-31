"""Independent exact rational and layout reference; no candidate helpers."""
from fractions import Fraction
Q, M = 65536, 1073741824

def posterior(previous, p, h, observation):
    flip, reliability = Fraction(h, Q), Fraction(p, Q)
    predicted = previous * (1 - flip) + (1 - previous) * flip
    if observation == 1:
        yes, no = reliability, 1 - reliability
    elif observation == -1:
        yes, no = 1 - reliability, reliability
    else:
        raise ValueError("reference observation")
    a, b = predicted * yes, (1 - predicted) * no
    return a / (a + b)

def risk_numerator(q, decision):
    if decision == 1:
        return q.denominator - q.numerator
    if decision == -1:
        return q.numerator
    raise ValueError("reference binary decision")

def width_bound(p, h):
    epsilon = Fraction(1, M)
    e = min(Fraction(p, Q), 1 - Fraction(p, Q))
    m = min(Fraction(h, Q), 1 - Fraction(h, Q))
    if not 0 < h < Q:
        return None
    delta = e * m / (e * m + (1 - e) * (1 - m))
    if delta <= epsilon:
        return None
    b, rho = delta - epsilon, abs(1 - 2 * Fraction(h, Q))
    return min(Fraction(1), epsilon / (2 * (1 - rho) * b * (1 - b)))

def encode_state(p, h, cursor, lower, upper):
    fields = (p, h, cursor, lower, upper)
    if any(type(v) is not int or not 0 <= v < 2 ** 32 for v in fields):
        raise ValueError("reference u32 layout")
    return b"MIQ1" + b"".join(v.to_bytes(4, "little") for v in fields)

def decode_state(raw):
    if type(raw) is not bytes or len(raw) != 24 or raw[:4] != b"MIQ1":
        raise ValueError("reference layout")
    return tuple(int.from_bytes(raw[i:i + 4], "little") for i in (4, 8, 12, 16, 20))
