"""Exact rational softmax bounds for sealed binary32 logits; no model execution."""
from fractions import Fraction

PRECISION = 128
MAX_BITS = 8192
MAX_X = Fraction(64)
HALF = Fraction(1, 2)
THRESHOLD = Fraction(9, 10)
COUNTERS = (
    "exp_attempted", "exp_completed", "range_halves_attempted", "range_halves_completed",
    "series_terms_attempted", "series_terms_completed", "squares_attempted", "squares_completed",
    "groups_attempted", "groups_completed", "differences_attempted", "differences_completed",
    "canonical_fraction_checks_attempted", "canonical_fraction_checks_completed",
    "max_canonical_fraction_bits_observed", "max_canonical_fraction_bits_accepted",
)


def new_trace():
    return {"status": "running", "work": {name: 0 for name in COUNTERS}}


def increment(trace, name, amount=1):
    trace["work"][name] = trace["work"].get(name, 0) + amount


def checked(value, trace):
    increment(trace, "canonical_fraction_checks_attempted")
    if type(value) is not Fraction:
        raise TypeError("exact_Fraction_required")
    bits = max(abs(value.numerator).bit_length(), value.denominator.bit_length())
    w = trace["work"]
    w["max_canonical_fraction_bits_observed"] = max(w["max_canonical_fraction_bits_observed"], bits)
    if bits > MAX_BITS:
        raise ValueError("canonical_fraction_bit_cap_exceeded")
    w["max_canonical_fraction_bits_accepted"] = max(w["max_canonical_fraction_bits_accepted"], bits)
    increment(trace, "canonical_fraction_checks_completed")
    return value


def ratio(value):
    return {"numerator": str(value.numerator), "denominator": str(value.denominator)}


def outward(value, upper, trace):
    checked(value, trace)
    if value < 0:
        raise ValueError("negative_rounding_input")
    numerator = value.numerator << PRECISION
    denominator = value.denominator
    integer = (numerator + denominator - 1) // denominator if upper else numerator // denominator
    return checked(Fraction(integer, 1 << PRECISION), trace)


def exp_negative(x, trace):
    """Return lower, upper and an exact witness for exp(-x), 0 <= x <= 64."""
    increment(trace, "exp_attempted")
    checked(x, trace)
    if not 0 <= x <= MAX_X:
        raise ValueError("exp_argument_outside_0_64")
    t = x
    reductions = 0
    while t > HALF:
        increment(trace, "range_halves_attempted")
        t = checked(t / 2, trace)
        reductions += 1
        increment(trace, "range_halves_completed")
    if reductions > 7:
        raise ValueError("range_reduction_cap_exceeded")
    term = Fraction(1)
    total = Fraction(1)
    upper_taylor = None
    for n in range(1, 34):
        increment(trace, "series_terms_attempted")
        term = checked(-term * t / n, trace)
        total = checked(total + term, trace)
        if n == 32:
            upper_taylor = total
        increment(trace, "series_terms_completed")
    lower_taylor = total
    if not 0 <= lower_taylor <= upper_taylor <= 1:
        raise ArithmeticError("alternating_Taylor_interval_invalid")
    lower = outward(lower_taylor, False, trace)
    upper = outward(upper_taylor, True, trace)
    square_witness = []
    for _ in range(reductions):
        increment(trace, "squares_attempted")
        lower = outward(checked(lower * lower, trace), False, trace)
        upper = outward(checked(upper * upper, trace), True, trace)
        if not 0 <= lower <= upper <= 1:
            raise ArithmeticError("square_interval_invalid")
        square_witness.append({"lower": ratio(lower), "upper": ratio(upper)})
        increment(trace, "squares_completed")
    witness = {
        "x": ratio(x), "reduced_argument": ratio(t), "range_reductions": reductions,
        "taylor_upper_even_32": ratio(upper_taylor), "taylor_lower_odd_33": ratio(lower_taylor),
        "square_intervals": square_witness, "lower": ratio(lower), "upper": ratio(upper),
    }
    increment(trace, "exp_completed")
    return lower, upper, witness


def audit_groups(logits, targets, trace):
    if type(logits) is not list or type(targets) is not list or not 1 <= len(logits) <= 6:
        raise ValueError("group_roster_invalid")
    if len(targets) != len(logits):
        raise ValueError("target_count_invalid")
    groups = []
    for group_index, (row, target) in enumerate(zip(logits, targets)):
        increment(trace, "groups_attempted")
        if type(row) is not list or len(row) != 7 or type(target) is not int or not 0 <= target < 7:
            raise ValueError("row_or_target_invalid")
        for value in row:
            checked(value, trace)
        lower_sum = Fraction(0)
        upper_sum = Fraction(0)
        terms = []
        for other in range(7):
            if other == target:
                continue
            increment(trace, "differences_attempted")
            difference = checked(row[target] - row[other], trace)
            if difference <= 0:
                raise ValueError("target_not_strict_argmax")
            if difference > MAX_X:
                raise ValueError("target_difference_exceeds_64")
            lower, upper, witness = exp_negative(difference, trace)
            lower_sum = checked(lower_sum + lower, trace)
            upper_sum = checked(upper_sum + upper, trace)
            terms.append({"other_slot": other, **witness})
            increment(trace, "differences_completed")
        probability_lower = checked(1 / (1 + upper_sum), trace)
        probability_upper = checked(1 / (1 + lower_sum), trace)
        if not 0 < probability_lower <= probability_upper <= 1:
            raise ArithmeticError("softmax_interval_invalid")
        groups.append({
            "group": group_index, "target_slot": target, "strict_argmax": True,
            "probability_lower": ratio(probability_lower), "probability_upper": ratio(probability_upper),
            "lower_ge_9_over_10": probability_lower >= THRESHOLD, "terms": terms,
        })
        increment(trace, "groups_completed")
    return groups


def execute_groups(logits, targets, trace=None):
    if trace is None:
        trace = {}
    if type(trace) is not dict or trace:
        raise ValueError("caller_trace_must_be_empty_plain_dict")
    trace.update(new_trace())
    try:
        groups = audit_groups(logits, targets, trace)
        trace["status"] = "completed"
        return {"groups": groups, "all_lower_bounds_ge_9_over_10": all(g["lower_ge_9_over_10"] for g in groups),
                "trace": trace}
    except Exception as error:
        trace.update(status="failed", error_type=type(error).__name__, error=str(error))
        raise
