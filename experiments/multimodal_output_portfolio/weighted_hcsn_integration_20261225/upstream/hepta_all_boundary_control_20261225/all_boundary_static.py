"""Exact all8 root-CE gradient for one separately trained fixed QVI route.

No actor is invoked. This differentiates the actual route's complete terminal
law, not an intermediate uniform-exit objective or a row-wise oracle choice.
"""
import numpy as np

import all_boundary_core as core
from base_dependencies import model, q

ROUTES = {"static_Emit": (), "static_A": (1,), "static_B": (2,),
          "static_AA": (1, 1), "static_AB": (1, 2),
          "static_BA": (2, 1), "static_BB": (2, 2)}


def loss_and_grad(parameters, observed, labels, targets, mean, *, route):
    route = tuple(route)
    if (route not in ROUTES.values()
            or any(not isinstance(a, (int, np.integer)) or isinstance(a, (bool, np.bool_)) for a in route)):
        raise ValueError("undeclared static training route")
    prepared = core.prepare(parameters, observed, mean)
    p, observed, encoded, offsets = prepared.parameters, prepared.observed, prepared.encoded, prepared.offsets
    labels, targets = np.asarray(labels), np.asarray(targets, dtype=np.float64)
    n = len(observed)
    if (labels.shape != (n,) or labels.dtype.kind not in "iu" or np.any(labels < 0)
            or np.any(labels >= 10) or targets.shape != (n, 64)
            or not np.isfinite(targets).all() or np.any(targets < 0) or np.any(targets > 1)):
        raise ValueError("invalid offline static targets")
    initial = q.initial_state(p["body"], encoded, p["adapter"])
    sequence = [encoded+offsets[action-1] for action in route for _ in range(model.TICKS)]
    length = model.TICKS*len(route)
    driven = np.stack(sequence) if sequence else encoded
    trace = q.rollout(p["body"], driven, length, state=initial)
    features = core.readout(trace.state(length))
    outputs = features @ p["head_w"]+p["head_b"]
    if not np.isfinite(outputs).all():
        raise FloatingPointError("nonfinite static decoder output")
    probabilities = model.log_softmax(outputs[:, :10])[1]
    image = q.sigmoid(outputs[:, 10:])
    difference = image-targets[:, model.MISSING]
    visible_difference = observed[:, model.VISIBLE]-targets[:, model.VISIBLE]
    mse = (np.sum(difference**2, axis=1)+np.sum(visible_difference**2, axis=1))/64
    py = probabilities[np.arange(n), labels]
    d = -np.expm1(-model.ETA*.5)
    conditional = (1-py)+np.exp(-model.ETA*.5)*py
    work = model.work(len(route), dynamic=False)
    log_moment = -model.ETA*(.5*(1-mse)-model.PRICE*work)+np.log(conditional)
    maximum = np.max(log_moment)
    unnormalized = np.exp(log_moment-maximum)
    weight = unnormalized/unnormalized.sum()
    if not np.isfinite(weight).all() or np.any(weight == 0):
        raise FloatingPointError("unrepresentable static risk weight")
    loss = (maximum+np.log(unnormalized.mean()))/model.ETA
    centered_token = -probabilities.copy()
    centered_token[np.arange(n), labels] += 1
    token_bar = (-weight*d*py/(model.ETA*conditional))[:, None]*centered_token
    image_bar = weight[:, None]*difference/64*q.sigmoid_derivative(outputs[:, 10:])
    output_bar = np.concatenate((token_bar, image_bar), axis=1)
    gradient = {name: np.zeros_like(value) for name, value in p.items()}
    gradient["head_w"] = features.T @ output_bar
    gradient["head_b"] = output_bar.sum(axis=0)
    feature_bar = output_bar @ p["head_w"].T
    boundary_bar = np.zeros((length+1, n, 8))
    boundary_bar[length] = feature_bar*2/q.SPAN
    body_bar, input_bar, initial_bar = q.pullback(trace, boundary_bar)
    gradient["body"] += body_bar
    encoded_bar = input_bar.sum(axis=0)
    for segment, action in enumerate(route):
        driver_bar = input_bar[model.TICKS*segment:model.TICKS*(segment+1)].sum(axis=(0, 1))
        gradient["driver_raw"][action-1] += driver_bar*model.OFFSET*model.tanh_derivative(p["driver_raw"][action-1])
    base_bar, xbar, adapter_bar = q.initial_pullback(p["body"], encoded, p["adapter"], initial, initial_bar)
    gradient["body"] += base_bar
    gradient["adapter"] += adapter_bar
    encoded_bar += xbar
    centered = prepared.centered
    raw_bar = encoded_bar*model.tanh_derivative(prepared.encoder_raw)
    gradient["encoder_w"] = centered.T @ raw_bar
    gradient["encoder_b"] = raw_bar.sum(axis=0)
    observed_bar = raw_bar @ p["encoder_w"].T
    observed_bar[:, model.VISIBLE] += weight[:, None]*visible_difference/64
    observed_bar[:, model.MISSING] = 0
    if any(not np.isfinite(v).all() for v in (*gradient.values(), observed_bar)):
        raise FloatingPointError("nonfinite static-route adjoint")
    metrics = {"profile": core.PROFILE, "root_ce": float(-loss), "mean_conditional_ce": float(-log_moment.mean()/model.ETA),
               "mean_work": work, "mean_correct_probability": float(py.mean()),
               "mean_image_mse": float(mse.mean()), "contexts": n,
               "qvi_tick_examples": n*length, "controller_calls": 0}
    return float(loss), gradient, observed_bar, metrics
