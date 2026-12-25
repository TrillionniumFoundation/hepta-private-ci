from collections import defaultdict
from fractions import Fraction
import hashlib
import itertools
import math

import numpy as np

from search import integer_words
from ray_math import action_events, meets_budget, policy_distribution, pooled, replace_distribution


def norm_limit(parameters, radius, bits=80):
    words = [Fraction(float(value)) for value in parameters.ravel()]
    squared = sum((value ** 2 for value in words), Fraction())
    assert squared <= radius ** 2
    bias_sum = sum((Fraction(float(value)) for value in parameters[:, 48]), Fraction())
    discriminant = bias_sum ** 2 + 3 * (radius ** 2 - squared)
    lower_root = Fraction(math.isqrt((discriminant.numerator << (2 * bits)) // discriminant.denominator), 1 << bits)
    limit = max(Fraction(), (bias_sum + lower_root) / 3) * (1 - Fraction(1, 1 << 40))
    assert squared - 2 * bias_sum * limit + 3 * limit ** 2 <= radius ** 2
    return limit


def compile_events(cases, base, limit, counts):
    parameter_words, parameter_power = integer_words(base)
    events, initial_actions = [], []
    for world_index, case in enumerate(cases):
        assert np.all(case["features"][:, 48] == 1.0)
        feature_words, feature_power = integer_words(case["features"])
        products = feature_words @ parameter_words.T
        denominator = 1 << (parameter_power + feature_power)
        selected = bytearray(len(case["keys"]))
        for position, (scores, mask, numerators) in enumerate(zip(case["scores"], case["masks"], products, strict=True)):
            fixed = max((action for action in (0, 4, 5) if mask[action]), key=lambda action: (scores[action], -action))
            lines = [(Fraction(), Fraction(float(scores[fixed])), fixed)]
            for action in (1, 2, 3):
                if mask[action]:
                    intercept = Fraction(float(scores[action])) + Fraction(int(numerators[action - 1]), denominator)
                    lines.append((-limit, intercept, action))
            initial, changes = action_events(lines)
            selected[position] = initial
            events.extend((point, world_index, position, exact, after) for point, exact, after in changes)
            counts["compiled_states"] += 1
        initial_actions.append(selected)
    events.sort()
    counts["state_switch_events"] += len(events)
    return events, initial_actions


def sweep(cases, base, limit, baselines, reference, counts):
    events, actions = compile_events(cases, base, limit, counts)
    distributions = [policy_distribution(case, action) for case, action in zip(cases, actions, strict=True)]
    pool, calls = pooled(distributions)
    metrics = reference["summary"].metrics(pool, calls, reference["eta"])
    original_calls = calls
    chosen, theoretical = {}, None
    curve = hashlib.sha256()

    def consider(position, kind, lower=None, upper=None):
        nonlocal theoretical
        counts["evaluated_" + kind] += 1
        curve.update((str(position) + ":" + kind + ":" + str(metrics["J"]) + "\n").encode())
        current = {"position": position, "kind": kind, "metrics": metrics.copy(), "lower": lower, "upper": upper}
        if theoretical is None or (metrics["J"], -position) > (theoretical["metrics"]["J"], -theoretical["position"]):
            theoretical = current
        if kind == "internal_point":
            return
        rules = {"maximum_NDU": True, "E6_budgets": meets_budget(metrics, baselines["e6"]),
                 "zero159_budgets": meets_budget(metrics, baselines["zero159"])}
        rules["both_budgets"] = rules["E6_budgets"] and rules["zero159_budgets"]
        for rule, permitted in rules.items():
            previous = chosen.get(rule)
            if permitted and (previous is None or (metrics["J"], -position) > (previous["metrics"]["J"], -previous["position"])):
                chosen[rule] = dict(current, actions=b"".join(bytes(value) for value in actions))

    def apply(group, exact_point):
        nonlocal calls, metrics
        previous_calls, affected = calls, set()
        for _, world_index, position, exact, after in group:
            selected = exact if exact_point else after
            if actions[world_index][position] != selected:
                if position in distributions[world_index]["reachable"]:
                    affected.add(world_index)
                actions[world_index][position] = selected
        for world_index in sorted(affected):
            replacement = policy_distribution(cases[world_index], actions[world_index])
            previous = distributions[world_index]
            replace_distribution(pool, previous, replacement, len(cases))
            calls += (replacement["calls"] - previous["calls"]) / len(cases)
            distributions[world_index] = replacement
            counts["affected_world_recomputations"] += 1
        assert calls <= previous_calls
        counts["monotone_call_checks"] += 1
        if affected:
            metrics = reference["summary"].metrics(pool, calls, reference["eta"])

    consider(Fraction(), "endpoint")
    previous_point = Fraction()
    for point, group in itertools.groupby(events, key=lambda event: event[0]):
        changes = list(group)
        if previous_point < point:
            consider((previous_point + point) / 2, "open_cell", previous_point, point)
        apply(changes, True)
        consider(point, "endpoint" if point in (0, 1) else "internal_point")
        apply(changes, False)
        previous_point = point
    if previous_point < 1:
        consider((previous_point + 1) / 2, "open_cell", previous_point, Fraction(1))
        consider(Fraction(1), "endpoint")
    return chosen, theoretical, curve.hexdigest(), original_calls, calls
