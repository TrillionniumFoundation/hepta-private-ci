"""Research-only anytime intervals for a frozen joint entropic target.

The probability theorem is in ANYTIME_ENTROPIC_ZH.md. These float computations
are not directed-rounding enclosures, and do not populate native production
error bounds. A scope reserves alpha across decisions, actions and sample times.
"""

from dataclasses import dataclass
from math import exp, expm1, isfinite, log, log1p, sqrt


@dataclass(frozen=True)
class FrozenTarget:
    name: str
    reward_contract: str
    eta: float
    continuation: tuple[tuple[str, float], ...]

    def __post_init__(self):
        states = [state for state, _ in self.continuation]
        if (
            not self.name
            or not self.reward_contract
            or not isfinite(self.eta)
            or self.eta <= 0
            or not states
            or len(set(states)) != len(states)
            or any(not state or not isfinite(value) for state, value in self.continuation)
        ):
            raise ValueError("invalid immutable target")

    def payoff(self, reward, successor):
        if not isfinite(reward):
            raise ValueError("non-finite outcome")
        for state, value in self.continuation:
            if state == successor:
                payoff = reward + value
                if not isfinite(payoff):
                    raise ValueError("non-finite joint payoff")
                return payoff
        raise ValueError("missing successor continuation")


@dataclass(frozen=True)
class Interval:
    lower: float
    upper: float
    point: float | None
    samples: int


@dataclass(frozen=True)
class Choice:
    action: str
    regret_upper_bound: float
    resolved: bool


class AnytimeMoment:
    def __init__(self, *, lower, upper, eta, alpha, decision_index, action_count):
        if (
            not all(isfinite(x) for x in (lower, upper, eta, alpha))
            or lower > upper
            or eta <= 0
            or not 0 < alpha < 1
            or type(decision_index) is not int
            or decision_index < 1
            or type(action_count) is not int
            or action_count < 1
        ):
            raise ValueError("invalid population bounds or alpha scope")
        self.lower, self.upper, self.eta = lower, upper, eta
        self.span = eta * (upper - lower)
        if not isfinite(self.span) or self.span > 50:
            raise ValueError("outside reference floating-point range")
        self.spread = -expm1(-self.span)
        self.log_allocation = (
            log(2) - log(alpha) + log(decision_index)
            + log(decision_index + 1) + log(action_count)
        )
        self.count, self.mean = 0, 0.0

    def observe(self, payoff):
        if not isfinite(payoff) or not self.lower <= payoff <= self.upper:
            raise ValueError("payoff violates declared population bounds")
        normalized = 0.0 if self.span == 0 else (
            1.0 + expm1(-self.eta * (payoff - self.lower)) / self.spread
        )
        normalized = min(1.0, max(0.0, normalized))
        self.count += 1
        self.mean += (normalized - self.mean) / self.count

    def _value(self, normalized_moment):
        if self.span == 0:
            return self.lower
        if normalized_moment <= 0:
            return self.upper
        if normalized_moment >= 1:
            return self.lower
        if self.span < 0.5:
            log_moment = log1p(-self.spread * (1 - normalized_moment))
        else:
            log_weighted = log(self.spread) + log(normalized_moment)
            largest = max(-self.span, log_weighted)
            log_moment = largest + log1p(exp(min(-self.span, log_weighted) - largest))
        return min(self.upper, max(self.lower, self.lower - log_moment / self.eta))

    def interval(self):
        if self.span == 0:
            return Interval(self.lower, self.upper, self.lower, self.count)
        if not self.count:
            return Interval(self.lower, self.upper, None, 0)
        radius = sqrt((self.log_allocation + log(self.count)
                       + log(self.count + 1)) / (2 * self.count))
        return Interval(
            self._value(min(1.0, self.mean + radius)),
            self._value(max(0.0, self.mean - radius)),
            self._value(self.mean), self.count,
        )


class JointRace:
    """One immutable state/action/target decision using genuinely new samples.

    Caller owns a durable globally unique positive decision_index and sampling
    semantics. Labels and this object's checks do not prove conditional sampling
    assumptions, population bounds or target independence.
    """

    def __init__(self, *, target, bounds, known, alpha, decision_index):
        if not bounds or set(bounds) & set(known):
            raise ValueError("need disjoint known and sampled legal actions")
        if any(not action or not isfinite(value) for action, value in known.items()):
            raise ValueError("invalid known action")
        self.target = target
        self._known = dict(known)
        self._moments = {
            action: AnytimeMoment(lower=lower, upper=upper, eta=target.eta,
                                  alpha=alpha, decision_index=decision_index,
                                  action_count=len(bounds))
            for action, (lower, upper) in bounds.items()
        }

    def observe(self, *, target, action, reward, successor):
        if target != self.target:
            raise ValueError("target changed: start a fresh decision scope")
        if action not in self._moments:
            raise ValueError("action not in frozen sampling table")
        payoff = target.payoff(reward, successor)
        self._moments[action].observe(payoff)

    def intervals(self):
        result = {action: Interval(value, value, value, 0)
                  for action, value in self._known.items()}
        result.update({action: moment.interval() for action, moment in self._moments.items()})
        return result

    def choose(self, epsilon=0.0):
        if not isfinite(epsilon) or epsilon < 0:
            raise ValueError("epsilon must be finite and nonnegative")
        intervals = self.intervals()
        action = max(intervals, key=lambda key: intervals[key].lower)
        upper = max((interval.upper for other, interval in intervals.items()
                     if other != action), default=intervals[action].lower)
        gap = max(0.0, upper - intervals[action].lower)
        return Choice(action, gap, gap <= epsilon)

    def next_action(self):
        intervals = self.intervals()
        best_lower = max(interval.lower for interval in intervals.values())
        active = [action for action in self._moments
                  if intervals[action].upper >= best_lower]
        if not active:
            raise ValueError("no unresolved sampled action")
        return max(active, key=lambda key: (
            intervals[key].upper - intervals[key].lower,
            -intervals[key].samples,
        ))
