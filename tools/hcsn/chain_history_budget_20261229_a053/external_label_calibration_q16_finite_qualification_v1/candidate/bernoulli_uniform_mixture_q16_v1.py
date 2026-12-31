"""SOURCE_ONLY conditional Bernoulli-mixture Q16 hull arithmetic.

Declared exact counts do not authenticate labels or predictable sampling.
No numerical qualification, filtering API, or data acquisition is included.
"""
from math import comb, gcd

Q = 65536
MAX_COUNT = 4096
ALPHA_BITS = 64
MAX_INTEGER_BITS = 70000
MAX_GRID_EVALUATIONS = 80


def _counts(successes, failures):
    if successes is None or failures is None:
        raise ValueError("unknown counts cannot be replaced by zero")
    if (type(successes) is not int or type(failures) is not int
            or successes < 0 or failures < 0):
        raise ValueError("known nonnegative integer counts required")
    n = successes + failures
    if n > MAX_COUNT:
        raise ValueError("declared count cap exceeded")
    return n


def _alpha(value):
    if type(value) is not tuple or len(value) != 2:
        raise ValueError("exact alpha numerator denominator tuple required")
    a, b = value
    if (type(a) is not int or type(b) is not int or not 0 < a < b
            or a.bit_length() > ALPHA_BITS or b.bit_length() > ALPHA_BITS):
        raise ValueError("alpha must be an exact bounded fraction in (0,1)")
    d = gcd(a, b)
    return a // d, b // d


def _fraction_record(a, b):
    d = gcd(a, b)
    return {"numerator": str(a // d), "denominator": str(b // d)}


def bernoulli_uniform_mixture_q16_hull(successes, failures, alpha):
    """Outward hull of K*x**s*(1-x)**f >= alpha over every real x in [0,1].

    K=(n+1)*binom(n,s). Return floor(Q*left_root), ceil(Q*right_root).
    The exact mode need not lie on the grid; accepted grid points may be absent.
    Statistical coverage requires the external contract in the proof.
    """
    n = _counts(successes, failures)
    a, b = _alpha(alpha)
    if n == 0:
        return {"counts": {"successes": 0, "failures": 0, "total": 0},
                "alpha": _fraction_record(a, b), "q16_outer": [0, Q],
                "mode_exact": None, "continuous_region": "all [0,1]",
                "grid_evaluations": 0,
                "maximum_integer_bits": max(a.bit_length(), b.bit_length()),
                "lower_branch": "no_observations", "upper_branch": "no_observations",
                "sampling_or_label_authentication": False}

    maximum_bits = 0
    evaluations = 0

    def bounded(value):
        nonlocal maximum_bits
        if type(value) is not int or value < 0:
            raise ArithmeticError("nonnegative exact integer required")
        size = value.bit_length()
        maximum_bits = max(maximum_bits, size)
        if size > MAX_INTEGER_BITS:
            raise ArithmeticError("internal exact integer cap")
        return value

    coefficient = bounded((n + 1) * comb(n, successes))
    weighted_coefficient = bounded(coefficient * b)
    grid_denominator = bounded(1 << (16 * n))
    threshold = bounded(a * grid_denominator)
    # Integer 0**0=1 is the continuous likelihood convention at endpoints.
    mode_score = bounded(weighted_coefficient
                         * pow(successes, successes) * pow(failures, failures))
    mode_threshold = bounded(a * pow(n, n))
    if mode_score <= mode_threshold:
        raise ArithmeticError("strictly accepted exact mode invariant")

    def compare_grid(k):
        nonlocal evaluations
        if type(k) is not int or not 0 <= k <= Q:
            raise ArithmeticError("Q16 comparison coordinate")
        evaluations += 1
        if evaluations > MAX_GRID_EVALUATIONS:
            raise ArithmeticError("finite grid comparison cap")
        numerator = bounded(weighted_coefficient
                            * pow(k, successes) * pow(Q - k, failures))
        return (numerator > threshold) - (numerator < threshold)

    mode_floor = (Q * successes) // n
    mode_ceil = (Q * successes + n - 1) // n

    if successes == 0:
        lower = 0
        lower_branch = "continuous_left_endpoint_zero"
    elif compare_grid(mode_floor) < 0:
        lower = mode_floor
        lower_branch = "root_in_non_grid_mode_cell"
    else:
        outside, inside = 0, mode_floor
        while inside - outside > 1:
            middle = (outside + inside) // 2
            if compare_grid(middle) >= 0:
                inside = middle
            else:
                outside = middle
        hit = compare_grid(inside)
        lower = inside if hit == 0 else inside - 1
        lower_branch = "exact_grid_root" if hit == 0 else "left_root_between_grids"

    if failures == 0:
        upper = Q
        upper_branch = "continuous_right_endpoint_one"
    elif compare_grid(mode_ceil) < 0:
        upper = mode_ceil
        upper_branch = "root_in_non_grid_mode_cell"
    else:
        inside, outside = mode_ceil, Q
        while outside - inside > 1:
            middle = (inside + outside) // 2
            if compare_grid(middle) >= 0:
                inside = middle
            else:
                outside = middle
        hit = compare_grid(inside)
        upper = inside if hit == 0 else inside + 1
        upper_branch = "exact_grid_root" if hit == 0 else "right_root_between_grids"

    if not 0 <= lower <= mode_floor <= mode_ceil <= upper <= Q:
        raise ArithmeticError("outward mode and ordered hull invariant")
    d = gcd(successes, n)
    return {"counts": {"successes": successes, "failures": failures, "total": n},
            "alpha": _fraction_record(a, b), "q16_outer": [lower, upper],
            "mode_exact": [successes // d, n // d],
            "continuous_region": "K*x^s*(1-x)^f >= alpha; K=(n+1)*binom(n,s)",
            "grid_evaluations": evaluations, "maximum_integer_bits": maximum_bits,
            "lower_branch": lower_branch, "upper_branch": upper_branch,
            "sampling_or_label_authentication": False}


def joint_declared_parameter_hulls(correct, incorrect, flips, stays,
                                   alpha_p, alpha_h, delta):
    """Arithmetic joint hull only; no labeling, sampling, or filtering API."""
    ap, bp = _alpha(alpha_p)
    ah, bh = _alpha(alpha_h)
    ad, bd = _alpha(delta)
    if (ap * bh + ah * bp) * bd > ad * bp * bh:
        raise ValueError("predeclared alpha allocation exceeds delta")
    p = bernoulli_uniform_mixture_q16_hull(correct, incorrect, (ap, bp))
    h = bernoulli_uniform_mixture_q16_hull(flips, stays, (ah, bh))
    p_lower, p_upper = p["q16_outer"]
    domain_suitable = 1 <= p_lower <= p_upper <= Q - 1
    return {
        "p_hull": p, "h_hull": h, "delta": _fraction_record(ad, bd),
        "formal_joint_coverage_lower_bound":
            _fraction_record(bp * bh - ap * bh - ah * bp, bp * bh),
        "coverage_condition":
            "two valid predictable-sampling Bernoulli contracts and authentic external labels",
        "coverage_verified_from_data": False,
        "mib1_domain_suitable_only": domain_suitable,
        "mib1_action": "NO_STATE_CONSTRUCTION_DOMAIN_ONLY" if domain_suitable
            else "FALL_BACK_P_ENDPOINT_NOT_REPRESENTABLE",
        "p_endpoint_clipping_performed": False,
        "ordinary_owner_connected": False,
        "parameter_rebinding_api": None,
        "new_numeric_qualification": False,
    }


def intersect_declared_q16_hulls(previous, proposed):
    """Pure arithmetic only; caller must prove provenance and unchanged history."""
    for value in (previous, proposed):
        if (type(value) not in (tuple, list) or len(value) != 2
                or any(type(x) is not int for x in value)
                or not 0 <= value[0] <= value[1] <= Q):
            raise ValueError("ordered declared Q16 hull required")
    lower, upper = max(previous[0], proposed[0]), min(previous[1], proposed[1])
    if lower > upper:
        raise ValueError("empty declared intersection; no new state permitted")
    return {"q16_outer": [lower, upper], "subset_of_both": True,
            "coverage_provenance_checked": False, "state_rebinding_performed": False}


