"""Unexecuted R1 wider-domain bounded-limb mirror; R0 remains preserved.

All multiword values are little-endian base-2**16 digits. Python integers only
hold explicitly bounded scalar/column values; no whole multiword value is
converted to an integer to choose an action. The bigint reference is separate.
"""
K = 65536
F = 10000
LOW_EXPONENT = 1016
DENOMINATOR_BITS = 59
ATANH_SHIFT = 10
ATANH_TERMS = 10
LOG_ABS_BITS = 184
WEIGHTED_ABS_BITS = 244
OUTPUT_ABS_BITS = 122
FINAL_SHIFT = 123
MAX_ACTION = 64512
D = 1 << DENOMINATOR_BITS
MASK = 65535
FEES = (0, 1, 5, 10, 50)
MIN_BITS = 0x3F80000000000000
MAX_BITS = 0x3FEFC00000000000
MIN_FACTOR = 7014400
MAX_FACTOR = 1300480000
BAD_INPUT = 0xFFFFFFFF
UNCERTAIN = 0xFFFFFFFD
BAD_INTERNAL = 0xFFFFFFFC


class LimbGuard(ArithmeticError):
    pass


class InputGuard(ValueError):
    pass


class Uncertain(ValueError):
    pass


def need(ok, message):
    if type(ok) is not bool or not ok:
        raise LimbGuard(message)


def u64(x):
    need(type(x) is int and 0 <= x < 1 << 64, "u64 scalar")
    return x


def valid(a):
    need(type(a) is list and 1 <= len(a) <= 24
         and all(type(x) is int and 0 <= x <= MASK for x in a), "limb vector")
    return a


def zero(cap):
    need(type(cap) is int and 1 <= cap <= 24, "limb capacity")
    return [0]*cap


def small(x, cap):
    u64(x)
    out = zero(cap)
    for i in range(min(4, cap)):
        out[i] = (x >> (16*i)) & MASK
    need(cap >= 4 or x >> (16*cap) == 0, "small conversion capacity")
    return out


def compare(a, b):
    valid(a); valid(b)
    need(len(a) == len(b), "compare capacity")
    for i in range(len(a)-1, -1, -1):
        if a[i] != b[i]:
            return 1 if a[i] > b[i] else -1
    return 0


def is_zero(a):
    valid(a)
    return not any(a)


def add(a, b):
    valid(a); valid(b)
    need(len(a) == len(b), "add capacity")
    out, carry = zero(len(a)), 0
    for i in range(len(a)):
        v = u64(a[i]+b[i]+carry)
        out[i], carry = v & MASK, v >> 16
    need(carry == 0, "addition overflow")
    return out


def increment(a):
    valid(a)
    return add(a, small(1, len(a)))


def subtract(a, b):
    valid(a); valid(b)
    need(len(a) == len(b), "subtract capacity")
    out, borrow = zero(len(a)), 0
    for i in range(len(a)):
        v = u64(65536+a[i]-b[i]-borrow)
        out[i], borrow = v & MASK, int(v < 65536)
    need(borrow == 0, "negative unsigned subtraction")
    return out


def multiply_small(a, factor):
    valid(a); u64(factor)
    need(factor < 1 << 32, "two-digit scalar factor")
    ds = (factor & MASK, factor >> 16)
    out, carry = zero(len(a)), 0
    for col in range(len(a)+2):
        value = carry
        for j in range(2):
            i = col-j
            if 0 <= i < len(a):
                value = u64(value+u64(a[i]*ds[j]))
        digit, carry = value & MASK, value >> 16
        if col < len(a):
            out[col] = digit
        else:
            need(digit == 0, "scalar product high digit")
    need(carry == 0, "scalar product final carry")
    return out


def multiply(a, b):
    valid(a); valid(b)
    need(len(a) <= 12 and len(b) <= 12 and len(a)+len(b) <= 24, "product capacities")
    out, carry = zero(len(a)+len(b)), 0
    for col in range(len(out)):
        value = carry
        lo, hi = max(0, col-len(b)+1), min(len(a)-1, col)
        for i in range(lo, hi+1):
            value = u64(value+u64(a[i]*b[col-i]))
        need(value < 12*(1 << 32), "diagonal carry bound")
        out[col], carry = value & MASK, value >> 16
    need(carry == 0, "full product final carry")
    return out


def divide_small(a, denominator):
    valid(a); u64(denominator)
    need(0 < denominator < 1 << 32, "small positive divisor")
    out, remainder = zero(len(a)), 0
    for i in range(len(a)-1, -1, -1):
        value = u64((remainder << 16)+a[i])
        need(value < 1 << 48, "small division column")
        out[i], remainder = divmod(value, denominator)
        need(out[i] <= MASK, "quotient digit")
    return out, remainder


def shift_left(a, shift):
    valid(a)
    need(type(shift) is int and 0 <= shift <= 15, "small shift")
    out, carry = zero(len(a)), 0
    for i in range(len(a)):
        value = u64((a[i] << shift)+carry)
        out[i], carry = value & MASK, value >> 16
    need(carry == 0, "left shift overflow")
    return out


def bracket_division(numerator, denominator):
    valid(numerator); valid(denominator)
    need(len(numerator) == len(denominator) == 8 and not is_zero(denominator), "bracket divide")
    remainder, quotient = numerator[:], 0
    for bit in range(15, -1, -1):
        trial = shift_left(denominator, bit)
        if compare(remainder, trial) >= 0:
            remainder = subtract(remainder, trial)
            quotient += 1 << bit
    need(compare(remainder, denominator) < 0 and quotient <= MAX_ACTION, "bounded bracket quotient")
    return quotient, remainder


def shift_right(a, shift, cap, upward=False):
    valid(a)
    need(type(shift) is int and 0 <= shift < 16*len(a)
         and type(upward) is bool, "right shift")
    out = zero(cap)
    whole, bits = divmod(shift, 16)
    dropped = any(a[:whole]) or bool(bits and (a[whole] & ((1 << bits)-1)))
    for j in range(cap):
        i = j+whole
        lo = a[i] if i < len(a) else 0
        hi = a[i+1] if i+1 < len(a) else 0
        out[j] = ((lo >> bits) | ((hi << (16-bits)) if bits else 0)) & MASK
    top = whole+cap
    need(top >= len(a) or ((a[top] >> bits) == 0 and not any(a[top+1:])),
         "right shift destination capacity")
    return increment(out) if upward and dropped else out


def q192_product(a, b, upward):
    need(len(a) == len(b) == 12 and type(upward) is bool, "Q192 product")
    raw = multiply(a, b)
    out = raw[12:]
    return increment(out) if upward and any(raw[:12]) else out


def initial_ratio(n, denominator):
    u64(n); u64(denominator)
    need(n <= 10050 and 0 < denominator < 1 << 32
         and (n << ATANH_SHIFT) < denominator, "narrow ratio")
    raw = zero(13); raw[12] = n
    quotient, remainder = divide_small(raw, denominator)
    need(quotient[12] == 0, "Q192 ratio capacity")
    low = quotient[:12]
    return low, increment(low) if remainder else low[:]


def log_magnitude(n, denominator):
    low_z, high_z = initial_ratio(n, denominator)
    if n == 0:
        return low_z, high_z
    low_square = q192_product(low_z, low_z, False)
    high_square = q192_product(high_z, high_z, True)
    low_power, high_power = low_z, high_z
    low_total, high_total = zero(12), zero(12)
    for r in range(ATANH_TERMS):
        low_term, _ = divide_small(multiply_small(low_power, 2), 2*r+1)
        high_term, rem = divide_small(multiply_small(high_power, 2), 2*r+1)
        if rem:
            high_term = increment(high_term)
        low_total, high_total = add(low_total, low_term), add(high_total, high_term)
        if r+1 < ATANH_TERMS:
            low_power = q192_product(low_power, low_square, False)
            high_power = q192_product(high_power, high_square, True)
    high_total = increment(high_total)
    need(low_total[11] < 1 << (LOG_ABS_BITS-176) and high_total[11] < 1 << (LOG_ABS_BITS-176), "log magnitude below 2**184")
    return low_total, high_total

def signed(sign, magnitude):
    valid(magnitude)
    need(type(sign) is int and sign in (-1, 0, 1), "signed magnitude tag")
    if is_zero(magnitude):
        return 0, magnitude
    need(sign != 0, "nonzero signed magnitude")
    return sign, magnitude


def signed_compare(a, b):
    sa, aa = signed(*a); sb, bb = signed(*b)
    need(len(aa) == len(bb), "signed comparison capacity")
    if sa != sb:
        return 1 if sa > sb else -1
    return sa*compare(aa, bb)


def signed_add(a, b):
    sa, aa = signed(*a); sb, bb = signed(*b)
    need(len(aa) == len(bb), "signed addition capacity")
    if sa == 0:
        return sb, bb[:]
    if sb == 0:
        return sa, aa[:]
    if sa == sb:
        return signed(sa, add(aa, bb))
    order = compare(aa, bb)
    if order >= 0:
        return signed(sa, subtract(aa, bb))
    return signed(sb, subtract(bb, aa))


def factor(encoded_j, y, fee):
    need(type(encoded_j) is int and K-MAX_ACTION <= encoded_j <= K+MAX_ACTION
         and type(y) is int and y in (-1, 1) and type(fee) is int
         and fee in FEES, "wealth factor arguments")
    positive = encoded_j >= K
    magnitude = encoded_j-K if positive else K-encoded_j
    base = u64(F*K-fee*magnitude)
    term = u64(F*magnitude)
    value = u64(base+term if positive == (y == 1) else base-term)
    need(MIN_FACTOR <= value <= MAX_FACTOR, "positive wealth factor")
    return value


def adjacent_log(left_value, right_value):
    u64(left_value); u64(right_value)
    need(MIN_FACTOR <= min(left_value, right_value)
         and max(left_value, right_value) <= MAX_FACTOR, "factor interval")
    difference = abs(right_value-left_value)
    low, high = log_magnitude(difference, u64(right_value+left_value))
    if right_value >= left_value:
        return signed(1, low), signed(1, high)
    return signed(-1, high), signed(-1, low)


def weighted(log_interval, weight):
    u64(weight)
    need(weight <= D, "exact probability numerator")
    factor_digits = small(weight, 4)
    return tuple(signed(sign, multiply(magnitude, factor_digits))
                 for sign, magnitude in log_interval)


def endpoint_to_q128(value, ceiling):
    sign, magnitude = signed(*value)
    need(len(magnitude) == 16 and magnitude[15] < 1 << (WEIGHTED_ABS_BITS-240)
         and type(ceiling) is bool, "signed weighted width")
    upward = (sign > 0 and ceiling) or (sign < 0 and not ceiling)
    out = shift_right(magnitude, FINAL_SHIFT, 8, upward)
    need(out[7] < 1 << (OUTPUT_ABS_BITS-112), "signed Q128 absolute width")
    return signed(sign, out)


def decision_interval(p, fee, left, right):
    need(type(p) is int and D//128 <= p <= 127*D//128 and right == left+1,
         "weighted adjacent gain arguments")
    minus = adjacent_log(factor(left, -1, fee), factor(right, -1, fee))
    plus = adjacent_log(factor(left, 1, fee), factor(right, 1, fee))
    wm, wp = weighted(minus, D-p), weighted(plus, p)
    low = endpoint_to_q128(signed_add(wm[0], wp[0]), False)
    high = endpoint_to_q128(signed_add(wm[1], wp[1]), True)
    need(signed_compare(low, high) <= 0, "ordered Q128 enclosure")
    return low, high


def exact_bracket(p, fee):
    u64(p); u64(fee)
    need(D//128 <= p <= 127*D//128 and fee in FEES, "bracket input")
    twice = u64(2*p)
    signal_positive = twice >= D
    signal_magnitude = twice-D if signal_positive else D-twice
    left_side = multiply_small(small(signal_magnitude, 8), F)
    right_side = multiply_small(small(D, 8), fee)
    if compare(left_side, right_side) <= 0:
        return K, K, 0
    delta = subtract(left_side, right_side)
    numerator = multiply_small(multiply_small(delta, F), K)
    denominator = multiply_small(small(D, 8), F*F-fee*fee)
    quotient, remainder = bracket_division(numerator, denominator)
    upper = quotient+int(not is_zero(remainder))
    left, right = ((K+quotient, K+upper) if signal_positive else (K-upper, K-quotient))
    need(K-MAX_ACTION <= left <= right <= K+MAX_ACTION and right-left in (0, 1), "bracket result")
    return left, right, 1 if left == right else None


def probability_numerator(bits):
    if type(bits) is not int or not MIN_BITS <= bits <= MAX_BITS:
        raise InputGuard("probability domain")
    exponent = bits >> 52
    if not LOW_EXPONENT <= exponent <= 1022:
        raise InputGuard("probability exponent")
    mantissa = (1 << 52)+(bits & ((1 << 52)-1))
    p = u64(mantissa << (exponent-LOW_EXPONENT))
    need(D//128 <= p <= 127*D//128, "exact probability conversion")
    return p


def signed_bytes(value):
    sign, magnitude = signed(*value)
    need(len(magnitude) == 8 and magnitude[7] < 1 << (OUTPUT_ABS_BITS-112), "signed128 serialization")
    words = increment([MASK-x for x in magnitude]) if sign < 0 else magnitude
    return b"".join(x.to_bytes(2, "little") for x in words)


def evaluate(source, output_before, workspace_before):
    """Pure reference ABI; no borrowed external mutable buffer is written early."""
    if not all(type(x) is bytes for x in (source, output_before, workspace_before)):
        raise TypeError("reference buffers are immutable byte strings")
    if (len(source), len(output_before), len(workspace_before)) != (32, 96, 0):
        return BAD_INPUT, output_before, workspace_before
    try:
        if source[:8] != b"FEEINR01" or int.from_bytes(source[8:16], "little") != 1:
            raise InputGuard("input magic/version")
        bits, fee = (int.from_bytes(source[i:i+8], "little") for i in (16, 24))
        if fee not in FEES:
            raise InputGuard("fee domain")
        p = probability_numerator(bits)
        left, right, mode = exact_bracket(p, fee)
        if left == right:
            chosen, low, high = left, signed(0, zero(8)), signed(0, zero(8))
        else:
            low, high = decision_interval(p, fee, left, right)
            if low[0] > 0:
                chosen, mode = right, 3
            elif high[0] < 0:
                chosen, mode = left, 2
            else:
                raise Uncertain("strict adjacent comparison not proved")
        need(mode in (0, 1, 2, 3), "complete result mode")
        words = (1, bits, fee, left, right, chosen, mode)
        result = b"FEEOUTR1"+b"".join(u64(x).to_bytes(8, "little") for x in words)
        result += signed_bytes(low)+signed_bytes(high)
        need(len(result) == 96, "full output size")
        return 96, result, workspace_before
    except InputGuard:
        return BAD_INPUT, output_before, workspace_before
    except Uncertain:
        return UNCERTAIN, output_before, workspace_before
    except LimbGuard:
        return BAD_INTERNAL, output_before, workspace_before
