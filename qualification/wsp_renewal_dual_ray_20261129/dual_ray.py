"""Exact optimal scaling of one saved nonnegative dual direction.

Pure arithmetic: no new multiplier vector, numerical optimizer, or model call.
A source-owning adapter must authenticate necessity, the original ball and data.
"""
from fractions import Fraction
import hashlib
import json
import math
import re
import struct

DIMENSION = 147
MAX_ROWS = 4096
MAX_BITS = 8192
MAX_CERTIFICATE_BYTES = 65536
_HASH = re.compile(r"[0-9a-f]{64}\Z")
_KEYS = {"matrix_sha256", "rhs_sha256", "multiplier_sha256",
         "parent_q_sha256", "fixed_lower_bound", "ball_objective_bound"}


class Meter:
    def __init__(self, work, budget):
        if (type(work) is not dict or len(work) > 64 or not callable(budget)
                or any(type(k) is not str or not re.fullmatch(r"[A-Za-z0-9_]{1,64}", k)
                       or type(v) is not int or not 0 <= v < 2**53
                       for k, v in work.items())):
            raise ValueError("bounded plain work ledger and budget required")
        self.work, self.budget = work, budget

    def count(self, key, amount=1):
        result = self.work.get(key, 0) + amount
        if result >= 2**53:
            raise ValueError("work counter bound")
        self.work[key] = result

    def check(self):
        self.count("budget_checks")
        self.budget()

    def call(self, key):
        self.count(key)
        self.check()

    def checked(self, value):
        if (abs(value.numerator).bit_length() > MAX_BITS
                or value.denominator.bit_length() > MAX_BITS):
            raise ValueError("exact fraction bit cap")
        return value

    def convert(self, value):
        self.call("fraction_from_float_attempts")
        return self.checked(Fraction.from_float(value))

    def op(self, kind, left, right):
        self.call("fraction_" + kind + "_attempts")
        if kind == "add":
            return self.checked(left + right)
        if kind == "subtract":
            return self.checked(left - right)
        if kind == "multiply":
            return self.checked(left * right)
        if kind == "divide":
            return self.checked(left / right)
        raise ValueError("unknown exact operation")

    def compare(self, left, right):
        # Internal comparison cross-products have <= 2*MAX_BITS bits.
        self.call("fraction_gt_comparisons_attempted")
        if left > right:
            return 1
        self.call("fraction_lt_comparisons_attempted")
        return -1 if left < right else 0


def packed(value):
    return {"numerator": str(value.numerator),
            "denominator": str(value.denominator)}


def unpack(value, meter):
    meter.call("recorded_fraction_parse_attempts")
    if type(value) is not dict or set(value) != {"numerator", "denominator"}:
        raise ValueError("exact recorded fraction required")
    parts = []
    for name in ("numerator", "denominator"):
        text = value[name]
        if (type(text) is not str or len(text) > 2500
                or not re.fullmatch(r"-?[0-9]+", text)):
            raise ValueError("bounded canonical decimal integer")
        integer = int(text)
        if str(integer) != text or abs(integer).bit_length() > MAX_BITS:
            raise ValueError("canonical integer bit cap")
        parts.append(integer)
    if parts[1] <= 0:
        raise ValueError("positive denominator")
    result = meter.checked(Fraction(*parts))
    if packed(result) != value:
        raise ValueError("reduced recorded fraction required")
    return result


def vector(values, length, meter):
    if type(values) not in (list, tuple) or len(values) != length:
        raise ValueError("complete plain vector extent")
    result = []
    for value in values:
        meter.count("input_word_visits")
        if type(value) is not float or not math.isfinite(value):
            raise ValueError("finite represented binary64 word required")
        result.append(value)
    meter.check()
    return tuple(result)


def word_digest(rows, meter):
    hashed = hashlib.sha256()
    for row in rows:
        meter.check()
        raw = struct.pack("<" + "d" * len(row), *row)
        hashed.update(raw)
        meter.count("input_bytes_hashed", len(raw))
    return hashed.hexdigest()


def audit_direction(matrix, rhs, multipliers, parent_q, expected, work, budget=lambda: None):
    """Verify old scalars, then optimize t>=0 analytically along the SAME ray."""
    meter = Meter(work, budget)
    meter.call("ray_audits_attempted")
    if type(expected) is not dict or set(expected) != _KEYS:
        raise ValueError("complete expected identity and old certificate")
    for key in _KEYS - {"fixed_lower_bound", "ball_objective_bound"}:
        if type(expected[key]) is not str or not _HASH.fullmatch(expected[key]):
            raise ValueError("expected lowercase whole-word SHA256")
    if type(matrix) not in (list, tuple) or not 1 <= len(matrix) <= MAX_ROWS:
        raise ValueError("bounded complete Q147 matrix")
    rows = len(matrix)
    matrix = tuple(vector(row, DIMENSION, meter) for row in matrix)
    rhs = vector(rhs, rows, meter)
    multipliers = vector(multipliers, rows, meter)
    parent_q = vector(parent_q, DIMENSION, meter)
    if any(value < 0 for value in multipliers):
        raise ValueError("nonnegative original direction required")
    identities = {
        "matrix_sha256": word_digest(matrix, meter),
        "rhs_sha256": word_digest((rhs,), meter),
        "multiplier_sha256": word_digest((multipliers,), meter),
        "parent_q_sha256": word_digest((parent_q,), meter),
    }
    if any(identities[key] != expected[key] for key in identities):
        raise ValueError("input word identity changed")
    old_lower = unpack(expected["fixed_lower_bound"], meter)
    old_objective = unpack(expected["ball_objective_bound"], meter)
    zero, two, four, eight = map(Fraction, (0, 2, 4, 8))
    alpha, image = zero, [zero for _ in range(DIMENSION)]
    for row, bound, weight in zip(matrix, rhs, multipliers):
        meter.check()
        if weight == 0.0:
            continue
        meter.count("positive_multiplier_rows")
        scale = meter.convert(weight)
        alpha = meter.op("add", alpha, meter.op("multiply", scale, meter.convert(bound)))
        for j, coefficient in enumerate(row):
            if coefficient != 0.0:
                image[j] = meter.op("add", image[j],
                    meter.op("multiply", scale, meter.convert(coefficient)))
    beta, q_squared = zero, zero
    for value in image:
        beta = meter.op("add", beta, meter.op("multiply", value, value))
    for word in parent_q:
        value = meter.convert(word)
        q_squared = meter.op("add", q_squared, meter.op("multiply", value, value))
    fixed_lower = meter.op("subtract", alpha, meter.op("divide", beta, two))
    ball_objective = meter.op("divide", q_squared, eight)
    radius_squared = meter.op("divide", q_squared, four)
    if (meter.compare(fixed_lower, old_lower) != 0
            or meter.compare(ball_objective, old_objective) != 0):
        raise ValueError("original exact fixed-scale or original-ball certificate changed")
    positive = meter.compare(alpha, zero) > 0
    zero_image = meter.compare(beta, zero) == 0
    alpha_squared = meter.op("multiply", alpha, alpha)
    rhs_squared = meter.op("multiply", radius_squared, beta)
    margin = meter.op("subtract", alpha_squared, rhs_squared)
    excluded = positive and meter.compare(alpha_squared, rhs_squared) > 0
    if positive and not zero_image:
        scale = meter.op("divide", alpha, beta)
        ray_bound = meter.op("divide", alpha_squared, meter.op("multiply", two, beta))
    elif positive:
        scale, ray_bound = None, None  # Unbounded dual ray; do not encode infinity.
    else:
        scale, ray_bound = zero, zero  # t=0 is the constrained ray maximum.
    result = {
        "schema": "hepta.exact-fixed-dual-ray.v1",
        "status": "RECORDED_BALL_EXCLUDED" if excluded else "NO_EXCLUSION",
        "certificate_kind": "AFFINE_FARKAS_RAY" if positive and zero_image else "BALL_CAUCHY_RAY",
        "rows": rows, "columns": DIMENSION, "input_word_sha256": identities,
        "alpha": packed(alpha), "beta": packed(beta),
        "fixed_lower_bound": packed(fixed_lower),
        "original_ball_objective_bound": packed(ball_objective),
        "original_radius_squared": packed(radius_squared),
        "squared_cauchy_margin": packed(margin),
        "alpha_strictly_positive": positive, "image_is_zero": zero_image,
        "optimal_nonnegative_ray_scale": None if scale is None else packed(scale),
        "maximum_ray_dual": None if ray_bound is None else packed(ray_bound),
        "recorded_constraint_ball_excluded": excluded,
        "recorded_fixed_fraction_identity_verified": True,
        "claim_scope": "RECORDED_AFFINE_SYSTEM_AT_ORIGINAL_RADIUS_ONLY",
        "source_authenticated": False, "necessary_rows_authenticated": False,
        "numerical_premises_authenticated": False, "actual_head_validated": False,
        "new_multiplier_vector_constructed": False, "new_numeric_optimizer_calls": 0,
        "analytic_scalar_optimization": True, "new_model_calls": 0,
        "new_radius_claim": False, "production_adoption_eligible": False,
    }
    meter.call("certificate_encodings_attempted")
    projected = dict(work)
    projected["ray_audits_completed"] = projected.get("ray_audits_completed", 0) + 1
    projected["certificate_encodings_completed"] = projected.get("certificate_encodings_completed", 0) + 1
    projected["budget_checks"] += 1
    result["work"] = projected
    frame = json.dumps(result, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    meter.count("certificate_encodings_completed")
    if len(frame) > MAX_CERTIFICATE_BYTES:
        raise ValueError("whole certificate including work exceeds cap")
    meter.check()
    if dict(work, ray_audits_completed=work.get("ray_audits_completed", 0) + 1) != projected:
        raise ValueError("work ledger mutated during final budget check")
    meter.count("ray_audits_completed")
    return result
