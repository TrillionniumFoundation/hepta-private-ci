"""Independent qualification-only rational oracle; never imported by either baseline."""
from fractions import Fraction
import math

GRID = 16777216
DIMENSION = 25
REGULARIZATION = Fraction(1, 1024)
FLOAT_ERROR_LIMIT = Fraction(1, 1 << 40)
LOW = [Fraction(-1)] * 24 + [Fraction(1, 4)]
HIGH = [Fraction(1)] * 24 + [Fraction(3, 4)]


def require(value, message):
    if not value:
        raise AssertionError(message)


def ratio(value):
    require(type(value) is float and math.isfinite(value), "finite original binary64")
    numerator, denominator = value.as_integer_ratio()
    return Fraction(numerator, denominator)


def encoded_fraction(value):
    require(type(value) is Fraction, "exact oracle scalar")
    return [value.numerator, value.denominator]


def encoded_vector(values):
    return [encoded_fraction(value) for value in values]


def rne(value):
    """Sign/magnitude quotient and parity; independent of tested floor-based projector."""
    require(type(value) is Fraction, "rational rounding input")
    sign = -1 if value.numerator < 0 else 1
    quotient, remainder = divmod(abs(value.numerator), value.denominator)
    if remainder > value.denominator - remainder:
        quotient += 1
    elif remainder == value.denominator - remainder and quotient % 2:
        quotient += 1
    return sign * quotient


def clip(value, low, high):
    return low if value < low else high if value > high else value


def project(values):
    require(len(values) == DIMENSION, "25 raw candidate values")
    integers = []
    for index, value in enumerate(values):
        rounded = rne(ratio(value) * GRID)
        low, high = (GRID // 4, 3 * GRID // 4) if index == 24 else (-GRID, GRID)
        integers.append(clip(rounded, low, high))
    return integers


def q24_values(values):
    require(len(values) == DIMENSION and all(type(value) is int for value in values), "Q24 vector")
    return [Fraction(value, GRID) for value in values]


def binary64_rows(exact_phi):
    return [[ratio(float(value)) for value in row] for row in exact_phi]


def expected_hex_rows(exact_phi):
    return [[float(value).hex() for value in row] for row in exact_phi]


def gradient_and_objective(phi, targets, parameters, parent):
    """Exact derivative/objective of the declared continuous affine loss."""
    count = len(phi)
    require(count in (16, 256) and len(targets) == count, "fixed oracle row count")
    require(all(len(row) == DIMENSION and all(type(x) is Fraction for x in row) for row in phi),
            "exact oracle matrix")
    require(len(parameters) == len(parent) == DIMENSION, "oracle parameter dimension")
    residuals = [sum((row[j] * parameters[j] for j in range(DIMENSION)), Fraction()) - y
                 for row, y in zip(phi, targets)]
    gradient = [
        sum((row[j] * residuals[i] for i, row in enumerate(phi)), Fraction()) / count
        + REGULARIZATION * (parameters[j] - parent[j]) for j in range(DIMENSION)
    ]
    objective = (sum((value * value for value in residuals), Fraction()) / (2 * count)
                 + REGULARIZATION * sum(((x - p) ** 2 for x, p in zip(parameters, parent)), Fraction()) / 2)
    return gradient, objective


def projected_gradient(parameters, gradient):
    return [x - clip(x - g, low, high) for x, g, low, high in zip(parameters, gradient, LOW, HIGH)]


def primal_violation(parameters):
    return max([Fraction()] + [low - x for low, x in zip(LOW, parameters)]
               + [x - high for x, high in zip(parameters, HIGH)])


def synthetic_scores(phi, theta_q24):
    """Artificial input numbers only; this function does not invoke the Reader."""
    scores = [rne(sum((feature * weight for feature, weight in zip(row, theta_q24)), Fraction()))
              for row in phi]
    require(all(0 <= value <= GRID for value in scores), "artificial score range")
    return scores


def reverse_reference(case, report):
    phi = case["phi"]
    require(report["phi_float64_hex"] == expected_hex_rows(phi), "one direct rational-to-float conversion")
    current, parent = q24_values(case["theta"]), q24_values(case["parent"])
    original_gradient, original_objective = gradient_and_objective(phi, case["targets"], current, parent)
    converted_gradient, converted_objective = gradient_and_objective(
        binary64_rows(phi), case["targets"], current, parent)
    actual = [ratio(float.fromhex(value)) for value in report["gradient_float64_hex"]]
    require(len(actual) == DIMENSION, "actual gradient width")
    converted_errors = [abs(a - b) for a, b in zip(actual, converted_gradient)]
    original_errors = [abs(a - b) for a, b in zip(actual, original_gradient)]
    require(max(converted_errors) <= FLOAT_ERROR_LIMIT and max(original_errors) <= FLOAT_ERROR_LIMIT,
            "reverse AD differs from independent rational derivative")
    raw = [float.fromhex(value) for value in report["unprojected_float64_hex"]]
    expected_projected = project(raw)
    require(report["theta_after_q24"] == expected_projected, "project actual returned binary64 exactly once")
    if case["expected_q24"] is not None:
        require(expected_projected == case["expected_q24"], "analytic reverse endpoint")
    require(report["theta_before_q24"] == case["theta"]
            and report["fixed_generation_parent_q24"] == case["parent"], "same current and fixed parent")
    require(report["actual_reader_scores_q24_from_caller"] == case["scores"], "artificial score input retained")
    return {"original_exact_gradient": encoded_vector(original_gradient),
            "converted_binary64_exact_gradient": encoded_vector(converted_gradient),
            "original_exact_objective": encoded_fraction(original_objective),
            "converted_binary64_exact_objective": encoded_fraction(converted_objective),
            "max_gradient_error_original": encoded_fraction(max(original_errors)),
            "max_gradient_error_converted": encoded_fraction(max(converted_errors)),
            "error_limit": encoded_fraction(FLOAT_ERROR_LIMIT),
            "independent_projected_q24": expected_projected,
            "synthetic_scores_are_actual_reader_outputs": False}


def kkt_reference(phi, targets, parent_q24, raw_x, floating_check):
    require(len(raw_x) == DIMENSION
            and len(floating_check["gradient"]) == DIMENSION
            and len(floating_check["projected_gradient"]) == DIMENSION, "complete KKT vectors")
    parameters = [ratio(value) for value in raw_x]
    parent = q24_values(parent_q24)
    gradient, objective = gradient_and_objective(binary64_rows(phi), targets, parameters, parent)
    mapping = projected_gradient(parameters, gradient)
    gradient_error = max(abs(ratio(value) - exact)
                         for value, exact in zip(floating_check["gradient"], gradient))
    mapping_error = max(abs(ratio(value) - exact)
                        for value, exact in zip(floating_check["projected_gradient"], mapping))
    norm = max(map(abs, mapping))
    norm_error = abs(ratio(floating_check["projected_gradient_inf"]) - norm)
    objective_error = abs(ratio(floating_check["objective"]) - objective)
    require(max(gradient_error, mapping_error, norm_error, objective_error) <= FLOAT_ERROR_LIMIT,
            "fsum KKT differs from independent Fraction recomputation")
    violation = primal_violation(parameters)
    return {"exact_gradient": encoded_vector(gradient), "exact_projected_gradient": encoded_vector(mapping),
            "exact_projected_gradient_inf": encoded_fraction(norm),
            "exact_raw_primal_violation": encoded_fraction(violation),
            "exact_objective": encoded_fraction(objective),
            "max_float_gradient_error": encoded_fraction(gradient_error),
            "max_float_mapping_error": encoded_fraction(mapping_error),
            "float_norm_error": encoded_fraction(norm_error), "float_objective_error": encoded_fraction(objective_error),
            "independent_projected_q24": project(raw_x),
            "raw_primal_within_1e_minus12": violation <= Fraction(1, 10**12),
            "exact_projected_gradient_within_1e_minus8": norm <= Fraction(1, 10**8)}
