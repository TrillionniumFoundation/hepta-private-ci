"""Qualify the actual coupled ODE gradient bridge, without Hopf inheritance."""

import hashlib
import json
import os
from pathlib import Path
import time

import numpy as np
import scipy

import model


HERE = Path(__file__).resolve().parent


def errors(actual, reference):
    actual, reference = np.asarray(actual), np.asarray(reference)
    return dict(max_abs=float(np.max(np.abs(actual - reference))),
                relative_l2=float(np.linalg.norm(actual - reference) / max(1e-14, np.linalg.norm(reference))))


def primitive_comparison(net, eta):
    rows = []
    for theta, reference_asset in zip(net.chart.to_theta(eta), net.reference_assets):
        cached = model.CachedFinancialCell(theta, net.chart, reference_asset, True, "full")
        for offset in (-.04, 0., .05):
            asset = reference_asset * np.exp(offset)
            value, parameter, state_partial = cached.primitive(asset)
            channels, jac, _, _ = model.GAUGE.PF.financial_channels(theta, asset)
            wanted = channels[1] - channels[0]
            wanted_parameter = net.chart.pullback(jac[1, :9] - jac[0, :9])
            rows.append(dict(value_abs=abs(value - wanted), parameter_abs=float(np.max(abs(parameter - wanted_parameter))),
                             state_abs=abs(state_partial - (jac[1, -1] - jac[0, -1]))))
    return {key: max(row[key] for row in rows) for key in rows[0]}


def parameter_difference(net, eta, inputs, target, step):
    result = np.empty_like(eta)
    for layer in range(2):
        for column in range(8):
            plus, minus = eta.copy(), eta.copy()
            plus[layer, column] += step * model.SCALES[column]
            minus[layer, column] -= step * model.SCALES[column]
            result[layer, column] = (net.loss(plus, inputs, target)["loss"]
                                     - net.loss(minus, inputs, target)["loss"]) / (2 * step)
    return result


def other_differences(net, eta, inputs, target, step=2e-5):
    input_gradient = np.empty_like(inputs)
    for index in range(len(inputs)):
        plus, minus = inputs.copy(), inputs.copy()
        plus[index] += step
        minus[index] -= step
        input_gradient[index] = (net.loss(eta, plus, target)["loss"] - net.loss(eta, minus, target)["loss"]) / (2 * step)
    initial_gradient = np.empty((2, 2))
    for index in range(4):
        plus, minus = net.initial.copy(), net.initial.copy()
        plus.flat[index] += step
        minus.flat[index] -= step
        initial_gradient.flat[index] = (net.loss(eta, inputs, target, initial=plus)["loss"]
                                       - net.loss(eta, inputs, target, initial=minus)["loss"]) / (2 * step)
    return input_gradient, initial_gradient


def residual_financial_gauge(net, eta, inputs, target, analytic):
    theta = net.chart.to_theta(eta)
    changed = theta.copy()
    directions = np.zeros_like(eta)
    amount = .03
    for layer, row in enumerate(theta):
        r, _, _, alpha, tax, liquidity, maturity, coupon, principal = row
        boundary = analytic["boundaries"][layer]
        rate = r + liquidity
        changed[layer, 7] = coupon + amount
        changed[layer, 8] = principal + amount / rate
        changed[layer, 3] = alpha + amount / (rate * boundary)
        changed[layer, 4] = 1 - (1 - tax) * coupon / (coupon + amount)
        directions[layer, [3, 4, 6, 7]] = [1 / (rate * boundary), (1 - tax) / coupon, maturity, 1 / rate]
    moved = net.loss(net.chart.from_theta(changed), inputs, target)
    return dict(transfer_amount=amount, maximum_state_change=float(np.max(abs(moved["states"] - analytic["states"]))),
                loss_change=abs(moved["loss"] - analytic["loss"]),
                per_layer_loss_direction=np.sum(analytic["gradient"] * directions, axis=1).tolist(),
                scope="Additional financial transfer invariance check: eight coordinates are not claimed identifiable or full rank.")


def optimize(net, eta, inputs, target):
    current = eta.copy()
    initial_loss = net.loss(current, inputs, target)["loss"]
    history = []
    for iteration in range(8):
        result = net.loss(current, inputs, target, gradient=True)
        normalized_gradient = result["gradient"] * model.SCALES
        norm = np.linalg.norm(normalized_gradient)
        if norm < 1e-13:
            break
        direction = -normalized_gradient / norm
        step, accepted = .35, False
        for backtrack in range(14):
            trial = current + step * model.SCALES * direction
            try:
                candidate = net.loss(trial, inputs, target)
                accepted = candidate["loss"] <= result["loss"] - 1e-4 * step * norm
            except ValueError:
                accepted = False
            if accepted:
                current = trial
                history.append(dict(iteration=iteration, before=result["loss"], after=candidate["loss"],
                                    step=step, backtracks=backtrack,
                                    minimum_margin=candidate["minimum_sampled_log_distance"]))
                break
            step /= 2
        if not accepted:
            break
    return dict(initial_loss=initial_loss, final_loss=net.loss(current, inputs, target)["loss"],
                accepted_steps=len(history), history=history, eta=current.tolist())


def run():
    started = time.monotonic()
    rng = np.random.default_rng(313099)
    net = model.PhaseNetwork()
    eta = net.chart.from_theta(np.tile(model.HX.BASE, (2, 1)))
    eta += np.array([[.1, -.1, .2, .1, .1, -.1, .2, -.1],
                     [-.15, .12, -.2, .15, -.1, .1, -.15, .12]]) * model.SCALES
    teacher = eta + rng.uniform(-.5, .5, (2, 8)) * model.SCALES
    inputs = np.array([-.5, .6, -.1, .4])
    target = net.forward(teacher, inputs)["states"][:, 2:]
    complex_target_error = None
    try:
        net.loss(eta, inputs, target.astype(complex) + 1j)
    except ValueError as error:
        complex_target_error = str(error)
    primitive = primitive_comparison(net, eta)
    analytic = net.loss(eta, inputs, target, gradient=True)
    normalized_gradient = analytic["gradient"] * model.SCALES
    fd_rows, last_fd = [], None
    for step in (2e-4, 5e-5):
        last_fd = parameter_difference(net, eta, inputs, target, step)
        fd_rows.append(dict(normalized_step=step, all_parameters=errors(normalized_gradient, last_fd),
                            per_layer=[errors(normalized_gradient[layer], last_fd[layer]) for layer in range(2)],
                            finite_difference=last_fd.tolist()))
        print(json.dumps({"parameter_difference": fd_rows[-1]}), flush=True)
    input_fd, initial_fd = other_differences(net, eta, inputs, target)
    input_error = errors(analytic["input_gradient"], input_fd)
    initial_error = errors(analytic["initial_gradient"], initial_fd)
    tight = model.PhaseNetwork(rtol=5e-11, atol=5e-13).loss(eta, inputs, target, gradient=True)
    refinement = dict(states=errors(analytic["states"], tight["states"]),
                      normalized_gradient=errors(normalized_gradient, tight["gradient"] * model.SCALES))
    wrong = net.loss(eta, inputs, target, gradient=True, derivative_mode="frozen_boundary")
    negative = dict(forward_max_abs=float(np.max(abs(wrong["states"] - analytic["states"]))),
                    gradient_error=errors(wrong["gradient"] * model.SCALES, last_fd))
    gauge = residual_financial_gauge(net, eta, inputs, target, analytic)
    training = optimize(net, eta, inputs, target)
    acceptance = (complex_target_error == "Real target required"
                  and max(primitive.values()) < 1e-9
                  and all(row["all_parameters"]["relative_l2"] < 2e-5
                          and max(layer["relative_l2"] for layer in row["per_layer"]) < 2e-5 for row in fd_rows)
                  and input_error["relative_l2"] < 2e-5 and initial_error["relative_l2"] < 2e-5
                  and refinement["normalized_gradient"]["relative_l2"] < 2e-5
                  and negative["forward_max_abs"] < 1e-8 and negative["gradient_error"]["relative_l2"] > .01
                  and gauge["maximum_state_change"] < 1e-8
                  and max(abs(x) for x in gauge["per_layer_loss_direction"]) < 1e-9
                  and training["accepted_steps"] >= 1 and training["final_loss"] < .8 * training["initial_loss"])
    sources = [HERE / "model.py", HERE / "qualify.py", model.GAUGE_SOURCE,
               model.GAUGE.FLOW_SOURCE, model.GAUGE.PF.SOURCE]
    result = dict(acceptance=bool(acceptance), provider=os.environ.get("HCSN_EXECUTION_PROVIDER", "unspecified CPU"),
                  runtime_seconds=time.monotonic() - started, eta=eta.tolist(), teacher_eta=teacher.tolist(),
                  inputs=inputs.tolist(), target=target.tolist(), segment_duration=net.segment_duration,
                  initial=net.initial.tolist(), loss=analytic["loss"], normalized_gradient=normalized_gradient.tolist(),
                  target_domain_check=dict(complex_target_rejected=complex_target_error == "Real target required",
                                           observed_error=complex_target_error),
                  primitive_comparison=primitive, parameter_differences=fd_rows,
                  input_gradient=analytic["input_gradient"].tolist(), input_difference=input_error,
                  initial_gradient=analytic["initial_gradient"].tolist(), initial_difference=initial_error,
                  tolerance_refinement=refinement, frozen_boundary_negative=negative,
                  residual_financial_gauge=gauge, optimization=training,
                  guaranteed_log_distance_lower_bounds=analytic["guaranteed_log_distance_lower_bounds"].tolist(),
                  minimum_sampled_log_distance=analytic["minimum_sampled_log_distance"],
                  versions=dict(numpy=np.__version__, scipy=scipy.__version__),
                  source_sha256={str(path.relative_to(HERE.parents[2])): hashlib.sha256(path.read_bytes()).hexdigest()
                                 for path in sources},
                  scope="Finite-time gradient bridge for a continuously coupled, forced HX/adaptation ODE and a synthetic last-layer loss. No inherited autonomous Hopf, unique parameter identification, analytic neural trajectory, or model-performance advantage is claimed.")
    (HERE / "results.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(json.dumps({key: result[key] for key in ("acceptance", "runtime_seconds", "input_difference", "initial_difference",
                                                "tolerance_refinement", "frozen_boundary_negative", "residual_financial_gauge", "optimization")}, indent=2))
    return acceptance


if __name__ == "__main__":
    raise SystemExit(0 if run() else 1)
