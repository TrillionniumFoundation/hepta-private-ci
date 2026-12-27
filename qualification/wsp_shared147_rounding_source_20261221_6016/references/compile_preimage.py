"""Source-only exact inverse for the fixed old33/Q56 single-binade domain.

No parameter query or candidate selection. All input words are supplied by a
separate complete-artifact binder. Only fixed first-legal action sets are solved.
"""
from fractions import Fraction
from exact_rounding import need, SIGN, MAG

LOWER, UPPER = 1134692051, 1134696389
K32 = 0x7f7fffff
COORDINATE = 56
STATES = 319


def f32_value(word):
    need(type(word) is int and 0 <= word < 1 << 32, "binary32 word")
    e, m = (word >> 23) & 255, word & ((1 << 23) - 1)
    need(e not in (0, 255), "normal fixed single-binade family")
    shift = e - 127 - 23
    m |= 1 << 23
    if word & (1 << 31):
        m = -m
    return Fraction(m << shift, 1) if shift >= 0 else Fraction(m, 1 << -shift)


def domain():
    left, right = 0x80000000 | (K32 - LOWER), 0x80000000 | (K32 - UPPER)
    need(left == 0xbbddf92c and right == 0xbbdde83a, "original literal rank endpoints")
    need((left >> 23) == (right >> 23), "same signed normal binade")
    w0, wn = f32_value(left), f32_value(right)
    step = Fraction(1, 1 << 31)
    need(wn - w0 == (UPPER - LOWER) * step, "exact increasing affine numeric grid")
    return w0, step


def projected_cut(value, increasing, closed, arithmetic):
    arithmetic.take("binary32_single_binade_cut_projections")
    w0, step = domain()
    offset = arithmetic.bounded((value - w0) / step)
    floor = offset.numerator // offset.denominator
    ceil = -((-offset.numerator) // offset.denominator)
    if increasing:
        first = LOWER + (ceil if closed else floor + 1)
        return max(LOWER, first), UPPER
    last = LOWER + (floor if closed else ceil - 1)
    return LOWER, min(UPPER, last)


def full_dot(weights, hidden, arithmetic):
    need(len(weights) == 49 and len(hidden) == 48, "literal 48 plus bias")
    accumulator = 0
    for weight, h in zip(weights[:48], hidden):
        accumulator = arithmetic.add(accumulator, arithmetic.multiply(weight, h))
    return arithmetic.add(accumulator, weights[48])


def winning_interval(weights, hidden, feature, threshold, arithmetic):
    need(len(weights) == 49 and len(hidden) == 48 and 0 <= feature <= 48,
         "one declared sequential circuit")
    prefix = 0
    for i in range(feature if feature < 48 else 48):
        prefix = arithmetic.add(prefix, arithmetic.multiply(weights[i], hidden[i]))
    if feature == 48:
        cut, closed = arithmetic.lower_rounding_cut(threshold)
        weight_cut = arithmetic.bounded(cut - arithmetic.value(prefix))
        return projected_cut(weight_cut, True, closed, arithmetic), {
            "kind": "bias", "prefix_word": f"{prefix:016x}",
            "weight_cut_exact": str(weight_cut), "closed": closed, "increasing": True}
    fixed_tail = [arithmetic.multiply(weights[i], hidden[i]) for i in range(feature + 1, 48)]
    before = threshold
    current = arithmetic.inverse_add(threshold, weights[48])
    for product in reversed(fixed_tail):
        current = arithmetic.inverse_add(current, product)
    current = arithmetic.inverse_add(current, prefix)
    h = arithmetic.value(hidden[feature])
    if h == 0:
        accepts = Fraction(0) >= arithmetic.value(current)
        return ((LOWER, UPPER) if accepts else (UPPER + 1, UPPER)), {
            "kind": "zero_hidden", "threshold_word": f"{before:016x}",
            "product_threshold_word": f"{current:016x}", "accepts": accepts}
    cut, closed = arithmetic.lower_rounding_cut(current)
    arithmetic.take("inverse_variable_multiplication_cuts")
    weight_cut = arithmetic.bounded(cut / h)
    interval = projected_cut(weight_cut, h > 0, closed, arithmetic)
    return interval, {"kind": "single_product", "feature": feature,
        "prefix_word": f"{prefix:016x}", "threshold_word": f"{before:016x}",
        "product_threshold_word": f"{current:016x}", "hidden_word": f"{hidden[feature]:016x}",
        "weight_cut_exact": str(weight_cut), "closed": closed, "increasing": h > 0,
        "inverse_addition_count": 49 - feature}


def clipped(interval):
    lo, hi = max(LOWER, interval[0]), min(UPPER, interval[1])
    return None if lo > hi else (lo, hi)


def complement_half(interval):
    interval = clipped(interval)
    if interval is None:
        return (LOWER, UPPER)
    lo, hi = interval
    if lo == LOWER and hi == UPPER:
        return None
    need(lo == LOWER or hi == UPPER, "a half-interval before complement")
    return (hi + 1, UPPER) if lo == LOWER else (LOWER, lo - 1)


def state_interval(state, hidden, q147, fixed_words, mask, allowed, arithmetic):
    need(type(state) is int and 0 <= state < STATES and len(hidden) == 48 and
         len(q147) == 147 and len(fixed_words) == 3, "complete declared row")
    need(type(mask) is int and 1 <= mask <= 63 and fixed_words[0] == 0,
         "nonempty original mask and STOP positive zero")
    need(type(allowed) in (tuple, list) and allowed and
         list(allowed) == sorted(set(allowed)) and
         all(type(a) is int and 0 <= a < 6 and mask & (1 << a) for a in allowed),
         "fixed nonempty legal allowed set")
    for word in hidden:
        need(abs(arithmetic.value(word)) <= 1, "fixed H48 domain")
    for word in list(q147) + list(fixed_words):
        need(abs(arithmetic.value(word)) <= 1 << 500, "fixed coefficients and terminal score bound")
    target, feature = COORDINATE // 49 + 1, COORDINATE % 49
    need((target, feature) == (2, 7), "one frozen READ feature")
    record = {"state": state, "target_action": target, "feature": feature,
              "mask": mask, "allowed_actions": list(allowed),
              "numeric_zero_equivalence_only": True}
    if mask == (1 << target):
        answer = (LOWER, UPPER) if target in allowed else None
        return dict(record, interval=answer, reason="only_target_is_legal")
    scores = {a: word for a, word in zip((0, 4, 5), fixed_words)}
    for action in (1, 3):
        start = 49 * (action - 1)
        scores[action] = full_dot(q147[start:start + 49], hidden, arithmetic)
    competitors = [a for a in range(6) if a != target and mask & (1 << a)]
    need(competitors, "at least one fixed legal competitor")
    winner = competitors[0]
    best = arithmetic.value(scores[winner])
    for action in competitors[1:]:
        arithmetic.take("fixed_competitor_comparisons")
        score = arithmetic.value(scores[action])
        if score > best:
            best, winner = score, action
    record.update(fixed_winner=winner, fixed_winner_word=f"{scores[winner]:016x}",
                  fixed_five_score_words={str(a): f"{scores[a]:016x}" for a in sorted(scores)})
    if not (mask & (1 << target)):
        return dict(record, interval=(LOWER, UPPER) if winner in allowed else None,
                    reason="target_is_illegal")
    admits_target, admits_fixed = target in allowed, winner in allowed
    if admits_target == admits_fixed:
        return dict(record, interval=(LOWER, UPPER) if admits_target else None,
                    reason="both_possible_actions_allowed" if admits_target else "both_possible_actions_disallowed")
    strict = target > winner
    threshold = arithmetic.neighbour(scores[winner], True) if strict else scores[winner]
    row = q147[49:98]
    winning, trace = winning_interval(row, hidden, feature, threshold, arithmetic)
    answer = clipped(winning) if admits_target else complement_half(winning)
    return dict(record, interval=answer, reason="exact_rounding_preimage",
                target_wins_comparison="strict_greater" if strict else "greater_or_equal",
                target_winning_interval=clipped(winning), inverse_trace=trace,
                allowed_is_target_winning=admits_target)


def compile_all(rows, q147, action_sets, arithmetic, emit_state):
    need(len(rows) == len(action_sets) == STATES and len(q147) == 147,
         "one full319 state axis and complete current Q147")
    domain()
    lower, upper = LOWER, UPPER
    lower_witness, upper_witness = None, None
    empty_states, complete_states = [], []
    for state, ((hidden, fixed, mask), allowed) in enumerate(zip(rows, action_sets)):
        arithmetic.take("state_inverse_intents")
        record = state_interval(state, hidden, q147, fixed, mask, allowed, arithmetic)
        interval = record["interval"]
        if interval is None:
            empty_states.append(state)
        else:
            lo, hi = interval
            if lo > lower:
                lower, lower_witness = lo, state
            if hi < upper:
                upper, upper_witness = hi, state
        emit_state(record)
        complete_states.append(state)
        arithmetic.counts["state_inverse_completed"] += 1
    interval = None if empty_states or lower > upper else [lower, upper]
    # Continue all319 states even after one conflict; no dropped adverse row.
    return {"status": "COMPLETE_FIXED_ACTION_SET_PREIMAGE", "states": STATES,
        "coordinate": COORDINATE, "domain": [LOWER, UPPER], "interval": interval,
        "empty_individual_states": empty_states, "aggregate_lower": lower,
        "aggregate_upper": upper, "lower_witness_state": lower_witness,
        "upper_witness_state": upper_witness, "all_state_rows_complete": len(complete_states) == STATES,
        "parameter_queries": 0, "native_calls": 0, "gradient_or_training_calls": 0,
        "new_policy_or_candidate_selected": False,
        "complete_value_feasibility_claimed": False,
        "arithmetic_api_operations": arithmetic.total, "counts": dict(arithmetic.counts),
        "max_numerator_bits": arithmetic.max_numerator_bits,
        "max_denominator_bits": arithmetic.max_denominator_bits}
