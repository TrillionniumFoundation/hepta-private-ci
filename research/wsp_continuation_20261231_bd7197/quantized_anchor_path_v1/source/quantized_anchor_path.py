"""Bounded, exact-rational F32 anchor path; no IO, training or adoption."""
from fractions import Fraction as Q
from exact_affine_planner import MAX_F32_WORD, nonnegative_f32_value, nearest_even_half_word

MAX_GUARDS = 354
MAX_TRIALS = 64
MAX_COMPONENT_BITS = 4096

def need(ok, code):
    if not ok:
        raise ValueError(code)

def bounded_q(value, nonnegative=False):
    need(type(value) is Q and abs(value.numerator).bit_length() <= MAX_COMPONENT_BITS
         and value.denominator.bit_length() <= MAX_COMPONENT_BITS, "BOUNDED_EXACT_RATIONAL")
    if nonnegative:
        need(value >= 0, "NONNEGATIVE_VALUE")
    return value

def validate_guards(guards):
    need(type(guards) is tuple and 1 <= len(guards) <= MAX_GUARDS, "BOUNDED_GUARD_BANK")
    names = set()
    for row in guards:
        need(type(row) is dict and set(row) == {"name", "constant", "coefficients"},
             "GUARD_SCHEMA")
        name = row["name"]
        need(type(name) is str and 0 < len(name) <= 128 and name not in names,
             "UNIQUE_BOUNDED_GUARD_NAME")
        names.add(name)
        bounded_q(row["constant"])
        coefficients = row["coefficients"]
        need(type(coefficients) is tuple and len(coefficients) == 12, "TWELVE_GUARD_COEFFICIENTS")
        for value in coefficients:
            bounded_q(value)

def inspect_decoded(half_values, guards, old_cost, costs):
    effective = tuple(2*x for x in half_values)
    slacks = tuple((row["name"], row["constant"] +
                    sum((v*a for v, a in zip(row["coefficients"], effective)), Q(0)))
                   for row in guards)
    cost = old_cost + sum((d*a for d, a in zip(costs, effective)), Q(0))
    failures = tuple(name for name, slack in slacks if slack < 0)
    return {"passed": not failures and cost <= 4,
            "failing_guard_names": failures, "budget_failed": cost > 4,
            "weighted_cost": cost, "budget_slack": Q(4)-cost,
            "minimum_guard_slack": min(x[1] for x in slacks)}

def original_word_plateau(original_words, original_values, target_values):
    safe = Q(1)
    moving = 0
    for word, old, target in zip(original_words, original_values, target_values):
        change = target-old
        if change == 0:
            continue
        moving += 1
        if change > 0:
            need(word < MAX_F32_WORD, "FINITE_UPPER_NEIGHBOR")
            margin = (nonnegative_f32_value(word+1)-old)/2
        else:
            need(word > 0, "NONNEGATIVE_LOWER_NEIGHBOR")
            margin = (old-nonnegative_f32_value(word-1))/2
        need(margin > 0, "POSITIVE_ROUNDING_CELL")
        safe = min(safe, margin/(2*abs(change)))
    need(0 < safe <= 1, "POSITIVE_ANCHOR_PLATEAU")
    numerator, denominator = safe.numerator, safe.denominator
    exponent = max(0, denominator.bit_length()-numerator.bit_length())
    if numerator*(1 << exponent) < denominator:
        exponent += 1
    need(numerator*(1 << exponent) >= denominator and
         (exponent == 0 or numerator*(1 << (exponent-1)) < denominator),
         "MINIMAL_EXACT_DYADIC_EXPONENT")
    return {"safe_tau": safe, "first_guaranteed_original_dyadic_exponent": exponent,
            "moving_half_values": moving, "strict_midpoint_interior": True}

def bounded_anchor_path(original_words, target_values, guards, old_cost, costs, max_trials):
    need(type(original_words) is tuple and len(original_words) == 12 and
         all(type(w) is int and 0 <= w <= MAX_F32_WORD for w in original_words),
         "TWELVE_FINITE_NONNEGATIVE_ORIGINAL_WORDS")
    need(type(target_values) is tuple and len(target_values) == 12, "TWELVE_TARGET_HALF_VALUES")
    maximum = nonnegative_f32_value(MAX_F32_WORD)
    for value in target_values:
        bounded_q(value, True)
        need(value <= maximum, "FINITE_TARGET_HALF_VALUE")
    validate_guards(guards)
    bounded_q(old_cost, True)
    need(type(costs) is tuple and len(costs) == 12, "TWELVE_ORIGINAL_RMS_COSTS")
    for value in costs:
        bounded_q(value, True)
    need(type(max_trials) is int and 1 <= max_trials <= MAX_TRIALS, "BOUNDED_PREDECLARED_TRIALS")
    original_values = tuple(nonnegative_f32_value(w) for w in original_words)
    original_check = inspect_decoded(original_values, guards, old_cost, costs)
    need(original_check["passed"], "ORIGINAL_ANCHOR_MUST_PASS")
    target_check = inspect_decoded(target_values, guards, old_cost, costs)
    need(target_check["passed"], "CONTINUOUS_TARGET_MUST_PASS")
    plateau = original_word_plateau(original_words, original_values, target_values)
    records = []
    rounding_calls = 0
    comparisons = 0
    for index in range(max_trials):
        fallback = index == max_trials-1
        tau = Q(0) if fallback else Q(1, 1 << index)
        if fallback:
            words, decoded = original_words, original_values
        else:
            exact_values = tuple(old+tau*(target-old)
                                 for old, target in zip(original_values, target_values))
            rounded = tuple(nearest_even_half_word(x) for x in exact_values)
            rounding_calls += 12
            comparisons += sum(x["binary_search_comparisons"] for x in rounded)
            words = tuple(x["word"] for x in rounded)
            decoded = tuple(x["value"] for x in rounded)
        check = inspect_decoded(decoded, guards, old_cost, costs)
        changed = sum(a != b for a, b in zip(words, original_words))
        record = {"index": index, "nominal_tau": tau, "explicit_original_fallback": fallback,
                  "half_words": words, "decoded_half_values": decoded,
                  "changed_half_words": changed, **check}
        records.append(record)
        if check["passed"]:
            return {"schema": "hepta.quantized-anchor-path.result.v1",
                    "status": "FORMAL_GUARDS_PASSED_CHANGED_WORDS" if changed else "ORIGINAL_WORDS_NO_EDIT",
                    "selected_half_words": words, "selected_tau": tau,
                    "records": tuple(records), "original_check": original_check,
                    "continuous_target_check": target_check, "anchor_plateau": plateau,
                    "nearest_even_calls": rounding_calls,
                    "binary_search_comparisons": comparisons,
                    "guard_rows_per_check": len(guards),
                    "decoded_checks": 2+len(records),
                    "realized_affine_membership_claimed": False,
                    "actual_F64_consumer_checked": False,
                    "quality_improvement_claimed": False,
                    "model_calls": 0, "gradient_steps": 0, "candidate_materializations": 0,
                    "production_adoption_admitted": False}
    raise AssertionError("EXPLICIT_ORIGINAL_FALLBACK_INVARIANT")
