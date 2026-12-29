"""Exact local quadratic rate allocation; this does not fit a value function."""
from dataclasses import dataclass
from fractions import Fraction as F


@dataclass(frozen=True)
class Problem:
    marginal: tuple
    curvature: tuple
    resource: tuple
    upper: tuple
    budget: F
    activation_fee: F = F(0)

    def validate(self):
        n = len(self.marginal)
        if not 1 <= n <= 4:
            raise ValueError("One through four rates")
        arrays = (self.marginal, self.curvature, self.resource, self.upper)
        if any(type(x) is not tuple or len(x) != n for x in arrays):
            raise ValueError("Four exact, equally sized tuples")
        values = tuple(v for row in arrays for v in row) + (self.budget, self.activation_fee)
        if any(type(x) is not F for x in values):
            raise TypeError("No implicit floating-point conversion")
        if any(max(abs(x.numerator).bit_length(), x.denominator.bit_length()) > 256 for x in values):
            raise ValueError("Bounded rational input profile")
        if any(x <= 0 for row in (self.curvature, self.resource) for x in row):
            raise ValueError("Positive diagonal curvature and resource weights")
        if any(x < 0 for x in self.upper) or self.budget < 0 or self.activation_fee < 0:
            raise ValueError("Nonnegative upper limits, budget and activation fee")


def _rates(p, price):
    return tuple(min(u, max(F(0), (a - price * k) / d))
                 for a, d, k, u in zip(p.marginal, p.curvature, p.resource, p.upper))


def _used(p, rates):
    return sum((k * r for k, r in zip(p.resource, rates)), F(0))


def value(p, rates):
    return sum((a * r - d * r * r / 2
                for a, d, r in zip(p.marginal, p.curvature, rates)), F(0))


def check_kkt(p, rates, price):
    """Exact primal, dual and complementary-slackness checks."""
    p.validate()
    if type(rates) is not tuple or len(rates) != len(p.marginal):
        raise ValueError("Complete rate vector")
    if type(price) is not F or price < 0 or any(type(x) is not F for x in rates):
        raise ValueError("Exact nonnegative dual price and exact rates")
    used = _used(p, rates)
    if used > p.budget or price * (p.budget - used) != 0:
        raise ValueError("Budget feasibility or complementary slackness")
    residuals = []
    for a, d, k, u, r in zip(p.marginal, p.curvature, p.resource, p.upper, rates):
        if not 0 <= r <= u:
            raise ValueError("Rate outside declared interval")
        delta = a - d * r - price * k
        if u != 0:
            if r == 0 and delta > 0:
                raise ValueError("Incorrect lower-bound derivative")
            if r == u and delta < 0:
                raise ValueError("Incorrect upper-bound derivative")
            if 0 < r < u and delta != 0:
                raise ValueError("Nonzero interior stationarity residual")
        residuals.append(delta)
    return {"used": used, "budget_slack": p.budget - used,
            "reduced_gradients": tuple(residuals), "passed": True}


def solve(p):
    p.validate()
    rates = _rates(p, F(0))
    price = F(0)
    if _used(p, rates) > p.budget:
        if p.budget == 0:
            price = max((F(0),) + tuple(a / k for a, k in zip(p.marginal, p.resource)))
            rates = _rates(p, price)
        else:
            points = {F(0)}
            for a, d, k, u in zip(p.marginal, p.curvature, p.resource, p.upper):
                points.update(x for x in ((a - d * u) / k, a / k) if x > 0)
            points = sorted(points)
            found = False
            for left, right in zip(points, points[1:]):
                use_left = _used(p, _rates(p, left))
                use_right = _used(p, _rates(p, right))
                if use_left >= p.budget >= use_right:
                    if use_left == p.budget:
                        price = left
                    elif use_right == p.budget:
                        price = right
                    else:
                        price = left + (right - left) * (use_left - p.budget) / (use_left - use_right)
                    rates = _rates(p, price)
                    found = True
                    break
            if not found:
                raise ArithmeticError("Piecewise-linear dual root not bracketed")
    kkt = check_kkt(p, rates, price)
    gross = value(p, rates)
    if gross < 0:
        raise ArithmeticError("Zero is feasible, so maximum cannot be negative")
    activate = gross > p.activation_fee
    chosen = rates if activate else tuple(F(0) for _ in rates)
    return {
        "continuous_rates": rates, "resource_shadow_price": price,
        "continuous_gross_value": gross, "kkt": kkt,
        "activation_fee": p.activation_fee, "activate": activate,
        "chosen_rates": chosen,
        "net_improvement_over_idle": gross - p.activation_fee if activate else F(0),
        "tie_rule": "idle", "global_local_problem_optimum": True,
        "whole_generation_or_NDU_global_optimum_claim": False,
    }
