"""New T8 implementation of directed interval AD; no RNG, model or native import.

This is independently authored from the displayed scalar recurrence. It is not
a byte-identical recovery of the unavailable historical static-analysis helper.
"""
from collections import Counter
from decimal import Context, Decimal, ROUND_CEILING, ROUND_FLOOR
from fractions import Fraction
import hashlib
import json
import math

PRECISION = 80
S = 1 << 32
BOUND = 3865470566
FACTOR = Fraction(9, 16)
FLOOR = Fraction(1, 10**12)


class IntervalArithmetic:
    def __init__(self):
        self.lower = Context(prec=PRECISION, rounding=ROUND_FLOOR)
        self.upper = Context(prec=PRECISION, rounding=ROUND_CEILING)
        self.operations = 0

    def pair(self, lo, hi):
        self.operations += 1
        if not lo.is_finite() or not hi.is_finite() or lo > hi:
            raise ArithmeticError("Nonfinite or unordered directed interval")
        return lo, hi

    def rational(self, value):
        value = Fraction(value)
        n, d = Decimal(value.numerator), Decimal(value.denominator)
        return self.pair(self.lower.divide(n, d), self.upper.divide(n, d))

    def point(self, value):
        if not isinstance(value, Decimal):
            raise TypeError("An exact Decimal endpoint is required")
        return self.pair(value, value)

    def add(self, a, b):
        return self.pair(self.lower.add(a[0], b[0]), self.upper.add(a[1], b[1]))

    def multiply(self, a, b):
        pairs = [(x, y) for x in a for y in b]
        return self.pair(min(self.lower.multiply(x, y) for x, y in pairs),
                         max(self.upper.multiply(x, y) for x, y in pairs))

    def negate(self, a):
        return self.pair(a[1].copy_negate(), a[0].copy_negate())

    def square(self, a):
        lo = Decimal(0) if a[0] <= 0 <= a[1] else min(self.lower.multiply(x, x) for x in a)
        hi = max(self.upper.multiply(x, x) for x in a)
        return self.pair(lo, hi)

    def downward_mean(self, values):
        if not values:
            raise ValueError("Nonempty exact lower endpoints required")
        total = Decimal(0)
        for value in values:
            if not isinstance(value, Decimal) or not value.is_finite():
                raise ArithmeticError("Invalid lower endpoint")
            total = self.lower.add(total, value)
        return self.lower.divide(total, Decimal(len(values)))


def encoded(interval):
    return [str(interval[0]), str(interval[1])]


def actual_float(value):
    if type(value) is not float or not math.isfinite(value):
        raise ValueError("Finite actual binary64 input required; bool/int are rejected")
    return Fraction.from_float(value)


def scalar_coefficients(world):
    reward, transition = world["reward"], world["transition"]
    terminal, initial = world["terminal"], world["initial"]
    if (type(reward) is not list or len(reward) != 2
            or any(type(row) is not list or len(row) != 2 for row in reward)
            or type(transition) is not list or len(transition) != 2
            or any(type(row) is not list or len(row) != 2 for row in transition)
            or any(type(action) is not list or len(action) != 2 for row in transition for action in row)
            or type(terminal) is not list or len(terminal) != 2
            or type(initial) is not list or len(initial) != 2):
        raise ValueError("Malformed known two-state input")
    for value in [x for row in reward for x in row] + [x for row in transition for action in row for x in action] + terminal + initial:
        actual_float(value)
    if reward[0] != reward[1] or transition != [[[0.75, 0.25], [0.25, 0.75]], [[0.75, 0.25], [0.25, 0.75]]] or initial != [0.5, 0.5]:
        raise ValueError("Saved input violates the predeclared scalar-reduction structure")
    rm, rp = map(actual_float, reward[0])
    tm, tp = map(actual_float, terminal)
    return {"c0": (rm + rp) / 2, "c1": (rp - rm) / 2,
            "z0": (tm + tp) / 2, "z1": (tp - tm) / 4,
            "beta": actual_float(world["beta"]), "gamma": actual_float(world["gamma"])}


def propagate(coefficients, box, horizon, arithmetic):
    if type(horizon) is not int or horizon < 0:
        raise ValueError("Nonnegative integer horizon required")
    a = arithmetic
    c0, c1, z0, z1, beta, gamma = [a.rational(coefficients[name]) for name in ("c0", "c1", "z0", "z1", "beta", "gamma")]
    two = a.rational(2)
    reward = a.add(c0, a.multiply(c1, box))
    value, first, second = a.add(z0, a.multiply(z1, box)), z1, a.rational(0)
    trace = [{"depth": 0, "value": encoded(value), "first": encoded(first), "second": encoded(second)}]
    kappas = []
    for depth in range(horizon):
        kappa = a.add(beta, a.multiply(a.multiply(two, gamma), value))
        next_value = a.add(reward, a.add(a.multiply(beta, value), a.multiply(gamma, a.square(value))))
        next_first = a.add(c1, a.multiply(kappa, first))
        next_second = a.add(a.multiply(a.multiply(two, gamma), a.square(first)),
                            a.multiply(kappa, second))
        value, first, second = next_value, next_first, next_second
        kappas.append(kappa)
        trace.append({"depth": depth + 1, "kappa_from_previous": encoded(kappa),
                      "value": encoded(value), "first": encoded(first), "second": encoded(second)})
    return value, first, second, kappas, trace


def world_bound(coefficients, box, horizon, arithmetic):
    a = arithmetic
    value, first, second, kappas, trace = propagate(coefficients, box, horizon, a)
    ad = second[1].copy_negate() if second[1] < 0 else Decimal(0)
    product = Decimal(0)
    product_interval = None
    if horizon > 0 and coefficients["gamma"] < 0 and all(k[0] > 0 for k in kappas):
        product_interval = a.multiply(a.negate(a.multiply(a.rational(2), a.rational(coefficients["gamma"]))),
                                      a.square(a.rational(coefficients["z1"])))
        if product_interval[0] > 0:
            for kappa in kappas[1:]:
                product_interval = a.multiply(product_interval, a.point(kappa[0]))
            product = product_interval[0]
    mu = max(ad, product)
    return {"coefficients_exact": {name: str(value) for name, value in coefficients.items()},
            "box": encoded(box), "horizon": horizon, "trace": trace,
            "final_second_derivative": encoded(second), "mu_ad_lower": str(ad),
            "mu_product_lower": str(product),
            "mu_product_interval": encoded(product_interval) if product_interval is not None else None,
            "mu_lower": str(mu), "proved": mu > 0}


def build_family_bound(data, protocol, shared_budget):
    if len(data) != protocol["training_worlds"] or len(data) != 12:
        raise ValueError("The actual twelve-world training multiset is required")
    if protocol["parameter_bound_q32"] != BOUND or protocol["horizon"] != 10:
        raise ValueError("Unexpected predeclared box or horizon")
    arithmetic = IntervalArithmetic()
    box = (arithmetic.rational(Fraction(-BOUND, S))[0],
           arithmetic.rational(Fraction(BOUND, S))[1])
    records, ordered = {}, []
    for world in data:
        coefficients = scalar_coefficients(world)
        identity = json.dumps({key: str(value) for key, value in coefficients.items()},
                              sort_keys=True, separators=(",", ":")).encode()
        key = hashlib.sha256(identity).hexdigest()
        ordered.append(key)
        if key not in records:
            if len(records) >= 3:
                raise ValueError("Training data exceeded the three-support model")
            shared_budget["world_propagations"] += 1
            if shared_budget["world_propagations"] > protocol["guard"]["maximum_unique_world_propagations"]:
                raise RuntimeError("Predeclared global curvature propagation budget exceeded")
            records[key] = world_bound(coefficients, box, protocol["horizon"], arithmetic)
    # A missing world proof cannot be treated as a zero curvature contribution.
    all_proved = all(record["proved"] for record in records.values())
    mu = arithmetic.downward_mean([Decimal(records[key]["mu_lower"]) for key in ordered]) if all_proved else None
    proved = mu is not None and mu.is_finite() and mu > 0
    return {"schema": "hepta.cell.T8.curvature.v1", "precision": PRECISION,
            "worlds": records, "ordered_world_keys": ordered, "multiplicities": dict(Counter(ordered)),
            "world_count": len(data), "unique_world_propagations": len(records),
            "all_worlds_proved": all_proved, "mu_lower": str(mu) if proved else None,
            "proved": proved, "reason": "positive_full_box_lower_bound" if proved else "curvature_not_proved",
            "directed_interval_operations": arithmetic.operations,
            "new_state_point_evaluations": 0, "subintervals_used": 1}


def stop_bound(mu_string, gradient):
    if len(gradient) != 2:
        raise ValueError("A tied derivative interval is required")
    lo, hi = map(actual_float, gradient)
    if lo > hi:
        raise ValueError("Unordered tied derivative interval")
    if mu_string is None:
        return {"stop": False, "reason": "curvature_not_proved", "gradient": list(gradient),
                "gradient_exact": [str(lo), str(hi)], "mu_lower": None}
    mu = Fraction(Decimal(mu_string))
    if mu <= 0:
        raise ValueError("A strictly positive proved lower bound is required")
    magnitude = max(abs(lo), abs(hi))
    remainder = FACTOR * magnitude * magnitude / (2 * mu)
    return {"stop": remainder < FLOOR, "reason": "strict_remainder_below_floor" if remainder < FLOOR else "remainder_not_strictly_below_floor",
            "gradient": list(gradient), "gradient_exact": [str(lo), str(hi)],
            "mu_lower": mu_string, "mu_exact": str(mu), "magnitude_exact": str(magnitude),
            "factor_exact": str(FACTOR), "remainder_upper_exact": str(remainder),
            "floor_exact": str(FLOOR), "comparison": "<"}


def fixed_checks():
    """Finite predetermined algebra only; no constructed study draws or RNG."""
    records = []
    coefficients = {"c0": Fraction(1, 64), "c1": Fraction(-1, 32),
                    "z0": Fraction(1, 8), "z1": Fraction(3, 16),
                    "beta": Fraction(5, 8), "gamma": Fraction(-1, 8)}
    for coordinate in (Fraction(-1, 2), Fraction(0), Fraction(1, 4)):
        for horizon in range(4):
            arithmetic = IntervalArithmetic()
            result = propagate(coefficients, arithmetic.rational(coordinate), horizon, arithmetic)
            value = coefficients["z0"] + coefficients["z1"] * coordinate
            first, second = coefficients["z1"], Fraction(0)
            reward = coefficients["c0"] + coefficients["c1"] * coordinate
            for _ in range(horizon):
                kappa = coefficients["beta"] + 2 * coefficients["gamma"] * value
                value, first, second = (reward + coefficients["beta"] * value + coefficients["gamma"] * value**2,
                                        coefficients["c1"] + kappa * first,
                                        2 * coefficients["gamma"] * first**2 + kappa * second)
            for interval, exact in zip(result[:3], (value, first, second)):
                if not Fraction(interval[0]) <= exact <= Fraction(interval[1]):
                    raise AssertionError("Fixed exact AD inclusion failed")
            records.append({"coordinate": str(coordinate), "horizon": horizon,
                            "intervals": [encoded(row) for row in result[:3]],
                            "exact": [str(value), str(first), str(second)]})
    arithmetic = IntervalArithmetic()
    if arithmetic.square((Decimal(-2), Decimal(3))) != (Decimal(0), Decimal(9)):
        raise AssertionError("Cross-zero square failed")
    equality_mu = str(Decimal(281250000000))
    strict_cases = []
    for sign in (-1.0, 1.0):
        for mu, expected in ((equality_mu, False), ("562500000000", True), ("140625000000", False)):
            result = stop_bound(mu, [sign, sign])
            if result["stop"] is not expected:
                raise AssertionError("Strict Armijo floor or derivative symmetry failed")
            strict_cases.append(result)
    if stop_bound(None, [1.0, 1.0])["stop"]:
        raise AssertionError("Unproved curvature must continue")
    if Fraction(arithmetic.downward_mean([Decimal(1), Decimal(2), Decimal(2)])) > Fraction(5, 3):
        raise AssertionError("Repeated lower-weight mean failed")
    rejected_nonfloat = 0
    for bad in (True, 1, float("nan"), float("inf")):
        try:
            actual_float(bad)
        except ValueError:
            rejected_nonfloat += 1
    if rejected_nonfloat != 4:
        raise AssertionError("Finite exact input typing failed")
    return {"status": "passed", "ad_cases": records, "strict_floor_cases": strict_cases,
            "cross_zero_square": True, "unproved_mu_continues": True,
            "nonfloat_or_nonfinite_rejections": rejected_nonfloat,
            "new_study_worlds": 0, "rng_calls": 0, "fit_calls": 0, "native_calls": 0}
