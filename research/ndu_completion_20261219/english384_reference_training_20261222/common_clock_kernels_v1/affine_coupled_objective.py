"""Exact UNCLIPPED affine coupled-loss reference. CACHE DRAFT; never executed.

No fit loop, model, export, selector, clipping, I/O or NumPy is called here.
Data use Q24 input words; targets and parameters are finite binary64 dyadics.
Proposal generation/projection is a separately admitted implementation.
Actual rounded parameters are checked across all four columns atomically.
"""
from fractions import Fraction

Q24 = 1 << 24
COLUMNS = 4
MAX_ROWS, MAX_FEATURES, MAX_BITS = 320, 800, 8192
KAPPA = Fraction(1, 4)  # Proposed fixed choice; preregister before any new fit.


class Invalid(ValueError):
    pass


def need(condition, name):
    if not condition:
        raise Invalid(name)


def fraction(pair):
    need(type(pair) is tuple and len(pair) == 2
         and all(type(x) is int for x in pair) and pair[1] > 0,
         "canonical integer rational pair")
    value = Fraction(*pair)
    need((value.numerator, value.denominator) == pair, "reduced rational")
    need(max(abs(value.numerator).bit_length(), value.denominator.bit_length(), 1)
         <= MAX_BITS, "bounded rational")
    return value


def public(value):
    need(max(abs(value.numerator).bit_length(), value.denominator.bit_length(), 1)
         <= MAX_BITS, "bounded exported rational")
    return (value.numerator, value.denominator)


def binary64_dyadic(pair):
    value = fraction(pair)
    denominator = value.denominator
    need(denominator & (denominator - 1) == 0, "dyadic denominator")
    if value == 0:
        return value
    n = abs(value.numerator)
    while n % 2 == 0:
        n //= 2
    need(n.bit_length() <= 53 and denominator.bit_length() <= 1075
         and abs(value) < (1 << 1024), "finite binary64 representable dyadic")
    # The raw binary64 word and its pin also need caller admission.
    return value


def prepare(features_q24, targets_dyadic, masks, ridge_pair, constraint_profile):
    """Uniform weight 1/N, legal-menu centering; no clipping of predictions."""
    need(type(features_q24) is tuple and 1 <= len(features_q24) <= MAX_ROWS, "rows")
    n, d = len(features_q24), len(features_q24[0])
    need(1 <= d <= MAX_FEATURES, "feature width")
    need(type(targets_dyadic) is tuple and type(masks) is tuple
         and len(targets_dyadic) == len(masks) == n, "row joins")
    x, y, active = [], [], [0] * COLUMNS
    for row, target, mask in zip(features_q24, targets_dyadic, masks):
        need(type(row) is tuple and len(row) == d
             and all(type(z) is int and abs(z) <= Q24 for z in row), "Q24 features")
        need(type(mask) is tuple and len(mask) == COLUMNS
             and all(type(v) is bool for v in mask) and any(mask), "legal menu")
        need(type(target) is tuple and len(target) == COLUMNS, "four target slots")
        converted = []
        for a in range(COLUMNS):
            if mask[a]:
                value = binary64_dyadic(target[a])
                need(abs(value) <= Fraction(1, 16), "teacher/64 target range")
                converted.append(value)
                active[a] += 1
            else:
                need(target[a] is None, "unavailable action has no target")
                converted.append(None)
        x.append(row + (Q24,))
        y.append(tuple(converted))
    need(all(active), "every output column has positive support")
    ridge = fraction(ridge_pair)
    need(0 <= ridge <= 1, "fixed nonnegative ridge")
    blocks, bias_box = validate_constraints(constraint_profile, d)
    return {"rows": n, "features": d, "x_q24": tuple(x), "target": tuple(y),
            "mask": masks, "ridge": ridge, "kappa": KAPPA,
            "blocks": blocks, "bias_box": bias_box, "prediction_kind": "unclipped_affine"}


def validate_constraints(profile, d):
    need(type(profile) is dict and set(profile) == {"blocks", "bias_box"},
         "explicit parent product constraint profile")
    need(type(profile["blocks"]) is tuple and 1 <= len(profile["blocks"]) <= d,
         "bounded product blocks")
    seen, result = set(), []
    for block in profile["blocks"]:
        need(type(block) is tuple and len(block) == 3, "block kind/indices/radius")
        kind, indices, pair = block
        need(kind in ("l1", "l2") and type(indices) is tuple and 1 <= len(indices) <= d
             and indices == tuple(sorted(set(indices)))
             and all(type(i) is int and 0 <= i < d for i in indices), "disjoint block")
        need(not seen.intersection(indices), "nonoverlapping Euclidean product")
        seen.update(indices)
        radius = fraction(pair)
        need(radius >= 0, "nonnegative block radius")
        result.append((kind, indices, radius))
    need(seen == set(range(d)), "all nonbias coordinates constrained")
    need(type(profile["bias_box"]) is tuple and len(profile["bias_box"]) == 2,
         "bias box")
    lo, hi = (fraction(pair) for pair in profile["bias_box"])
    need(lo <= 0 <= hi, "zero initialization lies in bias box")
    return tuple(result), (lo, hi)


def theta_words(problem, theta):
    d = problem["features"]
    need(type(theta) is tuple and len(theta) == COLUMNS, "four parameter columns")
    columns, exponent = [], 0
    for column in theta:
        need(type(column) is tuple and len(column) == d + 1, "weights plus bias")
        decoded = tuple(binary64_dyadic(pair) for pair in column)
        exponent = max(exponent, *(v.denominator.bit_length() - 1 for v in decoded))
        columns.append(decoded)
    scale = 1 << exponent
    words = tuple(tuple(v.numerator * (scale // v.denominator) for v in column)
                  for column in columns)
    need(all(abs(word).bit_length() <= MAX_BITS for column in words for word in column),
         "bounded exact aligned parameters")
    return words, exponent


def feasible(problem, theta):
    words, exponent = theta_words(problem, theta)
    scale, findings = 1 << exponent, []
    for a, column in enumerate(words):
        for index, (kind, coordinates, radius) in enumerate(problem["blocks"]):
            if kind == "l1":
                ok = sum(abs(column[j]) for j in coordinates) * radius.denominator \
                    <= radius.numerator * scale
            else:
                ok = sum(column[j] * column[j] for j in coordinates) * radius.denominator ** 2 \
                    <= radius.numerator ** 2 * scale ** 2
            if not ok:
                findings.append((a, "block", index))
        lo, hi = problem["bias_box"]
        if not lo <= Fraction(column[-1], scale) <= hi:
            findings.append((a, "bias", 0))
    return {"feasible": not findings, "violations": tuple(findings)}


def exact_value_gradient(problem, theta, with_gradient=False):
    """Ideal REAL affine predictions evaluated at actual binary64 parameters.

    No floating dot or clip. Integer alignment evaluates one exact objective.
    Counts cover completed affine products only, not all ancillary arithmetic.
    This reference returns no success claim about an interrupted partial call.
    """
    need(type(with_gradient) is bool, "explicit gradient selection")
    words, w_exp = theta_words(problem, theta)
    n, d = problem["rows"], problem["features"]
    target_exp = max((v.denominator.bit_length() - 1
                      for row in problem["target"] for v in row if v is not None), default=0)
    e_exp = max(w_exp + 24, target_exp)
    need(2 * e_exp + 32 < MAX_BITS, "bounded common objective denominator")
    scale = 1 << e_exp
    kn, kd = problem["kappa"].numerator, problem["kappa"].denominator
    factor_den, data_numerator = 12 * kd, 0
    gradients = [[0] * (d + 1) for _ in range(COLUMNS)] if with_gradient else None
    affine_dots, affine_products, rows_completed = 0, 0, 0
    for row, target, mask in zip(problem["x_q24"], problem["target"], problem["mask"]):
        errors = [None] * COLUMNS
        available = [a for a, active in enumerate(mask) if active]
        k = len(available)
        for a in available:
            raw = sum(word * z for word, z in zip(words[a], row))
            affine_dots += 1
            affine_products += d + 1
            aligned = raw << (e_exp - w_exp - 24)
            target_word = target[a].numerator * (scale // target[a].denominator)
            errors[a] = aligned - target_word
        total = sum(errors[a] for a in available)
        squares = sum(errors[a] * errors[a] for a in available)
        # LCM(1,2,3,4)=12; B=P+kappa*J on the legal subspace.
        row_numerator = (12 // k) * (kd * k * squares - (kd - kn) * total * total)
        need(row_numerator >= 0, "nonnegative anchored contrast objective")
        data_numerator += row_numerator
        if with_gradient:
            for a in available:
                multiplier = (12 // k) * (kd * k * errors[a] - (kd - kn) * total)
                for j, z in enumerate(row):
                    gradients[a][j] += 2 * z * multiplier
        rows_completed += 1
    data = Fraction(data_numerator, factor_den * n * scale * scale)
    penalty = problem["ridge"] * Fraction(
        sum(word * word for column in words for word in column[:d]), 1 << (2 * w_exp))
    value = data + penalty
    need(max(abs(value.numerator).bit_length(), value.denominator.bit_length()) <= MAX_BITS,
         "bounded exact objective")
    out = {"prediction_kind": "unclipped_affine", "value": public(value),
           "data_value": public(data), "ridge_value": public(penalty),
           "rows_completed": rows_completed, "legal_affine_dots": affine_dots,
           "completed_affine_products": affine_products, "gradient": None}
    if with_gradient:
        denominator = factor_den * n * Q24 * scale
        result = []
        for a in range(COLUMNS):
            column = []
            for j in range(d + 1):
                value = Fraction(gradients[a][j], denominator)
                if j < d:
                    value += 2 * problem["ridge"] * Fraction(words[a][j], 1 << w_exp)
                column.append(public(value))
            result.append(tuple(column))
        out["gradient"] = tuple(result)
    return out


def exact_hessian_entry(problem, left, right):
    """One entry for review/small checks; no dense 3204-square allocation."""
    a, r = left
    b, s = right
    d, n = problem["features"], problem["rows"]
    need(all(type(x) is int for x in (a, r, b, s))
         and 0 <= a < COLUMNS and 0 <= b < COLUMNS
         and 0 <= r <= d and 0 <= s <= d, "Hessian coordinate")
    kn, kd = problem["kappa"].numerator, problem["kappa"].denominator
    numerator = 0
    for z, mask in zip(problem["x_q24"], problem["mask"]):
        if mask[a] and mask[b]:
            k = sum(mask)
            coefficient = (12 // k) * ((kd * k if a == b else 0) - (kd - kn))
            numerator += 2 * coefficient * z[r] * z[s]
    result = Fraction(numerator, 12 * kd * n * Q24 * Q24)
    if a == b and r == s and r < d:
        result += 2 * problem["ridge"]
    return public(result)


def joint_step_bound(problem):
    """Exact positive L bounds; min of valid upper bounds remains valid.

    The sum-of-operator-norms bound is NOT called the Hessian trace.
    Gershgorin uses absolute row sums before any signed cancellation.
    """
    n, d = problem["rows"], problem["features"]
    kn, kd = problem["kappa"].numerator, problem["kappa"].denominator
    denominator = 12 * kd * n * Q24 * Q24
    row_sums = [[0] * (d + 1) for _ in range(COLUMNS)]
    operator_numerator, trace_numerator = 0, 0
    for z, mask in zip(problem["x_q24"], problem["mask"]):
        k = sum(mask)
        squared, one_norm = sum(v * v for v in z), sum(abs(v) for v in z)
        operator_numerator += 2 * squared * (kn if k == 1 else kd)
        trace_numerator += 2 * squared * (kd * (k - 1) + kn)
        absolute_b_row = (12 // k) * (kd * k + (kd - kn) * (k - 2))
        for a, present in enumerate(mask):
            if present:
                for j, value in enumerate(z):
                    row_sums[a][j] += 2 * abs(value) * one_norm * absolute_b_row
    norm_sum = Fraction(operator_numerator, kd * n * Q24 * Q24) + 2 * problem["ridge"]
    row_bounds = tuple(tuple(Fraction(value, denominator)
                             + (2 * problem["ridge"] if j < d else 0)
                             for j, value in enumerate(row))
                       for row in row_sums)
    gershgorin = max(value for row in row_bounds for value in row)
    trace = Fraction(trace_numerator, kd * n * Q24 * Q24) \
        + 2 * problem["ridge"] * COLUMNS * d
    selected = min(norm_sum, gershgorin)
    need(selected > 0 and selected <= trace, "positive joint step upper bound")
    return {"prediction_kind": "unclipped_affine", "L_sum_operator_norms": public(norm_sum),
            "L_gershgorin_upper": public(gershgorin), "exact_hessian_trace": public(trace),
            "L_selected": public(selected), "eta_max": public(1 / selected),
            "gershgorin_row_bounds": tuple(tuple(public(x) for x in row) for row in row_bounds)}


def verify_projected_rounded_candidate(problem, previous, proposed, eta_pair):
    """Accept actual rounded parameters atomically, never partial columns.

    This verifies feasibility/nonincrease, not generation by a gradient routine.
    No convergence rate is inferred for the rounded projection.
    """
    bound = joint_step_bound(problem)
    eta = fraction(eta_pair)
    need(0 < eta <= fraction(bound["eta_max"]), "one registered joint step")
    need(feasible(problem, previous)["feasible"], "previous iterate is feasible")
    proposed_constraints = feasible(problem, proposed)
    before = exact_value_gradient(problem, previous, with_gradient=False)
    after = exact_value_gradient(problem, proposed, with_gradient=False)
    nonincrease = fraction(after["value"]) <= fraction(before["value"])
    accepted = proposed_constraints["feasible"] and nonincrease
    return {"schema": "hepta.english384.unclipped-joint-candidate-check.draft.v1",
            "prediction_kind": "unclipped_affine", "step": public(eta), "bound": bound,
            "before": before, "after": after, "constraints": proposed_constraints,
            "exact_nonincrease": nonincrease, "accepted": accepted,
            "commit": "all_four_columns" if accepted else "retain_previous_all_four",
            "proposal_generation_verified": False, "f64_projection_is_exact": False,
            "convergence_rate_certified": False, "clip_Q32_selector_evaluated": False}
