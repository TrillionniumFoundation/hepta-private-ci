"""Pinned frozen generator with the operation shapes of actual single-input rollout."""

import hashlib
import importlib.util
from pathlib import Path

import numpy as np

MODEL_SHA = "fa688d20e359122d236275f44f74b67e4ad4d9846a65c66287c9fcda5ce4c921"
FIT_SHA = "4bbbabf3e97983bdae624cbda18b99cb8aa8200c5aed49ef767a649340d26905"
ROUTES = ("", "T", "TI", "I", "IT")
BASE, TEXT, IMAGE, FEE, ETA = 5792, 3200, 4928, 0.000005, 2.0
WORK = {"enumerated_input_rows": 0, "enumerator_generator_macs": 0,
        "enumerated_controller_feature_rows": 0, "enumerator_controller_macs": 0}


def load_pinned(root):
    modules = []
    for name, expected in (("numpy_model", MODEL_SHA), ("fit_policy", FIT_SHA)):
        path = Path(root) / "source" / (name + ".py")
        if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
            raise ValueError("Frozen source mismatch: " + name)
        spec = importlib.util.spec_from_file_location("frozen_" + name, path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        modules.append(module)
    return tuple(modules)


def normalized(probabilities):
    result = probabilities.astype(np.float64)
    result /= result.sum()
    if not np.isfinite(result).all() or (result <= 0).any():
        raise ValueError("Invalid sampling PMF")
    return result


def build_tree(model, weights, inputs):
    """Only visible inputs enter this exact finite enumeration; no targets."""
    rows = []
    for x in inputs:
        h, logits, image_logits = model._draft(weights, np.asarray(x, np.float32)[None, :])
        h, logits, image_logits = h[0], logits[0], image_logits[0]
        image0, original_p = model._sigmoid(image_logits), model._softmax(logits)
        context0 = [model._context(h, i, image0) for i in range(10)]
        root = np.stack([np.concatenate((c, original_p)) for c in context0])
        text_logits = [logits + model._refine(weights, "text_refiner", c) for c in context0]
        text_p = [model._softmax(v) for v in text_logits]
        image_i = np.stack([model._sigmoid(image_logits + model._refine(weights, "image_refiner", c))
                            for c in context0])
        after_t = np.stack([np.stack([np.concatenate((context0[j], text_p[i]))
                                     for j in range(10)]) for i in range(10)])
        context_i = [model._context(h, i, image_i[i]) for i in range(10)]
        after_i = np.stack([np.concatenate((c, original_p)) for c in context_i])
        p_it = np.stack([normalized(model._softmax(logits + model._refine(weights, "text_refiner", c)))
                         for c in context_i])
        rows.append({"features_root": root, "features_after_t": after_t,
                     "features_after_i": after_i, "p0": normalized(original_p),
                     "p_t": np.stack([normalized(p) for p in text_p]), "p_it": p_it,
                     "image0": image0, "image_i": image_i})
    result = {name: np.stack([row[name] for row in rows]) for name in rows[0]}
    n = len(inputs)
    result["image_ti"] = np.broadcast_to(result["image_i"][:, None], (n, 10, 10, 64))
    WORK["enumerated_input_rows"] += n
    WORK["enumerator_generator_macs"] += n * (BASE + 20 * TEXT + 10 * IMAGE)
    return result


def head_values(head, features):
    """Use the same one-feature @ head shape as original rollout."""
    weight, bias = np.asarray(head["weight"]), np.asarray(head["bias"])
    result = np.empty(features.shape[:-1] + (weight.shape[-1],), np.float64)
    for index in np.ndindex(features.shape[:-1]):
        row = features[index]
        token = int(row[16:26].argmax())
        result[index] = row @ weight[token] + bias[token]
    rows = int(np.prod(features.shape[:-1]))
    WORK["enumerated_controller_feature_rows"] += rows
    WORK["enumerator_controller_macs"] += rows * features.shape[-1] * weight.shape[-1]
    return result


def choices(policy, tree):
    margin = float(policy["margin"])
    root = head_values(policy["root"], tree["features_root"])
    best = root.argmax(-1)
    selected = np.where(np.max(root, -1) > margin, best + 1, 0)
    after_t = head_values(policy["after_t"], tree["features_after_t"])[..., 0] > margin
    after_i = head_values(policy["after_i"], tree["features_after_i"])[..., 0] > margin
    return selected, after_t, after_i


def child_choices(policy, tree):
    return (head_values(policy["after_t"], tree["features_after_t"])[..., 0] > policy["margin"],
            head_values(policy["after_i"], tree["features_after_i"])[..., 0] > policy["margin"])


def laws(tree, policy=None, route=None):
    if (policy is None) == (route is None):
        raise ValueError("Exactly one policy or fixed route required")
    p0, pt, pit = tree["p0"], tree["p_t"], tree["p_it"]
    if route is not None:
        if route not in ROUTES:
            raise ValueError("Invalid fixed route")
        mass = {"": p0, "T": p0[..., None] * pt, "TI": p0[..., None] * pt,
                "I": p0, "IT": p0[..., None] * pit}
        return {route: (mass[route], BASE + TEXT * ("T" in route) + IMAGE * ("I" in route))}
    root, do_i, do_t = choices(policy, tree)
    first_t, first_i = p0[..., None] * (root == 1)[..., None] * pt, p0 * (root == 2)
    cost = BASE + 2 * policy["width"]
    return {"": (p0 * (root == 0), cost),
            "T": (first_t * ~do_i, cost + TEXT + policy["width"]),
            "TI": (first_t * do_i, cost + TEXT + policy["width"] + IMAGE),
            "I": (first_i * ~do_t, cost + IMAGE + policy["width"]),
            "IT": ((first_i * do_t)[..., None] * pit, cost + IMAGE + policy["width"] + TEXT)}


def score(tree, rewards, policy=None, route=None):
    """Outcome scoring is separate from all visible-state decisions above."""
    q = {"": rewards["q0"], "T": rewards["q0"][:, None, :], "TI": rewards["q_ti"],
         "I": rewards["q_i"], "IT": rewards["q_it"]}
    n = len(tree["p0"])
    moment, utility, quality, macs, mass_total = [np.zeros(n) for _ in range(5)]
    route_mass = np.zeros((n, 5))
    for name, (mass, cost) in laws(tree, policy, route).items():
        axes = tuple(range(1, mass.ndim))
        if cost > 18000:
            raise ValueError("Hard MAC budget exceeded")
        probability = mass.sum(axes)
        net = q[name] - FEE * cost
        moment += (mass * np.exp(-ETA * net)).sum(axes)
        utility += (mass * net).sum(axes)
        quality += (mass * q[name]).sum(axes)
        macs += cost * probability
        mass_total += probability
        route_mass[:, ROUTES.index(name)] = probability
    if not np.allclose(mass_total, 1.0, atol=1e-12, rtol=0.0):
        raise ValueError("Finite law lost probability mass")
    return {"moment": moment, "conditional_ce": -np.log(moment) / ETA,
            "utility": utility, "quality": quality, "macs": macs, "route_mass": route_mass}


def global_ce(moments):
    return -np.log(np.mean(moments, axis=-1)) / ETA
