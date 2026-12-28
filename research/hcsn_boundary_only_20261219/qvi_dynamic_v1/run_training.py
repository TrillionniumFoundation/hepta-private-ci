"""Frozen, event-only training of the dynamic QVI finite network.

Qualification requires an externally prepared source manifest tied to an
already-published commit. The runner verifies its bytes before generating any
qualification data. Every start is charged and retained; only training loss
selects the candidate. Development output is never called qualification.
"""

import argparse
import copy
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import sys
import time

import numpy as np
import scipy
from scipy.optimize import minimize

import qvi_dynamic as model
from test_qvi_dynamic import fixture, serializable


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
PROTOCOL = json.loads((HERE / "PROTOCOL.json").read_text())
SOURCE_PATHS = [
    "research/hcsn_boundary_only_20261219/qvi_dynamic_v1/PROTOCOL.json",
    "research/hcsn_boundary_only_20261219/qvi_dynamic_v1/qvi_dynamic.py",
    "research/hcsn_boundary_only_20261219/qvi_dynamic_v1/test_qvi_dynamic.py",
    "research/hcsn_boundary_only_20261219/qvi_dynamic_v1/run_training.py",
    "research/hcsn_boundary_only_20261219/qvi_boundary_layer.py",
    "research/hcsn_audit_20261219/causal_population_completion_v1/population_flow.py",
    "research/hcsn_audit_20261219/stationary_reset_qvi/two_regime_v1/two_regime.py",
    "research/hcsn_audit_20261219/stationary_reset_qvi/two_regime_v1/stationary_reset_qvi.py",
]


def write_json(path, value):
    with path.open("x") as stream:
        json.dump(serializable(value), stream, indent=2, allow_nan=False)
        stream.write("\n")


def with_parameters(template, values):
    p = copy.deepcopy(template)
    p["W"][1, 0], p["W"][2, 1], p["H"][0, 0] = map(float, values[:3])
    p["cells"][2]["weight_call"], p["cells"][2]["weight_risk"] = map(float, values[3:])
    return p


def configuration():
    p, _, _, _ = fixture()
    p["Z"][:] = 0.
    return with_parameters(p, PROTOCOL["initial_parameters"][0])


def counters():
    return {"forward_trajectories": 0, "reverse_trajectories": 0,
            "scalar_qvi_solves": 0, "scalar_root_iterations": 0,
            "finite_cell_steps": 0, "local_adjoint_steps": 0}


def count_trace(counts, trace, reverse=False):
    counts["reverse_trajectories" if reverse else "forward_trajectories"] += 1
    for key, value in trace["counts"].items():
        counts[key] += value


def observations(config, rng, number, steps, sinusoidal=False):
    result = []
    costs = counters()
    for index in range(number):
        u = np.zeros((steps, 3))
        if sinusoidal:
            phase = rng.uniform(-np.pi, np.pi)
            u[:, 0] = .8 * np.sin(np.arange(steps) * (.11 + .04 * index) + phase)
        else:
            u[:, 0] = rng.uniform(-.8, .8, steps)
        x0 = np.concatenate([rng.dirichlet(np.full(6 + i, 3.)) for i in range(3)])
        b0 = rng.uniform(.3, .9, 3)
        trace = model.forward(config, u, x0, b0)
        count_trace(costs, trace)
        # The full teacher trajectory is retained for independent audit. The
        # learner interface below receives only u, x0, b0 and event targets.
        result.append({"u": u, "x0": x0, "b0": b0, "target": trace["e"][:, 1:],
                       "teacher_x": trace["x"], "teacher_b": trace["b"],
                       "teacher_e": trace["e"]})
    return result, costs


def learner_data(data):
    return [{key: item[key] for key in ("u", "x0", "b0", "target")} for item in data]


def objective(template, values, data, costs, gradient=False, include_feedback=True):
    p = with_parameters(template, values)
    denominator = PROTOCOL["loss_scale"] ** 2 * len(data) * len(data[0]["u"]) * 2
    loss, grad, predictions, masses, boundaries = 0., np.zeros(5), [], [], []
    for item in data:
        trace = model.forward(p, item["u"], item["x0"], item["b0"])
        count_trace(costs, trace)
        residual = trace["e"][:, 1:] - item["target"]
        loss += .5 * float(np.sum(residual * residual)) / denominator
        predictions.append(trace["e"][:, 1:])
        masses.append(trace["mass"])
        boundaries.append(trace["b"])
        if gradient:
            ebar = np.zeros_like(trace["e"])
            ebar[:, 1:] = residual / denominator
            reverse = model.reverse(trace, np.zeros(trace["x"].shape[1]), np.zeros(3), ebar,
                                    include_feedback=include_feedback)
            count_trace(costs, reverse, True)
            grad += np.array([reverse["W"][1, 0], reverse["W"][2, 1], reverse["H"][0, 0],
                              reverse["channels"][2, 0], reverse["channels"][2, 1]])
    if not np.isfinite(loss) or not np.isfinite(grad).all():
        raise model.DomainError("Nonfinite loss or gradient")
    return {"loss": loss, "gradient": grad, "predictions": np.asarray(predictions),
            "mass": np.asarray(masses), "boundaries": np.asarray(boundaries)}


def train(seed, directory):
    arrays, report = {}, {"seed": seed, "protocol": PROTOCOL}
    template = configuration()
    teacher = with_parameters(template, PROTOCOL["teacher_parameters"])
    rng = np.random.default_rng(seed)
    started = time.perf_counter()
    raw_train, train_generation = observations(teacher, rng, PROTOCOL["train_trajectories"], PROTOCOL["train_steps"])
    raw_test, heldout_generation = observations(teacher, rng, PROTOCOL["heldout_trajectories"], PROTOCOL["heldout_steps"], True)
    report["generation_seconds"] = time.perf_counter() - started
    report["generation_counts"] = {"train": train_generation, "heldout": heldout_generation}
    for prefix, data in (("train", raw_train), ("heldout", raw_test)):
        for key in data[0]:
            arrays[prefix + "_" + key] = np.stack([item[key] for item in data])
    train_data, heldout = learner_data(raw_train), learner_data(raw_test)
    report["learner_observation_keys"] = list(train_data[0])
    initial = np.asarray(PROTOCOL["initial_parameters"][0])
    grad_counts = counters()
    started = time.perf_counter()
    baseline_train = objective(template, initial, train_data, grad_counts, True)
    baseline_test = objective(template, initial, heldout, grad_counts)
    finite_difference = np.empty(5)
    difference_step = PROTOCOL["gradient_difference_step"]
    for index in range(5):
        shift = np.zeros(5)
        shift[index] = difference_step
        finite_difference[index] = (
            objective(template, initial + shift, train_data, grad_counts)["loss"]
            - objective(template, initial - shift, train_data, grad_counts)["loss"]) / (2 * difference_step)
    detached = objective(template, initial, train_data, grad_counts, True, False)["gradient"]
    report["gradient_check"] = {
        "analytic": baseline_train["gradient"], "finite_difference": finite_difference,
        "detached_feedback_negative_control": detached,
        "max_absolute_error": float(np.max(np.abs(baseline_train["gradient"] - finite_difference))),
        "seconds": time.perf_counter() - started, "counts": grad_counts}
    arrays["baseline_train_prediction"] = baseline_train["predictions"]
    arrays["baseline_heldout_prediction"] = baseline_test["predictions"]
    report["baseline_train_loss"] = baseline_train["loss"]
    report["baseline_heldout_loss"] = baseline_test["loss"]
    attempts = []
    for index, start_values in enumerate(PROTOCOL["initial_parameters"]):
        history, costs = [], counters()
        clock = time.perf_counter()

        def training_objective(values):
            item = objective(template, values, train_data, costs, True)
            history.append({"parameters": values.copy(), "loss": item["loss"],
                            "gradient": item["gradient"].copy(), "elapsed_seconds": time.perf_counter() - clock})
            return item["loss"], item["gradient"]

        opt_spec = dict(PROTOCOL["optimizer"])
        method = opt_spec.pop("method")
        optimized = minimize(training_objective, np.asarray(start_values), jac=True,
                             method=method, bounds=PROTOCOL["bounds"], options=opt_spec)
        final = objective(template, optimized.x, train_data, costs, True)
        attempt = {"index": index, "initial_parameters": start_values,
                   "parameters": optimized.x, "train_loss": final["loss"],
                   "final_train_gradient": final["gradient"], "optimizer_success": bool(optimized.success),
                   "optimizer_message": str(optimized.message), "optimizer_iterations": int(optimized.nit),
                   "optimizer_function_evaluations": int(optimized.nfev), "history": history,
                   "seconds": time.perf_counter() - clock, "counts": costs}
        attempts.append(attempt)
        arrays[f"attempt_{index}_train_prediction"] = final["predictions"]
        arrays[f"attempt_{index}_train_boundary"] = final["boundaries"]
        arrays[f"attempt_{index}_train_mass"] = final["mass"]
        write_json(directory / f"attempt_{index}_before_heldout.json", attempt)
    # No held-out objective is consulted by this selection.
    selected = min(range(len(attempts)), key=lambda index: attempts[index]["train_loss"])
    verification_clock, verification_counts = time.perf_counter(), counters()
    for attempt in attempts:
        final = objective(template, attempt["parameters"], heldout, verification_counts)
        attempt["heldout_loss"] = final["loss"]
        attempt["train_reduction"] = baseline_train["loss"] / max(attempt["train_loss"], np.finfo(float).tiny)
        attempt["heldout_reduction"] = baseline_test["loss"] / max(final["loss"], np.finfo(float).tiny)
        attempt["heldout_mass_error"] = float(np.max(np.abs(final["mass"] - 1.)))
        index = attempt["index"]
        arrays[f"attempt_{index}_heldout_prediction"] = final["predictions"]
        arrays[f"attempt_{index}_heldout_boundary"] = final["boundaries"]
        arrays[f"attempt_{index}_heldout_mass"] = final["mass"]
    winner = attempts[selected]
    passed = (report["gradient_check"]["max_absolute_error"] <= PROTOCOL["gradient_absolute_tolerance"]
              and winner["train_reduction"] >= PROTOCOL["minimum_train_loss_reduction"]
              and winner["heldout_reduction"] >= PROTOCOL["minimum_heldout_loss_reduction"]
              and winner["heldout_mass_error"] <= PROTOCOL["mass_tolerance"])
    report.update({"attempts": attempts, "selected_attempt": selected, "passed": bool(passed),
                   "verification_seconds": time.perf_counter() - verification_clock,
                   "verification_counts": verification_counts, "template_config": template,
                   "teacher_config": teacher, "optimizer_scope": "event-supervised five-parameter dynamic finite mechanism"})
    np.savez_compressed(directory / "arrays.npz", **arrays)
    return report


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--mode", choices=("development", "qualification"), required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--source-manifest", type=Path)
    args = parser.parse_args()
    if args.seed not in PROTOCOL[args.mode + "_seeds"]:
        parser.error("Seed is not allocated to the selected mode")
    source = {path: hashlib.sha256((ROOT / path).read_bytes()).hexdigest() for path in SOURCE_PATHS}
    frozen = None
    if args.mode == "qualification":
        if args.source_manifest is None:
            parser.error("Qualification requires a published source manifest")
        frozen = json.loads(args.source_manifest.read_text())
        if not re.fullmatch("[0-9a-f]{40}", frozen.get("source_commit", "")) or frozen.get("files") != source:
            parser.error("Published source manifest does not match exact source bytes")
    args.output.mkdir(parents=True, exist_ok=False)
    write_json(args.output / "source_manifest.json", {"mode": args.mode, "files": source, "published_manifest": frozen})
    snapshots = args.output / "source_snapshot"
    for path in SOURCE_PATHS:
        destination = snapshots / path
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes((ROOT / path).read_bytes())
    write_json(args.output / "environment.json", {
        "python": sys.version, "numpy": np.__version__, "scipy": scipy.__version__,
        "platform": platform.platform(), "cpu_count": os.cpu_count(),
        "thread_settings": {key: os.environ.get(key) for key in
                            ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS")}})
    start = time.perf_counter()
    try:
        report = train(args.seed, args.output)
        report["mode"] = args.mode
        report["science_and_persistence_seconds"] = time.perf_counter() - start
        write_json(args.output / "summary.json", report)
        compact = {"seed": args.seed, "mode": args.mode, "passed": report["passed"],
                   "selected_attempt": report["selected_attempt"],
                   "losses": [{k: a[k] for k in ("train_loss", "heldout_loss", "seconds")} for a in report["attempts"]],
                   "science_and_persistence_seconds": report["science_and_persistence_seconds"]}
        print(json.dumps(compact))
    except Exception as error:
        write_json(args.output / "failure.json", {"type": type(error).__name__, "message": str(error),
                    "seconds": time.perf_counter() - start,
                    "partial_trace": getattr(error, "partial_trace", None)})
        raise


if __name__ == "__main__":
    main()
