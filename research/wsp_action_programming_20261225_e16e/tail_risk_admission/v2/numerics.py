import ast
from fractions import Fraction
import math
import numpy as np


def require(condition, code):
    if not condition:
        raise ValueError(code)


def risk_interval(upper, parent_eta, candidate_eta):
    require(-1 <= parent_eta <= 3 and -1 <= candidate_eta <= 3 and -1 <= upper <= 3, "SUPPORT_DOMAIN")
    difference = parent_eta - candidate_eta
    return difference - 20 * max(upper - candidate_eta, 0), difference + 20 * max(upper - parent_eta, 0)


def upper_float(value):
    result = float(value)
    if Fraction(result) < value:
        result = math.nextafter(result, math.inf)
    require(math.isfinite(result) and Fraction(result) >= value, "DIRECTED_WIDTH")
    return result


def sufficient(total, cohort, margin, variance, width, logarithm):
    count = total if cohort == "pooled" else total // 2
    residual = margin - 7 * width * logarithm / (3 * (count - 1))
    return bool(np.all(residual > 0) and np.all(residual * residual > 2 * variance * logarithm / count))


def planning_count(cohort, margin, variance, width, logarithm, cap):
    require(cohort in ("pooled", "iid", "ood") and type(cap) is int and cap >= 0, "SEARCH_CONTRACT")
    margin, variance, width = np.broadcast_arrays(margin, variance, width)
    require(margin.size > 0 and all(np.isfinite(values).all() for values in (margin, variance, width)), "SEARCH_FINITE")
    require(np.all(variance >= 0) and np.all(width >= 0) and math.isfinite(logarithm) and logarithm > 0, "SEARCH_RANGE")
    if np.any(margin <= 0):
        return None, "nonpositive_planning_margin"
    limit, lower, upper = cap // 2, 1, 2
    if limit < upper:
        return None, "predeclared_search_cap"
    while not sufficient(2 * upper, cohort, margin, variance, width, logarithm):
        if upper == limit:
            return None, "predeclared_search_cap"
        lower, upper = upper, min(2 * upper, limit)
    while upper - lower > 1:
        middle = (lower + upper) // 2
        if sufficient(2 * middle, cohort, margin, variance, width, logarithm):
            upper = middle
        else:
            lower = middle
    result = 2 * upper
    require(result <= cap and sufficient(result, cohort, margin, variance, width, logarithm), "SEARCH_RESULT")
    require(result == 4 or not sufficient(result - 2, cohort, margin, variance, width, logarithm), "SEARCH_PREDECESSOR")
    return result, None


def exact_sufficient(total, cohort, margin, variance, width, logarithm):
    count = total if cohort == "pooled" else total // 2
    residual = margin - 7 * width * logarithm / (3 * (count - 1))
    return residual > 0 and residual ** 2 > 2 * variance * logarithm / count


def finite_tests(old_source, uppers):
    fixtures = ((Fraction(7, 10), Fraction(), Fraction(3)), (Fraction(1, 5), Fraction(1, 25), Fraction(2, 5)), (Fraction(1, 2), Fraction(), Fraction()))
    checked = 0
    for cohort in ("pooled", "iid", "ood"):
        for margin, variance, width in fixtures:
            for cap in range(36):
                expected = next((total for total in range(4, cap + 1, 2) if exact_sufficient(total, cohort, margin, variance, width, Fraction(1))), None)
                actual, reason = planning_count(cohort, float(margin), float(variance), float(width), 1.0, cap)
                require(actual == expected and (reason is None) == (expected is not None), "EXACT_CAP_ENUMERATION")
                checked += 1
    namespace = dict(np=np, require=require)
    selected = [node for node in ast.parse(old_source).body if isinstance(node, ast.FunctionDef) and node.name in ("sufficient", "planning_count")]
    require(len(selected) == 2, "V1_HELPER_AST")
    exec(compile(ast.Module(body=selected, type_ignores=[]), "frozen_v1_search", "exec"), namespace)
    arguments = ("pooled", np.asarray([0.7]), np.asarray([0.0]), np.asarray([3.0]), 1.0, 14)
    old_result = namespace["planning_count"](*arguments)
    require(old_result == (None, "predeclared_search_cap") and planning_count(*arguments) == (12, None), "CAP14_REGRESSION")
    require(planning_count("pooled", 0.7, 0.0, 3.0, 1.0, 13) == (12, None), "ODD_CAP13")
    require(planning_count("pooled", 0.7, 0.0, 3.0, 1.0, 11)[0] is None, "LAST_EVEN_CAP11")
    require(planning_count("pooled", 0.0, 0.0, 0.0, 1.0, 14)[1] == "nonpositive_planning_margin", "ZERO_MARGIN")
    endpoint_tests, mixture_tests = 0, 0
    for upper in uppers:
        thresholds = (Fraction(-1), upper - Fraction(1, 8), upper, upper + Fraction(1, 8), Fraction(3))
        for parent_eta in thresholds:
            for candidate_eta in thresholds:
                lower, higher = risk_interval(upper, parent_eta, candidate_eta)
                maximum_parent = parent_eta + 20 * max(upper - parent_eta, 0)
                maximum_candidate = candidate_eta + 20 * max(upper - candidate_eta, 0)
                require(lower == parent_eta - maximum_candidate and higher == maximum_parent - candidate_eta, "WIDTH_ENDPOINTS")
                require(higher - lower == 20 * (max(upper - parent_eta, 0) + max(upper - candidate_eta, 0)), "WIDTH_IDENTITY")
                require(Fraction(upper_float(higher - lower)) >= higher - lower, "WIDTH_UPWARD")
                if parent_eta >= upper and candidate_eta >= upper:
                    require(lower == higher == parent_eta - candidate_eta, "DETERMINISTIC_BOTH")
                if parent_eta >= upper and candidate_eta < upper:
                    require(higher > lower, "PARENT_ONLY_NOT_CONSTANT")
                for parent_mass in (Fraction(), Fraction(1, 3), Fraction(1)):
                    for candidate_mass in (Fraction(), Fraction(2, 5), Fraction(1)):
                        difference = parent_eta - candidate_eta + 20 * (parent_mass * max(upper - parent_eta, 0) - candidate_mass * max(upper - candidate_eta, 0))
                        require(lower <= difference <= higher, "RATIONAL_MIXTURE_SUPPORT")
                        mixture_tests += 1
                endpoint_tests += 1
        require((upper + 1) - (-1 - upper) == 2 * (upper + 1), "MEAN_WIDTH")
    return dict(exact_cap_cases=checked, cap14_old_result=list(old_result), cap14_new_result=12, odd_cap13_result=12, cap11_infeasible=True, width_endpoint_cases=endpoint_tests, exact_mixture_cases=mixture_tests, both_above_upper_deterministic=True, parent_only_above_upper_not_deterministic=True)
