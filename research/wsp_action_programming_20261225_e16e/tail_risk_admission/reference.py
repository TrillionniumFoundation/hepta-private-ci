from fractions import Fraction
import hashlib
import math

def require(condition, code):
    if not condition:
        raise ValueError(code)

def functional(pmf, threshold):
    return threshold + 20 * sum((mass * max(loss - threshold, Fraction()) for loss, mass in pmf), Fraction())

def tail_risk(pmf):
    remaining, total = Fraction(1, 20), Fraction()
    for loss, mass in sorted(pmf, reverse=True):
        taken = min(remaining, mass)
        total += loss * taken
        remaining -= taken
        if remaining == 0:
            return 20 * total
    raise ValueError("PMF_MASS")

def moments(values):
    count = len(values)
    require(count >= 2, "SAMPLE_COUNT")
    average = sum(values, Fraction()) / count
    variance = sum(((value - average) ** 2 for value in values), Fraction()) / (count - 1)
    return average, variance

def upward_root(value):
    require(value >= 0, "NEGATIVE_ROOT")
    scale = 2 ** 80
    integer = math.isqrt(value.numerator * scale * scale // value.denominator)
    result = Fraction(integer, scale)
    return result if result * result == value else Fraction(integer + 1, scale)

def lower_bound(values, lower, upper, logarithm):
    require(all(lower <= value <= upper for value in values), "OBSERVATION_SUPPORT")
    average, variance = moments(values)
    return average - upward_root(2 * variance * logarithm / len(values)) - Fraction(7, 3) * (upper - lower) * logarithm / (len(values) - 1)

def risk_lower(parent_pmfs, candidate_pmfs, candidate_threshold, grid, spacing, logarithm):
    require(len(parent_pmfs) == len(candidate_pmfs) >= 2, "PAIRED_WORLDS")
    bounds = []
    for threshold in grid:
        values = [functional(parent, threshold) - functional(candidate, candidate_threshold) for parent, candidate in zip(parent_pmfs, candidate_pmfs, strict=True)]
        lower = threshold - candidate_threshold - 20 * (3 - candidate_threshold)
        upper = threshold - candidate_threshold + 20 * (3 - threshold)
        bounds.append(lower_bound(values, lower, upper, logarithm))
    return min(bounds) - spacing

def scalar(value):
    numerator = abs(value.numerator).to_bytes(max(1, (abs(value.numerator).bit_length() + 7) // 8), "big")
    denominator = value.denominator.to_bytes(max(1, (value.denominator.bit_length() + 7) // 8), "big")
    body = bytes((value < 0,)) + len(numerator).to_bytes(8, "big") + numerator + denominator
    return dict(display=float(value), exact_rational_sha256=hashlib.sha256(body).hexdigest(), numerator_bits=abs(value.numerator).bit_length(), denominator_bits=value.denominator.bit_length())

def finite_tests():
    logarithm = Fraction(76, 5)
    exponential = sum((logarithm ** degree / math.factorial(degree) for degree in range(65)), Fraction())
    require(exponential > 3935040, "UNION_LOG_UPPER")
    checks, sharpness = 0, []
    fixtures = [((Fraction(0), Fraction(1)),), ((Fraction(-1), Fraction(19, 20)), (Fraction(3), Fraction(1, 20))),
                ((Fraction(-1), Fraction(1, 2)), (Fraction(1, 3), Fraction(9, 20)), (Fraction(2), Fraction(1, 20)))]
    for pmf in fixtures:
        exact = tail_risk(pmf)
        require(exact == min(functional(pmf, threshold) for threshold in {Fraction(-1), Fraction(3), *(loss for loss, mass in pmf)}), "TAIL_MINIMUM_IDENTITY")
        checks += 1
    for denominator in (256, 1024):
        spacing = Fraction(1, denominator)
        grid = [Fraction(-1) + index * spacing for index in range(4 * denominator + 1)]
        pmf = ((spacing / 20, Fraction(1)),)
        gap = min(functional(pmf, threshold) for threshold in grid) - tail_risk(pmf)
        require(gap == 19 * spacing / 20 and gap <= spacing, "SHARP_GRID_CONSTANT")
        epsilon = spacing / 1000
        upward_gap = functional(((epsilon, Fraction(1)),), spacing) - epsilon
        require(upward_gap == 999 * spacing / 1000, "UPWARD_CONSTANT")
        sharpness.append(dict(spacing=str(spacing), attained_full_grid_gap=str(gap), upward_rounding_gap=str(upward_gap)))
        checks += 2
    parent, candidate = ((Fraction(0), Fraction(1)),), ((Fraction(1, 2), Fraction(1)),)
    actual = tail_risk(parent) - tail_risk(candidate)
    wrong = functional(parent, Fraction(1)) - functional(candidate, Fraction(1, 2))
    require(actual == -Fraction(1, 2) and wrong == Fraction(1, 2), "FIXED_PARENT_COUNTEREXAMPLE")
    mixed = ((Fraction(0), Fraction(1, 2)), (Fraction(3), Fraction(1, 2)))
    require(tail_risk(mixed) == 3 and (tail_risk(parent) + 3) / 2 == Fraction(3, 2), "MIXTURE_NOT_MEAN_WORLD_CVAR")
    lower = risk_lower([parent] * 3, [candidate] * 3, Fraction(1, 2), [Fraction(-1), Fraction(0), Fraction(1), Fraction(2), Fraction(3)], Fraction(1), logarithm)
    require(lower <= actual, "RISK_BOUND_SIGN")
    candidate_J = Fraction(1, 2) - Fraction(3, 4) / 4 - Fraction(2, 100)
    parent_J = Fraction(1, 4) - Fraction(1, 4) - Fraction(3, 100)
    improvement = Fraction(1, 4) + Fraction(1, 4) / 4 + Fraction(1, 100)
    require(candidate_J - parent_J == improvement, "J_SIGN_IDENTITY")
    require(Fraction(1, 5) + Fraction(1, 5) / 4 + Fraction(1, 200) <= improvement, "J_LOWER_COMBINATION")
    checks += 3
    for threshold in (Fraction(-1), Fraction(0), Fraction(3)):
        for candidate_threshold in (Fraction(-1), Fraction(1), Fraction(3)):
            low = threshold - candidate_threshold - 20 * (3 - candidate_threshold)
            high = threshold - candidate_threshold + 20 * (3 - threshold)
            require(functional(((Fraction(-1), Fraction(1)),), threshold) - functional(((Fraction(3), Fraction(1)),), candidate_threshold) == low, "WIDTH_LOWER_ATTAINED")
            require(functional(((Fraction(3), Fraction(1)),), threshold) - functional(((Fraction(-1), Fraction(1)),), candidate_threshold) == high, "WIDTH_UPPER_ATTAINED")
            require(high - low == 20 * (6 - threshold - candidate_threshold), "WIDTH_FORMULA")
            checks += 1
    probabilities, violation, expected_variance = (Fraction(1, 10), Fraction(1, 5)), Fraction(), Fraction()
    true_mean = sum(probabilities) / 2
    for first_count in range(7):
        for second_count in range(7):
            count = first_count + second_count
            probability = Fraction(math.comb(6, first_count) * math.comb(6, second_count))
            for successes, parameter in zip((first_count, second_count), probabilities, strict=True):
                probability *= parameter ** successes * (1 - parameter) ** (6 - successes)
            values = [Fraction(1)] * count + [Fraction()] * (12 - count)
            average, variance = moments(values)
            expected_variance += probability * variance
            if lower_bound(values, Fraction(), Fraction(1), Fraction(3)) > true_mean:
                violation += probability
    require(0 < violation <= Fraction(1, 4), "FINITE_NONIDENTICAL_COVERAGE")
    require(expected_variance > sum(parameter * (1 - parameter) for parameter in probabilities) / 2, "HETEROGENEOUS_VARIANCE")
    return dict(completed=True, algebra_cases=checks, nonidentical_binomial_configurations=49, nonidentical_violation_probability=str(violation),
                tested_failure_budget="1/4", full_family_log_verified=True, sharpness=sharpness,
                fixed_parent_counterexample=dict(true_improvement=str(actual), invalid_fixed_parent_difference=str(wrong)), new_random_draws=0)
