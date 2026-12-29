"""Declared fixed one-hot law. Validation does not authenticate public disclosure."""
from dataclasses import asdict, dataclass
import math
import sys


@dataclass(frozen=True)
class Profile:
    alpha: tuple
    price: tuple
    event_weights: tuple
    dt: float = .5
    discount: float = .4
    utility_curvature: float = .15
    risk_weight: float = .3

    def __post_init__(self):
        if not all(isinstance(v, tuple) and len(v) == 4
                   for v in (self.alpha, self.price)):
            raise ValueError("four immutable alpha and price entries required")
        numbers = (*self.alpha, *self.price, self.dt, self.discount,
                   self.utility_curvature, self.risk_weight)
        if any(isinstance(v, bool) or not isinstance(v, (int, float))
               or not math.isfinite(v) for v in numbers):
            raise ValueError("finite numeric profile required")
        if not all(0 < v < math.log(2) for v in self.alpha):
            raise ValueError("each alpha must lie strictly in (0, log(2))")
        if min(self.price) < 0 or not 0 < self.dt <= 2:
            raise ValueError("nonnegative prices and bounded positive duration required")
        if not self.discount > self.utility_curvature >= 0 or self.risk_weight < 0:
            raise ValueError("discount > curvature >= 0 and risk >= 0 required")
        if (not isinstance(self.event_weights, tuple) or len(self.event_weights) != 8
                or any(isinstance(w, bool) or not isinstance(w, int) or w <= 0
                       for w in self.event_weights)
                or sum(self.event_weights) > 2**24):
            raise ValueError("eight positive bounded integer law weights required")
        if (not all(math.isfinite(v) for v in (self.h_linear, self.h_curvature))
                or not self.h_linear > self.h_curvature):
            raise ValueError("nonfinite implicit coefficients")
        if min(self.margins) <= 64 * sys.float_info.epsilon:
            raise ValueError("complete eight-event strict monotonicity gate")

    @property
    def probability(self):
        total = sum(self.event_weights)
        return tuple(w / total for w in self.event_weights)

    @property
    def margins(self):
        return tuple(1 - self.risk_weight * math.sqrt(self.dt * (1-p) / p)
                     for p in self.probability)

    @property
    def h_linear(self):
        return 1 + self.dt * self.discount

    @property
    def h_curvature(self):
        return self.dt * self.utility_curvature

    def binding(self):
        return {**asdict(self), "event_order": ["D1", "D2", "D3", "D4", "L1", "L2", "L3", "L4"],
                "law_denominator": sum(self.event_weights),
                "probability_f64": self.probability,
                "probability_f64_sum": math.fsum(self.probability),
                "observed_monotonicity_margins": self.margins,
                "late_target_public": "declared profile precondition, not a live receipt"}

    def curvature_bounds(self):
        curvature = [2*(a/(-math.expm1(-a)))**2*math.exp(-a)*(2*math.exp(-a)-1)
                     for a in self.alpha]
        weights = [p*m for p, m in zip(self.probability, self.margins)]
        early = math.fsum(weights[:4])
        late = [w/self.h_linear for w in weights[4:]]
        minimum = min(curvature)
        return {"terminal_curvatures_observed": curvature,
                "mu_early_observed": minimum*early/self.h_linear,
                "mu_full_observed": minimum/(self.h_linear*(5/early+math.fsum(1/w for w in late))),
                "formal_outward_enclosure": False}
