"""Exactly enumerable synthetic output allocation, not a language model."""

from dataclasses import dataclass, replace
from fractions import Fraction
from functools import lru_cache
from itertools import permutations, product
import math

MODALITIES = ("text", "audio", "image", "video")
STOP, OBSERVE = -1, 4


@dataclass(frozen=True)
class State:
    quality: tuple[int, int, int, int]
    belief: Fraction
    budget: int
    observed: bool = False


@dataclass(frozen=True)
class Model:
    costs: tuple = (1, 1, 2, 2)
    weights: tuple = (1.0, 1.0, 1.0, 1.0)
    probabilities: tuple = (
        (Fraction(4, 5), Fraction(1, 4), Fraction(3, 4), Fraction(1, 3)),
        (Fraction(1, 4), Fraction(4, 5), Fraction(1, 3), Fraction(3, 4)),
    )
    alignment_bonus: float = 2.0
    cost_price: float = 0.06
    risk_aversion: float = 0.0
    observation_accuracy: Fraction = Fraction(9, 10)
    belief_update: str = "bayesian"

    def __post_init__(self):
        if len(self.costs) != 4 or any(c <= 0 for c in self.costs):
            raise ValueError("four positive action costs required")
        if len(self.weights) != 4 or any(not math.isfinite(w) for w in self.weights):
            raise ValueError("four finite quality weights required")
        if not all(math.isfinite(v) and v >= 0 for v in
                   (self.alignment_bonus, self.cost_price, self.risk_aversion)):
            raise ValueError("finite nonnegative objective parameters required")
        if len(self.probabilities) != 2 or any(len(row) != 4 for row in self.probabilities):
            raise ValueError("two regimes and four modalities required")
        if any(not 0 <= p <= 1 for row in self.probabilities for p in row):
            raise ValueError("transition probability out of range")
        if not Fraction(1, 2) <= self.observation_accuracy <= 1:
            raise ValueError("observation accuracy out of range")
        if self.belief_update not in ("bayesian", "frozen"):
            raise ValueError("belief update must be bayesian or frozen")

    def terminal(self, quality):
        return math.fsum(w * q / 2 for w, q in zip(self.weights, quality)) + self.alignment_bonus * min(quality) / 2

    def success(self, regime, modality, quality):
        return self.probabilities[regime][modality] * Fraction(3 - quality, 3)

    def actions(self, state):
        feasible = [STOP]
        feasible.extend(m for m in range(4) if state.quality[m] < 2 and self.costs[m] <= state.budget)
        if not state.observed and state.budget >= 1:
            feasible.append(OBSERVE)
        return feasible

    def cost(self, action):
        return 1 if action == OBSERVE else self.costs[action]

    def branches(self, state, action):
        if action == STOP or action not in self.actions(state):
            raise ValueError("transition requires an admissible nonterminal action")
        if action == OBSERVE:
            p0, p1 = 1 - self.observation_accuracy, self.observation_accuracy
        else:
            p0 = self.success(0, action, state.quality[action])
            p1 = self.success(1, action, state.quality[action])
        marginal = (1 - state.belief) * p0 + state.belief * p1
        result = []
        for outcome, probability in ((1, marginal), (0, 1 - marginal)):
            if not probability:
                continue
            posterior = (state.belief if self.belief_update == "frozen" else
                         state.belief * (p1 if outcome else 1 - p1) / probability)
            q = list(state.quality)
            if action != OBSERVE and outcome:
                q[action] += 1
            successor = State(tuple(q), posterior, state.budget - self.cost(action), state.observed or action == OBSERVE)
            result.append((float(probability), successor))
        return result


def certainty_equivalent(weighted_values, risk_aversion):
    """Nested entropic utility; zero risk reduces to conditional expectation."""
    rows = [(float(p), float(v)) for p, v in weighted_values if p > 0]
    if not rows or abs(math.fsum(p for p, _ in rows) - 1) > 1e-10:
        raise ValueError("a normalized nonempty distribution is required")
    if risk_aversion == 0:
        return math.fsum(p * v for p, v in rows)
    anchor = min(v for _, v in rows)
    return anchor - math.log(math.fsum(p * math.exp(-risk_aversion * (v - anchor)) for p, v in rows)) / risk_aversion


class Bellman:
    """Exact backward induction on a finite, acyclic belief state space."""

    def __init__(self, model):
        self.model = model
        self.value = lru_cache(maxsize=None)(self._value)

    def action_value(self, state, action, continuation=None):
        if action == STOP:
            return self.model.terminal(state.quality)
        continuation = self.value if continuation is None else continuation
        values = [(p, continuation(n)) for p, n in self.model.branches(state, action)]
        return certainty_equivalent(values, self.model.risk_aversion) - self.model.cost_price * self.model.cost(action)

    def _value(self, state):
        return max(self.action_value(state, a) for a in self.model.actions(state))

    def choose(self, state):
        # STOP-first deterministic tie breaking is part of this profile.
        return max(self.model.actions(state), key=lambda a: self.action_value(state, a))

    def greedy(self, state):
        return max(self.model.actions(state), key=lambda a: self.action_value(state, a, lambda s: self.model.terminal(s.quality)))


def policy_statistics(model, initial, choose):
    """Evaluate a fixed policy under the true declared transition model."""
    @lru_cache(maxsize=None)
    def visit(state):
        action = choose(state)
        if action not in model.actions(state):
            raise ValueError("policy proposed an infeasible action")
        if action == STOP:
            value = model.terminal(state.quality)
            return value, value, 0.0, 0.0, 0.0
        rows = [(p, visit(n)) for p, n in model.branches(state, action)]
        ce = certainty_equivalent([(p, v[0]) for p, v in rows], model.risk_aversion) - model.cost_price * model.cost(action)
        quality = math.fsum(p * v[1] for p, v in rows)
        cost = model.cost(action) + math.fsum(p * v[2] for p, v in rows)
        steps = 1 + math.fsum(p * v[3] for p, v in rows)
        observations = float(action == OBSERVE) + math.fsum(p * v[4] for p, v in rows)
        return ce, quality, cost, steps, observations

    keys = ("recursive_utility", "mean_terminal_quality", "mean_action_cost_units", "mean_actions", "observation_probability")
    return dict(zip(keys, visit(initial)))


def committed_distribution(model, initial, counts):
    """Independent prepaid fixed-allocation enumeration, conditioned on regime.

    With fixed counts the order commutes; attempts affect only their own quality.
    This does not call Bellman transitions. All reserved attempts are charged,
    including failures and attempts after saturation. It is a weaker baseline
    than a plan that can skip saturated channels without paying for empty work.
    """
    distribution = {}
    for regime, regime_prob in ((0, 1 - initial.belief), (1, initial.belief)):
        marginals = []
        for m, attempts in enumerate(counts):
            mass = {initial.quality[m]: 1.0}
            for _ in range(attempts):
                updated = {}
                for q, p in mass.items():
                    success = float(model.success(regime, m, q)) if q < 2 else 0.0
                    updated[q] = updated.get(q, 0) + p * (1 - success)
                    if success:
                        updated[q + 1] = updated.get(q + 1, 0) + p * success
                mass = updated
            marginals.append(tuple(mass.items()))
        for joint in product(*marginals):
            q = tuple(row[0] for row in joint)
            p = float(regime_prob) * math.prod(row[1] for row in joint)
            distribution[q] = distribution.get(q, 0.0) + p
    return distribution


def best_committed(model, initial):
    """Best prepaid attempt counts; no outcome feedback or saturation refund."""
    best = None
    for counts in product(*(range(initial.budget // c + 1) for c in model.costs)):
        cost = sum(n * c for n, c in zip(counts, model.costs))
        if cost > initial.budget:
            continue
        distribution = committed_distribution(model, initial, counts)
        rows = [(p, model.terminal(q)) for q, p in distribution.items()]
        value = certainty_equivalent(rows, model.risk_aversion) - model.cost_price * cost
        if best is None or value > best["recursive_utility"]:
            best = {"recursive_utility": value,
                    "mean_terminal_quality": math.fsum(p * v for p, v in rows),
                    "mean_action_cost_units": cost, "mean_actions": sum(counts),
                    "observation_probability": 0.0, "counts": list(counts)}
    return best


def fixed_priority_policy(model, order):
    """A fixed channel order with quality/budget feedback, no belief or probe."""
    order = tuple(order)
    if sorted(order) != list(range(4)):
        raise ValueError("priority order must contain every modality exactly once")

    def choose(state):
        return next((m for m in order
                     if state.quality[m] < 2 and model.costs[m] <= state.budget), STOP)

    return choose


def best_fixed_priority(model, initial):
    """Oracle best of exactly 24 fixed orders under the true evaluation model.

    Saturated or unaffordable channels are skipped without charge. Selecting
    the best order uses exact scenario utility; the resulting policy uses only
    quality and remaining budget. This is not all possible static policies.
    """
    best = None
    for order in permutations(range(4)):
        metrics = policy_statistics(model, initial, fixed_priority_policy(model, order))
        if best is None or metrics["recursive_utility"] > best["recursive_utility"]:
            best = {**metrics, "order": list(order),
                    "modality_order": [MODALITIES[m] for m in order],
                    "candidate_policy_count": math.factorial(len(order))}
    return best


def policy_ablation(model, initial, kind):
    if kind == "no_alignment":
        alternative = Bellman(replace(model, alignment_bonus=0.0))
        return lambda s: alternative.choose(s)
    if kind == "frozen_belief":
        # Freeze every imagined successor as well as each real decision input.
        # Real policy evaluation still uses the original Bayesian model.
        alternative = Bellman(replace(model, belief_update="frozen"))
        return lambda s: alternative.choose(replace(s, belief=initial.belief))
    raise ValueError("unknown ablation")
