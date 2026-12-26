"""Exact payload integration for a fixed, payload-blind baseline rollout.

This is a simulator primitive, not an online policy. Future events/actions must
come from the frozen model, never evaluator future labels. All candidate first
actions share the same modeled future path. Conditioning on that path and the
static nuisance component, future payloads are IID and independent of the old
target. The actual baseline action sequence must not depend on payload values
or counterfactual actual memory. Otherwise this integration is inapplicable.
"""
from fractions import Fraction as F
from v3_rollout.finite_rollout import operation_cost


def _own_step(slots, action, payload_symbol):
    if action == 0:
        return list(slots)
    if action == 2:
        return [None, None]
    if action != 1:
        raise ValueError("H/W/R action")
    return [slots[0] if slots[0] is not None else payload_symbol, payload_symbol]


def _target_step(slots, event, payload_index):
    # Each marginal is (old_valid, old_mean, old_second, payload_index, payload_mass).
    if event == 0:
        return list(slots)
    if event == 2:
        return [(F(0), F(0), F(0), -1, F(0))] * 2
    if event != 1:
        raise ValueError("modeled event")
    first = slots[0]
    empty_mass = 1 - first[0] - first[4]
    if empty_mass:
        if first[4]:
            raise ArithmeticError("first slot already has a payload source but remains partly empty")
        first = first[:3] + (payload_index, empty_mass)
    return [first, (F(0), F(0), F(0), payload_index, F(1))]


def _expected_loss(own, target, payload_mean, payload_second):
    result = F(0)
    for symbol, slot in zip(own, target):
        old_valid, old_mean, old_second, payload_index, payload_mass = slot
        target_valid = old_valid + payload_mass
        target_mean = old_mean + payload_mass * payload_mean
        target_second = old_second + payload_mass * payload_second
        y = int(symbol is not None)
        if symbol is None:
            own_second, cross = F(0), F(0)
        elif symbol[0] == "constant":
            own_second, cross = symbol[1] ** 2, symbol[1] * target_mean
        else:
            own_second = payload_second
            shared_second = payload_second if symbol[1] == payload_index else payload_mean ** 2
            cross = payload_mean * old_mean + payload_mass * shared_second
        result += own_second - 2 * cross + target_second + y + target_valid - 2 * y * target_valid
    return result / 10


def _symbol_cost(slots, action):
    flags_only = (int(slots[0] is not None), 0, int(slots[1] is not None), 0)
    return operation_cost(flags_only, action)


def conditional_path_Q(target_moments, actual_memory, current_payload,
                       modeled_future_events, baseline_future_actions,
                       payload_mean=F(0), payload_second=F(2049, 6144), discount=F(1)):
    """Three Q samples with old-target/payload randomness integrated exactly.

The remaining randomness for a Monte Carlo wrapper is the modeled static
component plus future event/observation path. No Monte Carlo wrapper is launched
here. Inputs are exact rational values in the qualification implementation.
"""
    if len(modeled_future_events) != len(baseline_future_actions):
        raise ValueError("modeled event/action horizon mismatch")
    if not 0 <= payload_mean ** 2 <= payload_second <= 1 or not 0 <= discount <= 1:
        raise ValueError("bounded IID payload moments and discount")
    if len(target_moments) != 2 or any(len(slot) != 3 for slot in target_moments):
        raise ValueError("two target marginal moment triples")
    target = [tuple(slot) + (-1, F(0)) for slot in target_moments]
    initial_own = [("constant", actual_memory[2 * j + 1]) if actual_memory[2 * j] else None for j in range(2)]
    actual, totals = [], []
    for action in range(3):
        after = _own_step(initial_own, action, ("constant", current_payload))
        totals.append(_expected_loss(after, target, payload_mean, payload_second) + _symbol_cost(initial_own, action))
        actual.append(after)
    for index, (event, baseline_action) in enumerate(zip(modeled_future_events, baseline_future_actions)):
        target = _target_step(target, event, index)
        for candidate in range(3):
            before = actual[candidate]
            after = _own_step(before, baseline_action, ("payload", index))
            step_cost = _expected_loss(after, target, payload_mean, payload_second) + _symbol_cost(before, baseline_action)
            totals[candidate] += discount ** (index + 1) * step_cost
            actual[candidate] = after
    return tuple(totals)
