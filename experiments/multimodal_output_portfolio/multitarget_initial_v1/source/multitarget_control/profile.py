"""Fixed public profile; validation does not authenticate a real event law."""
from dataclasses import asdict, dataclass
from fractions import Fraction
import math
import sys


@dataclass(frozen=True)
class Profile:
    alpha: tuple
    length: tuple
    initial: tuple
    price: tuple
    event_weights: tuple
    deadline_targets: tuple
    late_targets: tuple
    dt: float = .5
    discount: float = .4
    utility_curvature: float = .15
    risk_weight: float = .3

    def __post_init__(self):
        for vector in (self.alpha, self.length, self.initial, self.price):
            if not isinstance(vector, tuple) or len(vector) != 4:
                raise ValueError("four immutable coordinate entries required")
        for matrix in (self.deadline_targets, self.late_targets):
            if (not isinstance(matrix, tuple) or len(matrix) != 4
                    or any(not isinstance(row, tuple) or len(row) != 4 for row in matrix)):
                raise ValueError("four immutable public four-target rows required")
        values = (*self.alpha, *self.length, *self.initial, *self.price, self.dt,
                  self.discount, self.utility_curvature, self.risk_weight,
                  *(v for row in self.deadline_targets+self.late_targets for v in row))
        if any(isinstance(v, bool) or not isinstance(v, (int, float))
               or not math.isfinite(v) for v in values):
            raise ValueError("finite numeric public profile required")
        for a, length, z in zip(self.alpha, self.length, self.initial):
            if (not 1 <= length <= 4 or not 0 < a*length < math.log(2)
                    or not 0 <= Fraction(z) <= Fraction(length)-1
                    or -math.expm1(-a*length) <= 0):
                raise ValueError("declared length/curvature/initial-state box required")
        if any(not 0 <= v <= 1 for row in self.deadline_targets+self.late_targets for v in row):
            raise ValueError("public target coordinates must lie in [0,1]")
        if not 0 <= min(self.price) or max(self.price) > 8 or not 0 < self.dt <= 2:
            raise ValueError("machine profile prices [0,8] and duration (0,2] required")
        if not self.discount > self.utility_curvature >= 0 or self.risk_weight < 0:
            raise ValueError("discount > curvature >= 0 and risk >= 0 required")
        if (not isinstance(self.event_weights, tuple) or len(self.event_weights) != 8
                or any(isinstance(v, bool) or not isinstance(v, int) or v <= 0 for v in self.event_weights)
                or sum(self.event_weights) > 2**24):
            raise ValueError("eight positive bounded integer law weights required")
        if (not all(math.isfinite(v) for v in (self.h_linear, self.h_curvature))
                or not self.h_linear > self.h_curvature
                or min(self.margins) <= 64*sys.float_info.epsilon):
            raise ValueError("implicit coefficients and strict complete-law monotonicity required")

    @property
    def probability(self):
        total = sum(self.event_weights)
        return tuple(v/total for v in self.event_weights)

    @property
    def margins(self):
        return tuple(1-self.risk_weight*math.sqrt(self.dt*(1-p)/p) for p in self.probability)

    @property
    def h_linear(self):
        return 1+self.dt*self.discount

    @property
    def h_curvature(self):
        return self.dt*self.utility_curvature

    def binding(self):
        return {**asdict(self), "event_order": ["D1", "D2", "D3", "D4", "L1", "L2", "L3", "L4"],
                "probability_f64": self.probability, "probability_sum": math.fsum(self.probability),
                "observed_risk_margins": self.margins,
                "public_profile": "fixed declared input; no private label or live disclosure authentication",
                "initial_state_cost": "initialization is outside this normalized remaining-budget model",
                "law_fee_clock_target_control_dependent": False}

    def curvature_bounds(self):
        k = [2*(a/-math.expm1(-a*length))**2*math.exp(-a*length)*(2*math.exp(-a*length)-1)
             for a, length in zip(self.alpha, self.length)]
        weights = [p*m for p, m in zip(self.probability, self.margins)]
        early = math.fsum(weights[:4])
        late = [v/self.h_linear for v in weights[4:]]
        return {"terminal_k_observed": k, "mu_early_observed": min(k)*early/self.h_linear,
                "mu_full_observed": min(k)/(self.h_linear*(5/early+math.fsum(1/v for v in late))),
                "formal_outward_enclosure": False}
