"""Exact source-based lower bound for a physical ridge objective.

The API checks a supplied point and multiplier. It does not solve for weights,
run a model, infer a rank, or replace equality by a numerical tolerance.
All inputs are explicit dyadic Fractions; intermediate values are exact.
"""
from fractions import Fraction as F

MAX_DIM = 768
MAX_ROWS = 224
MAX_PROTECTION = 112
MAX_INPUT_BITS = 256
MAX_INTERMEDIATE_BITS = 4096


def need(test, message):
    if not test:
        raise ValueError(message)


def scalar(value):
    need(type(value) is F, "An explicit Fraction is required")
    den = value.denominator
    need(den & (den - 1) == 0, "Input must be dyadic")
    need(abs(value.numerator).bit_length() <= MAX_INPUT_BITS
         and den.bit_length() <= MAX_INPUT_BITS + 1, "Input bit bound")
    return value


def bounded(value):
    need(abs(value.numerator).bit_length() <= MAX_INTERMEDIATE_BITS
         and value.denominator.bit_length() <= MAX_INTERMEDIATE_BITS + 1,
         "Intermediate bit bound")
    return value


def vector(value, size):
    need(type(value) in (list, tuple) and len(value) == size, "Vector shape")
    return tuple(scalar(x) for x in value)


def matrix(value, rows, columns):
    need(type(value) in (list, tuple) and len(value) == rows, "Matrix shape")
    return tuple(vector(row, columns) for row in value)


def dot(a, b):
    total = F(0)
    for x, y in zip(a, b, strict=True):
        total = bounded(total + bounded(x * y))
    return total


def assess(h, target, weights, k, epsilon, prior, regularizer,
           point, multiplier, *, radius_squared=None):
    """J(x)=sum_i w_i(h_i x-r_i)^2/2 + lambda ||x-p||^2/2.

    Protection is exactly |k_j x| <= epsilon_j. Optional physical radius is
    ||x||^2 <= radius_squared. Equality uses epsilon_j=0 without tolerance.
    Returns a lower bound for this problem even when point is infeasible;
    gap and distance claims are returned only for an exactly feasible point.
    The radius is omitted from the lower-bound relaxation, which is valid.
    """
    need(type(point) in (list, tuple), "Explicit point vector required")
    d = len(point)
    need(type(h) in (list, tuple) and type(k) in (list, tuple), "Explicit matrices required")
    n, s = len(h), len(k)
    need(1 <= d <= MAX_DIM and 0 <= n <= MAX_ROWS and 0 <= s <= MAX_PROTECTION,
         "Dimension profile")
    x, p = vector(point, d), vector(prior, d)
    h, k = matrix(h, n, d), matrix(k, s, d)
    r, w = vector(target, n), vector(weights, n)
    eps, nu = vector(epsilon, s), vector(multiplier, s)
    lam = scalar(regularizer)
    need(lam > 0 and all(v >= 0 for v in w) and all(v >= 0 for v in eps),
         "Positive regularizer and nonnegative weights/tolerances required")
    radius = None if radius_squared is None else scalar(radius_squared)
    need(radius is None or radius >= 0, "Nonnegative radius squared required")

    residual = tuple(bounded(dot(row, x) - y) for row, y in zip(h, r, strict=True))
    weighted = tuple(bounded(a * b) for a, b in zip(w, residual, strict=True))
    displacement = tuple(bounded(a - b) for a, b in zip(x, p, strict=True))
    objective = bounded((dot(residual, weighted) + bounded(lam * dot(displacement, displacement))) / 2)
    gradient = tuple(bounded(dot(tuple(row[j] for row in h), weighted)
                             + bounded(lam * displacement[j])) for j in range(d))
    constraint = tuple(dot(row, x) for row in k)
    normal = tuple(dot(tuple(row[j] for row in k), nu) for j in range(d))
    stationarity = tuple(bounded(a + b) for a, b in zip(gradient, normal, strict=True))
    residual_sq = dot(stationarity, stationarity)
    coupling = dot(nu, constraint)
    support = dot(eps, tuple(abs(v) for v in nu))
    penalty = bounded(residual_sq / bounded(2 * lam))
    lower = bounded(objective + coupling - support - penalty)
    difference = bounded(objective - lower)
    norm_sq = dot(x, x)
    box_feasible = all(abs(a) <= b for a, b in zip(constraint, eps, strict=True))
    radius_feasible = radius is None or norm_sq <= radius
    feasible = box_feasible and radius_feasible
    if feasible:
        need(difference >= 0, "Feasible point produced an invalid negative gap")
    return {
        "objective": objective,
        "unconditional_lower_bound": lower,
        "objective_minus_lower": difference,
        "stationarity_residual_norm_squared": residual_sq,
        "multiplier_constraint_pairing": coupling,
        "protection_support": support,
        "residual_penalty": penalty,
        "physical_norm_squared": norm_sq,
        "constraint_values": constraint,
        "exact_protection_feasible": box_feasible,
        "exact_radius_feasible": radius_feasible,
        "exact_feasible": feasible,
        "gap_upper_bound": difference if feasible else None,
        "distance_squared_upper_bound": bounded(2 * difference / lam) if feasible else None,
        "equality_rows": sum(v == 0 for v in eps),
        "source_dot_multiplications": 2 * d * (n + s),
        "gram_composed": False,
        "basis_metric_assumed_identity": False,
        "new_model_forwards": 0,
        "optimizer_steps": 0,
        "scope": "exact stored-source physical quadratic; no deployed-model acceptance",
    }
