"""Independent exact rational oracle; no shift/jam arithmetic and no float casts.

Only finite binary32 inputs are admitted. Rounding is nearest, ties to even;
gradual underflow and signed zeros are retained. Overflow-to-infinity is a
status, never silently clamped. Dot is 64 ordered RN-multiply/RN-add steps.
"""
from fractions import Fraction
import hashlib

SIGN = 1 << 31
MAX_FINITE_WORD = 0x7f7fffff
INVALID = 1 << 32
OVERFLOW = 2 << 32
BAD_EXTENT = 3 << 32


def require_word(word):
    if type(word) is not int or not 0 <= word < 1 << 32:
        raise ValueError('exact u32 word required')


def finite(word):
    require_word(word)
    return (word >> 23) & 255 != 255


def exact_value(word):
    require_word(word)
    exponent = (word >> 23) & 255
    if exponent == 255:
        raise ValueError('nonfinite word is outside the rational domain')
    significand = word & ((1 << 23) - 1)
    if exponent:
        significand += 1 << 23
        power = exponent - 150
    else:
        power = -149
    magnitude = (Fraction(significand << power) if power >= 0 else
                 Fraction(significand, 1 << (-power)))
    return -magnitude if word & SIGN else magnitude


def round_exact(value, zero_sign=0):
    """Search the monotone finite encoding lattice, not the HIA algorithm."""
    if not isinstance(value, Fraction) or zero_sign not in (0, 1):
        raise ValueError('exact Fraction and explicit zero sign required')
    if value == 0:
        return zero_sign << 31
    sign = SIGN if value < 0 else 0
    magnitude = abs(value)
    maximum = exact_value(MAX_FINITE_WORD)
    # The next extended-format finite point is 2**128. Its midpoint with
    # max finite is max_finite + 2**103; the upper significand is even.
    if magnitude > maximum:
        return sign | MAX_FINITE_WORD if magnitude < maximum + (1 << 103) else OVERFLOW
    low, high = 0, MAX_FINITE_WORD
    while low < high:
        middle = (low + high + 1) // 2
        if exact_value(middle) <= magnitude:
            low = middle
        else:
            high = middle - 1
    lower = exact_value(low)
    if lower == magnitude:
        return sign | low
    upper_word = low + 1
    upper = exact_value(upper_word)
    down, up = magnitude - lower, upper - magnitude
    word = low if down < up or (down == up and low % 2 == 0) else upper_word
    return sign | word


def add_words(left, right):
    if not finite(left) or not finite(right):
        return INVALID
    value = exact_value(left) + exact_value(right)
    both_negative_zero = left == right == SIGN
    return round_exact(value, int(both_negative_zero))


def mul_words(left, right):
    if not finite(left) or not finite(right):
        return INVALID
    value = exact_value(left) * exact_value(right)
    return round_exact(value, (left ^ right) >> 31)


def dot64_bytes(raw, *, trace=None):
    if type(raw) is not bytes:
        raise ValueError('exact immutable bytes required')
    if len(raw) != 512:
        return BAD_EXTENT
    accumulator = 0
    for index in range(64):
        left = int.from_bytes(raw[4 * index:4 * index + 4], 'little')
        right = int.from_bytes(raw[256 + 4 * index:260 + 4 * index], 'little')
        product = mul_words(left, right)
        row = {'index': index, 'left_word': left, 'right_word': right,
               'accumulator_before': accumulator, 'rounded_product': product}
        if product >> 32:
            if trace is not None:
                trace.append(row)
            return product
        total = add_words(accumulator, product)
        row['rounded_sum'] = total
        if trace is not None:
            trace.append(row)
        if total >> 32:
            return total
        accumulator = total
    return accumulator


def expected(case, *, dot_trace=None):
    function = case['function']
    if function == 'f32_add_rne':
        return add_words(*case['arguments'])
    if function == 'f32_mul_rne':
        return mul_words(*case['arguments'])
    if function == 'f32_dot64_rne':
        if len(bytes.fromhex(case['arguments'][1]['bytes_hex'])) != 4:
            return BAD_EXTENT
        return dot64_bytes(bytes.fromhex(case['arguments'][0]['bytes_hex']), trace=dot_trace)
    raise ValueError('unknown frozen function')


def observation(case, result):
    """Bind the existing borrowed-byte u32 ABI separately from scalar u64."""
    if case['function'] != 'f32_dot64_rne':
        return {'status': 'returned', 'values': [result]}
    raw = bytes.fromhex(case['arguments'][0]['bytes_hex'])
    initial = bytes.fromhex(case['arguments'][1]['bytes_hex'])
    status = result >> 32
    output = initial if status else result.to_bytes(4, 'little')
    def buffer(index, kind, data):
        return {'argument': index, 'kind': kind, 'byte_length': len(data),
                'sha256': hashlib.sha256(data).hexdigest()}
    return {'status': 'returned', 'values': [status],
            'buffers': [buffer(0, 'readbuf', raw), buffer(1, 'mutbuf', output)]}
