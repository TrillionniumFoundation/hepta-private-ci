"""Independent exact primal/dual arithmetic for a fixed linear-inequality QP.

This module has no model, optimization-library, random, or filesystem imports.
Finite binary64 words are rational inputs; the proposal solver has no authority
over the exact certificate. Omitted multiplier entries mean exact zero.
"""
from __future__ import annotations
from fractions import Fraction
import math
import re

F = Fraction
_INTEGER_RATIO = re.compile(r"-?(?:0|[1-9][0-9]*)(?:/[1-9][0-9]*)?\Z")


class CertificateInputError(ValueError):
    pass


def rational(text):
    if not isinstance(text, str) or len(text) > 512 or _INTEGER_RATIO.fullmatch(text) is None:
        raise CertificateInputError("CANONICAL_BOUNDED_RATIONAL_REQUIRED")
    parts = text.split("/")
    value = F(int(parts[0]), int(parts[1]) if len(parts) == 2 else 1)
    if str(value) != text:
        raise CertificateInputError("NONCANONICAL_RATIONAL")
    return value


def binary64(value):
    value = float(value)
    if not math.isfinite(value):
        raise CertificateInputError("FINITE_BINARY64_REQUIRED")
    return F.from_float(value)


def row_terms(row, dimension):
    if not isinstance(row, dict) or "coeff" not in row or "rhs" not in row:
        raise CertificateInputError("ROW_FIELDS")
    coefficients = row["coeff"]
    if not isinstance(coefficients, list) or len(coefficients) > dimension:
        raise CertificateInputError("COEFFICIENT_LIST")
    out = []
    previous = -1
    for pair in coefficients:
        if not isinstance(pair, list) or len(pair) != 2:
            raise CertificateInputError("COEFFICIENT_PAIR")
        index, value = pair
        if type(index) is not int or not previous < index < dimension:
            raise CertificateInputError("SORTED_UNIQUE_COLUMN_INDEX")
        previous = index
        out.append((index, rational(value)))
    return tuple(out), rational(row["rhs"])


def dot(terms, vector):
    return sum((coefficient * vector[index] for index, coefficient in terms), F(0))


def primal_scan(rows, q, threshold, budget=lambda: None):
    if not isinstance(rows, list) or not q or not all(isinstance(x, F) for x in q):
        raise CertificateInputError("PRIMAL_SHAPE")
    active, violated = [], []
    minimum = None
    for index, row in enumerate(rows):
        if index % 64 == 0:
            budget()
        terms, rhs = row_terms(row, len(q))
        slack = dot(terms, q) - rhs
        minimum = slack if minimum is None else min(minimum, slack)
        if slack < 0:
            violated.append(index)
        if slack <= threshold:
            active.append(index)
    return {"passed": not violated, "minimum_slack": minimum,
            "violated": tuple(violated), "active": tuple(active)}


def certify(rows, q, center, multipliers, budget=lambda: None):
    if not q or len(q) != len(center) or not all(isinstance(x, F) for x in (*q, *center)):
        raise CertificateInputError("PRIMAL_VECTOR_SHAPE")
    if not isinstance(rows, list) or not isinstance(multipliers, dict):
        raise CertificateInputError("DUAL_SHAPE")
    for index, value in multipliers.items():
        if type(index) is not int or not 0 <= index < len(rows):
            raise CertificateInputError("MULTIPLIER_ROW_INDEX")
        if not isinstance(value, F) or value < 0:
            raise CertificateInputError("NONNEGATIVE_EXACT_MULTIPLIER_REQUIRED")
    gradient = [F(0) for _ in q]
    linear_dual, complementarity = F(0), F(0)
    minimum = None
    violated = []
    for index, row in enumerate(rows):
        if index % 64 == 0:
            budget()
        terms, rhs = row_terms(row, len(q))
        slack = dot(terms, q) - rhs
        minimum = slack if minimum is None else min(minimum, slack)
        if slack < 0:
            violated.append(index)
        multiplier = multipliers.get(index, F(0))
        if multiplier:
            linear_dual += multiplier * (rhs - dot(terms, center))
            complementarity += multiplier * slack
            for column, coefficient in terms:
                gradient[column] += multiplier * coefficient
    delta = [x - y for x, y in zip(q, center)]
    norm_squared = sum((x*x for x in delta), F(0))
    primal = norm_squared / 2
    dual = linear_dual - sum((x*x for x in gradient), F(0)) / 2
    half_stationarity = sum(((x-g)*(x-g) for x, g in zip(delta, gradient)), F(0)) / 2
    gap = primal - dual
    if gap != half_stationarity + complementarity:
        raise AssertionError("EXACT_PRIMAL_DUAL_IDENTITY_FAILED")
    if half_stationarity < 0:
        raise AssertionError("NEGATIVE_SQUARED_RESIDUAL")
    feasible = not violated
    if feasible and (complementarity < 0 or gap < 0):
        raise AssertionError("EXACT_WEAK_DUALITY_FAILED")
    return {"primal_feasible": feasible, "violated": tuple(violated),
            "minimum_slack": minimum, "q_delta_norm_squared": norm_squared,
            "primal_objective": primal, "dual_lower_bound": dual,
            "primal_minus_dual": gap, "half_stationarity_squared": half_stationarity,
            "complementarity": complementarity, "identity_exact": True,
            "proximity_squared_upper": 2*gap if feasible else None,
            "exact_optimality_proved": feasible and gap == 0}


def decimal_sqrt_upper(value, places=24):
    if not isinstance(value, F) or value < 0 or type(places) is not int or not 0 <= places <= 30:
        raise CertificateInputError("SQRT_BOUND_DOMAIN")
    scale = 10**places
    numerator = value.numerator * scale * scale
    denominator = value.denominator
    integer = math.isqrt(numerator // denominator)
    if integer*integer*denominator < numerator:
        integer += 1
    bound = F(integer, scale)
    if bound*bound < value:
        raise AssertionError("OUTWARD_SQRT_BOUND_FAILED")
    return (str(integer) if places == 0 else
            str(integer//scale) + "." + str(integer % scale).zfill(places))


def analytic_self_check():
    # Independent analytic projection: q*=(1,0) for x>=1, y>=-2.
    rows = [{"coeff": [[0, "1"]], "rhs": "1"},
            {"coeff": [[1, "1"]], "rhs": "-2"}]
    exact = certify(rows, [F(1), F(0)], [F(0), F(0)], {0: F(1)})
    assert exact["primal_objective"] == exact["dual_lower_bound"] == F(1, 2)
    assert exact["primal_minus_dual"] == 0
    off = certify(rows, [F(2), F(0)], [F(0), F(0)], {0: F(1)})
    assert off["primal_minus_dual"] == F(3, 2)
    assert off["half_stationarity_squared"] == F(1, 2) and off["complementarity"] == 1
    zero = certify([{"coeff": [], "rhs": "-1"}], [F(0)], [F(0)], {})
    assert zero["primal_feasible"] and zero["primal_minus_dual"] == 0
    for bad in ({0: F(-1)}, {2: F(0)}):
        try:
            certify(rows, [F(1), F(0)], [F(0), F(0)], bad)
        except CertificateInputError:
            pass
        else:
            raise AssertionError("BAD_MULTIPLIER_ACCEPTED")
    assert F(decimal_sqrt_upper(F(2)))**2 >= 2
    return {"cases": 6, "passed": True, "model_calls": 0, "random_draws": 0}
