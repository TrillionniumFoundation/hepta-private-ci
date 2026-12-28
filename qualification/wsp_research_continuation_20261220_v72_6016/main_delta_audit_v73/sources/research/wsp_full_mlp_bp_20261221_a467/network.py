# Copyright 2026 TrillionniumFoundation
# SPDX-License-Identifier: Apache-2.0
"""Actual 85-48-4 MLP backpropagation, with the deployed six-action map."""
import numpy as np

KEYS = ("w1", "b1", "w2", "b2")
SHAPES = ((48, 85), (48,), (4, 48), (4,))


def from_model(model):
    if set(model["network"]) != set(KEYS):
        raise ValueError("unexpected MLP network fields")
    net = {k: np.asarray(model["network"][k], dtype=np.float64).copy() for k in KEYS}
    for key, shape in zip(KEYS, SHAPES):
        if net[key].shape != shape or not np.isfinite(net[key]).all():
            raise ValueError("invalid E6 MLP tensor " + key)
    return net


def parameters(net):
    return np.concatenate([net[k].ravel() for k in KEYS]).astype("<f8").tobytes()


def forward(net, x):
    hidden = np.tanh(x @ net["w1"].T + net["b1"])
    out = hidden @ net["w2"].T + net["b2"]
    probability = 1.0/(1.0+np.exp(-np.clip(out[:, 3], -700.0, 700.0)))
    q = np.column_stack((np.zeros(len(x)), out[:, :3], 1-2*probability, 2*probability-1))
    return hidden, out, probability, q


def loss_and_gradient(net, x, targets, mask, gradients=True):
    if targets.shape != (len(x), 2, 6) or mask.shape != (len(x), 6):
        raise ValueError("wrong paired-law target shape")
    hidden, out, probability, q = forward(net, x)
    denominator = mask.sum(axis=1)
    if np.any(denominator <= 0):
        raise ValueError("state with no legal action")
    weights = mask/(len(x)*denominator[:, None])
    residual = q[:, None, :]-targets
    loss = float(np.sum(np.square(residual)*weights[:, None, :])/2)
    if not gradients:
        return loss
    dq = 2*(q-targets.mean(axis=1))*weights
    dout = np.empty((len(x), 4), dtype=np.float64)
    dout[:, :3] = dq[:, 1:4]
    clip_derivative = np.abs(out[:, 3]) < 700.0
    dout[:, 3] = (dq[:, 5]-dq[:, 4])*2*probability*(1-probability)*clip_derivative
    grad = {"w2": dout.T @ hidden, "b2": dout.sum(axis=0)}
    dhidden = (dout @ net["w2"])*(1-hidden*hidden)
    grad["w1"] = dhidden.T @ x
    grad["b1"] = dhidden.sum(axis=0)
    if not np.isfinite(loss) or any(not np.isfinite(v).all() for v in grad.values()):
        raise FloatingPointError("nonfinite loss or backpropagation gradient")
    return loss, grad


def gradient_check(net, x, targets, mask):
    base, analytic = loss_and_gradient(net, x, targets, mask)
    eps = 1e-6
    entries = {"w1": [(0, 0), (0, 3), (17, 42), (47, 84)],
               "b1": [(0,), (17,), (47,)],
               "w2": [(0, 0), (1, 17), (2, 47), (3, 0), (3, 47)],
               "b2": [(0,), (1,), (2,), (3,)]}
    records = []
    for key, positions in entries.items():
        for index in positions:
            value = float(net[key][index])
            net[key][index] = value+eps
            upper = loss_and_gradient(net, x, targets, mask, False)
            net[key][index] = value-eps
            lower = loss_and_gradient(net, x, targets, mask, False)
            net[key][index] = value
            numerical = (upper-lower)/(2*eps)
            exact = float(analytic[key][index])
            error = abs(numerical-exact)
            allowed = 1e-8+1e-5*abs(exact)
            records.append({"tensor": key, "index": list(index), "analytic": exact,
                            "central_difference": numerical, "absolute_error": error,
                            "allowed_error": allowed, "passed": error <= allowed})
    rng = np.random.default_rng(46720261221)
    for ordinal in range(2):
        direction = {k: rng.normal(size=net[k].shape) for k in KEYS}
        norm = np.sqrt(sum(np.sum(d*d) for d in direction.values()))
        direction = {k: d/norm for k, d in direction.items()}
        plus = {k: net[k]+eps*direction[k] for k in KEYS}
        minus = {k: net[k]-eps*direction[k] for k in KEYS}
        numerical = (loss_and_gradient(plus, x, targets, mask, False)-
                     loss_and_gradient(minus, x, targets, mask, False))/(2*eps)
        exact = float(sum(np.sum(analytic[k]*direction[k]) for k in KEYS))
        error, allowed = abs(numerical-exact), 1e-8+1e-5*abs(exact)
        records.append({"direction": ordinal, "analytic": exact, "central_difference": numerical,
                        "absolute_error": error, "allowed_error": allowed, "passed": error <= allowed})
    return {"initial_loss": base, "epsilon": eps, "checks": records,
            "all_passed": all(r["passed"] for r in records), "forward_rows": 37*len(x)}
