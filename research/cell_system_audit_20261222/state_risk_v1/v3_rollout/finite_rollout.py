"""Exact rational finite POMDP for memory-only baseline policy improvement.

Target belief contains the static nuisance component AND ideal first/latest
memory. Actual memory is separate. Future payload/observation branches are
integrated from the declared model, never read from a real future input array.
"""
from dataclasses import dataclass
from fractions import Fraction as F
from functools import lru_cache

LAMBDA = F(167772, 1 << 24)


def transition(memory, action, payload):
    first_valid, first, last_valid, last = memory
    if action == 0:
        return memory
    if action == 2:
        return 0, 0, 0, 0
    if action != 1:
        raise ValueError("H/W/R action")
    return 1, first if first_valid else payload, 1, payload


def actual_loss(actual, target):
    return sum(F((actual[2 * j] * actual[2 * j + 1] - target[2 * j] * target[2 * j + 1]) ** 2
                 + int(actual[2 * j] != target[2 * j]), 10) for j in range(2))


def operation_cost(memory, action):
    return LAMBDA * F((2, 4 + int(not memory[0]), 4)[action], 5)


def freeze_belief(entries):
    combined = {}
    for latent, probability in entries:
        if probability < 0:
            raise ValueError("nonnegative belief")
        combined[tuple(latent)] = combined.get(tuple(latent), F(0)) + probability
    if sum(combined.values()) != 1:
        raise ValueError("normalized exact belief")
    return tuple(sorted((latent, probability) for latent, probability in combined.items() if probability))


def interval_gate(estimate, error, baseline_action):
    """Safe only if every supplied error is a valid Q_b error bound here."""
    if len(estimate) != 3 or len(error) != 3 or any(e < 0 for e in error):
        raise ValueError("three estimates and nonnegative bounds")
    upper = [estimate[a] + error[a] for a in range(3)]
    candidate = min(range(3), key=lambda a: upper[a])
    baseline_lower = estimate[baseline_action] - error[baseline_action]
    return candidate if upper[candidate] < baseline_lower else baseline_action


@dataclass(frozen=True)
class FiniteModel:
    event_prior: tuple  # [static nuisance component][event]
    emission: tuple  # [component][event][observation]
    payload_law: tuple = ((-1, F(1, 3)), (0, F(1, 3)), (1, F(1, 3)))
    discount: F = F(1)

    def __post_init__(self):
        if len(self.event_prior) != len(self.emission) or not self.event_prior:
            raise ValueError("component count")
        for prior, emission in zip(self.event_prior, self.emission):
            if len(prior) != 3 or sum(prior) != 1 or any(p < 0 for p in prior):
                raise ValueError("event law")
            if len(emission) != 3 or any(len(row) != 3 or sum(row) != 1 or any(p < 0 for p in row) for row in emission):
                raise ValueError("three-symbol observation channel")
        if sum(p for _, p in self.payload_law) != 1 or any(p < 0 or x not in (-1, 0, 1) for x, p in self.payload_law):
            raise ValueError("independent future payload distribution")
        if not 0 <= self.discount <= 1:
            raise ValueError("discount")


class ExactRollout:
    def __init__(self, model):
        self.model = model

    @lru_cache(maxsize=None)
    def observe(self, belief, payload, observation):
        """Bayes update of the full joint target state, including past memory."""
        entries, event_mass = {}, [F(0)] * 3
        for latent, prior_mass in belief:
            component, target = latent[0], latent[1:]
            for event in range(3):
                mass = prior_mass * self.model.event_prior[component][event] * self.model.emission[component][event][observation]
                next_latent = (component,) + transition(target, event, payload)
                entries[next_latent] = entries.get(next_latent, F(0)) + mass
                event_mass[event] += mass
        probability = sum(event_mass)
        if not probability:
            return F(0), (), ()
        posterior = freeze_belief((latent, mass / probability) for latent, mass in entries.items())
        return probability, posterior, tuple(p / probability for p in event_mass)

    @staticmethod
    def baseline_action(event_probability):
        # Same causal posterior, fixed MAP continuation; no oracle event.
        return max(range(3), key=lambda action: event_probability[action])

    @staticmethod
    def current_cost(belief_after_current_observation, own, payload, action):
        actual = transition(own, action, payload)
        loss = sum(weight * actual_loss(actual, latent[1:]) for latent, weight in belief_after_current_observation)
        return loss + operation_cost(own, action)

    def q_post(self, belief_after_observation, own_before_action, payload, action, horizon):
        if horizon < 1:
            raise ValueError("horizon includes the current action")
        current = self.current_cost(belief_after_observation, own_before_action, payload, action)
        actual_after = transition(own_before_action, action, payload)
        return current + self.model.discount * self.baseline_value_pre(belief_after_observation, actual_after, horizon - 1)

    @lru_cache(maxsize=None)
    def baseline_value_pre(self, belief_before_observation, own, horizon):
        if horizon == 0:
            return F(0)
        if horizon < 0:
            raise ValueError("nonnegative finite horizon")
        total = F(0)
        for payload, payload_probability in self.model.payload_law:
            for observation in range(3):
                probability, belief, event_probability = self.observe(belief_before_observation, payload, observation)
                if probability:
                    action = self.baseline_action(event_probability)
                    total += payload_probability * probability * self.q_post(belief, own, payload, action, horizon)
        return total

    def improved_action(self, belief_after_observation, own, payload, event_probability, horizon):
        baseline = self.baseline_action(event_probability)
        q = tuple(self.q_post(belief_after_observation, own, payload, a, horizon) for a in range(3))
        return interval_gate(q, (F(0),) * 3, baseline)

    @lru_cache(maxsize=None)
    def improved_value_pre(self, belief_before_observation, own, horizon):
        if horizon == 0:
            return F(0)
        if horizon < 0:
            raise ValueError("nonnegative finite horizon")
        total = F(0)
        for payload, payload_probability in self.model.payload_law:
            for observation in range(3):
                probability, belief, event_probability = self.observe(belief_before_observation, payload, observation)
                if not probability:
                    continue
                action = self.improved_action(belief, own, payload, event_probability, horizon)
                current = self.current_cost(belief, own, payload, action)
                future = self.improved_value_pre(belief, transition(own, action, payload), horizon - 1)
                total += payload_probability * probability * (current + self.model.discount * future)
        return total


def standard_model(noisy=True, shared=False):
    prior = (F(7, 10), F(1, 4), F(1, 20))
    channel = tuple(tuple(F(9, 10) if e == o else F(1, 20) for o in range(3)) for e in range(3)) if noisy else tuple(tuple(F(int(e == o)) for o in range(3)) for e in range(3))
    if not shared:
        return FiniteModel((prior,), (channel,))
    second = tuple(tuple(F(4, 5) if e == o else F(1, 10) for o in range(3)) for e in range(3))
    return FiniteModel((prior, prior), (channel, second))
