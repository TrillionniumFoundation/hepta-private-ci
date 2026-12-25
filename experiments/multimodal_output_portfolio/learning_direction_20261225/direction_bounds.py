"""Conditional finite-sample bounds for one frozen entropic-gradient direction.

These functions require iid trajectories, a direction fixed independently of them,
the actual law's score, and known population/derivative bounds. They do not infer
those conditions. Calculations use ordinary float arithmetic, not outward rounding.
"""

from dataclasses import dataclass
from math import exp, fsum, isfinite, log, sqrt


@dataclass(frozen=True)
class DirectionInterval:
    estimate: float
    lower: float
    upper: float
    sample_count: int
    failure_probability: float
    denominator_lower: float
    denominator_upper: float
    vacuous: bool


def direction_interval(rewards, direction_terms, *, eta, reward_bounds,
                       direction_bounds, failure_probability=0.05):
    """Bound d.J using H = d.R - (d.log p)/eta and a two-mean union bound.

Bounds are population bounds, not sample minima/maxima. All samples belong to one
frozen root law (including its context law), or one conditional-context law. A
pooled denominator must not be used for a mean-conditional objective.
"""
    rewards, terms = tuple(rewards), tuple(direction_terms)
    if not rewards or len(rewards) != len(terms):
        raise ValueError("nonempty equally sized sample arrays required")
    low_r, high_r = reward_bounds
    low_h, high_h = direction_bounds
    metadata = (eta, low_r, high_r, low_h, high_h, failure_probability)
    if not all(isfinite(x) for x in metadata):
        raise ValueError("finite profile values required")
    if eta <= 0 or not 0 < failure_probability < 1:
        raise ValueError("positive eta and failure probability in (0,1) required")
    width_r, width_h = high_r - low_r, high_h - low_h
    if min(width_r, width_h) < 0 or not isfinite(width_r + width_h):
        raise ValueError("ordered finite-width population bounds required")
    if not all(isfinite(r) and low_r <= r <= high_r for r in rewards):
        raise ValueError("reward outside declared population bounds")
    if not all(isfinite(h) and low_h <= h <= high_h for h in terms):
        raise ValueError("direction term outside declared population bounds")
    count = len(rewards)
    if width_h == 0:
        return DirectionInterval(low_h, low_h, high_h, count,
                                 failure_probability, 0.0, 1.0, False)

    # Shift by the observed minimum only for the estimate. The statistical bound
    # still uses the supplied population lower endpoint, never an inferred range.
    anchor = min(rewards)
    relative = [exp(-eta * (r - anchor)) for r in rewards]
    normalized_h = [(h - low_h) / width_h for h in terms]
    total = fsum(relative)
    weighted = fsum(w * h for w, h in zip(relative, normalized_h))
    estimate = max(low_h, min(high_h, low_h + width_h * weighted / total))
    risk_width = eta * width_r
    if not isfinite(risk_width) or risk_width > 700.0:
        # A tiny positive population denominator cannot be resolved here. Preserve
        # the known full derivative range; do not report a false improvement.
        return DirectionInterval(estimate, low_h, high_h, count,
                                 failure_probability, 0.0, 1.0, True)

    a = exp(-risk_width)
    anchor_factor = exp(-eta * (anchor - low_r))
    mu_hat = anchor_factor * total / count
    nu_hat = anchor_factor * weighted / count
    radius = sqrt((log(4.0) - log(failure_probability)) / (2.0 * count))
    mu_lower = max(a, mu_hat - (1.0 - a) * radius)
    mu_upper = min(1.0, mu_hat + (1.0 - a) * radius)
    nu_lower = max(0.0, nu_hat - radius)
    nu_upper = min(1.0, nu_hat + radius)
    ratio_lower = max(0.0, nu_lower / mu_upper)
    ratio_upper = min(1.0, nu_upper / mu_lower)
    lower = max(low_h, low_h + width_h * ratio_lower)
    upper = min(high_h, low_h + width_h * ratio_upper)
    return DirectionInterval(estimate, lower, upper, count,
                             failure_probability, mu_lower, mu_upper,
                             lower == low_h and upper == high_h)


def improvement_lower_bound(interval, *, step, curvature_bound,
                            admissible_step_bound):
    """Propagate a gradient interval through a supplied segment curvature bound.

Requires J''(theta + u*d) >= -curvature_bound throughout 0 <= u <= step,
and unchanged admissible support there. The caller supplies both valid bounds.
The result is conditional on the interval's coverage event, not an unconditional
update guarantee. Nonpositive results remain nonpositive.
"""
    values = (interval.lower, interval.upper, step, curvature_bound,
              admissible_step_bound)
    if not all(isfinite(x) for x in values):
        raise ValueError("finite gradient, step, curvature and support bounds required")
    if interval.lower > interval.upper or min(step, curvature_bound,
                                               admissible_step_bound) < 0:
        raise ValueError("ordered interval and nonnegative bounds required")
    if step > admissible_step_bound:
        raise ValueError("proposed step exceeds the declared admissible segment")
    result = step * interval.lower - 0.5 * curvature_bound * step * step
    if not isfinite(result):
        raise ArithmeticError("step-bound arithmetic overflow")
    return result
