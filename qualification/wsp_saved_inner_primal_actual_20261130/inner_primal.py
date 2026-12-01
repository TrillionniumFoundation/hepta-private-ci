"""Exact audit of one saved delta and its RN64 represented Q words.

No I/O, NumPy, solver, policy evaluation, scale search or parameter repair.
All word vectors/slacks returned here are private when original inputs are used.
"""
from fractions import Fraction
import hashlib
import struct

WIDTH, MAX_ROWS, MAX_BITS = 147, 657, 8192
SIGN = 1 << 63
FRACTION_MASK = (1 << 52) - 1
NO_BUDGET = lambda: None


def bounded(value):
    value = Fraction(value)
    if max(abs(value.numerator).bit_length(), value.denominator.bit_length()) > MAX_BITS:
        raise OverflowError("retained rational bound")
    return value


def rational_word(word):
    if type(word) is not int or not 0 <= word < (1 << 64):
        raise ValueError("uint64 word required")
    exponent, mantissa = (word >> 52) & 2047, word & FRACTION_MASK
    if exponent == 2047:
        raise ValueError("finite original F64 word required")
    if exponent:
        mantissa += 1 << 52
        power = exponent - 1075
    else:
        power = -1074
    if word & SIGN:
        mantissa = -mantissa
    return bounded(Fraction(mantissa << power) if power >= 0
                   else Fraction(mantissa, 1 << -power))


def round_even_ratio(numerator, denominator):
    quotient, remainder = divmod(numerator, denominator)
    return quotient + int(2 * remainder > denominator or
                          (2 * remainder == denominator and quotient & 1))


def round_binary64(value, negative_zero=False):
    """Nearest, ties-to-even by integers; overflow is rejected, never saturated."""
    value = bounded(value)
    if not value:
        return SIGN if negative_zero else 0
    sign = SIGN if value < 0 else 0
    n, d = abs(value.numerator), value.denominator
    exponent = n.bit_length() - d.bit_length()
    below = n < (d << exponent) if exponent >= 0 else (n << -exponent) < d
    if below:
        exponent -= 1
    quantum = max(exponent - 52, -1074)
    mantissa = (round_even_ratio(n, d << quantum) if quantum >= 0
                else round_even_ratio(n << -quantum, d))
    if not mantissa:
        return sign
    if quantum == -1074 and mantissa < (1 << 52):
        return sign | mantissa
    if exponent < -1022:
        exponent = -1022
    if mantissa == (1 << 53):
        mantissa >>= 1
        exponent += 1
    if exponent > 1023:
        raise OverflowError("RN64 addition would be nonfinite")
    if not (1 << 52) <= mantissa < (1 << 53):
        raise ArithmeticError("normal significand range")
    return sign | ((exponent + 1023) << 52) | (mantissa - (1 << 52))


def add_binary64(left, right):
    """RN64 exact sum, including -0 + -0; exact cancellation gives +0."""
    total = bounded(rational_word(left) + rational_word(right))
    return round_binary64(total, left == SIGN and right == SIGN)


def words(raw, length):
    if type(raw) is not bytes or len(raw) != 8 * length:
        raise ValueError("complete little-endian F64 payload")
    return tuple(x[0] for x in struct.iter_unpack("<Q", raw))


def squared_norm(vector):
    result = Fraction(0)
    for value in vector:
        result = bounded(result + bounded(value * value))
    return result


def domain(vector, original_radius_squared, coordinate_radius):
    norm2 = squared_norm(vector)
    maximum = max(map(abs, vector))
    return {
        "norm_squared": norm2,
        "maximum_absolute_coordinate": maximum,
        "within_original_l2_ball": norm2 <= original_radius_squared,
        "within_B0_l2_ball": norm2 <= coordinate_radius * coordinate_radius,
        "within_B0_coordinate_box": maximum <= coordinate_radius,
    }


def certify(matrix, inner, parent_q, point, rows, *, budget=NO_BUDGET, audit=None):
    """Audit both p and RN64(q0+p)-q0 against all rows, without changing p.

    rows may be smaller only for manufactured controls; the real input adapter
    independently requires all 657 rows and all fixed whole-file/payload pins.
    audit is caller-owned failure-prefix data, not a successful-return marker.
    """
    if audit is None:
        audit = {}
    if type(audit) is not dict or audit:
        raise ValueError("empty caller-owned audit required")
    audit.update(status="STARTED", rows_completed=0, exact_products=0,
                 exact_product_attempts=0, represented_additions_attempted=0,
                 represented_additions_completed=0, raw_slacks=[],
                 represented_slacks=[])
    try:
        if type(rows) is not int or not 1 <= rows <= MAX_ROWS or not callable(budget):
            raise ValueError("bounded row count and cooperative budget")
        if type(matrix) is not bytes or len(matrix) != rows * WIDTH * 8:
            raise ValueError("complete bounded matrix payload")
        q_words, p_words = words(parent_q, WIDTH), words(point, WIDTH)
        b_words = words(inner, rows)
        budget()
        q = tuple(rational_word(x) for x in q_words)
        p = tuple(rational_word(x) for x in p_words)
        b = tuple(rational_word(x) for x in b_words)
        representative, represented_delta = [], []
        for old, delta in zip(q_words, p_words):
            audit["represented_additions_attempted"] += 1
            new = add_binary64(old, delta)
            representative.append(new)
            represented_delta.append(bounded(rational_word(new) - rational_word(old)))
            audit["represented_additions_completed"] += 1
        d = tuple(represented_delta)
        candidate_bytes = struct.pack("<" + "Q" * WIDTH, *representative)
        B0 = bounded(sum(map(abs, q), Fraction(0)) / 2)
        R02 = bounded(squared_norm(q) / 4)
        raw_domain, represented_domain = domain(p, R02, B0), domain(d, R02, B0)
        budget()
        for index in range(rows):
            budget()
            start = index * WIDTH * 8
            a = tuple(rational_word(x) for x in words(
                matrix[start:start + WIDTH * 8], WIDTH))
            raw_dot = represented_dot = Fraction(0)
            for coefficient, raw_delta, rounded_delta in zip(a, p, d):
                audit["exact_product_attempts"] += 1
                raw_dot = bounded(raw_dot + bounded(coefficient * raw_delta))
                audit["exact_products"] += 1
                audit["exact_product_attempts"] += 1
                represented_dot = bounded(represented_dot + bounded(coefficient * rounded_delta))
                audit["exact_products"] += 1
            raw_slack = bounded(raw_dot - b[index])
            represented_slack = bounded(represented_dot - b[index])
            audit["raw_slacks"].append(raw_slack)
            audit["represented_slacks"].append(represented_slack)
            audit["rows_completed"] += 1
            budget()
        raw_negative = [i for i, s in enumerate(audit["raw_slacks"]) if s < 0]
        represented_negative = [i for i, s in enumerate(audit["represented_slacks"]) if s < 0]
        raw_ok, represented_ok = not raw_negative, not represented_negative
        result = {
            "schema": "hepta.saved-inner-primal.exact-v1",
            "rows": rows, "columns": WIDTH,
            "B0": B0, "original_radius_squared": R02,
            "raw_delta": {
                **raw_domain, "all_inner_slacks_nonnegative": raw_ok,
                "minimum_slack": min(audit["raw_slacks"]), "negative_rows": raw_negative,
            },
            "represented_delta": {
                **represented_domain, "all_inner_slacks_nonnegative": represented_ok,
                "minimum_slack": min(audit["represented_slacks"]),
                "negative_rows": represented_negative,
            },
            "recorded_inner_feasible_in_B0_coordinate_domain":
                represented_ok and represented_domain["within_B0_coordinate_box"],
            "recorded_inner_feasible_in_B0_l2_domain":
                represented_ok and represented_domain["within_B0_l2_ball"],
            "original_ball_recorded_inner_feasible":
                represented_ok and represented_domain["within_original_l2_ball"],
            "representative_word_sha256": hashlib.sha256(candidate_bytes).hexdigest(),
            "input_payload_sha256": {
                name: hashlib.sha256(raw).hexdigest() for name, raw in
                (("matrix", matrix), ("inner", inner), ("parent_q", parent_q), ("point", point))
            },
            "private": {
                "represented_Q_f64": candidate_bytes,
                "represented_delta": d,
                "raw_slacks": tuple(audit["raw_slacks"]),
                "represented_slacks": tuple(audit["represented_slacks"]),
            },
            "limitations": {
                "original_point_modified": False, "new_solver_calls": 0,
                "new_model_or_DP_calls": 0, "new_scaled_point": False,
                "actual_model_serialized_or_loaded": False,
                "actual_numeric_runtime_requalified": False,
                "actual_actions_or_initial_values_verified": False,
                "global_infeasibility_claim": False,
                "candidate_quality_claim": False,
                "source_implication_conditional_on_original_enclosure_premises": True,
            },
            "work": {
                "represented_additions": WIDTH,
                "represented_Q_words_derived": WIDTH,
                "full_checkpoint_builds": 0,
                "model_parameter_applications": 0,
                "head_or_model_forwards": 0,
                "policy_DP_calls": 0,
                "optimizer_calls": 0,
                "original_matrix_reconstructions": 0,
                "point_rescalings_or_repairs": 0,
                "two_systems_exact_products_completed": audit["exact_products"],
                "two_systems_exact_products_attempted": audit["exact_product_attempts"],
                "completed_rows": audit["rows_completed"],
            },
        }
        budget()
        audit["status"] = "RETURNED"
        return result
    except BaseException:
        audit["status"] = "FAILED_PREFIX"
        raise
