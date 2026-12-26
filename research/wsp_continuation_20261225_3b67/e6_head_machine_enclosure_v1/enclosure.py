"""Conditional E6 readout enclosures; no runtime, model, or adoption authority.

No filesystem, network, NumPy, Torch, or Hepta imports. The accepted contract
describes a mathematical sequential program. No actual NumPy/BLAS environment
is qualified by this source.
"""

from fractions import Fraction
import hashlib
import json
import re


E6_SOURCE_SHA256 = "c91ef40c484000e2a2b923425467c03fbbfb4e15a1f54856f6c850f9242c8e26"
REQUEST_SCHEMA = "hepta.e6.head147.machine-enclosure.request.v1"
SPECIFIED_SCOPE = "specified-sequential-program-only"
MAX_RATIONAL_BITS = 8192
SIGN = 1 << 63
FRAC_MASK = (1 << 52) - 1
U = Fraction(1, 1 << 53)
HALF_SUBNORMAL = Fraction(1, 1 << 1075)
MAX_FINITE = Fraction((1 << 53) - 1) * (1 << 971)
OVERFLOW_THRESHOLD = Fraction((1 << 1024) - (1 << 970))


class ContractError(ValueError):
    """Malformed, nonfinite, or unsupported data; never a quality rejection."""


class RNOverflow(ArithmeticError):
    """The exact specified RN operation would have a nonfinite result."""


class FiniteBoundUnproved(ArithmeticError):
    """A sufficient bound failed; the real program may still remain finite."""


def specification_profile():
    """Return a fresh exact contract, not a runtime certification token."""
    return {
        "schema": "hepta.e6.head147.sequential-rn64-specification.v1",
        "kind": "mathematical-program",
        "binary_precision": 53,
        "exponent_bits": 11,
        "rounding": "nearest-ties-even-after-each-operation",
        "subnormals": "gradual-input-and-output",
        "fma": False,
        "excess_precision": False,
        "initial_accumulator_word": "0000000000000000",
        "product_order": "j=0,1,...,47",
        "sum_order": "left-fold-of-separately-rounded-products",
        "bias_order": "one-separate-rn-add-after-the-48th-product-add",
        "hidden_extent": 48,
        "editable_rows": 3,
        "overflow": "reject-nonfinite-results",
        "actual_backend_qualification": "none",
    }


def _canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True, allow_nan=False).encode("ascii")


def _exact_profile(value):
    expected = specification_profile()
    if type(value) is not dict or set(value) != set(expected):
        return False
    return all(type(value[k]) is type(v) and value[k] == v
               for k, v in expected.items())


def _fraction(value):
    if type(value) is not Fraction:
        raise ContractError("exact Fraction required")
    if max(abs(value.numerator).bit_length(), value.denominator.bit_length()) > MAX_RATIONAL_BITS:
        raise ContractError("rational extent exceeded")
    return value


def _q(value):
    value = _fraction(value)
    return {"numerator": str(value.numerator), "denominator": str(value.denominator)}


def _word(value):
    if type(value) is not int or not 0 <= value < (1 << 64):
        raise ContractError("unsigned 64-bit word required; bool is not a word")
    if ((value >> 52) & 0x7ff) == 0x7ff:
        raise ContractError("NaN and infinity words are outside this contract")
    return value


def decode_word(value):
    """Interpret a finite binary64 word exactly; signed zero has value zero."""
    value = _word(value)
    exponent = (value >> 52) & 0x7ff
    significand = value & FRAC_MASK
    if exponent == 0:
        result = Fraction(significand, 1 << 1074)
    else:
        significand += 1 << 52
        power = exponent - 1075
        result = (Fraction(significand << power) if power >= 0
                  else Fraction(significand, 1 << -power))
    return -result if value & SIGN else result


def _floor_log2(positive):
    numerator, denominator = positive.numerator, positive.denominator
    exponent = numerator.bit_length() - denominator.bit_length()
    if exponent >= 0:
        if numerator < denominator << exponent:
            exponent -= 1
    elif numerator << -exponent < denominator:
        exponent -= 1
    return exponent


def round_fraction(value, zero_sign=0):
    """Exact rational -> finite RN-even binary64 word, or RNOverflow.

    zero_sign applies only to exact zero. A nonzero value underflowing to zero
    retains its own sign. This reference is not a native implementation.
    """
    value = _fraction(value)
    if type(zero_sign) is not int or zero_sign not in (0, 1):
        raise ContractError("zero_sign must be integer 0 or 1")
    if not value:
        return SIGN if zero_sign else 0
    sign = SIGN if value < 0 else 0
    magnitude = abs(value)
    if magnitude >= OVERFLOW_THRESHOLD:
        raise RNOverflow("exact RN64 input reaches the infinity midpoint")
    power = max(_floor_log2(magnitude) - 52, -1074)
    scaled = (magnitude / (1 << power) if power >= 0
              else magnitude * (1 << -power))
    rounded, remainder = divmod(scaled.numerator, scaled.denominator)
    twice = 2 * remainder
    if twice > scaled.denominator or (twice == scaled.denominator and rounded & 1):
        rounded += 1
    if rounded == 0:
        return sign
    if power == -1074 and rounded < (1 << 52):
        return sign | rounded
    if rounded == (1 << 53):
        rounded >>= 1
        power += 1
    exponent = power + 52 + 1023
    if not 1 <= exponent <= 2046 or not (1 << 52) <= rounded < (1 << 53):
        raise ArithmeticError("internal RN normalization invariant")
    return sign | (exponent << 52) | (rounded - (1 << 52))


def add_words(left, right):
    left, right = _word(left), _word(right)
    result = decode_word(left) + decode_word(right)
    # Under nearest-even, exact cancellation and mixed signed zeros give +0.
    zero_sign = int(left == SIGN and right == SIGN)
    return round_fraction(result, zero_sign)


def multiply_words(left, right):
    left, right = _word(left), _word(right)
    return round_fraction(decode_word(left) * decode_word(right),
                          int(bool((left ^ right) & SIGN)))


def sequential_reference(weights, hidden, bias):
    """Pure rational reference for the fixed 48-product program.

    Not called by review_head_edit. AST parsing executes none of this function.
    A future qualification must count every actual reference call separately.
    """
    if type(weights) is not list or type(hidden) is not list or len(weights) != 48 or len(hidden) != 48:
        raise ContractError("reference requires two exact lists of 48 words")
    weights = [_word(v) for v in weights]
    hidden = [_word(v) for v in hidden]
    bias = _word(bias)
    accumulator = 0
    for weight, h in zip(weights, hidden):
        accumulator = add_words(accumulator, multiply_words(weight, h))
    accumulator = add_words(accumulator, bias)
    return {"word": f"{accumulator:016x}", "rn_mul": 48, "rn_add": 49,
            "model_calls": 0, "native_calls": 0, "core_calls": 0}


def _buffer(value, extent):
    if type(value) is not str or len(value) != 2 * extent or re.fullmatch(r"[0-9a-f]*", value) is None:
        raise ContractError("buffer must have exact extent and lowercase hex encoding")
    return bytes.fromhex(value)


def _words(blob):
    return [_word(int.from_bytes(blob[i:i + 8], "little"))
            for i in range(0, len(blob), 8)]


def _mask_and_target(mask, target):
    if type(mask) is not list or len(mask) != 6 or any(type(x) is not bool for x in mask) or not any(mask):
        raise ContractError("mask must contain exactly six bools and a legal action")
    if type(target) is not int or not 0 <= target < 6 or not mask[target]:
        raise ContractError("target must be a legal integer action, not bool")


def argmax_enclosure(intervals, mask, target):
    """Sufficient low-index-tie certificate; unresolved is not rejection."""
    _mask_and_target(mask, target)
    if type(intervals) is not list or len(intervals) != 6:
        raise ContractError("six score intervals required")
    for interval in intervals:
        if type(interval) is not tuple or len(interval) != 2:
            raise ContractError("each interval must be a two-tuple")
        lower, upper = map(_fraction, interval)
        if lower > upper:
            raise ContractError("inverted interval")
    comparisons = []
    for other in range(6):
        if not mask[other] or other == target:
            continue
        gap_lower = intervals[target][0] - intervals[other][1]
        gap_upper = intervals[target][1] - intervals[other][0]
        strict = other < target
        passed = gap_lower > 0 if strict else gap_lower >= 0
        impossible = gap_upper <= 0 if strict else gap_upper < 0
        comparisons.append({"other": other, "strict": strict,
                            "gap_lower": _q(gap_lower), "gap_upper": _q(gap_upper),
                            "proved": passed, "target_ruled_out": impossible})
    return {"proved_for_supplied_intervals": all(c["proved"] for c in comparisons),
            "ruled_out_for_supplied_intervals": any(c["target_ruled_out"] for c in comparisons),
            "comparisons": comparisons, "decision": None,
            "adoption_authorized": False, "quality_evaluated": False}


def _row_bound(old_weights, new_weights, old_bias, new_bias, hidden, baseline, planned):
    old_ideal = sum((w * h for w, h in zip(old_weights, hidden)), Fraction(0)) + old_bias
    prefix = Fraction(0)
    error = Fraction(0)
    for j, (weight, h) in enumerate(zip(new_weights, hidden)):
        product = weight * h
        if abs(product) >= OVERFLOW_THRESHOLD:
            raise FiniteBoundUnproved(f"product finite precondition unproved at {j}")
        product_error = U * abs(product) + HALF_SUBNORMAL
        prefix += product
        if abs(prefix) + error + product_error >= OVERFLOW_THRESHOLD:
            raise FiniteBoundUnproved(f"addition finite precondition unproved at {j}")
        error = (1 + U) * (error + product_error) + U * abs(prefix) + HALF_SUBNORMAL
    new_ideal = prefix + new_bias
    if abs(new_ideal) + error >= OVERFLOW_THRESHOLD:
        raise FiniteBoundUnproved("bias-add finite precondition unproved")
    error = (1 + U) * error + U * abs(new_ideal) + HALF_SUBNORMAL
    baseline_error = baseline - old_ideal
    delta_response = new_ideal - old_ideal
    lower, upper = new_ideal - error, new_ideal + error
    report = {
        "old_ideal": _q(old_ideal), "new_ideal": _q(new_ideal),
        "actual_baseline_value": _q(baseline),
        "baseline_error_exact": _q(baseline_error),
        "saved_delta_response_exact": _q(delta_response),
        "new_program_error_absolute_bound": _q(error),
        "nu_interval": [_q(-error - baseline_error), _q(error - baseline_error)],
        "score_change_interval": [_q(delta_response - error - baseline_error),
                                  _q(delta_response + error - baseline_error)],
        "new_score_interval": [_q(lower), _q(upper)],
        "planned_delta_response": None,
        "parameter_write_response_discrepancy": None,
        "relative_to_planned_response_error_interval": None,
        "finite_guard_checks": 97,
        "conditional_program_rn_operations": 97,
        "executed_rn_reference_operations": 0,
    }
    if planned is not None:
        proposed = sum((d * h for d, h in zip(planned[:48], hidden)), Fraction(0)) + planned[48]
        write_error = delta_response - proposed
        report["planned_delta_response"] = _q(proposed)
        report["parameter_write_response_discrepancy"] = _q(write_error)
        report["relative_to_planned_response_error_interval"] = [
            _q(write_error - error - baseline_error),
            _q(write_error + error - baseline_error),
        ]
    return (lower, upper), report


def _not_evaluated(reason):
    return {"schema": "hepta.e6.head147.machine-enclosure.result.v1",
            "status": "NOT_EVALUATED", "reason": reason, "decision": None,
            "adoption_authorized": False, "quality_evaluated": False,
            "actual_e6_action_certified": False,
            "actual_numeric_profile_qualified": False,
            "model_calls": 0, "native_calls": 0, "core_calls": 0,
            "rn_reference_calls": 0}


def review_head_edit(request):
    """Enclose one supplied hidden row under the exact specification only.

    Caller bytes and hashes are records, not authenticated execution evidence.
    An actual-e6 request is always NOT_EVALUATED in this version. The caller
    cannot activate a backend by supplying a 'verified' flag.
    """
    keys = {"schema", "scope", "numeric_profile", "e6_source_sha256",
            "buffers", "mask", "desired_action"}
    if type(request) is not dict or set(request) != keys:
        raise ContractError("request key set must exactly match the v1 schema")
    if type(request["schema"]) is not str or request["schema"] != REQUEST_SCHEMA:
        raise ContractError("request schema mismatch")
    if type(request["scope"]) is not str or request["scope"] != SPECIFIED_SCOPE:
        return _not_evaluated("UNVERIFIED_ACTUAL_NUMERIC_SCOPE")
    if not _exact_profile(request["numeric_profile"]):
        return _not_evaluated("UNVERIFIED_NUMERIC_PROFILE")
    if type(request["e6_source_sha256"]) is not str or request["e6_source_sha256"] != E6_SOURCE_SHA256:
        return _not_evaluated("E6_SOURCE_IDENTITY_MISMATCH")
    _mask_and_target(request["mask"], request["desired_action"])
    extents = {"hidden_before": 384, "hidden_after": 384,
               "w2_before": 1536, "w2_after": 1536,
               "b2_before": 32, "b2_after": 32,
               "baseline_scores": 48, "protected_scores_after": 24}
    buffers = request["buffers"]
    if type(buffers) is not dict or set(buffers) != set(extents) | {"planned_delta"}:
        raise ContractError("buffer key set must exactly match the v1 schema")
    blobs = {k: _buffer(buffers[k], n) for k, n in extents.items()}
    if buffers["planned_delta"] is not None:
        blobs["planned_delta"] = _buffer(buffers["planned_delta"], 1176)
    if blobs["hidden_before"] != blobs["hidden_after"]:
        return _not_evaluated("HIDDEN_WORDS_CHANGED")
    if (blobs["w2_before"][1152:] != blobs["w2_after"][1152:]
            or blobs["b2_before"][24:] != blobs["b2_after"][24:]):
        return _not_evaluated("PROTECTED_HEAD_WORDS_CHANGED")
    protected = blobs["baseline_scores"][:8] + blobs["baseline_scores"][32:48]
    if blobs["baseline_scores"][:8] != bytes(8):
        return _not_evaluated("ORIGINAL_STOP_WORD_NOT_POSITIVE_ZERO")
    if blobs["protected_scores_after"] != protected:
        return _not_evaluated("PROTECTED_SCORE_WORDS_CHANGED")
    words = {k: _words(v) for k, v in blobs.items()}
    values = {k: [decode_word(w) for w in v] for k, v in words.items()}
    hidden = values["hidden_before"]
    if any(abs(h) > 1 for h in hidden):
        raise ContractError("hidden words lie outside the declared [-1,1] domain")
    scores = values["baseline_scores"]
    intervals = [(s, s) for s in scores]
    reports = []
    norm2 = Fraction(0)
    for row in range(3):
        start, stop = row * 48, (row + 1) * 48
        old = values["w2_before"][start:stop]
        new = values["w2_after"][start:stop]
        old_bias, new_bias = values["b2_before"][row], values["b2_after"][row]
        planned = (values["planned_delta"][row * 49:(row + 1) * 49]
                   if "planned_delta" in values else None)
        norm2 += sum(((n - o) ** 2 for o, n in zip(old, new)), Fraction(0)) + (new_bias - old_bias) ** 2
        try:
            interval, report = _row_bound(old, new, old_bias, new_bias, hidden, scores[row + 1], planned)
        except FiniteBoundUnproved as exc:
            result = _not_evaluated("FINITE_BOUND_UNPROVED")
            result["row"] = row
            result["detail"] = str(exc)
            result["actual_overflow_proved"] = False
            return result
        intervals[row + 1] = interval
        report["action_index"] = row + 1
        report["actual_baseline_word"] = f"{words['baseline_scores'][row + 1]:016x}"
        reports.append(report)
    comparison = argmax_enclosure(intervals, request["mask"], request["desired_action"])
    no_edit = (blobs["w2_before"] == blobs["w2_after"]
               and blobs["b2_before"] == blobs["b2_after"])
    return {
        "schema": "hepta.e6.head147.machine-enclosure.result.v1",
        "status": "SPECIFIED_PROGRAM_ENCLOSURE",
        "scope": SPECIFIED_SCOPE,
        "request_sha256": hashlib.sha256(_canonical(request)).hexdigest(),
        "profile_sha256": hashlib.sha256(_canonical(specification_profile())).hexdigest(),
        "input_sha256": {k: hashlib.sha256(v).hexdigest() for k, v in sorted(blobs.items())},
        "supplied_record_authentication": "not-performed",
        "source_semantics_binding": E6_SOURCE_SHA256,
        "hidden_and_protected_words_equal": True,
        "head_words_identical": no_edit,
        "saved_parameter_difference_squared_norm": _q(norm2),
        "radius_contract_applied": False,
        "legal_mask": list(request["mask"]), "desired_action": request["desired_action"],
        "zero_edit_actual_forward_identity": None,
        "rows": reports,
        "conditional_argmax": comparison,
        "actual_e6_action_certified": False,
        "actual_numeric_profile_qualified": False,
        "decision": None, "adoption_authorized": False, "quality_evaluated": False,
        "model_calls": 0, "native_calls": 0, "core_calls": 0,
        "rn_reference_calls": 0,
        "rational_product_bound_steps": 144,
        "rational_bias_bound_steps": 3,
        "conditional_program_rn_operations": 291,
        "note": "Intervals describe only the specified program, conditional on supplied records. No actual NumPy profile is qualified.",
    }
