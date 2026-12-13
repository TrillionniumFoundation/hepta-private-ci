"""Local external-cost inverse for a frozen full HX cash-flow model.

This scalar reference does not reprice financial debt when its neural threshold
moves. Cost sensitivities use analytic implicit derivatives; finite differences
appear only in the independent qualifier.
"""
from dataclasses import asdict, dataclass
from functools import lru_cache
import math

import numpy as np
from scipy.optimize import brentq

from hx_exact_reference import Parameters
from hx_price_gradient_v3 import DIMENSION, Dual, PriceProgram
from hx_price_gradient_v4 import high_precision_boundary
from finite_renewal.renewal import Model, evaluate as renewal_evaluate


RISK_TRACE_COLLAR = 1e-10


class LocalDomainError(ValueError):
    """Input is outside the explicitly declared local model/numerical domain."""


@dataclass(frozen=True)
class Solution:
    semantic: str
    cost: float
    next_continuation: float | None
    threshold: float
    physical_boundary: float
    dc_dcost: float
    db_dcost: float
    dc_dnext: float | None
    db_dnext: float | None
    coefficient: float
    boundary_value: float
    q_derivative: float
    rho: float
    residual_normalized: float
    cost_interval: tuple
    iterations: int
    function_calls: int


def expm1_minus_linear(value):
    if abs(value) >= 1e-3:
        return math.expm1(value) - value
    term = value * value / 2
    result = term
    for order in range(3, 15):
        term *= value / order
        result += term
    return result


class FrozenCostCell:
    def __init__(self, parameters, *, reset_gap, delay, span):
        parameters.validate()
        self.parameters = Parameters(**asdict(parameters))
        self.a = float(reset_gap)
        self.tau = float(delay)
        self.span = float(span)
        if not all(math.isfinite(v) for v in (self.a, self.tau, self.span)):
            raise LocalDomainError("Finite reset, delay and span required")
        if not (self.tau > 0 and 0 < self.span <= .025 and self.span < self.a):
            raise LocalDomainError("Require tau>0 and 0<span<=.025 with span<a")

        audit = high_precision_boundary(self.parameters)
        self.boundary = float(audit.boundary)
        self.boundary_identity = audit.boundary_96digits
        self.program = PriceProgram(self.parameters)
        # Only input/cost derivatives are exposed in this frozen-parameter API.
        self.program.boundary = Dual.constant(self.boundary)
        self.program.recovery = (self.program.p["recovery"] * self.program.boundary
                                 / self.program.p["maturity"])
        self.r = self.parameters.r
        self.delta = self.parameters.delta
        self.sigma = self.parameters.sigma
        self.d = .5 * self.sigma * self.sigma
        self.mu = self.program.drift.value
        self.eta = self.program.pos.value
        self.gamma = -self.program.neg.value
        self.s = math.exp(-self.r * self.tau)
        self.recovery = self.program.recovery.value
        self.overhead = self.program.overhead.value
        self.f_minus = self.recovery - self.overhead
        self.cash_zero = self.delta * self.boundary + self.f_minus
        recovery_margin = min(self.program.face.value,
                              self.program.amortized.value) - self.recovery
        domain_scale = 1 + abs(self.recovery) + abs(self.program.face.value)
        if recovery_margin <= 1e-12 * domain_scale or self.cash_zero >= -1e-12 * domain_scale:
            raise LocalDomainError("Conservative recovery/cash domain is not established")

        constant = self.f_minus / self.r
        self.negative_homogeneous = math.fsum(
            ((1-self.eta)*self.boundary, -self.eta*constant)
        ) / (self.gamma+self.eta)
        self.positive_homogeneous = math.fsum(
            (-(1+self.gamma)*self.boundary, -self.gamma*constant)
        ) / (self.gamma+self.eta)
        self.reset_equity = self.extension(self.a)[0]
        self.matched_cost = self.s * self.reset_equity
        if not (math.isfinite(self.matched_cost) and self.matched_cost > 0):
            raise LocalDomainError("Positive finite matched cost required")

        self.lower_curve = self.curve(-self.span)
        self.upper_curve = self.curve(self.span)
        if not (self.lower_curve["stationary_cost"] > self.matched_cost
                > self.upper_curve["stationary_cost"] > 0):
            raise LocalDomainError("Predeclared local bracket lacks positive ordered costs")

    def cash(self, x):
        if x <= 0:
            return self.cash_zero + self.delta*self.boundary*math.expm1(x)
        return self.program.cash(Dual.constant(x)).value

    def extension(self, x):
        """E_ext, its original x derivative and ODE second derivative.

        Positive x reuses the frozen smooth full-finite-maturity price primitive.
        The E'' primitive comes from the continuous model ODE, not literal AD
        through every numerical pricing branch; the independent qualifier checks
        the resulting finite-domain inverse/derivatives.
        """
        x = float(x)
        if not math.isfinite(x):
            raise LocalDomainError("Finite extension coordinate required")
        if x > 0:
            tangent = np.zeros(DIMENSION)
            tangent[-1] = 1.0
            value, _ = self.program.equity(Dual(x, tangent))
            equity, derivative = value.value, value.tangent[-1]
        elif x == 0:
            equity, derivative = 0.0, 0.0
        else:
            # Constants and linear terms are removed analytically using E(0)=E'(0)=0.
            equity = math.fsum((
                self.boundary*expm1_minus_linear(x),
                self.negative_homogeneous*expm1_minus_linear(-self.gamma*x),
                self.positive_homogeneous*expm1_minus_linear(self.eta*x),
            ))
            derivative = math.fsum((
                self.boundary*math.expm1(x),
                -self.gamma*self.negative_homogeneous*math.expm1(-self.gamma*x),
                self.eta*self.positive_homogeneous*math.expm1(self.eta*x),
            ))
        second = (self.r*equity-self.mu*derivative-self.cash(x))/self.d
        if not all(math.isfinite(v) for v in (equity, derivative, second)):
            raise LocalDomainError("Nonfinite particular solution")
        return float(equity), float(derivative), float(second)

    def curve(self, threshold):
        c = float(threshold)
        if not (math.isfinite(c) and -self.span <= c <= self.span and c < self.a):
            raise LocalDomainError("Threshold outside the predeclared local bracket")
        equity, derivative, second = self.extension(c)
        rho = -math.expm1(-self.r*self.tau-self.gamma*(self.a-c))
        q_derivative = second + self.gamma*derivative
        boundary_value = math.fsum((equity, derivative/self.gamma))
        cost = math.fsum((self.matched_cost, -equity,
                          -derivative*rho/self.gamma))
        if not (q_derivative > 0 and rho > 0
                and all(math.isfinite(v) for v in
                        (equity, derivative, q_derivative, boundary_value, cost, rho))):
            raise LocalDomainError("Nonpositive local inverse derivative or nonfinite curve")
        return {
            "threshold": c, "equity": equity, "equity_x": derivative,
            "boundary_value": boundary_value, "rho": rho,
            "q_derivative": q_derivative, "stationary_cost": cost,
            "stationary_cost_derivative": -rho*q_derivative/self.gamma,
            "coefficient": derivative*math.exp(self.gamma*c)/self.gamma,
        }

    def _inverse(self, cost, semantic, next_continuation):
        cost = float(cost)
        if not (math.isfinite(cost) and cost > 0):
            raise LocalDomainError("Finite strictly positive cost required")
        if semantic == "stationary":
            def mapping(c):
                return self.curve(c)["stationary_cost"]
            high = self.lower_curve["stationary_cost"]
            low = self.upper_curve["stationary_cost"]
        else:
            next_continuation = float(next_continuation)
            if not (math.isfinite(next_continuation) and next_continuation > 0):
                raise LocalDomainError("Finite positive fixed next continuation required")
            def mapping(c):
                return self.s*next_continuation-self.curve(c)["boundary_value"]
            high = self.s*next_continuation-self.lower_curve["boundary_value"]
            low = self.s*next_continuation-self.upper_curve["boundary_value"]
        if not low < cost < high:
            raise LocalDomainError("Cost outside the open predeclared inverse interval")

        root, info = brentq(lambda c: mapping(c)-cost, -self.span, self.span,
                           xtol=5e-15, rtol=4*np.finfo(float).eps,
                           maxiter=100, full_output=True, disp=False)
        curve = self.curve(root)
        residual = abs(mapping(root)-cost)/(1+abs(cost))
        if not info.converged or residual > 2e-11:
            raise LocalDomainError("Local inverse convergence/residual gate failed")
        divisor = curve["q_derivative"] * (curve["rho"] if semantic == "stationary" else 1)
        dc = -self.gamma/divisor
        dc_next = None if semantic == "stationary" else self.s*self.gamma/curve["q_derivative"]
        physical = self.boundary*math.exp(root)
        return Solution(
            semantic=semantic, cost=cost, next_continuation=next_continuation,
            threshold=root, physical_boundary=physical, dc_dcost=dc,
            db_dcost=physical*dc, dc_dnext=dc_next,
            db_dnext=None if dc_next is None else physical*dc_next,
            coefficient=curve["coefficient"], boundary_value=curve["boundary_value"],
            q_derivative=curve["q_derivative"], rho=curve["rho"],
            residual_normalized=residual, cost_interval=(low, high),
            iterations=info.iterations, function_calls=info.function_calls,
        )

    @lru_cache(maxsize=256)
    def solve_stationary(self, cost):
        return self._inverse(cost, "stationary", None)

    @lru_cache(maxsize=256)
    def solve_current(self, cost, next_continuation):
        return self._inverse(cost, "current_episode_only", next_continuation)

    def _state(self, solution, x):
        x = float(x)
        if not (math.isfinite(x) and -.1 <= x <= 1):
            raise LocalDomainError("State must be finite and within [-.1,1]")
        c = solution.threshold
        gap = x-c
        continuation = gap > 0
        hit = math.exp(-self.gamma*gap) if continuation else 1.0
        if continuation:
            equity, derivative, _ = self.extension(x)
            c_derivative = self.extension(c)[1]
            value = math.fsum((equity, c_derivative*hit/self.gamma))
            value_x = derivative-c_derivative*hit
        else:
            value = solution.boundary_value
            value_x = 0.0

        trace = abs(gap) <= RISK_TRACE_COLLAR
        if solution.semantic == "stationary":
            risk = hit/solution.rho
            value_cost = -risk
            value_next = None
            risk_active = (self.gamma*risk/solution.rho)*solution.dc_dcost
            risk_stop = (self.gamma*(1-solution.rho)/(solution.rho**2))*solution.dc_dcost
            risk_cost = None if trace else (risk_active if continuation else risk_stop)
            risk_name = "discounted_total_events"
        else:
            risk = hit
            value_cost = -hit
            value_next = self.s*hit
            risk_active = self.gamma*hit*solution.dc_dcost
            risk_stop = 0.0
            risk_cost = None if trace else (risk_active if continuation else risk_stop)
            risk_name = "first_event_discount"
        return {
            "x": x, "state_minus_threshold": gap,
            "value": value, "value_x": value_x,
            "value_cost_derivative": value_cost, "value_next_derivative": value_next,
            "risk": risk, "risk_name": risk_name, "risk_cost_derivative": risk_cost,
            "risk_derivative_status": "boundary_trace_refusal" if trace else
                                      ("continuation" if continuation else "immediate_intervention"),
            "risk_cost_one_sided": {
                "active_at_boundary": (self.gamma/solution.rho**2*solution.dc_dcost
                                       if solution.semantic == "stationary"
                                       else self.gamma*solution.dc_dcost),
                "stop_at_boundary": risk_stop,
            },
            "solution": asdict(solution),
            "financial_parameters_frozen": True,
            "financial_parameter_gradients_implemented": False,
        }

    def stationary(self, cost, *, x, times=None):
        solution = self.solve_stationary(cost)
        result = self._state(solution, x)
        if times is not None:
            if not x > solution.threshold:
                raise LocalDomainError("Continuous activity requires a positive initial gap")
            times = np.asarray(times, dtype=float)
            if times.ndim != 1 or times.size == 0:
                raise LocalDomainError("Activity times must be a nonempty vector")
            if not np.isfinite(times).all() or np.any(times < 0):
                raise LocalDomainError("Finite nonnegative activity times required")
            if math.floor(float(times.max())/self.tau)+1 > 256:
                raise LocalDomainError("More than 256 activity generations refused")
            model = Model(mu=self.mu, sigma=self.sigma,
                          initial=float(x)-solution.threshold,
                          reset=self.a-solution.threshold, delay=self.tau)
            flow = renewal_evaluate(model, times)
            density_initial = flow["density_gradient"][..., 2]
            density_reset = flow["density_gradient"][..., 3]
            count_initial = flow["count_gradient"][..., 2]
            count_reset = flow["count_gradient"][..., 3]
            result["activity"] = {
                "times": times.tolist(), "density": flow["density"].tolist(),
                "count": flow["count"].tolist(),
                "density_cost_derivative": (-solution.dc_dcost
                    *(density_initial+density_reset)).tolist(),
                "count_cost_derivative": (-solution.dc_dcost
                    *(count_initial+count_reset)).tolist(),
                "chain_partials": {
                    "density_initial": density_initial.tolist(),
                    "density_reset": density_reset.tolist(),
                    "count_initial": count_initial.tolist(),
                    "count_reset": count_reset.tolist(),
                },
                "generations_evaluated": flow["generations_evaluated"],
                "future_cost_semantic": "same stationary cost in every episode",
            }
        return result

    def current_episode(self, cost, *, next_continuation, x, times=None):
        if times is not None:
            raise LocalDomainError("A fixed continuation value does not define future activity")
        return self._state(self.solve_current(cost, next_continuation), x)

