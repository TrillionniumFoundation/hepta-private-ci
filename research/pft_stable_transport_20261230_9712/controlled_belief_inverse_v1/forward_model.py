"""Semi-analytic binary sensing control; floating-point research implementation.

The observation law and costs are explicit inputs. This module does not infer
them from an encoder, qualify sensor receipts, or solve a general coupled FBSDE.
"""

from dataclasses import dataclass
import math
from numbers import Real
import sys

from scipy.optimize import brentq


def _finite(name, value):
    if isinstance(value, bool) or not isinstance(value, Real):
        raise ValueError(f"{name} must be a finite real number, not bool")
    value = float(value)
    if not math.isfinite(value):
        raise ValueError(f"{name} must be finite")
    return value


@dataclass(frozen=True)
class Parameters:
    """Costs per physical time: eta + c*u + r*u*u/2; u in [u_min,u_max]."""

    mu: float
    sigma: float
    c: float
    eta: float
    r: float
    u_min: float = 0.0
    u_max: float = 4.0

    def __post_init__(self):
        for name in self.__dataclass_fields__:
            object.__setattr__(self, name, _finite(name, getattr(self, name)))
        if self.mu < 0 or self.c < 0:
            raise ValueError("mu and c must be nonnegative")
        if self.sigma <= 0 or self.eta <= 0 or self.r <= 0:
            raise ValueError("sigma, eta and r must be strictly positive")
        if not 0 <= self.u_min <= self.u_max or self.u_max <= 0:
            raise ValueError("require 0 <= u_min <= u_max and u_max > 0")

    def cost_rate(self, rate):
        rate = _finite("rate", rate)
        if not self.u_min <= rate <= self.u_max:
            raise ValueError("rate is outside the declared sensing interval")
        cost = self.eta + self.c * rate + 0.5 * self.r * rate * rate
        if not math.isfinite(cost) or cost <= 0:
            raise ArithmeticError("cost rate is not representable")
        return cost


def _h(prior):
    s = abs(2.0 * prior - 1.0)
    return s * (math.log1p(s) - math.log1p(-s))


def _h_prime(prior):
    return 2.0 * (math.log(prior) - math.log1p(-prior)) - 1.0 / prior + 1.0 / (1.0 - prior)


@dataclass(frozen=True)
class BeliefPlan:
    parameters: Parameters
    rate: float
    information_cost: float
    k_squared: float
    alpha: float
    lower: float
    upper: float
    threshold_residual: float

    @classmethod
    def solve(cls, parameters):
        if not isinstance(parameters, Parameters):
            raise TypeError("parameters must be Parameters")
        if parameters.mu == 0:
            return cls(parameters, 0.0, 0.0, 0.0, 0.0, 0.5, 0.5, 0.0)
        unconstrained = math.sqrt(parameters.eta) * math.sqrt(2.0) / math.sqrt(parameters.r)
        if not math.isfinite(unconstrained) or unconstrained <= 0:
            raise ArithmeticError("unconstrained rate is not representable")
        # Projection is the optimizer for the declared bounds, not a repair of
        # an invalid numerical solution or a hidden change of the problem.
        rate = min(parameters.u_max, max(parameters.u_min, unconstrained))
        cost = parameters.cost_rate(rate)
        information_cost = cost / rate
        k = 2.0 * parameters.mu / parameters.sigma
        k_squared = k * k
        if not math.isfinite(k_squared) or k_squared <= 0:
            raise ArithmeticError("signal-to-noise scale is not representable")
        alpha = 2.0 * information_cost / k_squared
        if not math.isfinite(alpha) or alpha <= 0:
            raise ArithmeticError("positive stopping coefficient is not representable")
        # If z = logit(b), then h'(b) = 2*(z+sinh(z)). A bounded
        # bracket avoids evaluating log(0), while rejecting unresolved tails.
        upper_float = math.nextafter(1.0, 0.0)
        max_logit = math.log(upper_float) - math.log1p(-upper_float)

        def root(z):
            result = 2.0 * alpha * (z + math.sinh(z)) - 1.0
            if not math.isfinite(result):
                raise ArithmeticError("threshold equation overflow")
            return result

        if root(max_logit) <= 0:
            raise ArithmeticError("threshold is beyond the representable belief interval")
        z = brentq(root, 0.0, max_logit, xtol=5e-324,
                   rtol=8.0 * sys.float_info.epsilon, maxiter=200)
        upper = 1.0 / (1.0 + math.exp(-z))
        lower = 1.0 - upper
        if not 0.0 < lower < 0.5 < upper < 1.0:
            raise ArithmeticError("threshold is not strictly representable")
        residual = abs(alpha * _h_prime(upper) - 1.0)
        if residual > 1e-9:
            raise ArithmeticError("rounded threshold does not satisfy the declared tolerance")
        return cls(parameters, rate, information_cost, k_squared, alpha,
                   lower, upper, residual)

    def evaluate(self, prior):
        """Return value, action, physical time, effort and all modeled costs.

        Prior endpoints are exact known-state inputs. Intermediate values use
        binary64 arithmetic and are not exact rational or interval results.
        """
        prior = _finite("prior", prior)
        if not 0.0 <= prior <= 1.0:
            raise ValueError("prior must lie in [0,1]")
        terminal = max(prior, 1.0 - prior)
        if prior <= self.lower or prior >= self.upper:
            return {"action": "stop_plus" if prior > 0.5 else "stop_minus",
                    "value": terminal, "success_probability": terminal,
                    "rate": 0.0, "expected_time": 0.0, "expected_effort": 0.0,
                    "time_cost": 0.0, "linear_cost": 0.0,
                    "quadratic_cost": 0.0, "expected_cost": 0.0,
                    "value_derivative": None if prior == 0.5 else (1.0 if prior > 0.5 else -1.0),
                    "bsde_z": 0.0, "qualification": "binary64_research"}
        delta = _h(self.upper) - _h(prior)
        if not math.isfinite(delta) or delta < 0:
            raise ArithmeticError("nonnegative remaining information time was not resolved")
        effort = 2.0 * delta / self.k_squared
        elapsed = effort / self.rate
        p = self.parameters
        time_cost = p.eta * elapsed
        linear_cost = p.c * effort
        quadratic_cost = 0.5 * p.r * self.rate * effort
        total_cost = math.fsum((time_cost, linear_cost, quadratic_cost))
        value = self.upper - total_cost
        derivative = self.alpha * _h_prime(prior)
        z = math.sqrt(self.k_squared * self.rate) * prior * (1.0 - prior) * derivative
        numbers = (effort, elapsed, time_cost, linear_cost, quadratic_cost,
                   total_cost, value, derivative, z)
        if not all(math.isfinite(x) for x in numbers):
            raise ArithmeticError("evaluation is not finite")
        envelope = 64.0 * sys.float_info.epsilon * max(1.0, total_cost)
        if value < terminal - envelope or value > 1.0 + envelope:
            raise ArithmeticError("value violates its numerical envelope")
        return {"action": "observe", "value": value,
                "success_probability": self.upper, "rate": self.rate,
                "expected_time": elapsed, "expected_effort": effort,
                "time_cost": time_cost, "linear_cost": linear_cost,
                "quadratic_cost": quadratic_cost, "expected_cost": total_cost,
                "value_derivative": derivative, "bsde_z": z,
                "qualification": "binary64_research"}
