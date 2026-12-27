"""Exact finite-law training of the F64 digits generator and soft controller.

This profile updates the 14,180 used generator parameters and 4,040 control
parameters. Its stochastic policy is also executed stochastically at inference.
"""

import numpy as np

from reverse_array import Array, concatenate


ETA = 2.0
FEE = 5e-6
TEMPERATURE = 0.05
BUDGET = 18000
COSTS = {"STOP": 5992, "T": 9292, "TI": 14220, "I": 11020, "IT": 14220}
LAYER_SHAPES = {
    "encoder.0": (32, 128), "encoder.2": (16, 32),
    "text_head": (10, 16), "image_head": (64, 16),
    "text_refiner.0": (32, 90), "text_refiner.2": (10, 32),
    "image_refiner.0": (32, 90), "image_refiner.2": (64, 32),
}


def initial_parameters(weights, policy):
    parameters = {}
    for name, shape in LAYER_SHAPES.items():
        for suffix, expected in (("weight", shape), ("bias", (shape[0],))):
            key = name + "." + suffix
            value = np.asarray(weights[key], np.float64)
            if value.shape != expected or not np.isfinite(value).all():
                raise ValueError("Invalid generator parameter: " + key)
            parameters["g/" + key] = value.copy()
    if policy["width"] != 100 or not np.isfinite(policy["margin"]):
        raise ValueError("Expected the registered width100 policy")
    for name, outputs in (("root", 2), ("after_t", 1), ("after_i", 1)):
        for suffix, expected in (("weight", (10, 100, outputs)), ("bias", (10, outputs))):
            value = np.asarray(policy[name][suffix], np.float64)
            if value.shape != expected or not np.isfinite(value).all():
                raise ValueError("Invalid controller parameter: " + name + "." + suffix)
            parameters["p/" + name + "." + suffix] = value.copy()
    return parameters


def parameter_nodes(parameters, derivatives):
    expected = {}
    for name, shape in LAYER_SHAPES.items():
        expected["g/" + name + ".weight"] = shape
        expected["g/" + name + ".bias"] = (shape[0],)
    for name, outputs in (("root", 2), ("after_t", 1), ("after_i", 1)):
        expected["p/" + name + ".weight"] = (10, 100, outputs)
        expected["p/" + name + ".bias"] = (10, outputs)
    if set(parameters) != set(expected):
        raise ValueError("Missing or extra joint-model parameter keys")
    result = {}
    for key, shape in expected.items():
        value = np.asarray(parameters[key])
        if value.dtype != np.float64 or value.shape != shape or not np.isfinite(value).all():
            raise ValueError("Invalid F64 joint-model parameter: " + key)
        result[key] = Array(value, requires_grad=derivatives)
    return result


def forward_graph(nodes, observed_inputs, margin, temperature=TEMPERATURE):
    """Build states and action probabilities using observed inputs only."""
    inputs = np.asarray(observed_inputs, np.float32)
    if (inputs.ndim != 2 or inputs.shape[1] != 128 or len(inputs) == 0
            or not np.isfinite(inputs).all()):
        raise ValueError("Expected finite nonempty observed inputs [N,128]")
    if not np.isfinite(margin) or not np.isfinite(temperature) or temperature <= 0:
        raise ValueError("Invalid soft-policy margin/temperature")
    n = len(inputs)

    def linear(name, value):
        return value.linear(nodes["g/" + name + ".weight"], nodes["g/" + name + ".bias"])

    def refine(name, value):
        return linear(name + ".2", linear(name + ".0", value).tanh())

    h = linear("encoder.2", linear("encoder.0", Array(inputs)).tanh()).tanh()
    tl, il = linear("text_head", h), linear("image_head", h)
    p0, image0 = tl.softmax(), il.sigmoid()
    h10 = h.reshape((n, 1, 16)).broadcast((n, 10, 16))
    onehot = Array(np.broadcast_to(np.eye(10), (n, 10, 10)))
    root_context = concatenate((h10, onehot, image0.reshape((n, 1, 64)).broadcast((n, 10, 64))))
    pt = (tl.reshape((n, 1, 10)) + refine("text_refiner", root_context)).softmax()
    image_i = (il.reshape((n, 1, 64)) + refine("image_refiner", root_context)).sigmoid()
    after_i_context = concatenate((h10, onehot, image_i))
    pit = (tl.reshape((n, 1, 10)) + refine("text_refiner", after_i_context)).softmax()
    p0_features = p0.reshape((n, 1, 10)).broadcast((n, 10, 10))
    features_root = concatenate((root_context, p0_features))
    features_i = concatenate((after_i_context, p0_features))
    features_t = concatenate((root_context.reshape((n, 1, 10, 90)).broadcast((n, 10, 10, 90)),
                              pt.reshape((n, 10, 1, 10)).broadcast((n, 10, 10, 10))))

    def head(name, features):
        return features.banked(nodes["p/" + name + ".weight"], nodes["p/" + name + ".bias"])

    root_scores = head("root", features_root)
    root_logits = concatenate((np.zeros((n, 10, 1)), (root_scores - margin) * (1.0 / temperature)))
    root_actions = root_logits.softmax()
    continue_t = ((head("after_t", features_t).last(0) - margin) * (1.0 / temperature)).sigmoid()
    continue_i = ((head("after_i", features_i).last(0) - margin) * (1.0 / temperature)).sigmoid()
    return {
        "h": h, "text_logits": tl, "image_logits": il,
        "p0": p0, "p_t": pt, "p_it": pit, "image0": image0, "image_i": image_i,
        "features_root": features_root, "features_after_t": features_t, "features_after_i": features_i,
        "root_actions": root_actions, "continue_t": continue_t, "continue_i": continue_i,
    }


def terminal_law(graph):
    """The 10+100+100+10+100 complete terminal outcomes and actual path costs."""
    p0, pt, pit = graph["p0"], graph["p_t"], graph["p_it"]
    root, ct, ci = graph["root_actions"], graph["continue_t"], graph["continue_i"]
    n = len(p0.value)
    text_prefix = (p0 * root.last(1)).reshape((n, 10, 1)) * pt
    image_prefix = p0 * root.last(2)
    return {
        "STOP": p0 * root.last(0),
        "T": text_prefix * (1.0 - ct), "TI": text_prefix * ct,
        "I": image_prefix * (1.0 - ci),
        "IT": (image_prefix * ci).reshape((n, 10, 1)) * pit,
    }


def offline_quality(graph, target, label):
    """Training/scoring only: the inference graph never receives targets."""
    target, label = np.asarray(target, np.float64), np.asarray(label)
    n = len(graph["p0"].value)
    if (target.shape != (n, 64) or label.shape != (n,)
            or not np.isfinite(target).all() or ((target < 0) | (target > 1)).any()
            or not np.issubdtype(label.dtype, np.integer) or not np.isin(label, np.arange(10)).all()):
        raise ValueError("Invalid target images/digit labels")
    weight = 1.0 + 3.0 * target
    weight /= weight.sum(axis=-1, keepdims=True)
    d0, di = graph["image0"] - target, graph["image_i"] - target[:, None, :]
    mse0 = (d0 * d0 * weight).sum(axis=-1)
    msei = (di * di * weight[:, None, :]).sum(axis=-1)
    correct = (np.arange(10)[None, :] == label[:, None]).astype(np.float64)
    q0 = (1.0 - mse0.reshape((n, 1))) * correct
    qi = (1.0 - msei) * correct
    return {"STOP": q0, "I": qi,
            "T": q0.reshape((n, 1, 10)).broadcast((n, 10, 10)),
            "TI": qi.reshape((n, 1, 10)).broadcast((n, 10, 10)),
            "IT": (1.0 - msei.reshape((n, 10, 1))) * correct[:, None, :]}


def batch_objective(parameters, inputs, target, label, margin, objective="moment",
                    derivatives=True, detach_law=False):
    if objective not in ("moment", "negative_net"):
        raise ValueError("Objective must be moment or negative_net")
    nodes = parameter_nodes(parameters, derivatives)
    graph = forward_graph(nodes, inputs, margin)
    law, quality = terminal_law(graph), offline_quality(graph, target, label)
    n = len(inputs)
    totals = {key: Array(np.zeros(n)) for key in ("moment", "quality", "macs", "mass")}
    for route, probability in law.items():
        if detach_law:
            probability = probability.detached()
        reward = quality[route] - FEE * COSTS[route]
        axes = tuple(range(1, probability.value.ndim))
        totals["moment"] = totals["moment"] + (probability * (-ETA * reward).exp()).sum(axis=axes)
        totals["quality"] = totals["quality"] + (probability * quality[route]).sum(axis=axes)
        totals["macs"] = totals["macs"] + (probability * COSTS[route]).sum(axis=axes)
        totals["mass"] = totals["mass"] + probability.sum(axis=axes)
    totals["net"] = totals["quality"] - FEE * totals["macs"]
    loss = (totals["moment"] if objective == "moment" else -totals["net"]).sum() * (1.0 / n)
    if not np.isfinite(loss.value):
        raise FloatingPointError("Nonfinite joint-model objective")
    if np.max(np.abs(totals["mass"].value - 1.0)) > 2e-12:
        raise ArithmeticError("Complete terminal law is not normalized")
    if derivatives:
        loss.backward()
    gradient = None if not derivatives else {
        key: np.zeros_like(node.value) if node.grad is None else node.grad.copy()
        for key, node in nodes.items()}
    return float(loss.value), gradient, {key: value.value.copy() for key, value in totals.items()}
