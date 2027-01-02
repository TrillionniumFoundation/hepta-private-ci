"""Independent Fraction/RNE oracle for a captured read-only forecast request.

No filtering step, observation argument, Hepta import, machine-code loading,
randomness, state mutation or owner authority. This file is source-only until
the separately reviewed qualification envelope is actually executed.
"""
from fractions import Fraction

ONE = 0x3FF0000000000000
MIN_NORMAL = 1 << 52
MASK = (1 << 52) - 1
N = 1089
Q = 2178
INPUT_BYTES = 19328
MODEL_BYTES = 1712
STATE_BYTES = 17584
MASS_BASE = 160
STATE_BASE = 1744
MAX_ARITHMETIC = 1_000_000
TOTAL_ARITHMETIC = {"add": 0, "multiply": 0}


class Rejected(ValueError):
    def __init__(self, code, reason):
        self.code = code
        super().__init__(reason)


def need(condition, reason, code=10):
    if not condition:
        raise Rejected(code, reason)


def word(data, offset):
    need(type(data) is bytes and type(offset) is int and
         0 <= offset <= len(data) - 8, "u64 read range")
    return int.from_bytes(data[offset:offset + 8], "little")


def value(bits):
    need(type(bits) is int and 0 <= bits < 1 << 64, "binary64 word")
    exponent = (bits >> 52) & 2047
    need(exponent != 2047, "finite binary64")
    fraction = bits & MASK
    significand = fraction if exponent == 0 else (1 << 52) + fraction
    power = -1074 if exponent == 0 else exponent - 1075
    result = (Fraction(significand << power) if power >= 0
              else Fraction(significand, 1 << -power))
    return -result if bits >> 63 else result


def nearest(numerator, denominator):
    quotient, remainder = divmod(numerator, denominator)
    return quotient + int(2 * remainder > denominator or
                          (2 * remainder == denominator and quotient & 1))


def scaled_nearest(numerator, denominator, power):
    if power >= 0:
        numerator <<= power
    else:
        denominator <<= -power
    return nearest(numerator, denominator)


def rne(x):
    """Round a finite exact rational, independently of Core significand code."""
    need(type(x) is Fraction, "Fraction operand")
    sign = (1 << 63) if x < 0 else 0
    x = abs(x)
    if not x:
        return 0
    numerator, denominator = x.numerator, x.denominator
    exponent = numerator.bit_length() - denominator.bit_length()
    if exponent >= 0:
        if numerator < denominator << exponent:
            exponent -= 1
    elif numerator << -exponent < denominator:
        exponent -= 1
    if exponent < -1022:
        mantissa = scaled_nearest(numerator, denominator, 1074)
        need(mantissa <= 1 << 52, "subnormal rounding extent")
        return sign | mantissa
    if exponent > 1023:
        return sign | 0x7FF0000000000000
    mantissa = scaled_nearest(numerator, denominator, 52 - exponent)
    need(1 << 52 <= mantissa <= 1 << 53, "normal rounding extent")
    if mantissa == 1 << 53:
        mantissa >>= 1
        exponent += 1
    if exponent > 1023:
        return sign | 0x7FF0000000000000
    return sign | ((exponent + 1023) << 52) | (mantissa - (1 << 52))


class Arithmetic:
    def __init__(self):
        self.add_calls = 0
        self.multiply_calls = 0

    def tick(self):
        need(sum(TOTAL_ARITHMETIC.values()) <= MAX_ARITHMETIC,
             "reference arithmetic budget")

    def add(self, a, b):
        self.add_calls += 1
        TOTAL_ARITHMETIC["add"] += 1
        self.tick()
        return rne(value(a) + value(b))

    def multiply(self, a, b):
        self.multiply_calls += 1
        TOTAL_ARITHMETIC["multiply"] += 1
        self.tick()
        return rne(value(a) * value(b))

    def tree(self, values):
        current = list(values)
        need(0 < len(current) <= Q, "fixed-tree extent")
        while len(current) > 1:
            following = [self.add(current[i], current[i + 1])
                         for i in range(0, len(current) - 1, 2)]
            if len(current) & 1:
                following.append(current[-1])
            current = following
        return current[0]


def model_arrays(model, arithmetic):
    need(type(model) is bytes and len(model) == MODEL_BYTES, "model length")
    need(model[:8] == b"GPMODR00" and word(model, 8) == 1 and
         word(model, 16) == 33 and word(model, 24) == 64, "model header")
    arrays = [[word(model, base + 8 * i) for i in range(33)]
              for base in (128, 392, 656, 920, 1184, 1448)]
    bounds = ((0x3FE0000000000001, 0x3FEFFC0000000000),
              (0x3F40000000000000, 0x3FDFFFFFFFFFFFFF),
              (0x3F40000000000000, 0x3FDFFFFFFFFFFFFF),
              (0x3FE0000000000000, 0x3FEFFC0000000000),
              (0x3EB0000000000000, ONE), (0x3EB0000000000000, ONE))
    for array, (low, high) in zip(arrays, bounds):
        need(all(low <= item <= high for item in array), "model numeric range")
    p, pn, h, hn, _wp, _wh = arrays
    for i in range(33):
        need(arithmetic.add(ONE, p[i] ^ (1 << 63)) == pn[i] and
             arithmetic.add(ONE, h[i] ^ (1 << 63)) == hn[i], "rounded complement")
    return arrays


def pack_request(model, state):
    need(type(model) is bytes and len(model) == MODEL_BYTES, "model input extent")
    need(type(state) is bytes and len(state) == STATE_BYTES, "state input extent")
    return b"GPFCRV1\0" + (1).to_bytes(8, "little") + bytes(16) + model + state


def forecast(source, output_length=8, workspace_length=0):
    """Only return the next-observation bits for the supplied complete state.

    `source` is immutable bytes. A successful return is numeric structure and
    arithmetic evidence only; the original owner must authenticate the entire
    model and state independently. No history is generated or accepted here.
    """
    need(type(source) is bytes and len(source) == INPUT_BYTES, "request length")
    need(type(output_length) is int and output_length == 8 and
         type(workspace_length) is int and workspace_length == 0, "mutable extents")
    need(source[:8] == b"GPFCRV1\0" and word(source, 8) == 1 and
         word(source, 16) == 0 and word(source, 24) == 0, "request header")
    arithmetic = Arithmetic()
    model, state = source[32:STATE_BASE], source[STATE_BASE:]
    arrays = model_arrays(model, arithmetic)
    need(state[:8] == b"GPSTATR0" and word(state, 8) == 1 and
         word(state, 24) == 64 and word(state, 120) == 1 and
         word(state, 152) == 0 and state[32:64] == model[32:64], "state header/tag")
    t, history = word(state, 16), word(state, 64)
    need(t <= 64 and (t == 64 or history < (1 << t)), "cursor/history range")
    low = (959 - 14 * t) << 52
    masses = [word(state, MASS_BASE + 8 * i) for i in range(Q)]
    need(all(low <= mass <= ONE for mass in masses), "positive normal mass range")
    need(all(MIN_NORMAL <= word(state, off) <= ONE + 16384 for off in (128, 136))
         and 0x3D70000000000000 <= word(state, 144) <= 0x40A0000000000000,
         "retained scalar fields")
    mass_sum = arithmetic.tree(masses)
    need(ONE - 8192 <= mass_sum <= ONE + 4096, "mass-sum gate", 11)
    p, pn, h, hn, _wp, _wh = arrays
    terms = []
    for ip in range(33):
        for ih in range(33):
            i = 33 * ip + ih
            minus, plus = masses[i], masses[N + i]
            if t == 0:
                predicted_minus, predicted_plus = minus, plus
            else:
                predicted_minus = arithmetic.add(arithmetic.multiply(minus, hn[ih]),
                                                 arithmetic.multiply(plus, h[ih]))
                predicted_plus = arithmetic.add(arithmetic.multiply(plus, hn[ih]),
                                                arithmetic.multiply(minus, h[ih]))
            terms.append(arithmetic.add(arithmetic.multiply(predicted_plus, p[ip]),
                                        arithmetic.multiply(predicted_minus, pn[ip])))
    result = arithmetic.tree(terms)
    need(MIN_NORMAL <= result <= ONE, "strict probability range", 11)
    return {
        "probability_bits": result, "consumed_observations": t,
        "predicts_observation_ordinal": t + 1, "mass_sum_bits": mass_sum,
        "node_terms_bits": terms,
        "arithmetic": {"add": arithmetic.add_calls, "multiply": arithmetic.multiply_calls},
        "state_updated": False, "future_observation_supplied": False,
    }
