"""Independent scalar reference for one frozen 2 -> 3 -> 1 synthetic network.
Only Python math and explicit scalar loops; never imports the target module.
"""
from __future__ import annotations
import math

X = ((-1.0, -0.5), (-0.5, 1.0), (0.5, -1.0), (1.0, 0.5))
Y = (0.0, 1.0, 0.0, 1.0)
INITIAL = (0.5, -0.25, -0.75, 0.5, 0.25, 0.75,
           0.4375, -0.125, 0.25, 0.5, -0.75, 0.25, -0.125)
PARAMETER_LABELS = ("W1[0,0]", "W1[0,1]", "W1[1,0]", "W1[1,1]",
                    "W1[2,0]", "W1[2,1]", "b1[0]", "b1[1]", "b1[2]",
                    "W2[0,0]", "W2[0,1]", "W2[0,2]", "b2[0]")
FD_STEP = 2.0 ** -20
FD_SCALED_TOLERANCE = 1e-7
SCALAR_SCALED_TOLERANCE = 2.0 ** -40
MIN_RELU_DISTANCE = 2.0 ** -5
ADAM_STEP = 7

def forward_loss(parameters, counters):
    if len(parameters) != 13:
        raise ValueError("thirteen fixed coordinates")
    counters["reference_forward_loss_started"] = counters.get("reference_forward_loss_started", 0) + 1
    logits, losses, distance = [], [], math.inf
    for row, label in zip(X, Y):
        hidden = []
        for j in range(3):
            pre = math.fsum((parameters[2*j] * row[0],
                             parameters[2*j+1] * row[1], parameters[6+j]))
            distance = min(distance, abs(pre))
            hidden.append(max(pre, 0.0))
        logit = math.fsum(tuple(parameters[9+j] * hidden[j] for j in range(3))
                         + (parameters[12],))
        loss = max(logit, 0.0) + math.log1p(math.exp(-abs(logit))) - label * logit
        if not math.isfinite(logit) or not math.isfinite(loss):
            raise ValueError("nonfinite independent reference")
        logits.append(logit)
        losses.append(loss)
    counters["reference_forward_loss_completed"] = counters.get("reference_forward_loss_completed", 0) + 1
    counters["reference_rows"] = counters.get("reference_rows", 0) + 4
    return math.fsum(losses) / 4.0, logits, distance

def central_differences(counters, checkpoint):
    reference_loss, logits, distance = forward_loss(INITIAL, counters)
    rows = []
    for j in range(13):
        checkpoint()
        plus, minus = list(INITIAL), list(INITIAL)
        plus[j] += FD_STEP
        minus[j] -= FD_STEP
        upper, _, du = forward_loss(plus, counters)
        lower, _, dl = forward_loss(minus, counters)
        distance = min(distance, du, dl)
        gradient = (upper - lower) / (2.0 * FD_STEP)
        rows.append({"coordinate": j, "name": PARAMETER_LABELS[j],
                     "plus_loss": upper, "minus_loss": lower,
                     "central_difference": gradient})
    return {"base_loss": reference_loss, "base_logits": logits,
            "min_hidden_preactivation_absolute": distance, "rows": rows}

def adam_scalar_reference(parameters, gradients, moments, variances):
    if not all(len(v) == 13 for v in (parameters, gradients, moments, variances)):
        raise ValueError("fixed Adam vectors")
    # Independent literals intentionally do not read target constants.
    alpha, beta1, beta2, epsilon = 0.001, 0.9, 0.999, 1e-8
    c1, c2 = 1.0 - beta1 ** ADAM_STEP, 1.0 - beta2 ** ADAM_STEP
    out, first, second = [], [], []
    for p, g, m, v in zip(parameters, gradients, moments, variances):
        nm = beta1 * m + (1.0 - beta1) * g
        nv = beta2 * v + (1.0 - beta2) * g * g
        np = p - alpha * (nm / c1) / (math.sqrt(nv / c2) + epsilon)
        if not all(math.isfinite(x) for x in (np, nm, nv)):
            raise ValueError("nonfinite independent Adam")
        out.append(np); first.append(nm); second.append(nv)
    return out, first, second
