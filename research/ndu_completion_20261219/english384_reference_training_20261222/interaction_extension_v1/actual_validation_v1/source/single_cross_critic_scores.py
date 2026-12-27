"""One public L/R interaction; source-only successor to additive critic_scores.

The eight exported heads, 800 public coordinates, legal mask, and tie-to-3
selector are external and unchanged. This changes the critic combiner and is
outside the original additive-native class. No fit, oracle, encoder, task head,
P head, or flow is called. The fixed 88-key arithmetic cap is not a tariff.
"""
from english_pair_math import Q24, rnd, need, count

CROSS_LIMITS = {
    "cross_calls": 88,
    "cross_projection_reads": 176,
    "cross_shift_adds": 176,
    "cross_products": 88,
    "cross_scale_multiplies": 88,
    "cross_rne_calls": 88,
    "cross_score_adjustments": 176,
}
RESPONSE_SCALE = 256
SHIFT = 32 * RESPONSE_SCALE
NUMERATOR = 7
DENOMINATOR = 512 * RESPONSE_SCALE
HEAD_LIMIT = 8 * Q24
PRODUCT_LIMIT = (HEAD_LIMIT + SHIFT) ** 2
SCALED_LIMIT = NUMERATOR * PRODUCT_LIMIT
CROSS_LIMIT = 962190118400
FULL_MIXED_LIMIT = 962469039616


def _charge(work, key, amount=1):
    need(key in CROSS_LIMITS and type(amount) is int and amount >= 0,
         "registered cross arithmetic counter")
    need(work.get(key, 0) + amount <= CROSS_LIMITS[key],
         "fixed 88-key cross arithmetic cap:" + key)
    count(work, key, amount)


def cross_adjustment(projections, work, trace=None):
    need(type(projections) is list and len(projections) == 4 and all(
        type(row) is list and len(row) == 2 and all(
            type(v) is int and abs(v) <= HEAD_LIMIT for v in row)
        for row in projections), "original signed head output domain")
    _charge(work, "cross_calls")
    left, right = projections[1]
    if trace is not None:
        trace.update(left_q24=left, right_q24=right)
    _charge(work, "cross_projection_reads", 2)
    u, v = left + SHIFT, right + SHIFT
    _charge(work, "cross_shift_adds", 2)
    product = u * v
    _charge(work, "cross_products")
    if trace is not None:
        trace["product_q48"] = product
    need(abs(product) <= PRODUCT_LIMIT, "full-domain cross product bound")
    numerator = NUMERATOR * product
    _charge(work, "cross_scale_multiplies")
    if trace is not None:
        trace["scaled_numerator"] = numerator
    need(abs(numerator) <= SCALED_LIMIT < (1 << 57),
         "signed 64-bit cross numerator bound")
    # Original rnd: divmod(abs(n), d), increment above half or at half with
    # odd quotient, then restore the sign. No F64 conversion is permitted.
    correction = -rnd(numerator, DENOMINATOR)
    _charge(work, "cross_rne_calls")
    need(abs(correction) <= CROSS_LIMIT, "full-domain signed RNE bound")
    if trace is not None:
        trace.update(correction_q24=correction, correction_returned=True)
    return correction


def critic_scores_single_cross(model, projections, control, work, trace=None):
    need(model["utility_scale"] == 64
         and model["normalized_value_clip_q24"] == [-Q24 // 16, Q24 // 16],
         "unchanged original critic clip and scale")
    need(len(control) == 32 and all(
        type(v) is int and abs(v) <= Q24 for v in control),
         "original public control domain")
    if trace is not None:
        need(type(trace) is dict and not trace, "fresh cross failure prefix")
        trace.update(complete=False, correction_returned=False, actions=[])
    correction = cross_adjustment(projections, work, trace)
    scores = []
    for action in range(4):
        row = model["control"][action]
        total = row["bias_q24"] * Q24
        for j in range(32):
            count(work, "control_multiplies")
            total += row["weights_q24"][j] * control[j]
        base = projections[action][0] + projections[action][1] + rnd(total, Q24)
        # Preserve the original bound BEFORE adding the cross correction.
        need(abs(base) <= 53 * Q24 // 8, "complete original critic bound")
        mixed = base
        if action == 1:
            mixed += correction
            _charge(work, "cross_score_adjustments")
        elif action == 2:
            mixed -= correction
            _charge(work, "cross_score_adjustments")
        need(abs(mixed) <= FULL_MIXED_LIMIT < (1 << 48),
             "wide signed mixed value before clipping")
        limited = max(-(Q24 // 16), min(Q24 // 16, mixed))
        if trace is not None:
            trace["actions"].append({"action": action, "base_q24": base,
                "mixed_q24": mixed, "clipped_q24": limited})
        count(work, "critic_value_clips", int(limited != mixed))
        scores.append((limited << 8) * model["utility_scale"])
        count(work, "control_returns")
    if trace is not None:
        trace.update(complete=True, returned_score_words=len(scores))
    return scores
