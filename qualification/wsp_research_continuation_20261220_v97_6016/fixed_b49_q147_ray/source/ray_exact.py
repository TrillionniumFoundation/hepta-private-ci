"""Exact fixed-B49/Q147 ray geometry. No model, BLAS, solver, or IO."""
from fractions import Fraction as F

ZERO = F(0)
ONE = F(1)
Q_INDICES = tuple(range(144)) + (192, 193, 194)
B_INDICES = tuple(range(144, 192)) + (195,)


def need(ok, message):
    if not ok:
        raise ValueError(message)


def finite_word(raw, fraction_bits=52, exponent_bits=11):
    size = (1 + fraction_bits + exponent_bits) // 8
    need(type(raw) is bytes and len(raw) == size, "exact binary word extent")
    bits = int.from_bytes(raw, "little")
    frac = bits & ((1 << fraction_bits) - 1)
    exponent = (bits >> fraction_bits) & ((1 << exponent_bits) - 1)
    need(exponent != (1 << exponent_bits) - 1, "finite IEEE word required")
    bias = (1 << (exponent_bits - 1)) - 1
    mantissa = frac if exponent == 0 else (1 << fraction_bits) + frac
    shift = 1 - bias - fraction_bits if exponent == 0 else exponent - bias - fraction_bits
    value = F(mantissa << shift) if shift >= 0 else F(mantissa, 1 << -shift)
    return -value if bits >> (size * 8 - 1) else value


def words64(raw, count):
    need(type(raw) is bytes and len(raw) == 8 * count, "complete F64 word array")
    return tuple(finite_word(raw[8*i:8*i+8]) for i in range(count))


def _round_ratio_even(numerator, denominator):
    q, r = divmod(numerator, denominator)
    twice = 2 * r
    return q + int(twice > denominator or (twice == denominator and q % 2 == 1))


def round_binary(value, fraction_bits=52, exponent_bits=11, zero_sign=0):
    """One exact rational -> IEEE RN ties-to-even. Never converts via float."""
    need(type(value) is F and zero_sign in (0, 1), "exact rational and explicit zero sign")
    size = (1 + fraction_bits + exponent_bits) // 8
    need((fraction_bits, exponent_bits) in ((52, 11), (23, 8)), "only admitted IEEE types")
    sign = int(value < 0) if value else zero_sign
    if not value:
        return (sign << (size*8-1)).to_bytes(size, "little")
    numerator, denominator = abs(value.numerator), value.denominator
    bias = (1 << (exponent_bits - 1)) - 1
    emin, emax = 1 - bias, bias
    exponent = numerator.bit_length() - denominator.bit_length()
    below = numerator < (denominator << exponent) if exponent >= 0 else (numerator << -exponent) < denominator
    if below:
        exponent -= 1
    power = max(exponent, emin) - fraction_bits
    if power >= 0:
        mantissa = _round_ratio_even(numerator, denominator << power)
    else:
        mantissa = _round_ratio_even(numerator << -power, denominator)
    if exponent < emin:
        need(0 <= mantissa <= 1 << fraction_bits, "subnormal/normal boundary")
        encoded_exponent = int(mantissa == 1 << fraction_bits)
        encoded_fraction = 0 if encoded_exponent else mantissa
    else:
        if mantissa == 1 << (fraction_bits+1):
            mantissa >>= 1
            exponent += 1
        need(exponent <= emax, "finite rounding overflow refused")
        need(1 << fraction_bits <= mantissa < 1 << (fraction_bits+1), "normal significand")
        encoded_exponent = exponent + bias
        encoded_fraction = mantissa - (1 << fraction_bits)
    bits = (sign << (size*8-1)) | (encoded_exponent << fraction_bits) | encoded_fraction
    return bits.to_bytes(size, "little")


def body_to_q147(body):
    words64(body, 196)
    return b"".join(body[row*384:(row+1)*384] + body[(192+row)*8:(193+row)*8] for row in range(3))


def replace_q147(fixed_b_body, q147):
    words64(fixed_b_body, 196)
    words64(q147, 147)
    out = bytearray(fixed_b_body)
    for row in range(3):
        out[row*384:(row+1)*384] = q147[row*392:row*392+384]
        out[(192+row)*8:(193+row)*8] = q147[row*392+384:(row+1)*392]
    need(all(out[i*8:(i+1)*8] == fixed_b_body[i*8:(i+1)*8] for i in B_INDICES),
         "all B49 words preserved")
    return bytes(out)


def squared_distance(left, right):
    need(len(left) == len(right) and len(left) % 8 == 0, "same exact F64 extent")
    return sum(((a-b)**2 for a, b in zip(words64(left, len(left)//8), words64(right, len(right)//8))), ZERO)


def affine_q(parent_q, target_q, hidden49):
    """Logical order: each row's 48 weights followed by its bias."""
    origin, endpoint = words64(parent_q, 147), words64(target_q, 147)
    need(len(hidden49) == 49 and all(type(x) is F for x in hidden49) and hidden49[48] == 1,
         "exact fixed H49 with unit bias")
    need(all(abs(x) <= 1 for x in hidden49), "original bounded hidden")
    coefficients = []
    for row in range(3):
        start = 49 * row
        intercept = sum((origin[start+j] * hidden49[j] for j in range(49)), ZERO)
        slope = sum(((endpoint[start+j]-origin[start+j]) * hidden49[j] for j in range(49)), ZERO)
        coefficients.append((intercept, slope))
    return coefficients


def affine_scores(q_lines, fixed_b_scores6):
    b = words64(fixed_b_scores6, 6)
    need(b[0] == 0 and b[4] == -b[5], "original paired returned terminal words")
    need(len(q_lines) == 3, "three continuation channels")
    # Constants below are retained machine B outputs. This is NOT exact-real sigmoid arithmetic.
    return [(ZERO, ZERO), *q_lines, (b[4], ZERO), (b[5], ZERO)]


def constraints(lines, desired, legal, source_id):
    need(len(lines) == len(legal) == 6 and all(type(v) is bool for v in legal), "original six-action mask")
    need(type(desired) is int and 0 <= desired < 6 and legal[desired], "desired action legal")
    answer = []
    for other in range(6):
        if not legal[other] or other == desired:
            continue
        alpha = lines[desired][0] - lines[other][0]
        beta = lines[desired][1] - lines[other][1]
        answer.append({"alpha": alpha, "beta": beta, "strict": other < desired,
                       "witness": {"source": source_id, "desired": desired, "other": other}})
    return answer


class Interval:
    """Intersection of [0,1] and finite rational affine strict/non-strict half-lines."""
    def __init__(self):
        self.lower, self.upper = ZERO, ONE
        self.lower_closed = self.upper_closed = True
        self.lower_witness, self.upper_witness = "lambda>=0", "lambda<=1"
        self.constant_failures = []
        self.rows = self.strict_rows = 0

    def add(self, row):
        alpha, beta, strict = row["alpha"], row["beta"], row["strict"]
        need(type(alpha) is F and type(beta) is F and type(strict) is bool, "exact affine constraint")
        self.rows += 1
        self.strict_rows += int(strict)
        if not beta:
            if alpha < 0 or (strict and alpha == 0):
                if len(self.constant_failures) < 16:
                    self.constant_failures.append(row["witness"])
            return
        boundary = -alpha / beta
        closed = not strict
        if beta > 0:
            if boundary > self.lower or (boundary == self.lower and self.lower_closed and not closed):
                self.lower, self.lower_closed, self.lower_witness = boundary, closed, row["witness"]
        elif boundary < self.upper or (boundary == self.upper and self.upper_closed and not closed):
            self.upper, self.upper_closed, self.upper_witness = boundary, closed, row["witness"]

    def empty(self):
        return bool(self.constant_failures) or self.lower > self.upper or (
            self.lower == self.upper and not (self.lower_closed and self.upper_closed))

    def contains(self, value):
        return not self.empty() and (value > self.lower or (self.lower_closed and value == self.lower)) and (
            value < self.upper or (self.upper_closed and value == self.upper))

    def midpoint(self):
        need(not self.empty() and self.upper > 0, "no positive ray candidate")
        value = (self.lower + self.upper) / 2
        need(value > 0 and self.contains(value), "single predetermined midpoint is admissible")
        return value

    def record(self):
        return {"lower": str(self.lower), "upper": str(self.upper),
                "lower_closed": self.lower_closed, "upper_closed": self.upper_closed,
                "lower_witness": self.lower_witness, "upper_witness": self.upper_witness,
                "empty": self.empty(), "constant_failures_first16": self.constant_failures,
                "rows": self.rows, "strict_rows": self.strict_rows}


def row_record(row):
    return {**row, "alpha": str(row["alpha"]), "beta": str(row["beta"])}


def primary_and_storage_diagnostics(parent_q, target_q, lam):
    """One primary F64 parameter set; RN32 values are arithmetic counterfactuals only."""
    need(type(lam) is F and 0 <= lam <= 1, "one rational ray point")
    origin, endpoint = words64(parent_q, 147), words64(target_q, 147)
    ideal = tuple(a+lam*(b-a) for a,b in zip(origin,endpoint))
    # Preserve endpoint words and unchanged values, including signed zero.
    primary_parts = []
    for i, (a,b,value) in enumerate(zip(origin,endpoint,ideal)):
        if lam == 0:
            part = parent_q[8*i:8*i+8]
        elif lam == 1:
            part = target_q[8*i:8*i+8]
        elif a == b:
            part = parent_q[8*i:8*i+8]
        else:
            part = round_binary(value)
        primary_parts.append(part)
    primary = b"".join(primary_parts)
    stored = words64(primary,147)
    direct32 = tuple(finite_word(round_binary(x,23,8),23,8) for x in ideal)
    via64_32 = tuple(finite_word(round_binary(x,23,8),23,8) for x in stored)
    errors64 = tuple(abs(x-y) for x,y in zip(stored,ideal))
    errors32 = tuple(abs(x-y) for x,y in zip(via64_32,ideal))
    def row_l1(errors):
        return tuple(sum(errors[49*r:49*(r+1)], ZERO) for r in range(3))
    diagnostics = {
        "primary_dtype": "F64", "primary_rounding": "exact rational -> RN64 ties-to-even",
        "one_primary_candidate": True,
        "lambda": str(lam), "F64_max_abs_storage_error": str(max(errors64)),
        "F64_row_L1_storage_error": [str(x) for x in row_l1(errors64)],
        "RN32_of_primary_F64_max_abs_storage_error": str(max(errors32)),
        "RN32_of_primary_F64_row_L1_storage_error": [str(x) for x in row_l1(errors32)],
        "direct_RN32_vs_RN32_of_F64_value_differences": sum(a != b for a,b in zip(direct32,via64_32)),
        "RN32_quality_evaluations": 0, "RN32_not_a_second_eligible_checkpoint": True,
        "storage_bounds_do_not_bound_BLAS_rounding_or_new_trajectories": True}
    return primary, ideal, diagnostics


def stored_score_error_bound(stored_q, ideal, hidden49):
    actual = words64(stored_q,147)
    return tuple(sum((abs(actual[49*r+j]-ideal[49*r+j])*abs(hidden49[j])
                      for j in range(49)),ZERO) for r in range(3))
