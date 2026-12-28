"""Independent scalar law, rational budget recursion, and integer Bayes oracle.

No compiled transition/event/alpha table is used by scalar_step or root_values.
"""
from fractions import Fraction
import math

import numpy as np

from artifact import Q


def scalar_step(prior, action, observation):
    rate = .5 + (.1, 1.)[action]
    stationary = .5 / rate
    prediction = stationary + (prior - stationary) * math.exp(-rate * (.4, .8)[action])
    likelihood0, likelihood1 = ((.85, .2), (.15, .8))[observation]
    mass = (1 - prediction) * likelihood0 + prediction * likelihood1
    return prediction * likelihood1 / mass, mass


def endpoint(prior, action):
    rate = .5 + (.1, 1.)[action]
    stationary = .5 / rate
    return stationary + (prior - stationary) * math.exp(-rate * (.4, .8)[action])


def root_values(prior, costs, remaining, horizon):
    if remaining < 0:
        return [None, None, None]
    if horizon == 0:
        return [0., None, None]
    roots = [0.]
    for action in range(2):
        if costs[action] > remaining:
            roots.append(None)
            continue
        future = 0.
        for observation in range(2):
            next_prior, probability = scalar_step(prior, action, observation)
            possible = root_values(next_prior, costs, remaining - costs[action], horizon - 1)
            future += probability * max(v for v in possible if v is not None)
        gross0, gross1 = ((.02, .35), (0., 1.25))[action]
        roots.append((1 - prior) * gross0 + prior * gross1 - float(costs[action])
            + math.exp(-.1 * (.4, .8)[action]) * future)
    return roots


def run_episode(episode, costs, denominator):
    posterior = episode["prior_q24"] / Q
    spent = Fraction(0)
    budget = Fraction(episode["budget_q24"], Q)
    records = []
    for t, (raw, price) in enumerate(zip(episode["raw_q24"], episode["price_profile"])):
        action, observation = raw[0] // Q, raw[1] // Q
        posterior, _ = scalar_step(posterior, action, observation)
        last_cost = costs[price][action]
        spent += last_cost
        remaining = budget - spent
        roots = root_values(posterior, costs[price], remaining, min(3, 64 - t - 1))
        scaled = [0.] + [-2. if v is None else v / 4 for v in roots[1:]]
        feature = [posterior, endpoint(posterior, 0), endpoint(posterior, 1),
                   scaled[1], scaled[2], max(scaled), float(last_cost) / 4, float(remaining) / 256, 0.]
        q = [int(round(v * Q)) for v in feature]
        action_q = max(range(3), key=lambda a: q[(8, 3, 4)[a]])
        exact_units = spent * denominator
        assert exact_units.denominator == 1
        records.append(dict(posterior=posterior, spent_units=exact_units.numerator,
            roots=roots, feasible=[v is not None for v in roots], features=feature,
            feature_q24=q, selected_action=action_q))
    return records


def integer_bayes(ready, action, observation, event_weights_q24):
    weight = event_weights_q24[action, observation]
    j0 = ((Q - ready) * int(weight[0, 0]) + ready * int(weight[1, 0]) + Q // 2) // Q
    j1 = ((Q - ready) * int(weight[0, 1]) + ready * int(weight[1, 1]) + Q // 2) // Q
    denominator = j0 + j1
    return (2 * Q * j1 + denominator) // (2 * denominator)


def observation_aliasing_bound(costs):
    """All 64 equiprotocol paths; probabilities come from the declared physical law."""
    groups = {0: [], 1: []}
    for bits in range(64):
        prior, probability = .5, 1.
        observations = [(bits >> (5 - t)) & 1 for t in range(6)]
        for observation in observations:
            prior, mass = scalar_step(prior, 0, observation)
            probability *= mass
        roots = root_values(prior, costs, Fraction(8) - 6 * costs[0], 3)
        groups[observations[-1]].append((probability, prior, roots, observations))
    result, brier, control = [], 0., 0.
    for observation, paths in groups.items():
        mass = sum(p[0] for p in paths)
        mean = sum(p[0] * p[1] for p in paths) / mass
        variance = sum(p[0] * (p[1] - mean) ** 2 for p in paths)
        best_history = sum(prob * max(values) for prob, _, values, _ in paths)
        latest_only = max(sum(prob * values[a] for prob, _, values, _ in paths) for a in range(3))
        gap = best_history - latest_only
        brier += variance
        control += gap
        low, high = min(paths, key=lambda p: p[1]), max(paths, key=lambda p: p[1])
        result.append(dict(last_observation=observation, probability=mass,
            conditional_posterior_mean=mean, unconditional_brier_excess=variance,
            unconditional_control_gap=gap, minimum_posterior=low[1], maximum_posterior=high[1],
            minimum_history=low[3], maximum_history=high[3]))
    return dict(histories=64, length=6, prior=.5, action="hold", episode_budget=8,
        probability_sum=sum(p["probability"] for p in result), groups=result,
        brier_excess_lower_bound=brier, conditional_value_gap=control,
        statement="For any estimator using only the last identical raw event and known step, Bayes squared-error excess is at least E[Var(p_ready | last observation)]. Full histories attain zero excess against their exact conditional posterior.")
