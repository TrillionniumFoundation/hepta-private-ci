"""Frozen synthetic optimizer panel; explicit partial runs retain missing AD status."""
import os
for _name in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[_name] = "1"
import argparse
import hashlib
import json
from pathlib import Path
import platform
import sys
from time import perf_counter
import numpy as np
import scipy
from scipy.optimize import minimize
from boundary import LearnedBoundaryWrite, FIXED_SOURCE_SHA256
from check import fixture

HERE = Path(__file__).resolve().parent
PROTOCOL = json.loads((HERE/"PROTOCOL.json").read_text())
TRUTH = np.array(PROTOCOL["truth_drift"]+PROTOCOL["truth_boundary"])


class BudgetStop(RuntimeError):
    pass


class Budget:
    def __init__(self, evaluate):
        self.inner, self.start = evaluate, perf_counter()
        self.calls, self.history, self.best_theta, self.best = 0, [], None, float("inf")

    def evaluate(self, theta, gradient=True, moments=False):
        if self.calls >= PROTOCOL["max_full_data_evaluations"]:
            raise BudgetStop("full_data_evaluation_cap")
        if perf_counter()-self.start >= PROTOCOL["max_train_seconds"]:
            raise BudgetStop("training_wall_cap")
        value = self.inner(theta, gradient=gradient, moments=moments)
        self.calls += 1
        if value["objective"] < self.best:
            self.best, self.best_theta = value["objective"], np.array(theta, copy=True)
        self.history.append(dict(call=self.calls, seconds=perf_counter()-self.start,
            objective=value["objective"], best_objective=self.best, moments=bool(moments)))
        return value


def score(model, theta):
    fit, oracle = model.evaluate(theta, gradient=False), model.evaluate(TRUTH, gradient=False)
    probability = np.where(model.y == 1, fit["evidence"], 1-fit["evidence"])
    return dict(nll=fit["nll"], accuracy=float(np.mean((probability >= .5) == (model.y == 1))),
                brier=float(np.mean((probability-(model.y == 1))**2)),
                distance_rmse=float(np.sqrt(np.mean((fit["distance"]-oracle["distance"])**2))),
                drift_rmse=float(np.sqrt(np.mean((fit["drift"]-oracle["drift"])**2))),
                oracle_nll=oracle["nll"])


def fisher_eigenvalues(model, theta):
    value = model.evaluate(theta)
    p, q = value["kernel"]["hit"], value["kernel"]["survival"]
    chain = model.state(theta)[-1]
    dp = np.concatenate((value["kernel"]["d_hit_drift"][..., None]*model.X,
        (value["kernel"]["d_hit_distance"]*chain)[..., None]*model.A), axis=-1)
    probability, derivative = (model.symbols[:, 0] == 1).astype(float), np.zeros((model.n, len(theta)))
    for j in range(model.steps):
        target = (model.symbols[:, j+1] == 1).astype(float)
        derivative = q[:, j, None]*derivative + (target-probability)[:, None]*dp[:, j]
        probability = q[:, j]*probability + p[:, j]*target
    interior = (probability > 0) & (probability < 1)
    if np.any(abs(derivative[~interior]) > 1e-12):
        raise ArithmeticError("nonzero score at deterministic design")
    scaled = derivative[interior]/np.sqrt(probability[interior]*(1-probability[interior]))[:, None]
    return np.linalg.eigvalsh(scaled.T@scaled/model.n).tolist()


def fit_one(observation, method, initial):
    setup_start = perf_counter()
    model = LearnedBoundaryWrite(observation)
    backend = model
    if method == "torch_lbfgsb":
        from torch_backend import TorchLikelihood
        backend = TorchLikelihood(model)
    tracker = Budget(backend.evaluate)
    setup_seconds = tracker.start-setup_start
    model.evaluate = tracker.evaluate
    theta = np.array(initial, dtype=float)
    lower, upper = np.array(PROTOCOL["lower_bounds"]), np.array(PROTOCOL["upper_bounds"])
    if method == "fixed_boundary":
        lower[model.dim:] = upper[model.dim:] = 0.
        theta[model.dim:] = 0.
    iterations, audits, status = 0, [], "outer_iteration_cap"
    tracker.evaluate(theta)
    try:
        if method == "hybrid_gem":
            for _ in range(PROTOCOL["max_outer_iterations"]):
                theta, audit = model.gem_step(theta, lower, upper)
                audits.append(audit)
                iterations += 1
        else:
            iterations = None
            def objective(parameters):
                value = tracker.evaluate(parameters)
                return value["objective"], value["gradient"]
            result = minimize(objective, theta, jac=True, method="L-BFGS-B",
                bounds=list(zip(lower, upper)),
                options={**{k:v for k,v in PROTOCOL["optimizer"].items() if k != "name"},
                         "maxiter":PROTOCOL["max_outer_iterations"]})
            iterations, status = int(result.nit), str(result.message)
    except BudgetStop as stop:
        status = str(stop)
    return dict(method=method, parameters=tracker.best_theta.tolist(),
                objective=tracker.best, full_data_evaluations=tracker.calls,
                training_seconds=perf_counter()-tracker.start, setup_seconds=setup_seconds,
                iterations=iterations, status=status, history=tracker.history, gem_updates=audits)


def digest_observation(observation):
    digest = hashlib.sha256()
    for item in (observation.features, observation.boundary_features, observation.sigma,
                 observation.window, observation.symbols, observation.label):
        array = np.asarray(item)
        digest.update(str((array.shape, array.dtype.str)).encode())
        digest.update(array.tobytes())
    return digest.hexdigest()


def persist(path, result):
    temporary = path.with_suffix(path.suffix+".tmp")
    temporary.write_text(json.dumps(result, indent=2, sort_keys=True, allow_nan=False)+"\n")
    temporary.replace(path)


def run(methods, output):
    if output.exists():
        raise FileExistsError("evidence output already exists; use a fresh path")
    if not methods or len(set(methods)) != len(methods) or not set(methods) <= set(PROTOCOL["methods"]):
        raise ValueError("nonempty unique protocol method subset required")
    source = {p.name:hashlib.sha256(p.read_bytes()).hexdigest()
              for p in [HERE/name for name in ("boundary.py", "check.py", "fit.py", "torch_backend.py", "PROTOCOL.json")]}
    report = dict(schema="hepta.hcsn.learned-boundary.optimizer-panel.v1", status="running",
        protocol=PROTOCOL, source_sha256=source, dependency_sha256=FIXED_SOURCE_SHA256,
        methods=methods, complete_matrix=set(methods) == set(PROTOCOL["methods"]),
        synthetic_only=True, environment=dict(python=sys.version,executable=sys.executable,
            numpy=np.__version__,scipy=scipy.__version__,platform=platform.platform(),threads=1),
        rows=[], designs=[], small_sample_preflight=[])
    if "torch_lbfgsb" in methods:
        import torch
        from torch_backend import parity
        torch.set_num_threads(1)
        torch.set_num_interop_threads(1)
        report["environment"]["torch"] = torch.__version__
        report["torch_parity"] = parity(LearnedBoundaryWrite(fixture(seed=2026122550, n=64)))
    else:
        report["torch_parity"] = "not_run; no AD speed conclusion"
    LearnedBoundaryWrite(fixture(seed=2026122550,n=64)).objective_gradient(np.zeros(7))
    for initialization in PROTOCOL["initializations"]:
        for method in methods:
            row = fit_one(fixture(seed=2026122550,n=64),method,initialization["parameters"])
            row["initialization"] = initialization["name"]
            report["small_sample_preflight"].append(row)
    persist(output, report)
    for n in PROTOCOL["train_sizes"]:
        for seed in PROTOCOL["seeds"]:
            datasets = [fixture(seed=seed+offset,n=size) for offset,size in
                        [(0,n),(1000,PROTOCOL["validation_size"]),(2000,PROTOCOL["test_size"])]]
            models = [LearnedBoundaryWrite(data) for data in datasets]
            order = np.random.default_rng(seed+n).permutation(methods).tolist()
            report["designs"].append(dict(seed=seed,n=n,method_order=order,
                data_sha256=[digest_observation(data) for data in datasets],
                training_fisher_eigenvalues_at_truth=fisher_eigenvalues(models[0],TRUTH)))
            for initialization in PROTOCOL["initializations"]:
                for method in order:
                    try:
                        row = fit_one(datasets[0],method,initialization["parameters"])
                        scoring_start = perf_counter()
                        theta = np.array(row["parameters"])
                        row.update(validation=score(models[1],theta),test=score(models[2],theta),
                                   parameter_error=float(np.linalg.norm(theta-TRUTH)))
                        row["scoring_seconds"] = perf_counter()-scoring_start
                    except Exception as error:
                        row = dict(method=method,status="failed",
                                   error_type=type(error).__name__,error=str(error))
                    row.update(seed=seed,n=n,initialization=initialization["name"])
                    report["rows"].append(row)
                    persist(output,report)
                    print(json.dumps({k:row[k] for k in ("seed","n","initialization","method","status",
                        "objective","training_seconds","full_data_evaluations","test","error") if k in row}),flush=True)
    report["status"] = "passed" if all(r["status"] != "failed" for r in report["rows"]) else "failed"
    persist(output,report)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out",type=Path,required=True)
    parser.add_argument("--methods",default=",".join(PROTOCOL["methods"]))
    args = parser.parse_args()
    run(args.methods.split(","),args.out)
