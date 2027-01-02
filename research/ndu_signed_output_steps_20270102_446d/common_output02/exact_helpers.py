import hashlib, json, struct
from fractions import Fraction as Q
UNIT = 1 << 1074

def require(v, message):
    if not v: raise ValueError(message)

def sha(b): return hashlib.sha256(b).hexdigest()

def fraction(x):
    require(type(x) is dict and set(x) == {'numerator', 'denominator'}, 'fraction fields')
    a, b = int(x['numerator']), int(x['denominator'])
    require(b > 0 and max(abs(a).bit_length(), b.bit_length()) <= 65536, 'fraction bound')
    return Q(a, b)

def encode(x):
    if isinstance(x, Q): return {'numerator': str(x.numerator), 'denominator': str(x.denominator)}
    if isinstance(x, dict): return {k: encode(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)): return [encode(v) for v in x]
    return x

def units(word):
    e, m = (word >> 52) & 2047, word & ((1 << 52) - 1)
    require(e != 2047, 'nonfinite word')
    x = m if e == 0 else ((1 << 52) + m) << (e - 1)
    return -x if word >> 63 else x

def bits(v): return struct.unpack('<Q', struct.pack('<d', v))[0]

def exact(v): return Q(units(bits(v)), UNIT)

def word(v): return {'word_hex': format(bits(v), '016x'), 'float_hex': v.hex()}

def write_once(path, value):
    with path.open('x') as f:
        json.dump(encode(value), f, ensure_ascii=False, indent=2, allow_nan=False)
        f.write('\n')
