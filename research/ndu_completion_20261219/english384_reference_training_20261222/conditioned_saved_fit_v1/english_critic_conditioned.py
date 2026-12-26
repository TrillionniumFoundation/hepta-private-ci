"""Critic-only fixed200 fit; exact dyadic descent gates and bounded projections.

No I/O, encoder, task fit, preference fit, retries or calibration selection.
NumPy proposes each step. Integer arithmetic checks the actual F64 objective.
"""
import math
from english_pair_math import Q24, f64words, need, r

STEPS = 200
RIDGE_DENOMINATOR = 1024
INTERIOR = 65535.0 / 65536.0
BLOCKS = ((0, 384, "l2", 1 / 8), (384, 768, "l2", 1 / 8),
          (768, 800, "l1", 1 / 2))
EXACT_DOT_TERMS = 143360000
DENSE_TERMS = 409600000


def rat_add(a, b):
    return r(a[0] * b[1] + b[0] * a[1], a[1] * b[1])


def rat_sub(a, b):
    return r(a[0] * b[1] - b[0] * a[1], a[1] * b[1])


def rat_le(a, b):
    return a[0] * b[1] <= b[0] * a[1]


def rat_json(a):
    return [str(a[0]), str(a[1])]


def finite(value):
    value = float(value)
    need(math.isfinite(value) and abs(value) <= 65536, "bounded finite binary64")
    return value


def aligned(values):
    pairs = [finite(x).as_integer_ratio() for x in values]
    bits = max((d.bit_length() - 1 for _, d in pairs), default=0)
    need(bits <= 1074 and all(d == 1 << (d.bit_length() - 1) for _, d in pairs),
         "binary64 dyadic denominator")
    return [n << (bits - (d.bit_length() - 1)) for n, d in pairs], bits


def inward(numerator, denominator, sign_source):
    """Round magnitude inward; retain negative zero. Error is exact rational."""
    need(type(numerator) is int and numerator >= 0 and denominator > 0,
         "nonnegative projection magnitude")
    value = numerator / denominator
    corrections = 0
    while True:
        n, d = value.as_integer_ratio()
        if n * denominator <= numerator * d:
            break
        need(corrections < 2, "bounded inward rounding correction")
        value = math.nextafter(value, 0.0)
        corrections += 1
    loss = r(numerator * d - n * denominator, denominator * d)
    return math.copysign(value, sign_source), loss, corrections


def l1_projection_exact(values, radius):
    """Exact real Euclidean projection of dyadic inputs onto an L1 ball."""
    need(1 <= len(values) <= 32 and 0 <= finite(radius) <= 1, "bounded L1 domain")
    values = [finite(x) for x in values]
    integers, bits = aligned(values + [radius])
    vector, bound = integers[:-1], integers[-1]
    if sum(map(abs, vector)) <= bound:
        return [r(v, 1 << bits) for v in vector], {
            "active": False, "support": sum(v != 0 for v in vector),
            "threshold": ["0", "1"], "exact_real_projection": True}
    if bound == 0:
        return [(0, 1) for _ in vector], {
            "active": True, "support": 0,
            "threshold": rat_json(r(max(map(abs, vector)), 1 << bits)),
            "exact_real_projection": True}
    ordered = sorted((abs(v) for v in vector), reverse=True)
    prefix = chosen_prefix = support = 0
    for index, magnitude in enumerate(ordered, 1):
        prefix += magnitude
        if index * magnitude > prefix - bound:
            chosen_prefix, support = prefix, index
    need(support > 0, "positive L1 active support")
    threshold_n = chosen_prefix - bound
    need(support * ordered[support - 1] > threshold_n
         and (support == len(vector) or support * ordered[support] <= threshold_n),
         "exact L1 KKT active/inactive conditions")
    result = []
    for value in vector:
        magnitude = max(0, support * abs(value) - threshold_n)
        result.append(r(-magnitude if value < 0 else magnitude, support << bits))
    norm = (0, 1)
    for n, d in result:
        norm = rat_add(norm, (abs(n), d))
    need(norm == r(bound, 1 << bits), "exact L1 boundary equality")
    return result, {"active": True, "support": support,
        "threshold": rat_json(r(threshold_n, support << bits)),
        "exact_real_projection": True}


def project_l1(values, radius):
    exact, certificate = l1_projection_exact(values, radius)
    result, error, corrections = [], (0, 1), 0
    for source, (n, d) in zip(values, exact):
        value, lost, count = inward(abs(n), d, source)
        result.append(value)
        error, corrections = rat_add(error, lost), corrections + count
    integer, bits = aligned(result + [radius])
    need(sum(map(abs, integer[:-1])) <= integer[-1], "actual F64 L1 feasible")
    certificate.update(actual_l2_error_upper=rat_json(error),
                       inward_nextafter=corrections, actual_feasible=True)
    return result, certificate


def project_l2(values, radius):
    """Euclidean radial target, bracketed sqrt, then certified inward F64."""
    need(1 <= len(values) <= 384 and 0 < finite(radius) <= 1, "bounded L2 domain")
    values = [finite(x) for x in values]
    integer, bits = aligned(values + [radius])
    vector, bound = integer[:-1], integer[-1]
    square = sum(v * v for v in vector)
    if square <= bound * bound:
        return values, {"active": False, "sqrt_bracket_bits": 0,
            "actual_l2_error_upper": ["0", "1"], "inward_nextafter": 0,
            "actual_feasible": True, "exact_real_projection": True}
    # sqrt(square)*2^64 lies in [lower, upper]. Integer operations are exact.
    lower = math.isqrt(square << 128)
    perfect = lower * lower == square << 128
    upper = lower if perfect else lower + 1
    need(lower > 0 and lower * lower <= square << 128
         and upper * upper >= square << 128, "exact L2 sqrt enclosure")
    result, rounding, corrections = [], (0, 1), 0
    for source, value in zip(values, vector):
        out, lost, count = inward(abs(value) * bound * (1 << 64),
                                   upper << bits, source)
        result.append(out)
        rounding, corrections = rat_add(rounding, lost), corrections + count
    actual, actual_bits = aligned(result + [radius])
    need(sum(v * v for v in actual[:-1]) <= actual[-1] ** 2,
         "actual F64 L2 feasible")
    bracket_error = (0, 1) if perfect else r(bound, (1 << bits) * lower)
    return result, {"active": True, "sqrt_bracket_bits": 64,
        "sqrt_lower": str(lower), "sqrt_upper": str(upper),
        "actual_l2_error_upper": rat_json(rat_add(bracket_error, rounding)),
        "inward_nextafter": corrections, "actual_feasible": True,
        "exact_real_projection": False,
        "interpretation": "enclosed exact Euclidean target; feasible F64 approximation"}


def project_bias(value, radius):
    need(0 < finite(radius) <= 1, "positive bias box")
    value = finite(value)
    return max(-radius, min(radius, value))


def lipschitz_bounds(qrows, masks):
    need(0 < len(qrows) <= 320 and len(qrows) == len(masks)
         and 0 < len(qrows[0]) <= 800 and 0 < len(masks[0]) <= 4,
         "bounded Lipschitz table")
    width, columns = len(qrows[0]), len(masks[0])
    energies, counts = [0] * columns, [0] * columns
    for xs, legal in zip(qrows, masks):
        need(len(xs) == width and all(type(x) is int and abs(x) <= Q24 for x in xs)
             and len(legal) == columns and all(type(x) is int and x in (0, 1) for x in legal),
             "complete exact Q24/mask input")
        energy = sum(x * x for x in xs) + Q24 * Q24  # bias coordinate included
        for column, allowed in enumerate(legal):
            if allowed:
                counts[column] += 1
                energies[column] += energy
    result = []
    for column, (count, energy) in enumerate(zip(counts, energies)):
        need(count > 0, "positive column denominator")
        bound = rat_add(r(2 * energy, count * Q24 * Q24), r(2, RIDGE_DENOMINATOR))
        exponent = 0
        while (1 << exponent) * bound[1] < bound[0]:
            exponent += 1
        need(exponent <= 11, "registered dyadic step range")
        result.append({"column": column, "n": count, "energy_q48": str(energy),
            "L_upper": rat_json(bound), "step_power": exponent,
            "step_f64": math.ldexp(1.0, -exponent)})
    return result


def bump(work, key, amount, cap):
    value = work.get(key, 0) + amount
    need(type(amount) is int and amount >= 0 and value <= cap, "work cap:" + key)
    work[key] = value


def column_objective(qrows, targets, weights, bias, work, tick):
    """Exact objective for actual F64 W/B/Y and original Q24 X; bias unpenalized."""
    need(0 < len(qrows) == len(targets) <= 320 and 0 < len(weights) <= 800
         and all(len(xs) == len(weights) for xs in qrows), "exact loss shape")
    bump(work, "objective_attempts", 1, 800)
    combined, bits = aligned(list(weights) + [bias] + list(targets))
    w = combined[:len(weights)]
    b, y = combined[len(weights)], combined[len(weights) + 1:]
    total = 0
    for row_number, (xs, target) in enumerate(zip(qrows, y)):
        tick()
        need(all(type(x) is int and abs(x) <= Q24 for x in xs), "exact loss Q24 input")
        bump(work, "dot_terms_reserved", len(w), EXACT_DOT_TERMS)
        work["pending_row"] = {"row": row_number, "terms": len(w)}
        residual = sum(x * weight for x, weight in zip(xs, w)) + (b - target) * Q24
        total += residual * residual
        bump(work, "dot_terms_completed", len(w), EXACT_DOT_TERMS)
        bump(work, "rows_completed", 1, 179200)
        work["pending_row"] = None
    mse = r(total, len(qrows) * (Q24 * Q24) * (1 << (2 * bits)))
    bump(work, "ridge_square_terms", len(w), 640000)
    ridge = r(sum(v * v for v in w), RIDGE_DENOMINATOR * (1 << (2 * bits)))
    bump(work, "objective_returns", 1, 800)
    return rat_add(mse, ridge)


def zero_objective(targets):
    integer, bits = aligned(targets)
    need(integer, "positive initial objective support")
    return r(sum(y * y for y in integer), len(integer) * (1 << (2 * bits)))


def descent_gate(before, after):
    return rat_le(after, before)


def fit_matrix(np, X, target, mask, blocks, bias_bound, trace, tick):
    """Same caller API, critic-only; fixed200 proposals, no backtracking or retry."""
    need(type(trace) is dict and not trace, "fresh caller-owned stable fit trace")
    trace.update(schema="hepta.english384.conditioned-critic-fit.v1",
        complete=False, first_error=None, rows=320, features=800, outputs=4,
        attempted_updates=0, completed_updates=0,
        matrix_multiply_attempts=0, matrix_multiply_returns=0,
        logical_multiply_terms_attempted=0, logical_multiply_terms_returned=0,
        projection_attempts=0, projection_returns=0, projected_coordinates_reserved=0,
        bias_box_attempts=0, bias_box_returns=0, iterations=[], exact_work={},
        last_candidate=None, last_accepted=None, actual_epoch_required=True,
        projection_interior_factor="65535/65536", actual_numerical_convergence_proved=False)
    try:
