"""Independent scalar rows and bigint/rational audit; no HIA or owner imports."""
from fractions import Fraction
import math

Q = 1 << 32
S = 2643056798
INVALID = -(1 << 63)
ALPHA = Fraction(8, 13)
CONTRACTION = Fraction(5, 13)


def flat(matrix):
    return [value for row in matrix for value in row]


def fexact(value):
    return Fraction.from_float(float(value))


def fraction_record(value):
    value = Fraction(value)
    return {"numerator": str(value.numerator), "denominator": str(value.denominator),
            "approximate_float": float(value)}


def nearest_even_q32(value):
    """Exact nearest/ties-to-even conversion of one supplied binary64 value."""
    value = float(value)
    if not math.isfinite(value):
        raise ValueError("NONFINITE_GRADIENT")
    numerator, denominator = value.as_integer_ratio()
    sign = -1 if numerator < 0 else 1
    whole, remainder = divmod(abs(numerator) * Q, denominator)
    if 2 * remainder > denominator or (2 * remainder == denominator and whole % 2):
        whole += 1
    return sign * whole


def integer_oracle(b, g0, g1):
    """Full bigint product, independent of HIA u64 quotient/remainder lowering."""
    b, g0, g1 = int(b), int(g0), int(g1)
    if abs(b) > 2 * Q or abs(g0) > Q or abs(g1) > Q:
        return INVALID
    if abs(g0 + g1) > 5 * Q // 4 + 2:
        return INVALID
    total = b + g0 + g1
    magnitude = S * abs(total) // Q
    return b - (magnitude if total >= 0 else -magnitude)


def probabilities(logits):
    peak = max(logits)
    shifted = [float(value) - peak for value in logits]
    exponentials = [math.exp(value) for value in shifted]
    denominator = math.fsum(exponentials)
    log_denominator = math.log(denominator)
    return ([value / denominator for value in exponentials],
            [value - log_denominator for value in shifted])


def evaluate_rows(b, data):
    """Independent ordinary-F64 data loss/gradient, explicit scalar row loops.

    It uses math.exp/math.fsum and no NumPy dot/matmul or owner evaluate.
    The returned data gradient excludes the mu prior. Floating arithmetic and
    stored anchor-probability normalization errors are not interval-certified.
    """
    b = [[float(value) for value in row] for row in b]
    classes, features = len(b), len(b[0])
    terms = [[[] for _ in range(features)] for _ in range(classes)]
    losses = []
    rows = 0
    for kind in ("train", "anchor"):
        if kind == "train":
            phi, base, weights = data["phi"], data["base"], data["weights"]
        else:
            phi, base, weights = data["anchor_phi"], data["anchor_base"], data["anchor_weights"]
        for index in range(len(phi)):
            x = [float(value) for value in phi[index]]
            logits = [float(base[index][c]) + math.fsum(b[c][j] * x[j] for j in range(features))
                      for c in range(classes)]
            probs, logs = probabilities(logits)
            weight = float(weights[index])
            if kind == "train":
                label = int(data["labels"][index])
                target = [1.0 if c == label else 0.0 for c in range(classes)]
                losses.append(-weight * logs[label])
            else:
                target = [float(value) for value in data["anchor_probs"][index]]
                losses.append(weight * math.fsum(
                    value * (math.log(value) - logs[c]) if value > 0 else 0.0
                    for c, value in enumerate(target)))
            for c in range(classes):
                multiplier = weight * (probs[c] - target[c])
                for j in range(features):
                    terms[c][j].append(multiplier * x[j])
            rows += 1
    gradient = [[math.fsum(terms[c][j]) for j in range(features)] for c in range(classes)]
    return math.fsum(losses), gradient, rows


def f64_update(b, data_gradient):
    step = float(ALPHA)
    return [[float(b[c][j]) - step * (float(b[c][j]) + float(data_gradient[c][j]))
             for j in range(len(b[c]))] for c in range(len(b))]


def total_gradient(b, data_gradient):
    return [[float(b[c][j]) + float(data_gradient[c][j])
             for j in range(len(b[c]))] for c in range(len(b))]


def norm_float(matrix):
    return math.sqrt(math.fsum(float(value) ** 2 for value in flat(matrix)))


def norm_bracket(values, bits=96):
    """Certified rational enclosure of a finite rational vector norm.

    This certifies algebra on stored values, not math.exp or BLAS accuracy.
    """
    square = sum((Fraction(value) ** 2 for value in values), Fraction(0))
    if square == 0:
        return Fraction(0), Fraction(0), square
    scale = 1 << bits
    scaled_numerator = square.numerator * scale * scale
    k = math.isqrt(scaled_numerator // square.denominator)
    lower = Fraction(k, scale)
    exact = k * k * square.denominator == scaled_numerator
    upper = lower if exact else Fraction(k + 1, scale)
    if not lower * lower <= square <= upper * upper:
        raise ArithmeticError("RATIONAL_SQRT_BRACKET")
    return lower, upper, square


def paired_step_bound(q_before, q_after, g0, g1, f_before, f_after, fg, previous_bound):
    qb = [Fraction(int(value), Q) for value in flat(q_before)]
    qn = [Fraction(int(value), Q) for value in flat(q_after)]
    gq = [fexact(a) + fexact(b) for a, b in zip(flat(g0), flat(g1))]
    fb, fn, gf = ([fexact(value) for value in flat(matrix)]
                  for matrix in (f_before, f_after, fg))
    tq = [b - ALPHA * (b + g) for b, g in zip(qb, gq)]
    tf = [b - ALPHA * (b + g) for b, g in zip(fb, gf)]
    difference = [a - b for a, b in zip(qb, fb)]
    mapped = [a - b for a, b in zip(tq, tf)]
    q_defect = [a - b for a, b in zip(qn, tq)]
    f_defect = [a - b for a, b in zip(fn, tf)]
    next_difference = [a - b for a, b in zip(qn, fn)]
    d_lower, d_upper, d_square = norm_bracket(difference)
    _, map_upper, map_square = norm_bracket(mapped)
    _, q_error, q_error_square = norm_bracket(q_defect)
    _, f_error, f_error_square = norm_bracket(f_defect)
    _, next_upper, next_square = norm_bracket(next_difference)
    excess = max(Fraction(0), map_upper - CONTRACTION * d_lower)
    bound = CONTRACTION * previous_bound + excess + q_error + f_error
    local_max = max(abs(value) for value in q_defect)
    result = {
        "q": fraction_record(CONTRACTION),
        "previous_error_lower": fraction_record(d_lower),
        "previous_error_upper": fraction_record(d_upper),
        "observed_mapping_norm_upper": fraction_record(map_upper),
        "observed_mapping_excess_upper": fraction_record(excess),
        "native_local_defect_norm_upper": fraction_record(q_error),
        "native_local_defect_maximum": fraction_record(local_max),
        "f64_arithmetic_local_defect_norm_upper": fraction_record(f_error),
        "next_error_norm_upper": fraction_record(next_upper),
        "envelope": fraction_record(bound),
        "paired_observed_map_is_q_contracting_exact_squared_test":
            map_square <= CONTRACTION * CONTRACTION * d_square,
        "native_same_input_defect_le_5_over_q": local_max <= Fraction(5, Q),
        "next_error_le_envelope_exact_squared_test": next_square <= bound * bound,
        "scope": "Exact rational algebra on observed binary64 gradients; no certified real-gradient error bound."
    }
    return bound, result


def stored_curvature_contract(data):
    """Exact feature/mass bounds; no numerical exp or BLAS accuracy assertion."""
    train_moment = Fraction(0)
    for row, weight in zip(data["phi"], data["weights"]):
        train_moment += fexact(weight) * sum((fexact(v) ** 2 for v in row), Fraction(0))
    field_anchor_moment = Fraction(0)
    kl_anchor_moment = Fraction(0)
    mass_gradient_bound = Fraction(0)
    maximum_mass_error = Fraction(0)
    for row, target, weight in zip(data["anchor_phi"], data["anchor_probs"], data["anchor_weights"]):
        mass = sum((fexact(v) for v in target), Fraction(0))
        if mass < 0 or any(fexact(v) < 0 for v in target):
            raise ValueError("NEGATIVE_ANCHOR_MASS")
        norm_lower, norm_upper, norm_square = norm_bracket([fexact(v) for v in row])
        w = fexact(weight)
        field_anchor_moment += w * norm_square
        kl_anchor_moment += w * mass * norm_square
        mass_error = abs(mass - 1)
        maximum_mass_error = max(maximum_mass_error, mass_error)
        mass_gradient_bound += w * mass_error * norm_upper
    field_upper = 1 + (train_moment + field_anchor_moment) / 2
    literal_kl_upper = 1 + (train_moment + kl_anchor_moment) / 2
    return {
        "mu": 1, "registered_nominal_L": "13/8", "registered_step": "8/13",
        "exact_stored_field_hessian_upper": fraction_record(field_upper),
        "exact_stored_literal_kl_hessian_upper": fraction_record(literal_kl_upper),
        "q_contracting_curvature_condition":
            ALPHA * field_upper <= 1 + CONTRACTION and ALPHA * literal_kl_upper <= 1 + CONTRACTION,
        "q_curvature_condition": "alpha*upper <= 1+q; alpha*mu=1-q",
        "maximum_anchor_mass_deviation_from_one": fraction_record(maximum_mass_error),
        "anchor_mass_gradient_defect_norm_upper": fraction_record(mass_gradient_bound),
        "scope": "Original p-target field and literal saved KL are distinguished. The known target-mass derivative defect is bounded; ordinary matrix/exp/gradient errors are not interval-certified."
    }
