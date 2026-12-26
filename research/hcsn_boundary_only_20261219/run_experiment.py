"""Frozen small mechanism experiments for boundary-only finite HCSN flow.

The direct solve receives complete states. BP receives only receiver event
targets and learns either three receiver parameters or five parameters across
both cells. Other physics is known. The direct and BP tasks use different
supervision; their clocks are not a training speed comparison.
"""

import argparse
import copy
import hashlib
import json
import os
from pathlib import Path
import platform
import sys
import time

import numpy as np
import scipy
from scipy.optimize import minimize

import boundary_only as model
from direct_identification import identify
from test_boundary_only import fixture


PROTOCOL = {
    "schema": "hcsn.boundary-only.experiment.v1",
    "qualification_seeds": [1301, 1302, 1303],
    "development_seed": 344,
    "joint_development_seed": 345,
    "identification": {"train_trajectories": 8, "train_steps": 12,
                       "heldout_trajectories": 3, "heldout_steps": 32,
                       "max_parameter_error": 1e-8, "max_prediction_error": 1e-10},
    "event_learning": {"train_trajectories": 4, "train_steps": 24,
                       "heldout_trajectories": 3, "heldout_steps": 40,
                       "initial_parameters": [-0.5, 1.2, 0.2],
                       "teacher_parameters": [1.4, 0.4, 0.7],
                       "bounds": [[-2.0, 3.0], [0.01, 2.0], [0.01, 2.0]],
                       "loss_scale": 0.02, "maximum_iterations": 35,
                       "minimum_train_loss_reduction": 1000.0,
                       "minimum_heldout_loss_reduction": 1000.0,
                       "gradient_absolute_tolerance": 2e-8},
    "scope": "Two finite cells; designed boundary filter; no optimal QVI boundary or continuum claim.",
    "timing_scope": "Separate generation, solving, checking and persistence clocks; no cross-supervision speed ratio.",
}
PROTOCOL["event_learning_joint"] = {
    **PROTOCOL["event_learning"],
    "initial_parameters": [-0.5, 1.2, 0.2, 0.25, -0.05],
    "teacher_parameters": [1.4, 0.4, 0.7, 0.65, -0.2],
    "bounds": [[-2.0, 3.0], [0.01, 2.0], [0.01, 2.0], [0.05, 0.8], [-0.4, 0.2]],
    "maximum_iterations": 80,
}


def serializable(value):
    if isinstance(value, np.ndarray):
        return value.tolist()
    if isinstance(value, np.generic):
        return value.item()
    if isinstance(value, dict):
        return {key: serializable(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [serializable(item) for item in value]
    return value


def write_json(path, value):
    path.write_text(json.dumps(serializable(value), indent=2, allow_nan=False) + "\n")


def configuration(general=False):
    config, _, x0, b0 = fixture()
    for cell in config["cells"]:
        cell["step"] = 0.04
    config["alpha"] = 0.6
    config["B"] = np.diag([0.8, 0.8])
    config["H"][0, :2] = (0.65, -0.2)
    if not general:
        config["W"][:] = 0.0
        config["W"][1, 0] = 1.4
        config["Z"][:] = 0.0
    return model.checked(config), x0, b0


def parameters(config, joint=False):
    result = [config["W"][1, 0], config["cells"][1]["weight_call"],
              config["cells"][1]["weight_risk"]]
    return np.asarray(result + list(config["H"][0, :2]) if joint else result)


def with_parameters(config, values, joint=False):
    result = copy.deepcopy(config)
    result["W"][1, 0] = float(values[0])
    result["cells"][1]["weight_call"] = float(values[1])
    result["cells"][1]["weight_risk"] = float(values[2])
    if joint:
        result["H"][0, :2] = values[3:]
    return result


def observations(config, rng, count, steps, sinusoidal=False, receiver_quiet=False):
    """Generate prescribed probes, with each cell's initial mass equal to one."""
    result = []
    for index in range(count):
        if sinusoidal:
            t = np.arange(steps)
            phase = rng.uniform(-np.pi, np.pi, 2)
            u = np.column_stack((0.8 * np.sin(t * (0.15 + 0.04 * index) + phase[0]),
                                 0.7 * np.cos(t * (0.11 + 0.03 * index) + phase[1])))
        else:
            u = rng.uniform(-0.8, 0.8, (steps, 2))
        if receiver_quiet:
            u[:, 1] = 0.0
        x0 = np.concatenate([rng.dirichlet(np.full(size, 3.0)) for size in (5, 6)])
        b0 = rng.uniform(-0.12, 0.12, 2)
        trace = model.forward(config, u, x0, b0)
        result.append({"u": u, "x": trace["x"], "b": trace["b"], "e": trace["e"]})
    return result


def pack_observations(arrays, prefix, data):
    for key in ("u", "x", "b", "e"):
        arrays[prefix + "_" + key] = np.stack([item[key] for item in data])


def causal_check(arrays):
    config, x0, b0 = configuration()
    u = np.column_stack((np.sin(np.arange(10) / 3), np.zeros(10))) * 0.2
    altered = x0.copy()
    altered[0] += 0.05
    altered[3] -= 0.05
    cases = {}
    for name in ("connected", "cut_W10", "constant_sender_boundary"):
        p = copy.deepcopy(config)
        initial_boundary = b0.copy()
        if name == "cut_W10":
            p["W"][1, 0] = 0.0
        elif name == "constant_sender_boundary":
            p["H"][0] = 0.0
            initial_boundary[0] = p["B"][0, 0] * np.tanh(p["beta"][0])
        left, right = [model.forward(p, u, initial, initial_boundary) for initial in (x0, altered)]
        for key in ("x", "b", "e"):
            arrays["causal_" + name + "_reference_" + key] = left[key]
            arrays["causal_" + name + "_perturbed_" + key] = right[key]
        dx = np.max(np.abs(left["x"][:, 5:] - right["x"][:, 5:]), axis=1)
        db = np.abs(left["b"][:, 1] - right["b"][:, 1])
        cases[name] = {"receiver_state_max_error_by_step": dx,
                       "receiver_boundary_error_by_step": db,
                       "initial_boundary": initial_boundary}
        if name == "constant_sender_boundary":
            cases[name]["sender_boundary_max_deviation_from_equilibrium"] = float(
                np.max(np.abs(left["b"][:, 0] - initial_boundary[0])))
    connected = cases["connected"]
    passed = (np.all(connected["receiver_state_max_error_by_step"][:2] == 0)
              and connected["receiver_state_max_error_by_step"][2] > 1e-10
              and np.all(connected["receiver_boundary_error_by_step"][:3] == 0)
              and connected["receiver_boundary_error_by_step"][3] > 1e-12
              and cases["constant_sender_boundary"]["sender_boundary_max_deviation_from_equilibrium"] <= 2e-15
              and all(np.all(cases[name][key] == 0)
                      for name in ("cut_W10", "constant_sender_boundary")
                      for key in ("receiver_state_max_error_by_step", "receiver_boundary_error_by_step")))
    arrays["causal_u"], arrays["causal_x0"], arrays["causal_changed_x0"] = u, x0, altered
    return {"passed": bool(passed), "cases": cases, "config": config}


def identification_check(seed, arrays):
    spec = PROTOCOL["identification"]
    config, _, _ = configuration(general=True)
    rng = np.random.default_rng(seed)
    started = time.perf_counter()
    train = observations(config, rng, spec["train_trajectories"], spec["train_steps"])
    heldout = observations(config, rng, spec["heldout_trajectories"], spec["heldout_steps"], sinusoidal=True)
    generation = time.perf_counter() - started
    pack_observations(arrays, "ident_train", train)
    pack_observations(arrays, "ident_heldout", heldout)
    known = copy.deepcopy(config)
    for name in ("W", "Z", "H", "beta"):
        known[name][:] = 0.0
    for cell in known["cells"]:
        cell["weight_call"] = cell["weight_risk"] = 0.0
    input_observations = [{key: item[key] for key in ("u", "x", "b")} for item in train]
    started = time.perf_counter()
    fitted = identify(known, input_observations)
    solve = time.perf_counter() - started
    started = time.perf_counter()
    recovered = fitted["config"]
    errors = {name: float(np.max(np.abs(config[name] - recovered[name])))
              for name in ("W", "Z", "H", "beta")}
    for index in range(2):
        for name in ("weight_call", "weight_risk"):
            errors[str(index) + "_" + name] = abs(config["cells"][index][name] - recovered["cells"][index][name])
    prediction_errors = {}
    for index, item in enumerate(heldout):
        prediction = model.forward(recovered, item["u"], item["x"][0], item["b"][0])
        for key in ("x", "b", "e"):
            arrays[f"ident_prediction_{index}_{key}"] = prediction[key]
            prediction_errors[f"{index}_{key}"] = float(np.max(np.abs(prediction[key] - item[key])))
    verification = time.perf_counter() - started
    return {"passed": max(errors.values()) < spec["max_parameter_error"]
            and max(prediction_errors.values()) < spec["max_prediction_error"],
            "teacher_config": config, "known_config": known, "recovered_config": recovered,
            "parameter_errors": errors, "heldout_prediction_errors": prediction_errors,
            "fits": fitted["fits"], "transition_diagnostics": fitted["transition_diagnostics"],
            "observation_keys_seen_by_solver": ["u", "x", "b"], "optimizer_steps": 0,
            "seconds": {"data_generation": generation, "direct_identification": solve,
                        "heldout_and_parameter_verification": verification}}


def event_learning(seed, arrays, joint=False):
    spec = PROTOCOL["event_learning_joint" if joint else "event_learning"]
    prefix = "bp_joint" if joint else "bp"
    config, _, _ = configuration()
    rng = np.random.default_rng(seed + 100000)
    started = time.perf_counter()
    train = observations(config, rng, spec["train_trajectories"], spec["train_steps"], receiver_quiet=True)
    heldout = observations(config, rng, spec["heldout_trajectories"], spec["heldout_steps"], sinusoidal=True, receiver_quiet=True)
    generation = time.perf_counter() - started
    pack_observations(arrays, prefix + "_train", train)
    pack_observations(arrays, prefix + "_heldout", heldout)
    history = []
    counters = {"objective_evaluations": 0, "forward_trajectories": 0, "reverse_trajectories": 0}

    def objective(values, data, gradient=False, include_feedback=True):
        candidate = with_parameters(config, values, joint)
        value, grad, predictions = 0.0, np.zeros(len(values)), []
        denominator = spec["loss_scale"] ** 2 * len(data) * len(data[0]["u"])
        for item in data:
            trace = model.forward(candidate, item["u"], item["x"][0], item["b"][0])
            counters["forward_trajectories"] += 1
            error = trace["e"][:, 1] - item["e"][:, 1]
            value += 0.5 * float(error @ error) / denominator
            predictions.append(trace["e"][:, 1])
            if gradient:
                ebar = np.zeros_like(trace["e"])
                ebar[:, 1] = error / denominator
                reverse = model.reverse(trace, np.zeros(trace["x"].shape[1]), np.zeros(2), ebar,
                                        include_feedback=include_feedback)
                counters["reverse_trajectories"] += 1
                component = [reverse["W"][1, 0], *reverse["channels"][1]]
                grad += np.asarray(component + list(reverse["H"][0, :2]) if joint else component)
        return value, grad, np.asarray(predictions)

    initial = np.asarray(spec["initial_parameters"])
    started = time.perf_counter()
    initial_loss, initial_gradient, initial_train = objective(initial, train, True)
    finite_difference = np.empty(len(initial))
    for index in range(len(initial)):
        shift = np.zeros(len(initial))
        shift[index] = 1e-5
        finite_difference[index] = (objective(initial + shift, train)[0]
                                    - objective(initial - shift, train)[0]) / (2e-5)
    gradient_error = float(np.max(np.abs(initial_gradient - finite_difference)))
    detached_gradient = objective(initial, train, True, include_feedback=False)[1] if joint else None
    gradient_check_seconds = time.perf_counter() - started
    gradient_counters = dict(counters)
    counters = {key: 0 for key in counters}

    def train_objective(values):
        value, grad, _ = objective(values, train, True)
        counters["objective_evaluations"] += 1
        history.append({"parameters": values.copy(), "loss": value, "gradient": grad.copy()})
        return value, grad

    started = time.perf_counter()
    result = minimize(train_objective, initial, jac=True, method="L-BFGS-B",
                      bounds=spec["bounds"], options={"maxiter": spec["maximum_iterations"],
                                                     "ftol": 1e-14, "gtol": 1e-10, "maxls": 25})
    training_seconds = time.perf_counter() - started
    training_counters = dict(counters)
    counters = {key: 0 for key in counters}
    started = time.perf_counter()
    final_loss, _, final_train = objective(result.x, train)
    initial_heldout_loss, _, initial_heldout = objective(initial, heldout)
    final_heldout_loss, _, final_heldout = objective(result.x, heldout)
    verification_seconds = time.perf_counter() - started
    for name, value in (("initial_train", initial_train), ("final_train", final_train),
                        ("initial_heldout", initial_heldout), ("final_heldout", final_heldout),
                        ("initial_gradient", initial_gradient), ("initial_finite_difference", finite_difference)):
        arrays[prefix + "_" + name] = value
    if joint:
        arrays[prefix + "_detached_initial_gradient"] = detached_gradient
    train_ratio = initial_loss / max(final_loss, np.finfo(float).tiny)
    heldout_ratio = initial_heldout_loss / max(final_heldout_loss, np.finfo(float).tiny)
    passed = (gradient_error <= spec["gradient_absolute_tolerance"]
              and train_ratio >= spec["minimum_train_loss_reduction"]
              and heldout_ratio >= spec["minimum_heldout_loss_reduction"])
    if joint:
        passed = passed and np.linalg.norm(initial_gradient[3:]) > 1e-10 and np.all(detached_gradient[3:] == 0)
    return {"passed": bool(passed), "teacher_config": config,
            "initial_parameters": initial, "teacher_parameters": parameters(config, joint),
            "learned_parameters": result.x,
            "parameter_order": ["W10", "receiver_call", "receiver_risk"] + (["sender_H00", "sender_H01"] if joint else []),
            "initial_train_loss": initial_loss, "final_train_loss": final_loss,
            "initial_heldout_loss": initial_heldout_loss, "final_heldout_loss": final_heldout_loss,
            "train_loss_reduction": train_ratio, "heldout_loss_reduction": heldout_ratio,
            "gradient_absolute_error": gradient_error, "optimizer_success": bool(result.success),
            "optimizer_status": int(result.status), "optimizer_message": str(result.message),
            "optimizer_iterations": int(result.nit), "objective_history": history,
            "supervision": "Receiver event targets, known prescribed full initial x0/b0 and inputs u; all unlisted physics and feedback coefficients known; no future teacher x/b used by the objective.",
            "initial_sender_gradient": initial_gradient[3:] if joint else None,
            "detached_initial_sender_gradient": detached_gradient[3:] if joint else None,
            "counts": {"gradient_check": gradient_counters, "training": training_counters,
                       "final_verification": counters},
            "seconds": {"data_generation": generation, "gradient_check": gradient_check_seconds,
                        "training": training_seconds, "final_verification": verification_seconds}}


def run(output, seeds, mode):
    started = time.perf_counter()
    output.mkdir(parents=True, exist_ok=False)
    write_json(output / "protocol.json", PROTOCOL)
    environment = {"python": sys.version, "numpy": np.__version__, "scipy": scipy.__version__,
                   "platform": platform.platform(), "processor": platform.processor(),
                   "threads": {key: os.environ.get(key) for key in
                               ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS")}}
    write_json(output / "environment.json", environment)
    results = []
    for seed in seeds:
        arrays, record = {}, {"seed": seed, "mode": mode}
        operations = [("causality", lambda: causal_check(arrays))]
        if mode != "joint_development":
            operations.extend((("direct_identification", lambda: identification_check(seed, arrays)),
                               ("event_learning", lambda: event_learning(seed, arrays))))
        if mode != "development":
            operations.append(("event_learning_joint", lambda: event_learning(seed, arrays, joint=True)))
        for name, operation in operations:
            begin = time.perf_counter()
            try:
                record[name] = operation()
            except Exception as error:
                record[name] = {"passed": False, "error_type": type(error).__name__, "error": str(error)}
            record[name]["total_seconds"] = time.perf_counter() - begin
        begin = time.perf_counter()
        path = output / ("seed_" + str(seed) + ".npz")
        np.savez_compressed(path, **arrays)
        record["array_artifact"] = {"name": path.name, "bytes": path.stat().st_size,
                                    "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
        record["array_persistence_seconds"] = time.perf_counter() - begin
        record["passed"] = all(record[name]["passed"] for name, _ in operations)
        write_json(output / ("seed_" + str(seed) + ".json"), record)
        results.append({"seed": seed, "passed": record["passed"],
                        "cases": {name: record[name]["passed"] for name, _ in operations}})
    summary = {"schema": PROTOCOL["schema"], "mode": mode, "seeds": seeds,
               "results": results, "all_passed": all(item["passed"] for item in results),
               "scientific_elapsed_seconds": time.perf_counter() - started,
               "scope": PROTOCOL["scope"], "timing_scope": PROTOCOL["timing_scope"]}
    write_json(output / "summary.json", summary)
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("--development", action="store_true")
    modes.add_argument("--joint-development", action="store_true")
    modes.add_argument("--qualification", action="store_true")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    mode = "development" if args.development else "joint_development" if args.joint_development else "qualification"
    selected_seeds = ([PROTOCOL["development_seed"]] if args.development else
                      [PROTOCOL["joint_development_seed"]] if args.joint_development else PROTOCOL["qualification_seeds"])
    summary = run(args.output, selected_seeds, mode)
    print(json.dumps(summary))
    raise SystemExit(0 if summary["all_passed"] else 1)
