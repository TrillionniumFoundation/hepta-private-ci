"""Partially evaluate a fixed blind greedy controller into a static schedule.

This is finite-state policy specialization, not machine-code compilation. It
does not apply to content-aware actors or stochastic action selection.
"""

import numpy as np

from frozen_generator import ACTOR_MACS, BASE_MACS, BUDGET, IMAGE_MACS, TEXT_MACS, softmax


def compile_blind_greedy(actor):
    """Compile all three decision states before seeing any generation input.

    The protocol has two single-use refiners, constant costs, a fixed budget,
    no actor RNG in greedy mode, and a blind mask retaining only flags 90:93.
    Admission and computation match the existing single-row F64 actor path.
    """
    weight, bias = (np.asarray(value, dtype=np.float64) for value in actor)
    if (weight.shape != (96, 3) or bias.shape != (3,) or
            not np.isfinite(weight).all() or not np.isfinite(bias).all()):
        raise ValueError("Expected finite weight[96,3] and bias[3]")
    if (ACTOR_MACS, BASE_MACS, BUDGET, TEXT_MACS, IMAGE_MACS) != (288, 5792, 18000, 3200, 4928):
        raise ValueError("Compiler is bound to the fixed two-refiner cost protocol")
    states = (("root", (False, False), BASE_MACS),
              ("after_T", (True, False), BASE_MACS + ACTOR_MACS + TEXT_MACS),
              ("after_I", (False, True), BASE_MACS + ACTOR_MACS + IMAGE_MACS))
    table = {}
    for name, used, spent in states:
        features = np.zeros((1, 96), dtype=np.float64)
        features[0, 90:93] = [*used, (BUDGET - spent) / BUDGET]
        legal = [True,
                 not used[0] and spent + ACTOR_MACS + TEXT_MACS +
                 (0 if used[1] else ACTOR_MACS) <= BUDGET,
                 not used[1] and spent + ACTOR_MACS + IMAGE_MACS +
                 (0 if used[0] else ACTOR_MACS) <= BUDGET]
        logits = features @ weight + bias
        if not np.isfinite(logits).all():
            raise FloatingPointError("Actor logits overflow")
        probabilities = softmax(np.where(legal, logits, -np.inf))[0]
        action = int(np.argmax(probabilities))
        table[name] = dict(used=list(used), spent=spent, features=features[0].tolist(),
                           legal=legal, probabilities=probabilities.tolist(), action=action)
    state, route, decisions = "root", "", []
    while True:
        node = table[state]
        action = node["action"]
        decisions.append(dict(state=state, action=action))
        if action == 0:
            break
        route += {1: "T", 2: "I"}[action]
        if len(route) == 2:
            break
        state = "after_" + route
    static = BASE_MACS + TEXT_MACS * int("T" in route) + IMAGE_MACS * int("I" in route)
    savings = len(decisions) * ACTOR_MACS
    return dict(schema="hepta.ndu.blind-greedy-specialization.v2", route=route,
                states=table, decisions=decisions, original_macs=static + len(decisions) * ACTOR_MACS,
                static_macs=static, saved_macs=savings, per_execution_saved_macs=savings,
                compile_macs=len(states) * ACTOR_MACS, compile_actor_evaluations=len(states),
                minimum_reuses_for_positive_net_macs=len(states) * ACTOR_MACS // savings + 1,
                generator_input_read=False, targets_read=False,
                applicability="Only blind, greedy, fixed budget/cost, two single-use refiners",
                deployment="Execute the compiled static schedule; do not reevaluate budget flags after removing actor cost")
