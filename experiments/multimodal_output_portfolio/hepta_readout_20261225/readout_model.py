"""Explicit eight-boundary readout profile over the frozen real QVI operator.

No legacy artifact is reinterpreted. This module has no native-envelope codec.
The direct-model map uses only parameters, never labels, images or utilities.
"""
import hashlib
from pathlib import Path
import sys

import numpy as np


BASE = Path(__file__).resolve().parent.parent / "hepta_initial_state_20261225"
DEPENDENCIES = {
    "qvi_batch.py": "40bb9a0d9de91a45b35a3cefd34e43e1b31c93cf9036fe9a6a2bbbad7331c7ca",
    "joint_model.py": "2af94dc4a8845e6a8f2286f9dcb8f8060022b152f9c80f30350eb37361290a7f",
}
for _name, _digest in DEPENDENCIES.items():
    if hashlib.sha256((BASE / _name).read_bytes()).hexdigest() != _digest:
        raise RuntimeError("readout study requires frozen dependency " + _name)
sys.path.insert(0, str(BASE))
import joint_model as legacy

q = legacy.q
if Path(legacy.__file__).resolve() != BASE / "joint_model.py" or Path(q.__file__).resolve() != BASE / "qvi_batch.py":
    raise RuntimeError("conflicting loaded QVI module")

PROFILES = ("upper_mean_last8", "all_boundary_last8")
PROFILE_ID = "hepta.hcsn.qvi.readout.v2.all-boundary-last8.f64.research"
SHAPES = {"encoder_w": (64, 5), "encoder_b": (5,), "head_w": (8, 42),
          "head_b": (42,), "body": (76,), "adapter": (8, 6)}
DIRECT_SHAPES = {k: v for k, v in SHAPES.items() if k not in ("body", "adapter")}
DIRECT_SHAPES.update(hidden_w=(5, 8), hidden_b=(8,))


def validate_parameters(parameters, shapes, *, bound=None):
    if set(parameters) != set(shapes):
        raise ValueError("unexpected parameter keys")
    for name, shape in shapes.items():
        value = np.asarray(parameters[name])
        if value.shape != shape or value.dtype != np.float64 or not np.isfinite(value).all():
            raise ValueError("invalid parameter " + name)
        if bound is not None and np.any(np.abs(value) > bound):
            raise ValueError("parameter outside declared box: " + name)


def transfer_direct(direct, body, *, bound=16.):
    """Construct the same real-valued depth-zero function under the new readout.

    The box-qualified profile rejects a transformed parameter outside its box;
    it does not clip, fine-tune or change the requested mathematical function.
    """
    if bound is not None and (not np.isfinite(bound) or bound <= 0):
        raise ValueError("invalid parameter bound")
    validate_parameters(direct, DIRECT_SHAPES, bound=bound)
    body = np.asarray(body, dtype=np.float64)
    if body.shape != (76,) or not np.isfinite(body).all():
        raise ValueError("invalid retained QVI body")
    result = {k: direct[k].copy() for k in ("encoder_w", "encoder_b", "head_w", "head_b")}
    result["body"] = body.copy()
    result["adapter"] = np.concatenate((2*direct["hidden_w"].T,
                                       (2*direct["hidden_b"]-body[68:76])[:, None]), axis=1)
    validate_parameters(result, SHAPES, bound=bound)
    return result


def readout(trace, depth, profile):
    if profile == "upper_mean_last8":
        return trace.features(depth)
    if profile == "all_boundary_last8":
        return 2*(trace.state(depth).boundary-q.LOW)/q.SPAN-1
    raise ValueError("unknown readout profile")


def cotangents(trace, by_depth, profile):
    if profile == "upper_mean_last8":
        return q.feature_cotangents(trace, by_depth)
    if profile != "all_boundary_last8":
        raise ValueError("unknown readout profile")
    bars = np.zeros((len(trace.steps)+1, len(trace.initial.boundary), 8))
    for depth, value in by_depth.items():
        if value.shape != (len(trace.initial.boundary), 8) or not np.isfinite(value).all():
            raise ValueError("invalid readout cotangent")
        if not isinstance(depth, int) or not 0 <= depth <= len(trace.steps):
            raise ValueError("invalid readout depth")
        bars[depth] += value*2/q.SPAN
    return bars


def forward(parameters, centered, *, profile="all_boundary_last8", depths=legacy.DEPTHS):
    validate_parameters(parameters, SHAPES)
    centered = np.asarray(centered, dtype=np.float64)
    if centered.ndim != 2 or centered.shape[1] != 64 or not len(centered) or not np.isfinite(centered).all():
        raise ValueError("invalid observed centered images")
    if np.any(centered[:, legacy.MISSING] != 0):
        raise ValueError("missing pixels must be absent from the observation")
    if profile not in PROFILES or not depths or len(set(depths)) != len(depths):
        raise ValueError("invalid readout profile or exits")
    if any(type(d) is not int or d not in legacy.DEPTHS for d in depths):
        raise ValueError("invalid exit")
    encoded = np.tanh(centered @ parameters["encoder_w"]+parameters["encoder_b"])
    trace = q.rollout(parameters["body"], encoded, max(depths), adapter=parameters["adapter"])
    features = np.stack([readout(trace, d, profile) for d in depths], axis=1)
    outputs = features @ parameters["head_w"]+parameters["head_b"]
    return {"encoded": encoded, "features": features, "trace": trace, "outputs": outputs,
            "profile": profile, "depths": tuple(depths)}


def gradients(parameters, centered, cache, output_bar):
    features, encoded, trace = cache["features"], cache["encoded"], cache["trace"]
    if output_bar.shape != cache["outputs"].shape or not np.isfinite(output_bar).all():
        raise ValueError("invalid paired-output cotangent")
    result = {name: np.zeros_like(value) for name, value in parameters.items()}
    result["head_w"] = features.reshape(-1, 8).T @ output_bar.reshape(-1, 42)
    result["head_b"] = output_bar.sum(axis=(0, 1))
    by_depth = {d: (output_bar @ parameters["head_w"].T)[:, j]
                for j, d in enumerate(cache["depths"])}
    body_bar, input_bar, initial_bar = q.pullback(trace, cotangents(trace, by_depth, cache["profile"]))
    init_body, init_input, adapter_bar = q.initial_pullback(
        parameters["body"], encoded, parameters["adapter"], trace.initial, initial_bar)
    result["body"] = body_bar+init_body
    result["adapter"] = adapter_bar
    encoded_bar = (input_bar.sum(0)+init_input)*(1-encoded**2)
    result["encoder_w"] = centered.T @ encoded_bar
    result["encoder_b"] = encoded_bar.sum(0)
    observed_bar = encoded_bar @ parameters["encoder_w"].T
    observed_bar[:, legacy.MISSING] = 0
    if any(not np.isfinite(v).all() for v in (*result.values(), observed_bar)):
        raise FloatingPointError("nonfinite readout gradient")
    return result, observed_bar


def loss_and_grad(parameters, centered, labels, targets, *, profile="all_boundary_last8",
                  depths=legacy.DEPTHS, eta=4., work=None):
    cache = forward(parameters, centered, profile=profile, depths=depths)
    work = np.array([3.+d for d in depths]) if work is None else np.asarray(work, dtype=np.float64)
    loss, output_bar, metrics = legacy.joint_loss(cache["outputs"], labels, targets, work, eta)
    result, input_bar = gradients(parameters, centered, cache, output_bar)
    return loss, result, input_bar, metrics
