"""Declared batch-array F32 shadow and independent finite-path scoring.

Generator features retain raw F32 text probabilities. Only the six sampling
PMFs are cast to F64 and normalized. This is not an HIA or single-path backend.
"""

from contextlib import contextmanager
import math

import numpy as np

import numeric_transfer_bound as bounds


CONDITIONALS = ("initial_token", "root_action", "text_token", "after_text_action",
                "after_image_action", "image_then_text_token")
ROUTES = ("STOP", "T", "TI", "I", "IT")
SIZES = (10, 100, 100, 10, 100)
COSTS = (5992, 9292, 14220, 11020, 14220)
LEAF_COSTS = np.repeat(np.array(COSTS, np.float64), SIZES)
ETA, FEE = 2.0, 5e-6


@contextmanager
def dtype_guard(model):
    """Observe every pinned generator linear/softmax/sigmoid input and output."""
    originals, ledger = {}, {}
    for name in ("_linear", "_softmax", "_sigmoid"):
        original = getattr(model, name)
        originals[name] = original
        ledger[name] = {"calls": 0, "input_dtype": "float32", "output_dtype": "float32"}

        def wrapper(*args, _name=name, _original=original):
            value = args[2] if _name == "_linear" else args[0]
            if np.asarray(value).dtype != np.float32:
                raise TypeError("F32 operator received promoted input: " + _name)
            result = _original(*args)
            if np.asarray(result).dtype != np.float32:
                raise TypeError("F32 operator returned promoted output: " + _name)
            ledger[_name]["calls"] += 1
            return result

        setattr(model, name, wrapper)
    try:
        yield ledger
    finally:
        for name, original in originals.items():
            setattr(model, name, original)


def normalized_pmf(raw):
    values = np.array(raw, dtype=np.float64, copy=True)
    if not np.isfinite(values).all() or (values < 0).any():
        raise ValueError("Invalid conditional probability values")
    mass = values.sum(axis=-1, keepdims=True)
    if (mass <= 0).any():
        raise ValueError("Zero conditional probability mass")
    normalized = values / mass
    return normalized, {"raw_sum_error": float(np.max(np.abs(mass - 1))),
                         "maximum_normalization_change": float(np.max(np.abs(normalized - values)))}


def assemble_profile(tree, root_actions, ct, ci, dtype, ledger):
    one = dtype(1.0)
    raw = (tree["p0"], root_actions, tree["p_t"], np.stack((one - ct, ct), axis=-1),
           np.stack((one - ci, ci), axis=-1), tree["p_it"])
    conditionals, normalization = {}, {}
    for name, value in zip(CONDITIONALS, raw):
        if value.dtype != dtype:
            raise TypeError("Wrong raw conditional dtype: " + name)
        conditionals[name], normalization[name] = normalized_pmf(value)
    features = {key: tree[key] for key in ("features_root", "features_after_t", "features_after_i")}
    expected = {"features_root": tree["p0"][:, None, :],
                "features_after_i": tree["p0"][:, None, :],
                "features_after_t": tree["p_t"][:, :, None, :]}
    for name, value in features.items():
        if value.dtype != dtype or not np.array_equal(value[..., -10:], np.broadcast_to(expected[name], value[..., -10:].shape)):
            raise AssertionError("Visible text features no longer use original raw probabilities")
    images = {name: tree[name] for name in ("image0", "image_i")}
    if any(value.dtype != dtype or not np.isfinite(value).all() or ((value < 0) | (value > 1)).any()
           for value in images.values()):
        raise ValueError("Image values/dtypes violate the declared profile")
    return {"conditionals": conditionals, "normalization": normalization, "images": images,
            "dtype_ledger": ledger, "raw_dtype": np.dtype(dtype).name,
            "feature_probability_source": "Raw profile probability arrays, before F64 sampling normalization"}


def f64_profile(parameters, inputs, margin, joint):
    graph = joint.forward_graph(joint.parameter_nodes(parameters, False), inputs, margin)
    tree = {key: value.value for key, value in graph.items()}
    return assemble_profile(tree, tree["root_actions"], tree["continue_t"], tree["continue_i"],
                            np.float64, {"source": "Frozen R3 forward_graph, unchanged F64 operations"})


def f32_profile(parameters32, inputs, margin, model):
    if any(value.dtype != np.float32 or not np.isfinite(value).all() for value in parameters32.values()):
        raise ValueError("The shadow requires explicitly cast finite F32 parameters")
    generator = {key[2:]: value for key, value in parameters32.items() if key.startswith("g/")}
    margin32, temperature32 = np.float32(margin), np.float32(0.05)
    with dtype_guard(model) as ledger:
        tree = model.build_tree(generator, np.asarray(inputs, np.float32), width=100)
        if any(np.asarray(value).dtype != np.float32 for value in tree.values()):
            raise TypeError("Pinned F32 tree contains a promoted intermediate")

        def head(name, feature):
            weight, bias = parameters32["p/" + name + ".weight"], parameters32["p/" + name + ".bias"]
            scores = np.einsum("...td,tdk->...tk", feature, weight) + bias
            if scores.dtype != np.float32:
                raise TypeError("F32 control head was promoted")
            return scores

        root = head("root", tree["features_root"])
        zero = np.zeros(root.shape[:-1] + (1,), dtype=np.float32)
        root_logits = np.concatenate((zero, (root - margin32) / temperature32), axis=-1)
        root_actions = model._softmax(root_logits)
        ct = model._sigmoid((head("after_t", tree["features_after_t"])[..., 0] - margin32) / temperature32)
        ci = model._sigmoid((head("after_i", tree["features_after_i"])[..., 0] - margin32) / temperature32)
    ledger.update({"control_head_dtype": "float32", "stop_zero_dtype": str(zero.dtype),
                   "margin_dtype": str(margin32.dtype), "margin_value": float(margin32),
                   "temperature_dtype": str(temperature32.dtype), "temperature_value": float(temperature32),
                   "sampling_normalization_dtype": "float64"})
    return assemble_profile(tree, root_actions, ct, ci, np.float32, ledger)


def complete_leaves(profile, target, label):
    """Assemble then independently normalize all320 probabilities per input."""
    p = profile["conditionals"]
    p0, root, pt = p["initial_token"], p["root_action"], p["text_token"]
    ct, ci, pit = p["after_text_action"], p["after_image_action"], p["image_then_text_token"]
    n = len(p0)
    prefix_t = (p0 * root[..., 1])[..., None] * pt
    prefix_i = p0 * root[..., 2]
    laws = (p0 * root[..., 0], prefix_t * ct[..., 0], prefix_t * ct[..., 1],
            prefix_i * ci[..., 0], (prefix_i * ci[..., 1])[..., None] * pit)
    raw_law = np.concatenate([value.reshape(n, -1) for value in laws], axis=-1)
    raw_mass = raw_law.sum(axis=-1)
    probabilities = raw_law / raw_mass[:, None]
    target = np.asarray(target, np.float64)
    if target.shape != (n, 64) or np.asarray(label).shape != (n,):
        raise ValueError("Target shape differs from the fixed input population")
    images = profile["images"]
    weight = 1 + 3 * target
    d0 = np.asarray(images["image0"], np.float64) - target
    di = np.asarray(images["image_i"], np.float64) - target[:, None, :]
    mse0 = (weight * d0 * d0).sum(-1) / weight.sum(-1)
    msei = (weight[:, None, :] * di * di).sum(-1) / weight.sum(-1)[:, None]
    correct = (np.arange(10)[None, :] == np.asarray(label)[:, None]).astype(np.float64)
    q0, qi = (1 - mse0[:, None]) * correct, (1 - msei) * correct
    qualities = (q0, np.broadcast_to(q0[:, None, :], (n, 10, 10)),
                 np.broadcast_to(qi[:, None, :], (n, 10, 10)), qi,
                 (1 - msei[:, :, None]) * correct[:, None, :])
    quality = np.concatenate([value.reshape(n, -1) for value in qualities], axis=-1)
    reward = quality - FEE * LEAF_COSTS
    if probabilities.shape != (n, 320) or quality.shape != (n, 320) or not np.isfinite(reward).all():
        raise AssertionError("Complete law/reward assembly failed")
    moments = (probabilities * np.exp(-ETA * reward)).sum(-1)
    return {"probabilities": probabilities, "quality": quality, "reward": reward, "moment": moments,
            "raw_leaf_mass": raw_mass, "expected_macs": probabilities @ LEAF_COSTS}


def scalar_leaves(profile, row, target, label):
    """Independent scalar loops for qualification, with math.fsum scoring."""
    p = {name: value[row] for name, value in profile["conditionals"].items()}
    im0, imi = profile["images"]["image0"][row], profile["images"]["image_i"][row]
    target = np.asarray(target, np.float64)
    weight = 1 + 3 * target

    def quality(image, token):
        error = math.fsum(float(w) * (float(a) - float(b)) ** 2 for w, a, b in zip(weight, image, target))
        return float(token == label) * (1 - error / math.fsum(weight))

    leaves = {route: [] for route in ROUTES}
    for i in range(10):
        base = float(p["initial_token"][i])
        root = p["root_action"][i]
        leaves["STOP"].append((base * float(root[0]), quality(im0, i)))
        for j in range(10):
            prefix = base * float(root[1]) * float(p["text_token"][i, j])
            leaves["T"].append((prefix * float(p["after_text_action"][i, j, 0]), quality(im0, j)))
            leaves["TI"].append((prefix * float(p["after_text_action"][i, j, 1]), quality(imi[j], j)))
        prefix = base * float(root[2])
        leaves["I"].append((prefix * float(p["after_image_action"][i, 0]), quality(imi[i], i)))
        for j in range(10):
            probability = prefix * float(p["after_image_action"][i, 1]) * float(p["image_then_text_token"][i, j])
            leaves["IT"].append((probability, quality(imi[i], j)))
    mass = math.fsum(item[0] for route in ROUTES for item in leaves[route])
    probabilities = [item[0] / mass for route in ROUTES for item in leaves[route]]
    qualities = [item[1] for route in ROUTES for item in leaves[route]]
    moment = math.fsum(pv * math.exp(-ETA * (qv - FEE * cost))
                       for pv, qv, cost in zip(probabilities, qualities, LEAF_COSTS))
    return np.array(probabilities), np.array(qualities), moment


def compare_profiles(a, b, leaves_a, leaves_b):
    n = len(leaves_a["moment"])
    delta = np.empty((n, len(CONDITIONALS)))
    for column, name in enumerate(CONDITIONALS):
        values = np.abs(a["conditionals"][name] - b["conditionals"][name]).sum(-1) / 2
        delta[:, column] = values.reshape(n, -1).max(-1)
    path = np.abs(leaves_a["probabilities"] - leaves_b["probabilities"]).sum(-1) / 2
    branch_bound = np.array([bounds.hepta_path_tv(*row) for row in delta])
    pixel = np.maximum(np.abs(np.asarray(a["images"]["image0"], np.float64) - b["images"]["image0"]).max(-1),
                       np.abs(np.asarray(a["images"]["image_i"], np.float64) - b["images"]["image_i"]).reshape(n, -1).max(-1))
    quality_error = np.abs(leaves_a["quality"] - leaves_b["quality"]).max(-1)
    quality_bound = pixel * (2 - pixel)
    ce_difference = -np.log(leaves_b["moment"]) / ETA + np.log(leaves_a["moment"]) / ETA
    ce_bound = np.array([bounds.entropic_joint_modulus(tv, err, ETA, 1.09)
                         for tv, err in zip(branch_bound, quality_bound)])
    if ((path > branch_bound + 2e-12).any() or (quality_error > quality_bound + 2e-12).any()
            or (np.abs(ce_difference) > ce_bound + 2e-12).any()):
        raise AssertionError("A finite-domain transfer inequality failed at numerical tolerance")
    return {"conditional_tv": delta, "path_tv": path, "branch_path_bound": branch_bound,
            "pixel_linf_error": pixel, "observed_quality_error": quality_error, "quality_error_bound": quality_bound,
            "conditional_ce_f32_minus_f64": ce_difference, "conditional_ce_bound_R1": ce_bound,
            "moment_f64": leaves_a["moment"], "moment_f32": leaves_b["moment"],
            "raw_leaf_mass_f64": leaves_a["raw_leaf_mass"], "raw_leaf_mass_f32": leaves_b["raw_leaf_mass"]}
