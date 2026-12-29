"""Integer-only binary64 and saved typed-word decoding; no numerical model."""
from dataclasses import dataclass
from math import gcd
from . import profile as P

def bounded(*integers):
    if any(type(x) is not int or abs(x).bit_length() > P.INTEGER_BITS for x in integers):
        raise ValueError('Fixed integer bit/type gate')

def rational(n, d=1):
    bounded(n, d)
    if d <= 0:
        raise ValueError('Positive rational denominator required')
    g = gcd(n, d)
    return n // g, d // g

@dataclass(frozen=True)
class Word:
    le: str

    def __post_init__(self):
        if type(self.le) is not str or len(self.le) != 16 or bytes.fromhex(self.le).hex() != self.le:
            raise ValueError('Canonical eight little-endian binary64 bytes required')
        bits = int.from_bytes(bytes.fromhex(self.le), 'little')
        if (bits >> 52) & 2047 == 2047:
            raise ValueError('Saved NaN/infinity is not a real word')

    def ratio(self):
        bits = int.from_bytes(bytes.fromhex(self.le), 'little')
        sign = -1 if bits >> 63 else 1
        exp = (bits >> 52) & 2047
        frac = bits & ((1 << 52) - 1)
        n = frac if exp == 0 else (1 << 52) + frac
        shift = -1074 if exp == 0 else exp - 1075
        return rational(sign * (n << max(shift, 0)), 1 << max(-shift, 0))

@dataclass(frozen=True)
class Vector:
    words: tuple

@dataclass(frozen=True)
class Ratio:
    n: int
    d: int

    def __post_init__(self):
        if rational(self.n, self.d) != (self.n, self.d):
            raise ValueError('Canonical exact fraction required')

@dataclass(frozen=True)
class Ref:
    record_id: int

def round_even(n, d):
    bounded(n, d)
    if n < 0 or d <= 0:
        raise ValueError('Nonnegative ties-to-even operands required')
    q, r = divmod(n, d)
    return q + (2*r > d or (2*r == d and q & 1))

def binary64(n, d=1):
    """Exact RN-even conversion, including subnormals; reject overflow."""
    n, d = rational(n, d)
    if max(abs(n).bit_length(),d.bit_length())>1100:
        raise ValueError('Fixed binary64 conversion operand gate')
    sign = 1 if n < 0 else 0
    n = abs(n)
    if not n:
        return Word('0000000000000000')
    k = n.bit_length() - d.bit_length()
    if (n < (d << k)) if k >= 0 else ((n << -k) < d):
        k -= 1
    if k < -1022:
        m = round_even(n << 1074, d)
        if m > 1 << 52:
            raise ArithmeticError('Subnormal conversion invariant')
        bits = (sign << 63) | m
    else:
        shift = 52-k
        m = round_even(n << max(shift, 0), d << max(-shift, 0))
        if m == 1 << 53:
            m >>= 1
            k += 1
        if k > 1023 or not (1 << 52) <= m < (1 << 53):
            raise ValueError('Binary64 conversion overflow/invariant')
        bits = (sign << 63) | ((k+1023) << 52) | (m-(1 << 52))
    return Word(bits.to_bytes(8, 'little').hex())

def canonical_json(value):
    """Lossless, explicit projection; does not confuse tuple with JSON list."""
    if isinstance(value, Word):
        return {'f64_le': value.le}
    if isinstance(value, Vector):
        return {'vector_f64_le': [w.le for w in value.words]}
    if isinstance(value, Ratio):
        return {'fraction': [str(value.n), str(value.d)]}
    if isinstance(value, Ref):
        return {'original_record_id': value.record_id}
    if type(value) is bytes:
        return {'bytes_hex': value.hex()}
    if type(value) is tuple:
        return {'tuple': [canonical_json(x) for x in value]}
    if type(value) is list:
        return [canonical_json(x) for x in value]
    if type(value) is dict:
        return {k: canonical_json(x) for k, x in value.items()}
    if value is None or type(value) in (str, int, bool):
        return value
    raise TypeError('Unregistered saved value: '+type(value).__name__)
