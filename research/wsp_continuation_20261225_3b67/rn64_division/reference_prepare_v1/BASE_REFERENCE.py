"""Independent exact rational oracle for restricted binary64 arithmetic.

No HIA shift/jam code, host float, NumPy or libm is used. The rounding oracle
searches the monotone nonnegative finite encoding lattice and compares exact
rational distances. Error priority is extent first, then ordered execution.
Importing this module performs no oracle evaluation or case generation.
"""
from fractions import Fraction
import hashlib

SIGN = 1 << 63
MAX_FINITE_WORD = 0x7fefffffffffffff
INVALID = 0x7ff8000000000001
OVERFLOW = 0x7ff8000000000002
BAD_EXTENT = 0x7ff8000000000003
ERROR_WORDS = (INVALID, OVERFLOW, BAD_EXTENT)


def require_word(word):
    if type(word) is not int or not 0 <= word < 1 << 64:
        raise ValueError('exact u64 word required')


def finite(word):
    require_word(word)
    return (word >> 52) & 2047 != 2047


def exact_value(word):
    require_word(word)
    exponent = (word >> 52) & 2047
    if exponent == 2047:
        raise ValueError('nonfinite input is outside the rational domain')
    significand = word & ((1 << 52) - 1)
    if exponent:
        significand += 1 << 52
        power = exponent - 1075
    else:
        power = -1074
    magnitude = (Fraction(significand << power) if power >= 0 else
                 Fraction(significand, 1 << (-power)))
    return -magnitude if word & SIGN else magnitude


def round_exact(value, zero_sign=0):
    """Nearest point of the exact finite lattice; midpoint ties use word parity."""
    if not isinstance(value, Fraction) or type(zero_sign) is not int or zero_sign not in (0, 1):
        raise ValueError('exact Fraction and explicit zero sign required')
    if not value:
        return zero_sign << 63
    sign = SIGN if value < 0 else 0
    magnitude = abs(value)
    maximum = exact_value(MAX_FINITE_WORD)
    # The next extended-format point is 2**1024. Half its spacing from
    # max-finite is 2**970; equality rounds to the even overflowing endpoint.
    if magnitude > maximum:
        return sign | MAX_FINITE_WORD if magnitude < maximum + (1 << 970) else OVERFLOW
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
    return round_exact(value, int(left == right == SIGN))


def mul_words(left, right):
    if not finite(left) or not finite(right):
        return INVALID
    return round_exact(exact_value(left) * exact_value(right), (left ^ right) >> 63)


def result_status(result):
    require_word(result)
    if result in ERROR_WORDS:
        return result & 3
    if not finite(result):
        raise ValueError('oracle returned an unregistered nonfinite result word')
    return 0


def dot53_bytes(raw, *, trace=None):
    if type(raw) is not bytes:
        raise ValueError('exact immutable bytes required')
    if len(raw) != 848:
        return BAD_EXTENT
    accumulator = 0
    for index in range(53):
        left = int.from_bytes(raw[8 * index:8 * index + 8], 'little')
        right = int.from_bytes(raw[424 + 8 * index:432 + 8 * index], 'little')
        product = mul_words(left, right)
        row = {'index': index, 'left_word': left, 'right_word': right,
               'accumulator_before': accumulator, 'rounded_product': product}
        if result_status(product):
            if trace is not None:
                trace.append(row)
            return product
        total = add_words(accumulator, product)
        row['rounded_sum'] = total
        if trace is not None:
            trace.append(row)
        if result_status(total):
            return total
        accumulator = total
    return accumulator


def buffers(case):
    arguments = case['arguments']
    if type(arguments) is not list or len(arguments) != 2:
        raise ValueError('exact borrowed readbuf plus mutbuf argument pair required')
    if any(type(arg) is not dict or set(arg) != {'bytes_hex'} or
           type(arg['bytes_hex']) is not str for arg in arguments):
        raise ValueError('byte-hex arguments required')
    return tuple(bytes.fromhex(arg['bytes_hex']) for arg in arguments)


def expected(case, *, dot_trace=None):
    function = case['function']
    extent = {'f64_add_rne': 16, 'f64_mul_rne': 16, 'f64_dot53_rne': 848}
    if function not in extent:
        raise ValueError('unknown frozen function')
    raw, initial = buffers(case)
    if len(raw) != extent[function] or len(initial) != 8:
        return BAD_EXTENT
    if function == 'f64_dot53_rne':
        return dot53_bytes(raw, trace=dot_trace)
    left, right = int.from_bytes(raw[:8], 'little'), int.from_bytes(raw[8:], 'little')
    return add_words(left, right) if function == 'f64_add_rne' else mul_words(left, right)


def observation(case, result):
    """All public exports return u32 status and both borrowed-buffer identities."""
    raw, initial = buffers(case)
    status = result_status(result)
    output = initial if status else result.to_bytes(8, 'little')
    def buffer(index, kind, data):
        return {'argument': index, 'kind': kind, 'byte_length': len(data),
                'sha256': hashlib.sha256(data).hexdigest()}
    return {'status': 'returned', 'values': [status],
            'buffers': [buffer(0, 'readbuf', raw), buffer(1, 'mutbuf', output)]}
