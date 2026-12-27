"""Bounded rational proof arithmetic; no scientific candidate is imported."""
from decimal import Decimal, localcontext
from fractions import Fraction as F
import struct
import time

BITS = 200
SCALE = 1 << BITS
TERMS = 96
ETA = F(4)
START = time.monotonic()
STATS = {"calls": 0, "unique": 0, "max_fraction_bits": 0, "largest_abs_argument": F(0)}
CACHE = {}


def budget():
    if time.monotonic() - START >= 120:
        raise RuntimeError("Fixed pure-analysis wall limit")


def guarded(x):
    x = F(x)
    n = max(x.numerator.bit_length(), x.denominator.bit_length())
    STATS["max_fraction_bits"] = max(STATS["max_fraction_bits"], n)
    if n > 32768:
        raise ValueError("Declared rational-arithmetic bit cap")
    return x


def down(x):
    x = guarded(x)
    return F(x.numerator * SCALE // x.denominator, SCALE)


def up(x):
    x = guarded(x)
    return F(-((-x.numerator * SCALE) // x.denominator), SCALE)


def exp_interval(x):
    """Real exp enclosure on [-16,16], exact Taylor sum and directed rounding."""
    x = guarded(x)
    STATS["calls"] += 1
    if STATS["calls"] > 600 or abs(x) > 16:
        raise ValueError("Fixed exponential-proof domain")
    STATS["largest_abs_argument"] = max(STATS["largest_abs_argument"], abs(x))
    if x in CACHE:
        return CACHE[x]
    budget()
    if x == 0:
        result = F(1), F(1)
    else:
        a, term, total = abs(x), F(1), F(1)
        for k in range(1, TERMS + 1):
            term = guarded(term * a / k)
            total = guarded(total + term)
        t97 = guarded(term * a / 97)
        # Ratios after t97 are at most a/98<1; t97 is included in the tail.
        lo, hi = total, guarded(total + t97 / (1 - a / 98))
        if x < 0:
            lo, hi = 1 / hi, 1 / lo
        result = down(lo), up(hi)
    if not 0 < result[0] <= result[1]:
        raise ValueError("Positive exponential enclosure")
    STATS["unique"] += 1
    CACHE[x] = result
    return result


def tanh_square_interval(z):
    lo, hi = exp_interval(2 * abs(z))
    lo = max(lo, F(1))
    return down(((lo - 1) / (lo + 1))**2), up(((hi - 1) / (hi + 1))**2)


def interval_abs(interval):
    return max(abs(interval[0]), abs(interval[1]))


def residual(y, mu, z, rho, kappa, amplitude):
    lo, hi = tanh_square_interval(z)
    polynomial = guarded((1 + rho) * y + kappa * y**3 - mu)
    return (down(polynomial + amplitude * lo), up(polynomial + amplitude * hi)), (lo, hi)


def ce_defect(logs, actions, value):
    nl = nu = sl = su = F(0)
    for logp, action in zip(logs, actions):
        if logp is None:
            continue
        a, b = exp_interval(logp + ETA * (value - action))
        nl += a; nu += b
        a, b = exp_interval(logp)
        sl += a; su += b
    if min(nl, sl) <= 0:
        raise ValueError("Positive CE mass")
    # |log t| <= |t-1|/min(1,t), from the integral of 1/x.
    raw = up(max(abs(nl - 1), abs(nu - 1)) / (ETA * min(F(1), nl)))
    ml, mu = nl / su, nu / sl
    normalized = up(max(abs(ml - 1), abs(mu - 1)) / (ETA * min(F(1), ml)))
    shift = up(max(abs(sl - 1), abs(su - 1)) / (ETA * min(F(1), sl)))
    return {"raw_log_CE_error_bound": raw, "normalized_log_CE_error_bound": normalized,
            "raw_exponential_residual_interval": (down(nl), up(nu)),
            "normalized_exponential_residual_interval": (down(ml), up(mu)),
            "raw_log_mass_interval": (down(sl), up(su)), "normalization_shift_bound": shift}


def context_defect(values, value):
    lo = hi = F(0)
    for child in values:
        a, b = exp_interval(ETA * (value - child))
        lo += a / 2; hi += b / 2
    error = up(max(abs(lo - 1), abs(hi - 1)) / (ETA * min(F(1), lo)))
    return error, (down(lo), up(hi))


def moments(p, x, y):
    if sum(p) != 1 or min(p) <= 0:
        raise ValueError("Positive normalized two-point law")
    mx = sum(a * b for a, b in zip(p, x))
    my = sum(a * b for a, b in zip(p, y))
    c = sum(a * (b - mx)**2 for a, b in zip(p, x))
    b = sum(a * (xx - mx) * (yy - my) for a, xx, yy in zip(p, x, y))
    if c <= 0:
        raise ValueError("Actual covariance must be positive")
    return {"mean_increment": mx, "mean_utility": my, "covariance": c, "cross_moment": b, "z": b / c}


def bits_fraction(bits):
    sign, exponent, mantissa = bits >> 63, (bits >> 52) & 2047, bits & ((1 << 52) - 1)
    if exponent == 2047:
        if sign and mantissa == 0:
            return None
        raise ValueError("NaN or positive infinity")
    n, e = (mantissa, -1074) if exponent == 0 else ((1 << 52) + mantissa, exponent - 1075)
    n = -n if sign else n
    return F(n << e) if e >= 0 else F(n, 1 << -e)


def fword(v, *, minus_infinity=False):
    raw = v.get("raw_le_hex", v.get("ieee754_le_hex"))
    if not isinstance(raw, str) or len(raw) != 16:
        raise ValueError("Exactly one original F64 word")
    b = bytes.fromhex(raw)
    # float is used only for canonical label identity, never bound arithmetic.
    if struct.unpack("<d", b)[0].hex() != v["f64_hex"]:
        raise ValueError("F64 label and original bytes differ")
    q = bits_fraction(int.from_bytes(b, "little"))
    if q is None and not minus_infinity:
        raise ValueError("Unexpected negative infinity")
    return q


def big_word(s):
    if not isinstance(s, str) or len(s) != 16 or s.lower() != s:
        raise ValueError("Native F64 word")
    q = bits_fraction(int(s, 16))
    if q is None:
        raise ValueError("Nonfinite native scalar")
    return q


def fraction(v):
    if set(v) != {"numerator", "denominator"}:
        raise ValueError("Exact Fraction projection")
    return F(int(v["numerator"]), int(v["denominator"]))


def key(v):
    if isinstance(v, dict) and set(v) == {"tuple"}:
        return tuple(key(x) for x in v["tuple"])
    if type(v) in (str, int):
        return v
    raise TypeError("Projected dictionary key")


def obj(v):
    if set(v) != {"dict_items"}:
        raise ValueError("Exact saved dictionary projection")
    out = {}
    for k, value in v["dict_items"]:
        k = key(k)  # Key-before-value, retaining tuple identity.
        if k in out:
            raise ValueError("Duplicate projected key")
        out[k] = value
    return out


def tup(v):
    if set(v) != {"tuple"}:
        raise ValueError("Saved tuple projection")
    return v["tuple"]


def array(v, shape):
    if set(v) != {"dtype", "raw_hex", "shape"} or v["dtype"] != "<f8" or v["shape"] != list(shape):
        raise ValueError("Original scalar-array layout")
    size = 1
    for x in shape:
        size *= x
    raw = bytes.fromhex(v["raw_hex"])
    if len(raw) != 8 * size:
        raise ValueError("Complete array words")
    values = [bits_fraction(int.from_bytes(raw[i:i + 8], "little")) for i in range(0, len(raw), 8)]
    if any(x is None for x in values):
        raise ValueError("Finite retained scalar array")
    return values if len(shape) == 1 else [values[i * shape[1]:(i + 1) * shape[1]] for i in range(shape[0])]


def approximation(q):
    with localcontext() as c:
        c.prec = 24
        return str(Decimal(q.numerator) / Decimal(q.denominator))
