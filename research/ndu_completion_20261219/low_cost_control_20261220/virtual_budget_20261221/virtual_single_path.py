"""Virtual-coordinate single-path execution with the unchanged physical budget shield.

Only the selected refiner is evaluated. Layer shapes and dense Linear MACs
describe the actual calls; activations, features, sampling and IO are excluded.
No target, terminal reward, enumerated tree or HIA selector is read here.
"""

import numpy as np

from virtual_control import (BudgetUnavailable, FEATURE_BUDGET, FEATURE_UNIT,
                             cost_of_route, legal_actions, state_features)
from frozen_generator import (ACTOR_MACS, BASE_MACS, IMAGE_MACS,
                              ROUTES, TEXT_MACS, sigmoid, softmax)


ORIGINAL_ACTOR_MACS = 1536


def rollout(generator, inputs, actor, arm, rng, greedy=True, static_route=None, *, budget):
    """Execute one text/image path and return its payload, decisions and ledger.

    ``actor`` is (weight[96,3], bias[3]) for confidence/state/blind, or None for
    original/static execution. Greedy applies only to actor choices; text is
    always sampled. Static schedules make no actor calls and pay no actor MACs.
    """
    if type(budget) is not int or budget < 0:
        raise ValueError("Expected a nonnegative integer budget")
    if not greedy:
        raise ValueError("This diagnostic freezes greedy actor choices")
    actor_macs = ORIGINAL_ACTOR_MACS if arm == "original" else ACTOR_MACS
    required = cost_of_route(static_route) if static_route is not None else BASE_MACS + actor_macs
    if required > budget:
        raise BudgetUnavailable("Complete draft/static route cannot fit; no Linear call executed")
    x = np.asarray(inputs, dtype=np.float64)
    if (x.shape != (1, 128) or not np.isfinite(x).all()
            or np.any((x < 0) | (x > 1)) or not np.isin(x[:, 64:], [0, 1]).all()):
        raise ValueError("Expected one finite observed pixel/visibility row [1,128]")
    if arm not in ("confidence", "state", "blind", "original"):
        raise ValueError("Unknown actor arm")
    if static_route is not None and static_route not in ROUTES:
        raise ValueError("Unknown static route")
    if static_route is None and arm != "original":
        if actor is None or len(actor) != 2:
            raise ValueError("The low-cost actor requires weight and bias")
        weight, bias = (np.asarray(value, dtype=np.float64) for value in actor)
        if (weight.shape != (96, 3) or bias.shape != (3,)
                or not np.isfinite(weight).all() or not np.isfinite(bias).all()):
            raise ValueError("Expected finite actor weight[96,3] and bias[3]")
    calls, trace, samples = [], [], []

    def linear(name, value):
        matrix = generator.weights[name + ".weight"]
        if value.shape != (1, matrix.shape[1]):
            raise ValueError("A neural Linear call must execute one row")
        output = generator.linear(name, value)
        if output.shape != (1, matrix.shape[0]) or not np.isfinite(output).all():
            raise FloatingPointError("Invalid Linear output")
        calls.append(dict(layer=name, input_shape=list(value.shape),
                          weight_shape=list(matrix.shape), weight_layout="out_in",
                          output_shape=list(output.shape), macs=int(matrix.size)))
        return output

    def mlp(name, value):
        return linear(name + ".2", np.tanh(linear(name + ".0", value)))

    def sample(probabilities, kind):
        p = np.asarray(probabilities).reshape(-1)
        if (not np.isfinite(p).all() or np.any(p < 0)
                or abs(float(p.sum()) - 1) > 2e-14):
            raise FloatingPointError("Invalid categorical law")
        selected = int(rng.choice(len(p), p=p))
        if not 0 <= selected < len(p) or p[selected] <= 0:
            raise RuntimeError("RNG returned an impossible categorical result")
        samples.append(dict(kind=kind, selected=selected, probability=float(p[selected])))
        return selected

    h = np.tanh(mlp("encoder", x))
    text_logits, image_logits = linear("text_head", h), linear("image_head", h)
    token = sample(softmax(text_logits), "initial_text")
    used, spent, route = (False, False), BASE_MACS, ""
    static_steps = list(static_route) if static_route is not None else None
    while not all(used):
        context = np.concatenate((h, np.eye(10)[[token]], sigmoid(image_logits)), axis=-1)
        before, current_token = spent, token
        if static_steps is None:
            legal = legal_actions(used, spent, actor_macs, budget)
            features = state_features(context, softmax(text_logits), np.array([token]),
                                      used, spent, actor_macs, budget)
            if arm == "original":
                logits = mlp("actor", features[:, :93])
            else:
                if arm != "confidence":
                    features[:, 93:] = 0
                if arm == "blind":
                    features[:, :90] = 0
                logits = features @ weight + bias
                calls.append(dict(layer="linear_actor", input_shape=list(features.shape),
                                  weight_shape=list(weight.shape), weight_layout="in_out",
                                  output_shape=list(logits.shape), macs=int(weight.size)))
                if not np.isfinite(logits).all():
                    raise FloatingPointError("Invalid actor output")
            probabilities = softmax(np.where(legal, logits, -np.inf))[0]
            action = int(np.argmax(probabilities)) if greedy else sample(probabilities, "actor")
            if not legal[action]:
                raise RuntimeError("Actor selected an infeasible action")
            spent += actor_macs
            trace.append(dict(token=current_token, action=action, legal=legal,
                              probabilities=probabilities.tolist(), spent_before=before,
                              spent_after_decision=spent, actor_macs=actor_macs,
                              used_before=list(used), remaining_units=float(features[0, 92]),
                              physical_remaining_units=(budget - before) / FEATURE_UNIT))
        else:
            action = 0 if not static_steps else {"T": 1, "I": 2}[static_steps.pop(0)]
            if spent + (0, TEXT_MACS, IMAGE_MACS)[action] > budget:
                raise RuntimeError("Static route exceeds budget")
            trace.append(dict(token=current_token, action=action, spent_before=before,
                              spent_after_decision=spent, actor_macs=0, used_before=list(used)))
        if action == 0:
            break
        if action == 1:
            text_logits = text_logits + mlp("text_refiner", context)
            token = sample(softmax(text_logits), "refined_text")
            used, spent, route = (True, used[1]), spent + TEXT_MACS, route + "T"
        else:
            image_logits = image_logits + mlp("image_refiner", context)
            used, spent, route = (used[0], True), spent + IMAGE_MACS, route + "I"
    image = sigmoid(image_logits)[0]
    measured = sum(call["macs"] for call in calls)
    if (measured != spent or spent > budget or not np.isfinite(image).all()
            or np.any((image < 0) | (image > 1))):
        raise RuntimeError("Executed layer ledger or terminal payload is invalid")
    return dict(token=token, image=image, route=route, spent=spent, macs=spent, budget=budget,
                trace=trace, linear_calls=calls, samples=samples, forced_stop=all(used),
                measured_macs=measured, actor_arm=arm, feature_budget=FEATURE_BUDGET,
                additional_dispatch_linear_macs=0,
                mode="static" if static_steps is not None else ("greedy_actor" if greedy else "stochastic"))
