"""Predeclared complete-root finite differences and omitted-chain controls."""
import math
import numpy as np
import weighted_control_core as core
import weighted_control_adjoint as adjoint
from weighted_control_objective import evaluate

SEED, STEPS, TOLERANCE = 41820261225, (2e-5, 7e-6), 2e-7


def normalize(value):
    norm = float(np.linalg.norm(value))
    if norm == 0 or not math.isfinite(norm):
        raise ValueError("the declared gradient direction is zero or nonfinite")
    return value/norm


def shifted(parameters, observed, parameter_direction, input_direction, step):
    p = {key: value+step*parameter_direction.get(key, 0.) for key, value in parameters.items()}
    return p, observed+step*input_direction


def loss(parameters, observed, mean, signal, provider):
    tree = core.forward(parameters, observed, mean, signal)
    return evaluate(tree, provider.bind(observed)).loss


def finite(parameters, observed, mean, signal, provider, pd, xd, epsilon):
    plus = shifted(parameters, observed, pd, xd, epsilon)
    minus = shifted(parameters, observed, pd, xd, -epsilon)
    lp = loss(*plus, mean, signal, provider)
    lm = loss(*minus, mean, signal, provider)
    return (lp-lm)/(2*epsilon), lp, lm


def contraction(gradient, input_bar, pd, xd):
    return math.fsum(float(np.sum(gradient[k]*v)) for k, v in pd.items())+float(np.sum(input_bar*xd))


def checks(parameters, observed, mean, signal, provider, tree, objective,
           gradient, input_bar, arrays):
    rng = np.random.default_rng(SEED)
    directions = []
    for key, value in parameters.items():
        for index in range(2):
            directions.append((key+"_"+str(index), {key: normalize(rng.normal(size=value.shape))},
                               np.zeros_like(observed)))
    for name, interval in (("body_initial_deposition_geometry", slice(68, 76)),
                           ("body_gains", slice(28, 44)),
                           ("body_coupling", slice(52, 68))):
        direction = np.zeros(76)
        direction[interval] = rng.normal(size=len(direction[interval]))
        directions.append((name, {"body": normalize(direction)}, np.zeros_like(observed)))
    for index in range(3):
        direction = rng.normal(size=observed.shape)
        direction[:, core.MISSING] = 0.
        directions.append(("observed_"+str(index), {}, normalize(direction)))
    records = []
    for index, (name, pd, xd) in enumerate(directions):
        arrays["fd_direction_"+str(index)+"_observed"] = xd
        for key, value in pd.items():
            arrays["fd_direction_"+str(index)+"_"+key] = value
        predicted = contraction(gradient, input_bar, pd, xd)
        for step in STEPS:
            measured, plus, minus = finite(parameters, observed, mean, signal, provider, pd, xd, step)
            error = abs(measured-predicted)/max(1., abs(measured), abs(predicted))
            row = {"direction": name, "epsilon": step, "analytic": predicted,
                   "central_difference": measured, "scaled_error": error,
                   "positive_loss": plus, "negative_loss": minus}
            records.append(row)
            if error > TOLERANCE:
                raise AssertionError("complete-root differential failed: "+repr(row))
    if len(records) != 48:
        raise AssertionError("the predeclared differential count changed")
    controls = []
    for name in adjoint.ABLATIONS[1:]:
        bad, bad_input, details = adjoint.gradients(tree, objective, provider, ablation=name)
        pd = {key: gradient[key]-bad[key] for key in gradient}
        xd = input_bar-bad_input
        norm = math.sqrt(math.fsum(float(np.sum(x*x)) for x in (*pd.values(), xd)))
        if not math.isfinite(norm) or norm <= 1e-10:
            raise AssertionError("this fixture cannot detect the omitted chain: "+name)
        pd, xd = {key: value/norm for key, value in pd.items()}, xd/norm
        arrays[name+"_direction_observed"] = xd
        for key, value in pd.items():
            arrays[name+"_direction_"+key] = value
        good_prediction = contraction(gradient, input_bar, pd, xd)
        bad_prediction = contraction(bad, bad_input, pd, xd)
        rows = []
        for step in STEPS:
            measured, plus, minus = finite(parameters, observed, mean, signal, provider, pd, xd, step)
            good_error, bad_error = abs(good_prediction-measured), abs(bad_prediction-measured)
            row = {"epsilon": step, "complete_error": good_error, "omitted_error": bad_error,
                   "complete_analytic": good_prediction, "omitted_analytic": bad_prediction,
                   "central_difference": measured, "positive_loss": plus, "negative_loss": minus}
            rows.append(row)
            if good_error > TOLERANCE or bad_error <= max(1e-10, 20*good_error):
                raise AssertionError("omitted-chain negative control is not discriminating: "+repr(row))
        controls.append({"ablation": name, "gradient_difference_norm": norm,
                         "checks": rows, "diagnostics": details})
    return {"seed": SEED, "steps": STEPS, "tolerance": TOLERANCE,
            "count": len(records), "maximum_scaled_error": max(r["scaled_error"] for r in records),
            "records": records, "negative_controls": controls}
