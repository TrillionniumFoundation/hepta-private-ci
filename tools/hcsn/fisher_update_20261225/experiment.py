"""Paired rerun of analytic L-BFGS and explicit Fisher updates on frozen data."""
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
import torch
from threadpoolctl import threadpool_info

HERE = Path(__file__).resolve().parent
COUPLED = HERE.parent/"coupled_force_20261225"
sys.path.insert(0, str(COUPLED))
from fit import generate, model, score, digest, P
from natural import fit_fisher


def baseline(current, initial):
    started, cpu_started = time.perf_counter(), time.process_time()
    attempts, completed = 0, 0
    best, best_value, history = None, float("inf"), []
    status, failure = "not_started", None
    class BudgetStop(RuntimeError):
        pass
    def objective(weights):
        nonlocal attempts, completed, best, best_value
        if attempts >= 96:
            raise BudgetStop("full_filter_cap")
        if time.perf_counter()-started >= 15:
            raise BudgetStop("training_wall_cap")
        attempts += 1
        start = time.perf_counter()
        record = {"attempt": attempts, "kind": "analytic_gradient", "weights": weights.tolist()}
        try:
            loss, gradient = current.objective_gradient(weights)
            completed += 1
            if loss < best_value:
                best, best_value = weights.copy(), loss
            record.update({"status": "completed", "objective": loss})
            return loss, gradient
        except Exception as exc:
            record.update({"status": "failed", "error_type": type(exc).__name__, "error": str(exc)})
            raise
        finally:
            record.update({"call_seconds": time.perf_counter()-start, "elapsed_seconds": time.perf_counter()-started})
            history.append(record)
    try:
        result = minimize(objective, np.array(initial, dtype=float), jac=True, method="L-BFGS-B",
            bounds=list(zip(P["lower"], P["upper"])),
            options={**P["lbfgsb"], "maxiter": 40, "maxfun": 96})
        status = str(result.message)
    except BudgetStop as exc:
        status = str(exc)
    except Exception as exc:
        status, failure = "execution_failure", {"type": type(exc).__name__, "message": str(exc)}
    return {"method": "analytic_lbfgsb", "parameters": None if best is None else best.tolist(),
        "objective": None if best is None else float(best_value), "status": status, "failure": failure,
        "full_filter_attempts": attempts, "full_filter_completed": completed, "history": history,
        "training_seconds": time.perf_counter()-started, "training_cpu_seconds": time.process_time()-cpu_started,
        "wall_cap_overrun": time.perf_counter()-started > 15}


def run():
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    output = HERE/"RESULTS_CPU2.json"
    if output.exists():
        raise FileExistsError("refusing to overwrite a previous formal panel")
    report = {"schema": "hcsn.explicit_fisher.panel.v1", "complete": False, "runs": [],
        "environment": {"python": platform.python_version(), "numpy": np.__version__, "scipy": scipy.__version__,
                        "torch": torch.__version__, "affinity": sorted(os.sched_getaffinity(0)), "threadpools": threadpool_info()},
        "source_sha256": {str(p.relative_to(HERE.parent)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in [HERE/"natural.py", HERE/"experiment.py", HERE/"PROTOCOL.json",
                      COUPLED/"coupled.py", COUPLED/"fit.py", COUPLED/"PROTOCOL.json", COUPLED/"CURVES.json"]}}
    started = time.perf_counter()
    for seed in P["seeds"]:
        test_data = generate(seed+2000, P["test_size"])
        valid_data = generate(seed+1000, P["validation_size"])
        for count in P["train_sizes"]:
            training = generate(seed, count)
            identities = {"train": digest(training), "validation": digest(valid_data), "test": digest(test_data)}
            for start_id, initial in enumerate(P["initializations"]):
                methods = ["analytic_lbfgsb", "explicit_fisher"]
                np.random.default_rng(seed+count+start_id+430000).shuffle(methods)
                for method in methods:
                    row = {"seed": seed, "n": count, "initialization": initial["name"], "data_sha256": identities}
                    setup = time.perf_counter()
                    current = model(training)
                    row["setup_seconds"] = time.perf_counter()-setup
                    outcome = (baseline(current, initial["parameters"]) if method == "analytic_lbfgsb" else
                        fit_fisher(current, initial["parameters"], P["lower"], P["upper"]))
                    row.update(outcome)
                    validation_start = time.perf_counter()
                    try:
                        if row["parameters"] is not None:
                            weights = np.array(row["parameters"])
                            loss, gradient = current.objective_gradient(weights)
                            pg = float(np.max(abs(weights-np.clip(weights-gradient, P["lower"], P["upper"]))))
                            row.update({"verified_objective": loss, "observed_projected_gradient": pg,
                                        "validation": score(model(valid_data), weights), "test": score(model(test_data), weights)})
                    except Exception as exc:
                        row["validation_failure"] = {"type": type(exc).__name__, "message": str(exc)}
                    row["validation_seconds"] = time.perf_counter()-validation_start
                    report["runs"].append(row)
                    report["elapsed_seconds"] = time.perf_counter()-started
                    output.write_text(json.dumps(report, indent=2, allow_nan=False)+"\n")
                    print(json.dumps({k: row[k] for k in ("seed", "n", "initialization", "method", "status", "objective", "training_seconds", "test") if k in row}), flush=True)
    report["complete"] = True
    report["elapsed_seconds"] = time.perf_counter()-started
    output.write_text(json.dumps(report, indent=2, allow_nan=False)+"\n")


if __name__ == "__main__":
    run()
