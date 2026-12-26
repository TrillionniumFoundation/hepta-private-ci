"""Frozen matched-optimizer panel for persistent/reset and moving-boundary models."""
import hashlib
import json
import os
from pathlib import Path
import platform
import time

import numpy as np
import scipy
from scipy.optimize import minimize
import torch
from threadpoolctl import threadpool_info

from persistent import Grid, Observation, PersistentWrite
from torch_reference import TorchWrite
from em import em_step

ROOT = Path(__file__).resolve().parent
PROTOCOL = json.loads((ROOT/"PROTOCOL.json").read_text())


def make_data(seed, count, grid):
    rng = np.random.default_rng(seed)
    features = rng.uniform(-.5, .5, (count, 4, 3))
    features[:, :, 0] = .5
    features[:, :, 2] *= -1
    durations = rng.uniform(.2, .65, (count, 4))
    symbols = rng.choice([-1., 1.], (count, 5))
    symbols[:, 0], symbols[:, 1], symbols[:, 2] = -1, 1, -1
    probe = Observation(features, durations, symbols, np.ones(count))
    p = PersistentWrite(probe, grid).evidence(PROTOCOL["teacher_weights"])
    labels = np.where(rng.random(count) < p, 1., -1.)
    observation = Observation(features, durations, symbols, labels)
    hashes = {name: hashlib.sha256(array.tobytes()).hexdigest()
              for name, array in zip(("features", "durations", "symbols", "labels"),
                                     (features, durations, symbols, labels))}
    return observation, hashes


class BudgetStop(Exception):
    pass


def direct_fit(model, method):
    setup_start = time.perf_counter()
    implementation = TorchWrite(model) if method == "persistent_torch_ad" else model
    setup_seconds = time.perf_counter()-setup_start
    bounds = [(-.7, .7)]*model.dim
    count, best_value = 0, float("inf")
    best = np.zeros(model.dim)
    budget = PROTOCOL["direct_budgets"]
    start, cpu_start = time.perf_counter(), time.process_time()
    history = []
    def objective(weights):
        nonlocal count, best_value, best
        if count >= budget["max_full_evaluations"]:
            raise BudgetStop("full_evaluation_budget")
        if time.perf_counter()-start >= budget["wall_seconds"]:
            raise BudgetStop("wall_budget")
        value, gradient = implementation.objective_gradient(weights)
        count += 1
        if value < best_value:
            best_value, best = value, np.array(weights, copy=True)
        history.append({"evaluation": count, "loss": value, "elapsed": time.perf_counter()-start})
        return value, gradient
    try:
        result = minimize(objective, best, method="L-BFGS-B", jac=True, bounds=bounds,
                          options={"maxiter": budget["max_outer_iterations"], "maxfun": budget["max_full_evaluations"],
                                   "ftol": 1e-12, "gtol": 1e-7, "maxls": 20})
        status, message = "optimizer_returned", str(result.message)
        success, iterations = bool(result.success), int(result.nit)
        weights = np.array(result.x, copy=True)
    except BudgetStop as exc:
        status, message = str(exc), str(exc)
        success, iterations, weights = False, None, best
    return weights, {"status": status, "message": message, "optimizer_success": success,
        "outer_iterations": iterations, "full_passes": count, "sensitivity_calls": count,
        "posterior_moment_calls": 0, "conditional_q_calls": 0, "setup_seconds": setup_seconds,
        "elapsed_seconds": time.perf_counter()-start, "cpu_seconds": time.process_time()-cpu_start,
        "wall_budget_exceeded": time.perf_counter()-start > budget["wall_seconds"], "history": history}


def marked_fit(model):
    budget = PROTOCOL["em_budgets"]
    weights = np.zeros(model.dim)
    lower, upper = np.full(model.dim, -.7), np.full(model.dim, .7)
    passes = posterior_calls = sensitivity_calls = q_calls = observed_calls = 0
    history = []
    start, cpu_start = time.perf_counter(), time.process_time()
    status, success = "outer_iteration_budget", False
    for _ in range(budget["max_outer_steps"]):
        remaining = budget["max_full_passes"]-passes
        if remaining < 4:
            status = "full_pass_budget"
            break
        if time.perf_counter()-start >= budget["wall_seconds"]:
            status = "wall_budget"
            break
        weights, audit = em_step(model, weights, lower, upper,
            maxiter=budget["conditional_maxiter"], max_backtracks=min(30, remaining-3))
        posterior_calls += 1
        observed_calls += audit["observed_objective_calls"]
        q_calls += audit["surrogate_optimizer_calls"]
        value, gradient = model.objective_gradient(weights)
        sensitivity_calls += 1
        passes = posterior_calls+observed_calls+sensitivity_calls
        projected = float(np.max(np.abs(weights-np.clip(weights-gradient, lower, upper))))
        history.append({**audit, "observed_projected_gradient": projected, "loss": value,
                        "full_passes": passes, "elapsed": time.perf_counter()-start})
        if projected <= 1e-7:
            status, success = "observed_stationarity", True
            break
        if not audit["accepted"]:
            status = "no_accepted_gem_step"
            break
    return weights, {"status": status, "optimizer_success": success, "outer_iterations": len(history),
        "full_passes": passes, "posterior_moment_calls": posterior_calls, "sensitivity_calls": sensitivity_calls,
        "observed_objective_calls": observed_calls, "conditional_q_calls": q_calls, "setup_seconds": 0.,
        "elapsed_seconds": time.perf_counter()-start, "cpu_seconds": time.process_time()-cpu_start,
        "wall_budget_exceeded": time.perf_counter()-start > budget["wall_seconds"], "history": history}


def run():
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    sources = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in ROOT.iterdir()
               if p.name in ("persistent.py", "em.py", "torch_reference.py", "experiment.py", "PROTOCOL.json")}
    report = {"schema": "hcsn.persistent_passage.experiment.v1", "complete": False, "source_sha256": sources,
              "environment": {"python": platform.python_version(), "torch": torch.__version__,
              "numpy": np.__version__, "scipy": scipy.__version__, "platform": platform.platform(),
              "affinity": sorted(os.sched_getaffinity(0)), "threadpools": threadpool_info()}, "runs": []}
    grid = Grid(**PROTOCOL["grid"])
    start = time.perf_counter()
    for seed in PROTOCOL["seeds"]:
        test, test_hashes = make_data(seed+100000, PROTOCOL["test_size"], grid)
        for count in PROTOCOL["train_sizes"]:
            train, train_hashes = make_data(seed+count, count, grid)
            methods = list(PROTOCOL["methods"])
            np.random.default_rng(seed+count+700000).shuffle(methods)
            for method in methods:
                static = method == "fixed_boundary_analytic"
                training = Observation(train.features[:, :, :2] if static else train.features,
                                       train.durations, train.symbols, train.labels)
                testing = Observation(test.features[:, :, :2] if static else test.features,
                                      test.durations, test.symbols, test.labels)
                memory = "restart" if method == "restart_analytic" else "persistent"
                model = PersistentWrite(training, grid, memory=memory)
                row = {"seed": seed, "train_count": count, "method": method,
                       "train_sha256": train_hashes, "test_sha256": test_hashes}
                try:
                    weights, audit = marked_fit(model) if method == "persistent_marked_em" else direct_fit(model, method)
                    loss, gradient = model.objective_gradient(weights)
                    predicted_label = PersistentWrite(testing, grid, memory=memory).evidence(weights)
                    positive = np.where(test.labels == 1, predicted_label, 1-predicted_label)
                    pg = float(np.max(np.abs(weights-np.clip(weights-gradient, -.7, .7))))
                    row.update(audit)
                    row.update({"weights": weights.tolist(), "training_objective": loss,
                        "observed_projected_gradient": pg, "test_nll": float(-np.log(predicted_label).mean()),
                        "test_brier": float(np.mean((positive-(test.labels == 1))**2)),
                        "test_accuracy": float(np.mean((positive >= .5) == (test.labels == 1))),
                        "final_validation_full_passes_outside_training_budget": 2})
                except Exception as exc:
                    row.update({"status": "execution_failure", "error_type": type(exc).__name__, "error": str(exc)})
                report["runs"].append(row)
                report["elapsed_seconds"] = time.perf_counter()-start
                (ROOT/"RESULTS_LOCAL.json").write_text(json.dumps(report, indent=2, allow_nan=False)+"\n")
                print(json.dumps({key: row[key] for key in ("seed", "train_count", "method", "status", "test_nll", "elapsed_seconds") if key in row}), flush=True)
    report["complete"] = True
    report["elapsed_seconds"] = time.perf_counter()-start
    (ROOT/"RESULTS_LOCAL.json").write_text(json.dumps(report, indent=2, allow_nan=False)+"\n")


if __name__ == "__main__":
    run()
