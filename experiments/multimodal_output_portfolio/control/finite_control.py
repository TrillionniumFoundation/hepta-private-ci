"""Finite, budget-constrained recursive control reference.

This solves an explicitly supplied finite Markov model. It neither estimates
neural generation quality nor proves that an encoded real task is Markov.
Resources are pathwise integers; terminal decoding is reserved before every
refinement. The registered recursive aggregator is a nested entropic certainty
equivalent, with conditional expectation as its zero-risk limit.
"""

from dataclasses import dataclass
from functools import lru_cache
import math


@dataclass(frozen=True)
class State:
    quality: tuple[int, ...]
    remaining: int
    urgency: int = 0


@dataclass(frozen=True)
class Model:
    probabilities: tuple[float, ...]
    costs: tuple[int, ...]
    decode_cost: int = 1
    quality_cap: int = 1
    joint_weight: float = 0.75
    unit_price: float = 0.012
    risk_aversion: float = 0.4
    urgency_price: float = 0.15

    def __post_init__(self):
        n = len(self.probabilities)
        if not 1 <= n <= 4 or len(self.costs) != n:
            raise ValueError("one to four equally shaped modality slots required")
        if any(not math.isfinite(p) or not 0 < p <= 1 for p in self.probabilities):
            raise ValueError("finite success probabilities in (0,1] required")
        if any(type(c) is not int or c <= 0 for c in (*self.costs, self.decode_cost)):
            raise ValueError("resource costs must be positive integers")
        if type(self.quality_cap) is not int or not 1 <= self.quality_cap <= 4:
            raise ValueError("quality cap must be an integer in [1,4]")
        scalars = (self.joint_weight, self.unit_price, self.risk_aversion, self.urgency_price)
        if any(not math.isfinite(x) or x < 0 for x in scalars) or self.joint_weight > 1:
            raise ValueError("invalid fixed utility profile")

    def validate(self, state):
        if len(state.quality) != len(self.costs):
            raise ValueError("quality dimension mismatch")
        if any(type(q) is not int or not 0 <= q <= self.quality_cap for q in state.quality):
            raise ValueError("invalid finite quality state")
        if type(state.remaining) is not int or not self.decode_cost <= state.remaining <= 32:
            raise ValueError("budget must reserve decoding and be at most 32")
        if type(state.urgency) is not int or not 0 <= state.urgency <= 2:
            raise ValueError("invalid bounded preference state")

    def legal(self, state):
        self.validate(state)
        return (-1,) + tuple(i for i, cost in enumerate(self.costs)
                             if state.quality[i] < self.quality_cap
                             and cost <= state.remaining - self.decode_cost)

    def terminal(self, state):
        normalized = [q / self.quality_cap for q in state.quality]
        separate = math.fsum(normalized) / len(normalized)
        joint = math.prod(normalized)
        return (1 - self.joint_weight) * separate + self.joint_weight * joint

    def instant(self, state, action):
        return -self.unit_price * (1 + self.urgency_price * state.urgency) * self.costs[action]

    def transitions(self, state, action):
        if action == -1 or action not in self.legal(state):
            raise ValueError("a legal refinement is required")
        remaining = state.remaining - self.costs[action]
        quality = list(state.quality)
        quality[action] += 1
        success = State(tuple(quality), remaining, max(0, state.urgency - 1))
        failure = State(state.quality, remaining, min(2, state.urgency + 1))
        p = self.probabilities[action]
        return ((p, success), (1 - p, failure))


def certainty_equivalent(outcomes, risk):
    """Cash-invariant, monotone one-step aggregation; stable log-sum-exp."""
    if not outcomes or not math.isfinite(risk) or risk < 0:
        raise ValueError("invalid certainty-equivalent input")
    if any(not math.isfinite(p) or p < 0 or not math.isfinite(v) for p, v in outcomes):
        raise ValueError("invalid probability or utility")
    if not math.isclose(math.fsum(p for p, _ in outcomes), 1.0, abs_tol=1e-12):
        raise ValueError("probabilities must sum to one")
    if risk == 0:
        return math.fsum(p * v for p, v in outcomes)
    floor = min(v for p, v in outcomes if p > 0)
    span = max(v for p, v in outcomes if p > 0) - floor
    if risk * span < 1e-8:
        # The bounded small-span cumulant limit avoids both cancellation and
        # subnormal division. The omitted term is O(risk^2 * span^3).
        mean = math.fsum(p * v for p, v in outcomes)
        variance = math.fsum(p * (v - mean) ** 2 for p, v in outcomes)
        return mean - risk * variance / 2
    if risk * span < 0.1:
        offset = math.fsum(p * math.expm1(-risk * (v - floor)) for p, v in outcomes)
        return floor - math.log1p(offset) / risk
    return floor - math.log(math.fsum(p * math.exp(-risk * (v - floor))
                                     for p, v in outcomes if p > 0)) / risk


class Solver:
    """Exact finite-model Bellman recursion, up to floating arithmetic error.

    Every continuation reduces the integer budget. Backward induction therefore
    terminates, and maximization is over the entire declared legal action set.
    STOP wins ties. Optimality is conditional on this model and this aggregator.
    """

    def __init__(self, model):
        self.model = model
        self.solve = lru_cache(maxsize=None)(self._solve)

    def action_value(self, state, action, continuation):
        if action == -1:
            return self.model.terminal(state)
        outcomes = [(p, continuation(s)) for p, s in self.model.transitions(state, action)]
        return self.model.instant(state, action) + certainty_equivalent(
            outcomes, self.model.risk_aversion)

    def _solve(self, state):
        values = [(a, self.action_value(state, a, lambda s: self.solve(s)[1]))
                  for a in self.model.legal(state)]
        return max(values, key=lambda pair: pair[1])

    def greedy(self, state):
        values = [(a, self.action_value(state, a, self.model.terminal))
                  for a in self.model.legal(state)]
        return max(values, key=lambda pair: pair[1])[0]

    def evaluate(self, initial, policy):
        @lru_cache(maxsize=None)
        def value(state):
            action = policy(state)
            if action not in self.model.legal(state):
                raise ValueError("policy attempted an infeasible action")
            return self.action_value(state, action, value)
        return value(initial)

    def fixed_plan_value(self, initial, plan):
        """A precommitted list; already completed modalities are skipped.

        Infeasible suffixes terminate. This minor feasibility feedback is also
        available to the baseline, avoiding deliberately wasting completed work.
        """
        @lru_cache(maxsize=None)
        def value(state, cursor):
            while cursor < len(plan) and state.quality[plan[cursor]] == self.model.quality_cap:
                cursor += 1
            if cursor == len(plan) or plan[cursor] not in self.model.legal(state):
                return self.model.terminal(state)
            return self.action_value(state, plan[cursor], lambda s: value(s, cursor + 1))
        return value(initial, 0)

    def pathwise_summary(self, initial, policy):
        """Exact distribution of terminal physical work; separate from NDU."""
        @lru_cache(maxsize=None)
        def summary(state):
            action = policy(state)
            if action not in self.model.legal(state):
                raise ValueError("infeasible policy")
            if action == -1:
                return (self.model.terminal(state), float(self.model.decode_cost),
                        self.model.decode_cost, 1.0, 1)
            rows = [(p, summary(s)) for p, s in self.model.transitions(state, action) if p]
            cost = self.model.costs[action]
            return (math.fsum(p * row[0] for p, row in rows),
                    cost + math.fsum(p * row[1] for p, row in rows),
                    cost + max(row[2] for _, row in rows),
                    math.fsum(p * row[3] for p, row in rows),
                    sum(row[4] for _, row in rows))
        quality, expected_cost, maximum_cost, mass, paths = summary(initial)
        return {"expected_terminal_quality": quality,
                "expected_physical_cost": expected_cost,
                "maximum_physical_cost": maximum_cost,
                "probability_mass": mass,
                "terminal_paths": paths}


def joint_completion_counterexample():
    """Strict delayed-complementarity gap without a learned or privileged critic."""
    model = Model((1.0, 1.0), (1, 1), joint_weight=1.0, unit_price=0.1,
                  risk_aversion=0.0, urgency_price=0.0)
    initial = State((0, 0), 3)
    solver = Solver(model)
    return {"optimal": solver.solve(initial)[1],
            "greedy": solver.evaluate(initial, solver.greedy),
            "optimal_first_action": solver.solve(initial)[0]}
