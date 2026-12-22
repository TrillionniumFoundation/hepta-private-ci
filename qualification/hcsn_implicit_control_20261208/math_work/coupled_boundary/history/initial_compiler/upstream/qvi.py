"""An exact endogenous reset-boundary QVI benchmark, not the original HX model.

Active X follows Brownian drift/diffusion. Running reward is q*X. An impulse
costs c now, earns no reward for delay units, and then restarts at physical a.
The positive-cost discounted impulse-control problem has the solution below.
"""
from dataclasses import dataclass
import math

import mpmath as mp
import numpy as np


def _excess(z):
    """z + exp(-z) - 1 without losing its quadratic small-z term."""
    z = np.asarray(z, dtype=float)
    small = np.abs(z) < 1e-3
    result = np.empty_like(z)
    x = z[small]
    result[small] = x*x*(.5+x*(-1/6+x*(1/24+x*(-1/120+x/720))))
    result[~small] = z[~small] + np.expm1(-z[~small])
    return result


@dataclass(frozen=True)
class Contract:
    drift: float = -.15
    volatility: float = .6
    discount: float = .3
    reward_slope: float = 1.
    reset_cost: float = .2
    reset_level: float = .5
    delay: float = .05

    def __post_init__(self):
        values = [self.drift, self.volatility, self.discount, self.reward_slope,
                  self.reset_cost, self.reset_level, self.delay]
        if not np.isfinite(values).all():
            raise ValueError("Finite contract parameters required")
        if min(self.volatility, self.discount, self.reward_slope, self.reset_cost) <= 0 or self.delay < 0:
            raise ValueError("Positive sigma/r/q/c and nonnegative delay required")


class Solution:
    def __init__(self, contract=Contract()):
        self.contract = contract
        p = contract
        mu, sigma, r, q, c, a, delay = (p.drift, p.volatility, p.discount,
                                       p.reward_slope, p.reset_cost, p.reset_level, p.delay)
        root = math.hypot(mu, math.sqrt(2*r)*sigma)
        self.kappa = ((mu+root)/sigma**2 if mu >= 0 else 2*r/(root-mu))
        k = self.kappa
        self.wait_discount = math.exp(-r*delay)
        self.one_minus_wait_discount = -math.expm1(-r*delay)
        delta, omd = self.wait_discount, self.one_minus_wait_discount
        # mu/r + 1/k = sigma^2*k/(2r), avoiding cancellation for negative mu.
        self.offset = sigma**2*k/(2*r)
        test = omd*(a+self.offset) + r*c/q
        self.branch_test = test
        if test > 0:
            # Principal Lambert W is essential; the -1 branch has nonpositive gap.
            # Extra precision resolves the c -> 0, delay -> 0 branch-point limit.
            with mp.workdps(60):
                mk, mdelta, mtest = mp.mpf(k), mp.exp(-mp.mpf(r)*delay), mp.mpf(test)
                s = mdelta+mk*mtest
                gap = (s+mp.lambertw(-mdelta*mp.exp(-s), 0))/mk
                if abs(mp.im(gap)) > mp.mpf('1e-40'):
                    raise ArithmeticError("Lambert solution left the real principal branch")
                self.gap = float(mp.re(gap))
            if not self.gap > 0:
                raise ArithmeticError("Unresolved strictly positive reset gap")
            self.boundary = a-self.gap
            self.reset_hit = math.exp(-k*self.gap)
            self.regime = "positive_reset_gap"
        else:
            if delay <= 0 or omd <= 0:
                raise ArithmeticError("Immediate-release repeated-reset regime is inadmissible")
            self.boundary = -r*c/(q*omd)-self.offset
            self.gap = a-self.boundary
            self.reset_hit = 1.
            self.regime = "release_into_stopping_region"
        self.renewal_denominator = omd + delta*(-math.expm1(-k*max(self.gap, 0.)))
        if self.renewal_denominator <= 0:
            raise ArithmeticError("Nonpositive renewal denominator")
        self.intervention_value = q/r*(self.boundary+self.offset)
        self.boundary_cost_derivative = -r/(q*self.renewal_denominator)
        self.boundary_reward_slope_derivative = -c/q*self.boundary_cost_derivative
        self.boundary_reset_level_derivative = (
            delta*(-math.expm1(-k*self.gap))/self.renewal_denominator
            if self.regime == "positive_reset_gap" else 0.)
        numbers = [self.kappa, self.boundary, self.gap, self.renewal_denominator,
                   self.intervention_value, self.boundary_cost_derivative,
                   self.boundary_reward_slope_derivative, self.boundary_reset_level_derivative]
        if not np.isfinite(numbers).all():
            raise ArithmeticError("Contract leaves representable solution domain")

    def evaluate(self, state):
        x = np.asarray(state, dtype=float)
        if not np.isfinite(x).all():
            raise ValueError("Finite states required")
        p, b, k = self.contract, self.boundary, self.kappa
        y = np.maximum(x-b, 0.)
        active = x > b
        hit = np.exp(-k*y)
        advantage = p.reward_slope/(p.discount*k)*_excess(k*y)
        value = self.intervention_value + advantage
        dx = p.reward_slope/p.discount*(-np.expm1(-k*y))
        dxx = np.where(active, p.reward_slope*k/p.discount*hit, 0.)
        events = hit/self.renewal_denominator
        event_dx = np.where(active, -k*events, 0.)
        running_occupation = (value+p.reset_cost*events)/p.reward_slope
        # Envelope derivatives of the optimized value (not a fixed-policy fit).
        dc = -events
        dq = running_occupation
        qvi_continuation = p.drift*dx + .5*p.volatility**2*dxx - p.discount*value + p.reward_slope*x
        return {"value": value, "continuation_advantage": advantage,
                "value_state_derivative": dx, "value_state_second_derivative": dxx,
                "discounted_events": events, "event_state_derivative": event_dx,
                "discounted_first_hit": hit, "running_state_occupation": running_occupation,
                "value_cost_derivative": dc, "value_reward_slope_derivative": dq,
                "qvi_continuation_residual": qvi_continuation,
                "qvi_intervention_residual": -advantage}

    def refractory_value(self, remaining):
        remaining = np.asarray(remaining, dtype=float)
        if not np.isfinite(remaining).all() or np.any(remaining < 0) or np.any(remaining > self.contract.delay):
            raise ValueError("Refractory remaining time must lie within the declared delay")
        return np.exp(-self.contract.discount*remaining)*self.evaluate(self.contract.reset_level)["value"]

    def cost_for_boundary(self, boundary):
        """Directly compile positive reset cost for a declared target boundary.

        This is source/target compilation in this specific controlled process;
        it does not find task targets or arbitrary neural weights.
        """
        if not np.isfinite(boundary):
            raise ValueError("Finite target boundary required")
        p, k = self.contract, self.kappa
        gap = p.reset_level-float(boundary)
        omd, delta = self.one_minus_wait_discount, self.wait_discount
        if gap > 0:
            positive_part = omd*gap + delta/k*float(_excess(k*gap))
            cost = p.reward_slope/p.discount*(positive_part-omd*(p.reset_level+self.offset))
        else:
            if p.delay <= 0:
                raise ValueError("A positive reset gap is required without refractory delay")
            cost = -omd*p.reward_slope/p.discount*(boundary+self.offset)
        if not np.isfinite(cost) or cost <= 0:
            raise ValueError("Target boundary requires a nonpositive or unrepresentable reset cost")
        return float(cost)
