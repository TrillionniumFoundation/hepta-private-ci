"""Two real-QVI segments with a continuous, current-state feedback actuator.

Shares mix held-input actuators before the nonlinear state transition. They do
not sample between output distributions. The fixed output and resource contract
is independent of labels, training targets and the policy's numerical score.
"""
import hashlib
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
READOUT = ROOT / "hepta_readout_20261225"
if hashlib.sha256((READOUT/"readout_model.py").read_bytes()).hexdigest() != "2bf6e1f8ae441e68c5aad99772489fea25f75a41e9d70e69a81d69da9a13fac8":
    raise RuntimeError("changed readout dependency")
sys.path.insert(0, str(READOUT))
import readout_model as model
if Path(model.__file__).resolve() != READOUT/"readout_model.py":
    raise RuntimeError("conflicting readout module")
q = model.q
LENGTH = 16
BUDGET = 37
SHAPES = dict(model.SHAPES, driver_a=(5,), driver_b=(5,),
              allocation_w=(15,), allocation_b=(1,))
BASE_KEYS = tuple(model.SHAPES)


def tanh_derivative(value):
    return 4*q.sigmoid_derivative(2*value)


def forward(parameters, centered, *, forced_shares=None):
    model.validate_parameters(parameters, SHAPES, bound=16.)
    centered = np.asarray(centered, dtype=np.float64)
    if (centered.ndim != 2 or centered.shape[1] != 64 or not len(centered)
            or not np.isfinite(centered).all()
            or np.any(centered[:, model.legacy.MISSING] != 0)):
        raise ValueError("invalid visible centered input")
    if forced_shares is not None:
        forced_shares = np.asarray(forced_shares, dtype=np.float64)
        if (forced_shares.shape != (2, len(centered)) or not np.isfinite(forced_shares).all()
                or np.any(forced_shares < 0) or np.any(forced_shares > 1)):
            raise ValueError("invalid actuator qualification shares")
    preencoder = centered @ parameters["encoder_w"]+parameters["encoder_b"]
    encoded = np.tanh(preencoder)
    da, db = [.25*np.tanh(parameters[k]) for k in ("driver_a", "driver_b")]
    initial = q.initial_state(parameters["body"], encoded, parameters["adapter"])
    state = initial
    nodes = []
    for stage in range(2):
        remaining = BUDGET-1-stage*(LENGTH+1)
        bookkeeping = np.broadcast_to([stage/2, remaining/BUDGET], (len(encoded), 2))
        features = np.concatenate((2*(state.boundary-q.LOW)/q.SPAN-1,
                                   encoded, bookkeeping), axis=1)
        logits = features @ parameters["allocation_w"]+parameters["allocation_b"][0]
        share = q.sigmoid(logits) if forced_shares is None else forced_shares[stage]
        held = encoded+db+share[:, None]*(da-db)
        trace = q.rollout(parameters["body"], held, LENGTH, state=state)
        nodes.append({"features": features, "logits": logits, "share": share,
                      "trace": trace, "remaining_before": remaining,
                      "remaining_after": remaining-LENGTH-1})
        state = trace.state(LENGTH)
    feature = 2*(state.boundary-q.LOW)/q.SPAN-1
    outputs = feature @ parameters["head_w"]+parameters["head_b"]
    if nodes[-1]["remaining_after"] != 2:
        raise AssertionError("paired output reserve was not preserved")
    return {"initial": initial, "nodes": nodes, "features": feature, "outputs": outputs,
            "encoded": encoded, "preencoder": preencoder, "driver_a": da, "driver_b": db,
            "forced": forced_shares is not None, "charged_work": BUDGET,
            "qvi_tick_examples": 2*LENGTH*len(centered), "allocation_calls": 2*len(centered)}


def gradients(parameters, centered, cache, output_bar, *, omit_feedback_state=False):
    if output_bar.shape != cache["outputs"].shape or not np.isfinite(output_bar).all():
        raise ValueError("invalid output cotangent")
    result = {k: np.zeros_like(v) for k, v in parameters.items()}
    result["head_w"] = cache["features"].T @ output_bar
    result["head_b"] = output_bar.sum(0)
    terminal = cache["nodes"][-1]["trace"].state(LENGTH)
    carry_bar = q.zero_cotangent(terminal)
    carry_bar.boundary += (output_bar @ parameters["head_w"].T)*2/q.SPAN
    encoded_bar = np.zeros_like(cache["encoded"])
    n = len(centered)
    for node in reversed(cache["nodes"]):
        pbar, tick_bar, state_bar = q.pullback(
            node["trace"], np.zeros((LENGTH+1, n, 8)), terminal=carry_bar)
        result["body"] += pbar
        held_bar = tick_bar.sum(0)
        share = node["share"]
        share_bar = np.sum(held_bar*(cache["driver_a"]-cache["driver_b"]), axis=1)
        feature_bar = np.zeros_like(node["features"])
        if not cache["forced"]:
            logit_bar = share_bar*q.sigmoid_derivative(node["logits"])
            result["allocation_w"] += node["features"].T @ logit_bar
            result["allocation_b"][0] += logit_bar.sum()
            feature_bar = logit_bar[:, None]*parameters["allocation_w"]
        if not omit_feedback_state:
            state_bar.boundary += feature_bar[:, :8]*2/q.SPAN
        encoded_bar += held_bar+feature_bar[:, 8:13]
        result["driver_a"] += np.sum(held_bar*share[:, None], axis=0)
        result["driver_b"] += np.sum(held_bar*(1-share[:, None]), axis=0)
        carry_bar = state_bar
    init_body, init_input, adapter_bar = q.initial_pullback(
        parameters["body"], cache["encoded"], parameters["adapter"], cache["initial"], carry_bar)
    result["body"] += init_body
    result["adapter"] = adapter_bar
    encoded_bar += init_input
    pre_bar = encoded_bar*tanh_derivative(cache["preencoder"])
    result["encoder_w"] = np.asarray(centered).T @ pre_bar
    result["encoder_b"] = pre_bar.sum(0)
    for name in ("driver_a", "driver_b"):
        result[name] *= .25*tanh_derivative(parameters[name])
    observed_bar = pre_bar @ parameters["encoder_w"].T
    observed_bar[:, model.legacy.MISSING] = 0
    if any(not np.isfinite(v).all() for v in (*result.values(), observed_bar)):
        raise FloatingPointError("nonfinite continuous allocation adjoint")
    return result, observed_bar


def loss_and_grad(parameters, centered, labels, targets):
    cache = forward(parameters, centered)
    loss, output_bar, metrics = model.legacy.joint_loss(
        cache["outputs"][:, None], labels, targets, np.array([float(BUDGET)]), eta=4.)
    gradient, observed_bar = gradients(parameters, centered, cache, output_bar[:, 0])
    return loss, gradient, observed_bar, cache, metrics
