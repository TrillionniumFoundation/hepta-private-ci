"""Exact symbolic NDU moment bounds and outward rational evaluation.

SOURCE ONLY. No CLI, data reader, experiment, RNG, model, SDK or H entry.
No workload has been run. A future finite input/resource contract is separate.
All public scalar inputs must already be exact Fraction instances.
"""
from dataclasses import dataclass
from fractions import Fraction
from math import isqrt

class EmptyMomentRegion(ValueError):
    pass

def need(value, code):
    if not value:
        raise ValueError(code)

def qcheck(*values):
    need(all(type(x) is Fraction for x in values), "EXACT_FRACTION_INPUTS_ONLY")

def sign(x):
    return (x > 0) - (x < 0)

def rational_record(x):
    qcheck(x)
    return {"n_hex": hex(x.numerator), "d_hex": hex(x.denominator)}

def rational_from_record(value):
    need(type(value) is dict and set(value) == {"n_hex", "d_hex"}, "RATIONAL_RECORD")
    ns, ds = value["n_hex"], value["d_hex"]
    need(type(ns) is str and type(ds) is str, "EXACT_STRING_TRANSPORT")
    n, d = int(ns, 16), int(ds, 16)
    need(hex(n) == ns and hex(d) == ds and d > 0, "CANONICAL_HEX_POSITIVE_DENOMINATOR")
    result = Fraction(n, d)
    need(result.numerator == n and result.denominator == d, "REDUCED_RATIONAL_RECORD")
    return result

def sqrt_interval(r, precision_bits):
    """Exact enclosing dyadic endpoints, using integer isqrt only."""
    qcheck(r)
    need(r >= 0 and type(precision_bits) is int and 0 <= precision_bits <= 4096,
         "SQRT_DOMAIN_AND_DECLARED_PRECISION")
    scale = 1 << precision_bits
    scaled_num = r.numerator * scale * scale
    den = r.denominator
    k = isqrt(scaled_num // den)
    low = Fraction(k, scale)
    if k * k * den == scaled_num:
        return low, low
    return low, Fraction(k + 1, scale)

@dataclass(frozen=True)
class Radical:
    constant: Fraction
    coefficient: Fraction
    radicand: Fraction

    def __post_init__(self):
        qcheck(self.constant, self.coefficient, self.radicand)
        need(self.radicand >= 0, "NONNEGATIVE_RADICAND")

    def interval(self, precision_bits):
        need(type(precision_bits) is int and 0 <= precision_bits <= 4096,
             "DECLARED_INTERVAL_PRECISION")
        if self.coefficient == 0:
            return self.constant, self.constant
        low, high = sqrt_interval(self.radicand, precision_bits)
        if self.coefficient >= 0:
            return self.constant + self.coefficient * low, self.constant + self.coefficient * high
        return self.constant + self.coefficient * high, self.constant + self.coefficient * low

    def record(self):
        return {"kind": "constant_plus_coefficient_sqrt",
                "constant": rational_record(self.constant),
                "coefficient": rational_record(self.coefficient),
                "radicand": rational_record(self.radicand)}

def rational_radical(x):
    qcheck(x)
    return Radical(x, Fraction(0), Fraction(0))

@dataclass(frozen=True)
class ExactMomentBounds:
    lower: Radical
    upper: Radical
    lower_mean: Radical
    lower_second_moment: Radical
    upper_mean: Radical
    upper_second_moment: Radical
    lower_branch: str
    upper_branch: str
    clipped_box: tuple

    def outward_interval(self, precision_bits):
        lower_interval = self.lower.interval(precision_bits)
        upper_interval = self.upper.interval(precision_bits)
        return {"J_lower_outward": rational_record(lower_interval[0]),
                "J_upper_outward": rational_record(upper_interval[1]),
                "exact_lower_formula": self.lower.record(),
                "exact_upper_formula": self.upper.record(),
                "precision_bits": precision_bits,
                "lower_branch": self.lower_branch, "upper_branch": self.upper_branch,
                "statistical_coverage_not_established_by_this_function": True,
                "actual_task_or_policy_acceptance_admitted": False}

def constant_range_value(L, U, beta, delta):
    """Separate zero-range case: Y normalization is not formed."""
    qcheck(L, U, beta, delta)
    need(L == U and beta >= 0 and delta > 0, "CONSTANT_RANGE_DOMAIN")
    return rational_radical(L)

def value_at_rational_moments(L, R, beta, delta, mu, nu):
    qcheck(L, R, beta, delta, mu, nu)
    need(R > 0 and beta >= 0 and delta > 0 and 0 <= mu <= 1 and
         mu * mu <= nu <= mu, "BOUNDED_LAW_MOMENTS")
    variance = nu - mu * mu
    return Radical(L + R * mu + beta * delta, -beta * delta,
                   Fraction(1) + R * R * variance / delta)

def bernoulli_derivative_sign(x, R, beta, delta):
    """Sign of f1'(x), without approximate square roots or extraneous roots."""
    qcheck(x, R, beta, delta)
    need(0 <= x <= 1 and R > 0 and beta >= 0 and delta > 0, "DERIVATIVE_DOMAIN")
    if beta == 0 or 2 * x >= 1:
        return 1
    square = Fraction(1) + (R * R / delta) * x * (1 - x)
    comparison = 4 * square - beta * beta * R * R * (1 - 2 * x) ** 2
    return sign(comparison)

def exact_moment_bounds(L, U, beta, delta, a, b, c, d):
    """Sharp extrema over all supported laws in the supplied moment rectangle.

    Empty regions raise; they never authorize improvement. beta/delta are target
    parameters, not estimates silently substituted for unknown deployment values.
    R=0 must use constant_range_value, not normalization by zero.
    """
    qcheck(L, U, beta, delta, a, b, c, d)
    need(U > L and beta >= 0 and delta > 0, "POSITIVE_RANGE_NDU_DOMAIN")
    R = U - L
    A0, B0 = max(Fraction(0), a), min(Fraction(1), b)
    C, D = max(Fraction(0), c), min(Fraction(1), d)
    if A0 > B0 or C > D:
        raise EmptyMomentRegion("EMPTY_CLIPPED_RECTANGLE")
    A = max(A0, C)
    if A > B0 or A * A > D:
        raise EmptyMomentRegion("MOMENT_SUPPORT_CONSTRAINTS_EMPTY")

    if B0 * B0 <= D:
        mu_u = B0
        nu_u = max(C, mu_u * mu_u)
        upper = value_at_rational_moments(L, R, beta, delta, mu_u, nu_u)
        upper_mean = rational_radical(mu_u)
        upper_nu = rational_radical(nu_u)
        upper_branch = "RATIONAL_MAXIMUM_MEAN"
    else:
        upper = Radical(L, R, D)
        upper_mean = Radical(Fraction(0), Fraction(1), D)
        upper_nu = rational_radical(D)
        upper_branch = "SQRT_D_DETERMINISTIC_LAW"

    if A >= D:
        lower = value_at_rational_moments(L, R, beta, delta, A, D)
        lower_mean, lower_nu = rational_radical(A), rational_radical(D)
        lower_branch = "INCREASING_CONSTANT_SECOND_MOMENT_LEFT_ENDPOINT"
    else:
        H = min(B0, D)
        need(A <= H, "DERIVED_BERNOULLI_INTERVAL_NONEMPTY")
        left_sign = bernoulli_derivative_sign(A, R, beta, delta)
        right_sign = bernoulli_derivative_sign(H, R, beta, delta)
        if left_sign >= 0:
            x = A
            lower = value_at_rational_moments(L, R, beta, delta, x, x)
            lower_mean = lower_nu = rational_radical(x)
            lower_branch = "BERNOULLI_LEFT_ENDPOINT"
        elif right_sign <= 0:
            x = H
            lower = value_at_rational_moments(L, R, beta, delta, x, x)
            lower_mean = lower_nu = rational_radical(x)
            lower_branch = "BERNOULLI_RIGHT_ENDPOINT_OR_D_KINK"
        else:
            need(beta * R > 2 and A < H, "STRICT_INTERIOR_STATIONARY_POINT")
            q = (R * R + 4 * delta) / (R * R * (1 + beta * beta * delta))
            lower_mean = lower_nu = Radical(Fraction(1, 2), Fraction(-1, 2), q)
            lower = Radical(L + R / 2 + beta * delta, Fraction(-1, 2),
                            (R * R + 4 * delta) * (1 + beta * beta * delta))
            lower_branch = "BERNOULLI_INTERIOR_STATIONARY_POINT"
    return ExactMomentBounds(lower, upper, lower_mean, lower_nu,
                             upper_mean, upper_nu, lower_branch, upper_branch,
                             (A0, B0, C, D, A))

def log_interval_1_to_2(x, terms):
    """Rational artanh series enclosure for 1<=x<=2."""
    qcheck(x)
    need(1 <= x <= 2 and type(terms) is int and 1 <= terms <= 4096, "LOG_SERIES_DOMAIN")
    t = (x - 1) / (x + 1)
    power = t
    total = Fraction(0)
    for j in range(terms):
        total += 2 * power / (2 * j + 1)
        power *= t * t
    # Here power=t^(2*terms+1).
    remainder_upper = 2 * power / ((2 * terms + 1) * (1 - t * t))
    return total, total + remainder_upper

def log_interval_at_least_one(z, terms):
    qcheck(z)
    need(z >= 1, "LOG_Z_AT_LEAST_ONE")
    k = max(0, z.numerator.bit_length() - z.denominator.bit_length())
    x = z / (1 << k)
    if x < 1:
        k -= 1
        x *= 2
    need(k >= 0 and 1 <= x < 2, "EXACT_POWER_OF_TWO_REDUCTION")
    xl, xu = log_interval_1_to_2(x, terms)
    ll, lu = log_interval_1_to_2(Fraction(2), terms)
    return k * ll + xl, k * lu + xu

def cluster_radius_upper(K, failure_probability, member_counts, precision_bits, series_terms):
    """Uniform-all-members fixed-design radius for two moments and K fixed laws.

    member_counts is design metadata, not derived from success/missing outcomes.
    This function cannot establish cluster independence or the target-law claim.
    """
    qcheck(failure_probability)
    need(type(K) is int and K >= 1 and 0 < failure_probability < 1, "FIXED_K_AND_DELTA")
    need(type(member_counts) in (tuple, list) and len(member_counts) >= 1 and
         all(type(m) is int and m in (1, 2) for m in member_counts),
         "PREDECLARED_CLUSTER_SIZES_ONE_OR_TWO")
    M = sum(member_counts)
    square_sum = Fraction(sum(m * m for m in member_counts), M * M)
    log_low, log_high = log_interval_at_least_one(4 * K / failure_probability, series_terms)
    _, radius_high = sqrt_interval(square_sum * log_high / 2, precision_bits)
    return {"radius_upper": radius_high, "weight_square_sum": square_sum,
            "effective_cluster_count": 1 / square_sum, "cluster_count": len(member_counts),
            "member_count": M, "log_lower": log_low, "log_upper": log_high,
            "required_independence_unit": "whole cluster vectors across r",
            "target": "fixed-design uniform-all-members marginal mixture",
            "independence_established": False, "actual_task_covered": False}

def expanded_moment_rectangle(mu_estimate, nu_estimate, radius_upper,
                              mu_numeric_error, nu_numeric_error):
    """Outward box; errors are assumptions supplied by a separate valid analysis."""
    qcheck(mu_estimate, nu_estimate, radius_upper, mu_numeric_error, nu_numeric_error)
    need(radius_upper >= 0 and mu_numeric_error >= 0 and nu_numeric_error >= 0,
         "NONNEGATIVE_VALID_ERROR_BOUNDS")
    r1, r2 = radius_upper + mu_numeric_error, radius_upper + nu_numeric_error
    return (max(Fraction(0), mu_estimate - r1), min(Fraction(1), mu_estimate + r1),
            max(Fraction(0), nu_estimate - r2), min(Fraction(1), nu_estimate + r2))
