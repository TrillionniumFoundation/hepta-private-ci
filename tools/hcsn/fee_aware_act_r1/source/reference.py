"""Unexecuted R1 wider-domain reference; the R0 source remains preserved.

This module consumes an online binary64 probability word, not a saved policy
lookup table. It is a new mathematical implementation version; the original
fee-aware diagnostic, saved-data reader, and RNE converter remain unchanged.
"""
K = 1 << 16
F = 10000
DOMAIN_POWER = 7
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
T = 1 << 192
FEES = (0, 1, 5, 10, 50)
MIN_BITS = 0x3F80000000000000
MAX_BITS = 0x3FEFC00000000000
MIN_FACTOR = 7014400
MAX_FACTOR = 1300480000
INPUT_MAGIC = b"FEEINR01"
OUTPUT_MAGIC = b"FEEOUTR1"
INPUT_BYTES, OUTPUT_BYTES, WORK_BYTES = 32, 96, 0
INPUT_REFUSED = 0xFFFFFFFF
UNCERTAIN = 0xFFFFFFFD
INTERNAL_REFUSED = 0xFFFFFFFC


class InputRefusal(ValueError):
    pass


class IntervalRefusal(ValueError):
    def __init__(self, left, right, interval):
        super().__init__("adjacent utility interval does not have a strict sign")
        self.left, self.right, self.interval = left, right, interval


class InternalGuard(ArithmeticError):
    pass


def need(ok, message):
    if type(ok) is not bool or not ok:
        raise InternalGuard(message)


def ceil_div(n, d):
    need(type(n) is int and type(d) is int and d > 0, "integer division domain")
    return -((-n) // d)


def probability_numerator(bits):
    if type(bits) is not int or not MIN_BITS <= bits <= MAX_BITS:
        raise InputRefusal("positive finite binary64 probability outside [1/128,127/128]")
    exponent = (bits >> 52) & 2047
    if not LOW_EXPONENT <= exponent <= 1022:
        raise InputRefusal("probability exponent")
    mantissa = (1 << 52) | (bits & ((1 << 52)-1))
    numerator = mantissa << (exponent-LOW_EXPONENT)
    need(D//128 <= numerator <= 127*D//128, "exact common-denominator probability")
    return numerator


def decode_request(source):
    if type(source) is not bytes or len(source) != INPUT_BYTES:
        raise InputRefusal("exact input bytes")
    if source[:8] != INPUT_MAGIC or int.from_bytes(source[8:16], "little") != 1:
        raise InputRefusal("input magic/version")
    bits = int.from_bytes(source[16:24], "little")
    fee = int.from_bytes(source[24:32], "little")
    if fee not in FEES:
        raise InputRefusal("unsupported fee numerator")
    return bits, fee, probability_numerator(bits)


def bracket(p, fee):
    need(type(p) is int and D//128 <= p <= 127*D//128 and type(fee) is int and fee in FEES,
         "internal bracket inputs")
    signal = 2*p-D
    delta = F*abs(signal)-fee*D
    if delta <= 0:
        return {"left": 0, "right": 0, "mode": 0, "numerator": 0,
                "denominator": 1, "quotient": 0, "remainder": 0}
    numerator = K*F*delta
    denominator = D*(F*F-fee*fee)
    need(0 < numerator < 1 << 102 and 0 < denominator < 1 << 86, "bracket bit widths")
    quotient, remainder = divmod(numerator, denominator)
    upper = quotient + int(remainder != 0)
    left, right = ((quotient, upper) if signal > 0 else (-upper, -quotient))
    need(-MAX_ACTION <= left <= right <= MAX_ACTION and right-left in (0, 1), "exact adjacent bracket")
    return {"left": left, "right": right, "mode": 1 if left == right else None,
            "numerator": numerator, "denominator": denominator,
            "quotient": quotient, "remainder": remainder}


def factor_numerator(j, sign, fee):
    need(type(j) is int and -MAX_ACTION <= j <= MAX_ACTION and type(sign) is int
         and sign in (-1, 1) and type(fee) is int and fee in FEES, "factor input domain")
    value = F*K+F*sign*j-fee*abs(j)
    need(MIN_FACTOR <= value <= MAX_FACTOR < 1 << 31, "strict positive factor bounds")
    return value


def positive_atanh_q192(n, d):
    need(type(n) is int and type(d) is int and 0 <= n <= 10050
         and 0 < d < 1 << 32 and (n << ATANH_SHIFT) < d, "narrow positive atanh domain")
    if n == 0:
        return 0, 0
    zl, remainder = divmod(T*n, d)
    zu = zl + int(remainder != 0)
    need(0 <= zl <= zu <= 1 << (192-ATANH_SHIFT), "Q192 initial interval")
    sl, su = zl*zl//T, ceil_div(zu*zu, T)
    pl, pu, low, high = zl, zu, 0, 0
    for index in range(ATANH_TERMS):
        odd = 2*index+1
        low += (2*pl)//odd
        high += ceil_div(2*pu, odd)
        if index+1 < ATANH_TERMS:
            pl, pu = pl*sl//T, ceil_div(pu*su, T)
        need(0 <= pl <= pu <= 1 << (192-ATANH_SHIFT), "positive power enclosure range")
    high += 1
    need(0 <= low <= high < 1 << LOG_ABS_BITS, "positive partial sum and full tail")
    return low, high


def adjacent_log_q192(right_value, left_value):
    need(type(right_value) is int and type(left_value) is int
         and MIN_FACTOR <= min(right_value, left_value)
         and max(right_value, left_value) <= MAX_FACTOR
         and abs(right_value-left_value) <= 10050, "adjacent positive factor inputs")
    if right_value == left_value:
        return 0, 0
    low, high = positive_atanh_q192(abs(right_value-left_value), right_value+left_value)
    return (low, high) if right_value > left_value else (-high, -low)


def adjacent_gain_q128(p, fee, left, right):
    need(type(p) is int and D//128 <= p <= 127*D//128 and right == left+1, "weighted adjacent inputs")
    minus = adjacent_log_q192(factor_numerator(right, -1, fee), factor_numerator(left, -1, fee))
    plus = adjacent_log_q192(factor_numerator(right, 1, fee), factor_numerator(left, 1, fee))
    weighted_low = (D-p)*minus[0]+p*plus[0]
    weighted_high = (D-p)*minus[1]+p*plus[1]
    need(-(1 << WEIGHTED_ABS_BITS) < weighted_low <= weighted_high < 1 << WEIGHTED_ABS_BITS, "weighted signed intermediate")
    answer = weighted_low//(1 << FINAL_SHIFT), ceil_div(weighted_high, 1 << FINAL_SHIFT)
    need(-(1 << OUTPUT_ABS_BITS) < answer[0] <= answer[1] < 1 << OUTPUT_ABS_BITS, "signed Q128 output width")
    return answer, {"minus_log_q192": minus, "plus_log_q192": plus,
                    "weighted_low_q251": weighted_low, "weighted_high_q251": weighted_high}


def select(bits, fee):
    p = probability_numerator(bits)
    if type(fee) is not int or fee not in FEES:
        raise InputRefusal("unsupported fee numerator")
    exact = bracket(p, fee)
    left, right = exact["left"], exact["right"]
    if left == right:
        chosen, mode, interval, detail = left, exact["mode"], (0, 0), {}
    else:
        interval, detail = adjacent_gain_q128(p, fee, left, right)
        if interval[0] > 0:
            chosen, mode = right, 3
        elif interval[1] < 0:
            chosen, mode = left, 2
        else:
            raise IntervalRefusal(left, right, interval)
    return {"probability_bits": bits, "probability_numerator_q59": p, "fee_numerator": fee,
            "left": left, "right": right, "selected": chosen, "mode": mode,
            "interval_q128": interval, "bracket": exact, "log_detail": detail}


def encode_result(result):
    words = (1, result["probability_bits"], result["fee_numerator"],
             result["left"]+K, result["right"]+K, result["selected"]+K, result["mode"])
    low, high = result["interval_q128"]
    need(all(type(w) is int and 0 <= w < 1 << 64 for w in words), "output word types")
    need(type(low) is type(high) is int and -(1 << 127) <= low <= high < 1 << 127,
         "canonical signed128 endpoints")
    raw = OUTPUT_MAGIC+b"".join(w.to_bytes(8, "little") for w in words)
    raw += low.to_bytes(16, "little", signed=True)+high.to_bytes(16, "little", signed=True)
    need(len(raw) == OUTPUT_BYTES, "complete output representation")
    return raw


def evaluate(source, output_before, workspace_before):
    """Pure ABI reference: failure retains the complete external mutable bytes."""
    if not all(type(x) is bytes for x in (source, output_before, workspace_before)):
        raise TypeError("reference buffer values must be immutable bytes")
    if (len(source), len(output_before), len(workspace_before)) != (INPUT_BYTES, OUTPUT_BYTES, WORK_BYTES):
        return INPUT_REFUSED, output_before, workspace_before
    try:
        bits, fee, _ = decode_request(source)
        result = encode_result(select(bits, fee))
    except InputRefusal:
        return INPUT_REFUSED, output_before, workspace_before
    except IntervalRefusal:
        return UNCERTAIN, output_before, workspace_before
    except InternalGuard:
        return INTERNAL_REFUSED, output_before, workspace_before
    return OUTPUT_BYTES, result, workspace_before
