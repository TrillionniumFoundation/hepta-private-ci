"""Target-blind single-path execution for the declared F64 soft-policy profile."""

import numpy as np

from joint_model import BUDGET, TEMPERATURE


def rollout(parameters, observed_input, margin, rng, reference_model):
    """Execute sampled refiners with the independently pinned NumPy primitives.

    Observed inputs retain the original F32 boundary; weights and subsequent
    operations use the new F64 profile. No target is accepted by this function.
    """
    x = np.asarray(observed_input, np.float32)
    if x.shape == (128,):
        x = x[None, :]
    if x.shape != (1, 128) or not np.isfinite(x).all() or not np.isfinite(margin):
        raise ValueError("Expected one finite observed input and finite margin")
    model = reference_model
    weights = {key[2:]: value for key, value in parameters.items() if key.startswith("g/")}
    h, tl, il = (value[0] for value in model._draft(weights, x))
    probabilities = model._softmax(tl)
    token = int(rng.choice(10, p=probabilities))
    probability = float(probabilities[token])
    spent, route, trace = 5792, "", []
    while len(route) < 2:
        context = model._context(h, token, model._sigmoid(il))
        features = np.concatenate((context, model._softmax(tl)))
        name = {"": "root", "T": "after_t", "I": "after_i"}[route]
        scores = features @ parameters["p/" + name + ".weight"][token] + parameters["p/" + name + ".bias"][token]
        if route == "":
            action_probabilities = model._softmax(np.concatenate(([0.0], (scores - margin) / TEMPERATURE)))
            chosen = int(rng.choice(3, p=action_probabilities))
            action, controller_macs = ("", "T", "I")[chosen], 200
        else:
            continue_probability = float(model._sigmoid((scores[0] - margin) / TEMPERATURE))
            action_probabilities = np.asarray((1.0 - continue_probability, continue_probability))
            chosen = int(rng.choice(2, p=action_probabilities))
            action, controller_macs = ("" if chosen == 0 else ("I" if route == "T" else "T")), 100
        before = spent
        spent += controller_macs
        cost = {"": 0, "T": 3200, "I": 4928}[action]
        reserve = 100 if action and route == "" else 0
        if spent + cost + reserve > BUDGET:
            raise ValueError("Sampled action violates the hard budget and continuation reserve")
        probability *= float(action_probabilities[chosen])
        event = {"token": token, "action": action or "STOP", "spent_before": before,
                 "controller_macs": controller_macs, "scores": scores.tolist(),
                 "action_probabilities": action_probabilities.tolist()}
        if action == "T":
            tl = tl + model._refine(weights, "text_refiner", context)
            probabilities = model._softmax(tl)
            token = int(rng.choice(10, p=probabilities))
            probability *= float(probabilities[token])
            event["next_token"] = token
            event["token_probabilities"] = probabilities.tolist()
        elif action == "I":
            il = il + model._refine(weights, "image_refiner", context)
        trace.append(event)
        spent += cost
        route += action
        if not action:
            break
    return {"route": route or "STOP", "token": token, "image": model._sigmoid(il),
            "macs": spent, "path_probability": probability, "trace": trace}
