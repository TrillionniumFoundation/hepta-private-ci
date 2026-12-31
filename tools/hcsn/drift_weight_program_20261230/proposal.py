"""Exact-arithmetic proposals for the two frozen drift bases.

This module neither evaluates an oracle nor writes a checkpoint.  The supplied
oracle enclosure is a source-bound input, not an authenticated mathematical
object.  Decisions use the actual Q32 increment, exact Fraction endpoint
arithmetic, and the supplied global curvature upper bound.
"""

from fractions import Fraction
from hashlib import sha256

from .interval import Interval


SCHEMA = "hepta.hcsn.drift-weight-proposal.v1"
ORACLE_SCHEMA = "hepta.hcsn.drift-weight-interval-oracle.v1"
Q32_SCALE = 1 << 32
BASES = (Fraction(0), Fraction(-1, 4))
TARGETS = (Fraction(-1, 40), Fraction(-1, 100),
           Fraction(1, 100), Fraction(1, 40))
BOX_LO, BOX_HI = Fraction(-1, 4), Fraction(1, 4)
COUNT_KEYS = ("proposal_attempts", "proposal_completed", "accepted",
              "rejected", "no_change", "input_rejected")


def new_counters():
    """Candidate rejection completes a call; input rejection does not."""
    return dict.fromkeys(COUNT_KEYS, 0)


def _enter(counters):
    if counters is None:
        counters = new_counters()
    if type(counters) is not dict or set(counters) != set(COUNT_KEYS):
        raise TypeError("counters must be a new_counters() dictionary")
    if any(type(v) is not int or v < 0 for v in counters.values()):
        raise ValueError("counter values must be nonnegative Python integers")
    counters["proposal_attempts"] += 1
    return counters


def _validate(a, d, result):
    if type(a) is not Fraction or type(d) is not Fraction:
        raise TypeError("a and d must be exact Fraction objects")
    if a not in BASES:
        raise ValueError("a must be 0 or -1/4; the old b is fixed at zero")
    if d not in TARGETS and d != 0:
        raise ValueError("d must be a frozen target or the no-change control")
    if type(result) is not dict or result.get("schema") != ORACLE_SCHEMA:
        raise ValueError("wrong oracle result schema")
    if type(result.get("a")) is not Fraction or result["a"] != a:
        raise ValueError("oracle base a does not match the proposed base")
    expected = {"x": Fraction(1, 2), "sigma": Fraction(3, 4),
                "T": Fraction(2), "r": Fraction(1, 4), "K": 8,
                "a": a, "b": Fraction(0)}
    parameters = result.get("parameters")
    if type(parameters) is not dict or set(parameters) != set(expected):
        raise ValueError("oracle parameter layout does not match")
    for key, value in expected.items():
        if type(parameters[key]) is not type(value) or parameters[key] != value:
            raise ValueError("oracle parameter mismatch: " + key)
    for name in ("M", "Ma", "Mb", "curvature"):
        enclosure = result.get(name)
        if not isinstance(enclosure, Interval):
            raise TypeError("oracle " + name + " must be an Interval")
        if type(enclosure.lo) is not Fraction or type(enclosure.hi) is not Fraction:
            raise TypeError("interval endpoints must be exact Fractions")
        if enclosure.lo > enclosure.hi:
            raise ValueError("reversed interval endpoints")
    if result["curvature"].hi < 0:
        raise ValueError("the curvature upper bound must be nonnegative")


def fraction_record(value):
    """JSON representation; no decimal or binary floating conversion."""
    if type(value) is not Fraction:
        raise TypeError("fraction_record requires a Fraction")
    return {"numerator": str(value.numerator),
            "denominator": str(value.denominator)}


def _interval_record(lo, hi):
    return {"lo": fraction_record(lo), "hi": fraction_record(hi)}


def _pair_record(a, b):
    return {"a": fraction_record(a), "b": fraction_record(b)}


def _round_q32(value):
    """Nearest signed integer to 2**32 * value, ties to the even integer.

    divmod uses floor division with a nonnegative remainder, including for
    negative numerators.  The same parity rule therefore handles both signs.
    """
    numerator = value.numerator * Q32_SCALE
    quotient, remainder = divmod(numerator, value.denominator)
    twice = 2 * remainder
    if twice > value.denominator or (twice == value.denominator and quotient % 2):
        quotient += 1
    return quotient


def _energy(da, db):
    # G = [[2, 1], [1, 2/3]] for T=2 and features (1, t/T).
    return 2 * da * da + 2 * da * db + Fraction(2, 3) * db * db


def _grid_state(qa, qb, old_a):
    a, b = Fraction(qa, Q32_SCALE), Fraction(qb, Q32_SCALE)
    da, db = a - old_a, b
    encodable = all(-(1 << 63) <= q < (1 << 63) for q in (qa, qb))
    words = tuple(q % (1 << 64) for q in (qa, qb)) if encodable else None
    payload = b"".join(w.to_bytes(8, "little") for w in words) if encodable else None
    return {"parameters": _pair_record(a, b),
            "delta": _pair_record(da, db),
            "energy": fraction_record(_energy(da, db)),
            "signed_q32": {"a": str(qa), "b": str(qb)},
            "u64_words_hex": [format(w, "016x") for w in words] if encodable else None,
            "pair_hex": payload.hex() if encodable else None,
            "pair_sha256": sha256(payload).hexdigest() if encodable else None,
            "encoding": "a then b; two little-endian two's-complement u64 words",
            "int64_encodable": encodable}


def _scaled_endpoints(enclosure, coefficient):
    left, right = enclosure.lo * coefficient, enclosure.hi * coefficient
    return min(left, right), max(left, right)


def _finish(record, counters, status):
    record["status"] = status
    count_key = {"accepted": "accepted", "rejected": "rejected",
                 "no_change": "no_change"}[status]
    counters["proposal_completed"] += 1
    counters[count_key] += 1
    per_call = new_counters()
    per_call["proposal_attempts"] = per_call["proposal_completed"] = 1
    per_call[count_key] = 1
    record["counts_this_call"] = per_call
    return record


def proposal(a, d, oracle_result, *, counters=None):
    """Return a JSON-ready candidate and the increment actually authorized.

    Allowed nonzero d are +/-1/100 and +/-1/40.  d=0 is a no-change control.
    The target means M(old)+d with its exact unknown M(old), not a midpoint
    baseline target.  Hence baseline uncertainty is used for the [0,8] target
    range check; the response-error bound needs the derivative enclosures.

    No clipping, damping, line search, forward evaluation or gradient descent
    is performed.  Any rejected candidate leaves applied equal to old.
    """
    counts = _enter(counters)
    try:
        _validate(a, d, oracle_result)
    except (TypeError, ValueError):
        counts["input_rejected"] += 1
        raise

    old = _grid_state(_round_q32(a), 0, a)
    ma = (oracle_result["Ma"].lo + oracle_result["Ma"].hi) / 2
    mb = (oracle_result["Mb"].lo + oracle_result["Mb"].hi) / 2
    target_lo, target_hi = oracle_result["M"].lo + d, oracle_result["M"].hi + d
    target_inside = Fraction(0) <= target_lo <= target_hi <= Fraction(8)
    tolerance = abs(d) / 4
    record = {"schema": SCHEMA, "oracle_schema": ORACLE_SCHEMA,
              "d": fraction_record(d), "old": old,
              "gradient_midpoint": _pair_record(ma, mb),
              "oracle_intervals": {
                  key: _interval_record(oracle_result[key].lo, oracle_result[key].hi)
                  for key in ("M", "Ma", "Mb", "curvature")},
              "target_interval": _interval_record(target_lo, target_hi),
              "target_semantics": "exact M(old) + d",
              "response_error_bound_scope":
              "candidate relative to old versus d; a rejected candidate is not applied",
              "response_tolerance": fraction_record(tolerance),
              "rounding": "Q32 nearest integer, ties to even; no clipping",
              "applied": old}

    if d == 0:
        zero = Fraction(0)
        record.update({"nominal": {"parameters": _pair_record(a, zero),
                                   "delta": _pair_record(zero, zero),
                                   "energy": fraction_record(zero)},
                       "candidate": old,
                       "linear_response_residual": _interval_record(zero, zero),
                       "linear_residual_bound": fraction_record(zero),
                       "curvature_remainder_bound": fraction_record(zero),
                       "response_error_bound": fraction_record(zero),
                       "checks": {"candidate_in_parameter_box": True,
                                  "target_interval_in_count_range": target_inside,
                                  "response_error_within_tolerance": True},
                       "reasons": []})
        return _finish(record, counts, "no_change")

    va, vb = 2 * ma - 3 * mb, -3 * ma + 6 * mb
    dual_energy = ma * va + mb * vb
    record["midpoint_dual_energy"] = fraction_record(dual_energy)
    if dual_energy == 0:
        record.update({"nominal": None, "candidate": None,
                       "linear_response_residual": None,
                       "linear_residual_bound": None,
                       "curvature_remainder_bound": None,
                       "response_error_bound": None,
                       "checks": {"candidate_in_parameter_box": False,
                                  "target_interval_in_count_range": target_inside,
                                  "response_error_within_tolerance": False},
                       "reasons": ["zero_midpoint_gradient"]})
        return _finish(record, counts, "rejected")
    if dual_energy < 0:
        raise ArithmeticError("positive definite Gram gave negative dual energy")

    nominal_da, nominal_db = d * va / dual_energy, d * vb / dual_energy
    qa, qb = _round_q32(a + nominal_da), _round_q32(nominal_db)
    new_a, new_b = Fraction(qa, Q32_SCALE), Fraction(qb, Q32_SCALE)
    da, db = new_a - a, new_b
    energy = _energy(da, db)
    if energy < 0:
        raise ArithmeticError("positive definite Gram gave negative energy")
    # Endpoints are combined exactly, without introducing another Q192 round.
    a_lo, a_hi = _scaled_endpoints(oracle_result["Ma"], da)
    b_lo, b_hi = _scaled_endpoints(oracle_result["Mb"], db)
    residual_lo, residual_hi = a_lo + b_lo - d, a_hi + b_hi - d
    linear_bound = max(abs(residual_lo), abs(residual_hi))
    remainder = oracle_result["curvature"].hi * energy
    bound = linear_bound + remainder
    candidate = _grid_state(qa, qb, a)
    checks = {"candidate_in_parameter_box":
              BOX_LO <= new_a <= BOX_HI and BOX_LO <= new_b <= BOX_HI,
              "target_interval_in_count_range": target_inside,
              "response_error_within_tolerance": bound <= tolerance}
    accepted = all(checks.values())
    if accepted and not candidate["int64_encodable"]:
        raise ArithmeticError("box-valid Q32 parameters must fit signed int64")
    record.update({
        "nominal": {"parameters": _pair_record(a + nominal_da, nominal_db),
                    "delta": _pair_record(nominal_da, nominal_db),
                    "energy": fraction_record(_energy(nominal_da, nominal_db)),
                    "midpoint_linear_response":
                    fraction_record(ma * nominal_da + mb * nominal_db)},
        "candidate": candidate,
        "linear_response_residual": _interval_record(residual_lo, residual_hi),
        "linear_residual_bound": fraction_record(linear_bound),
        "curvature_remainder_bound": fraction_record(remainder),
        "response_error_bound": fraction_record(bound),
        "checks": checks,
        "reasons": [name for name, passed in checks.items() if not passed],
        "applied": candidate if accepted else old})
    return _finish(record, counts, "accepted" if accepted else "rejected")
