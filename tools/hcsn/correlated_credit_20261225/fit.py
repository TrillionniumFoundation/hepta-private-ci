"""Paired registered experiments: independent versus shared-pressure inference."""

import argparse
import hashlib
import json
import os
import platform
import time
from pathlib import Path
import numpy as np
import scipy
from scipy.optimize import minimize
from model import SharedPressure, sample

PLAN = {
    "seeds": [202612250 + j for j in range(4)],
    "rho": [0.0, 0.75], "rho_definition": "conditional Gaussian noise correlation given X", "training_samples": [256, 1024],
    "validation_samples": 512, "test_samples": 2048,
    "steps": 12, "dimension": 24, "weight_norm": 0.4, "tau": 0.25,
    "nodes": 64, "iterations": 24, "prior_precision": 24.0,
    "pressure_prior_precision": 1.0, "validation_oracle_nll_allowance": 0.02,
    "methods": [
        "independent_em", "independent_lbfgs", "calibrated_em",
        "calibrated_lbfgs", "estimated_em", "estimated_lbfgs", "calibrated_autograd", "estimated_autograd",
    ],
    "selection": "best observed validation NLL including the common initial point",
    "timing": "initialization, fitting and per-iteration validation; excludes final test",
    "scope": "synthetic endpoint supervision, one Gaussian common factor, no hidden writes",
}


def configured_model(data, nodes):
    return SharedPressure(
        data, nodes=nodes, tau=PLAN["tau"], lam=PLAN["prior_precision"],
        pressure_lam=PLAN["pressure_prior_precision"],
    )


def initialize(data):
    model = configured_model(data, nodes=1)
    direction = -model.objective_gradient(np.zeros(model.dim), 0)[1]
    norm = np.linalg.norm(direction)
    if not np.isfinite(norm) or norm < 1e-12:
        raise ArithmeticError("initial direction")
    return 0.25 * direction / norm


def fit(train, validation, kappa_true, name, threshold, iterations):
    start = time.perf_counter()
    w = initialize(train)
    independent = name.startswith("independent")
    joint = name.startswith("estimated")
    kappa = 0.0 if independent else (0.25 if joint else kappa_true)
    nodes = 1 if independent else PLAN["nodes"]
    model = SharedPressure(train, nodes=nodes)
    val = SharedPressure(validation, nodes=nodes)
    trajectory = []
    best = {"loss": float("inf")}
    calls = 0
    automatic = None
    if name.endswith("_autograd"):
        from torch_check import AutogradObjective
        automatic = AutogradObjective(model, kappa, joint)

    def save(guess, pressure):
        score = val.metrics(guess, pressure)["nll"]
        elapsed = time.perf_counter() - start
        objective = model.objective_gradient(guess, pressure, joint=joint)[0]
        trajectory.append({
            "validation_nll": score, "objective": objective, "seconds": elapsed,
        })
        if score < best["loss"]:
            best.update(loss=score, w=guess.copy(), kappa=float(pressure))
        return objective

    save(w, kappa)
    if name.endswith("_em"):
        for _ in range(iterations):
            w, kappa = model.em_step(w, kappa, joint=joint)
            value = save(w, kappa)
            if value > trajectory[-2]["objective"] + 1e-8:
                raise ArithmeticError("EM posterior objective increased")
        optimizer = {"status": "fixed_iteration_budget", "function_calls": iterations}
    else:
        initial = np.r_[w, kappa] if joint else w.copy()

        def objective(theta):
            nonlocal calls
            calls += 1
            if automatic is not None:
                return automatic(theta)
            return model.objective_gradient(
                theta[:-1] if joint else theta, float(theta[-1]) if joint else kappa,
                joint=joint,
            )

        def callback(theta):
            save(theta[:-1] if joint else theta, float(theta[-1]) if joint else kappa)

        bounds = [(None, None)] * len(w) + [(0.0, None)] if joint else None
        result = minimize(
            objective, initial, jac=True, method="L-BFGS-B", bounds=bounds,
            callback=callback, options={"maxiter": iterations, "ftol": 1e-11, "gtol": 1e-6},
        )
        optimizer = {
            "status": str(result.message), "success": bool(result.success),
            "function_calls": calls, "iterations": int(result.nit),
        }
    elapsed = time.perf_counter() - start
    reached = [r["seconds"] for r in trajectory if r["validation_nll"] <= threshold]
    return {
        "method": name, "w": best["w"].tolist(), "kappa": best["kappa"],
        "validation_nll": best["loss"], "total_seconds": elapsed,
        "first_threshold_seconds": reached[0] if reached else None,
        "threshold": threshold, "trajectory": trajectory, "optimizer": optimizer,
    }


def run(seed, rho, n, iterations=40):
    rng = np.random.default_rng(seed)
    w = rng.normal(size=PLAN["dimension"])
    w *= PLAN["weight_norm"] / np.linalg.norm(w)
    kappa = PLAN["tau"] * np.sqrt(rho / (1 - rho))
    full = sample(rng, 1024, PLAN["steps"], w, kappa, tau=PLAN["tau"])
    train = tuple(a[:n] for a in full)
    validation = sample(rng, PLAN["validation_samples"], PLAN["steps"], w, kappa, tau=PLAN["tau"])
    test = sample(rng, PLAN["test_samples"], PLAN["steps"], w, kappa, tau=PLAN["tau"])
    oracle = SharedPressure(validation, nodes=128).metrics(w, kappa)["nll"]
    threshold = oracle + PLAN["validation_oracle_nll_allowance"]
    test_oracle = SharedPressure(test, nodes=128).metrics(w, kappa)
    # Rotate execution order deterministically; retain every method and every seed.
    names = PLAN["methods"]
    offset = seed % len(names)
    names = names[offset:] + names[:offset]
    records = []
    for name in names:
        result = fit(train, validation, kappa, name, threshold, iterations)
        fitted = np.asarray(result["w"])
        evaluated = SharedPressure(test, nodes=128).metrics(fitted, result["kappa"])
        result["test"] = evaluated
        result["cosine_to_truth"] = float(
            (fitted @ w) / (np.linalg.norm(fitted) * np.linalg.norm(w))
        )
        check_data = tuple(a[:64] for a in test)
        low = SharedPressure(check_data, nodes=64).terms(fitted, result["kappa"])
        high = SharedPressure(check_data, nodes=128).terms(fitted, result["kappa"])
        result["quadrature_64_128_max_evidence_difference"] = float(np.max(abs(
            low["evidence"] - high["evidence"]
        )))
        reference128 = SharedPressure(check_data, nodes=128)
        reference256 = SharedPressure(check_data, nodes=256)
        a, ga = reference128.objective_gradient(fitted, result["kappa"], joint=True)
        b, gb = reference256.objective_gradient(fitted, result["kappa"], joint=True)
        result["quadrature_128_256"] = {
            "samples": len(check_data[0]),
            "mean_nll_absolute_difference": abs(a - b) / len(check_data[0]),
            "mean_gradient_max_absolute_difference": float(np.max(abs(ga - gb))) / len(check_data[0]),
            "scope": "resolution diagnostic at the fitted point, not a uniform integration bound",
        }
        records.append(result)
    return {
        "seed": seed, "rho": rho, "n": n, "true_kappa": kappa,
        "oracle_test": test_oracle, "oracle_validation_nll": oracle, "results": records,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--pilot", action="store_true")
    parser.add_argument("--out", default="results")
    parser.add_argument("--without-autograd", action="store_true")
    args = parser.parse_args()
    if args.without_autograd:
        PLAN["methods"] = [m for m in PLAN["methods"] if not m.endswith("_autograd")]
    else:
        import torch
        torch.set_num_threads(1)
        torch.set_num_interop_threads(1)
        PLAN["torch_version"] = torch.__version__
    destination = Path(args.out)
    destination.mkdir(parents=True, exist_ok=False)
    plan = {
        **PLAN, "pilot": args.pilot,
        "environment": {
            "python": platform.python_version(), "numpy": np.__version__,
            "scipy": scipy.__version__, "machine": platform.machine(),
            "platform": platform.system(), "processor": platform.processor(),
            "thread_environment": {key: os.environ.get(key) for key in [
                "OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS",
                "VECLIB_MAXIMUM_THREADS",
            ]},
        },
        "sources_sha256": {
            p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
            for p in ["model.py", "check.py", "fit.py", "torch_check.py"]
        },
    }
    (destination / "plan.json").write_text(json.dumps(plan, indent=2) + "\n")
    seeds = PLAN["seeds"][:1] if args.pilot else PLAN["seeds"]
    correlations = [0.75] if args.pilot else PLAN["rho"]
    sizes = [256] if args.pilot else PLAN["training_samples"]
    for seed in seeds:
        for rho in correlations:
            for n in sizes:
                result = run(seed, rho, n, 8 if args.pilot else PLAN["iterations"])
                filename = "seed_%s_rho_%s_n_%s.json" % (seed, rho, n)
                (destination / filename).write_text(
                    json.dumps(result, indent=2, allow_nan=False) + "\n"
                )
                print(json.dumps({
                    "file": filename,
                    "results": [{
                        "method": r["method"], "nll": r["test"]["nll"],
                        "accuracy": r["test"]["accuracy"], "seconds": r["total_seconds"],
                        "kappa": r["kappa"],
                        "quadrature": r["quadrature_64_128_max_evidence_difference"],
                    } for r in result["results"]],
                }), flush=True)
