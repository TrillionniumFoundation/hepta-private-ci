"""Fixed synthetic panel for renewal pressure; same SciPy optimizer comparison."""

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
from renewal import RenewingPressure, sample

PLAN = dict(
    seeds=[20261225120+j for j in range(4)], persistence=[0., .5, .9],
    training_samples=512, validation_samples=512, test_samples=2048,
    steps=8, dimension=8, weight_norm=.4, true_kappa=.25*3**.5, tau=.25,
    nodes=64, iterations=32, prior_precision=8., pressure_prior_precision=1.,
    methods=["static_em", "renewal_em", "renewal_lbfgs", "renewal_autograd"],
    validation_oracle_allowance=.02,
    selection="minimum validation NLL, including initialization",
    timing="construction, updates, forward-only train/validation monitoring; excludes final test",
    scope="synthetic continuous-Gaussian refreshing pressure; finite GH likelihood fit",
)


def configured(data, nodes=None):
    return RenewingPressure(
        data, nodes=PLAN["nodes"] if nodes is None else nodes, tau=PLAN["tau"],
        lam=PLAN["prior_precision"], pressure_lam=PLAN["pressure_prior_precision"],
    )


def fit(train, validation, name, threshold):
    start = time.perf_counter()
    model, val = configured(train), configured(validation)
    static = name == "static_em"
    w, kappa, alpha = np.zeros(model.dim), .25, 1. if static else .5
    best, trajectory = dict(loss=float("inf")), []
    calls = 0
    automatic = None
    if name.endswith("autograd"):
        from torch_check import AutogradObjective
        automatic = AutogradObjective(model, kappa, alpha)

    def save(w, kappa, alpha):
        objective = model.objective(w, kappa, alpha, joint_kappa=True)
        score = val.metrics(w, kappa, alpha)["nll"]
        elapsed = time.perf_counter()-start
        trajectory.append(dict(objective=objective, validation_nll=score, seconds=elapsed))
        if score < best["loss"]:
            best.update(loss=score, w=w.copy(), kappa=float(kappa), alpha=float(alpha))

    save(w, kappa, alpha)
    if name.endswith("_em"):
        for _ in range(PLAN["iterations"]):
            w, kappa, alpha = model.em_step(w, kappa, alpha, True, not static)
            save(w, kappa, alpha)
            if trajectory[-1]["objective"] > trajectory[-2]["objective"]+1e-8:
                raise ArithmeticError("EM posterior objective increased")
        optimizer = dict(status="fixed_EM_iteration_budget", iterations=PLAN["iterations"])
    else:
        def objective(theta):
            nonlocal calls
            calls += 1
            if automatic is not None:
                return automatic(theta)
            return model.objective_gradient(theta[:-2], theta[-2], theta[-1], True, True)

        def callback(theta):
            save(theta[:-2], theta[-2], theta[-1])

        result = minimize(
            objective, np.r_[w, kappa, alpha], jac=True, method="L-BFGS-B",
            bounds=[(None, None)]*len(w)+[(0., None), (0., 1.)],
            callback=callback,
            options=dict(maxiter=PLAN["iterations"], ftol=1e-11, gtol=1e-6),
        )
        optimizer = dict(status=str(result.message), success=bool(result.success),
                         iterations=int(result.nit), objective_calls=calls)
    seconds = time.perf_counter()-start
    first = [r["seconds"] for r in trajectory if r["validation_nll"] <= threshold]
    return dict(
        method=name, w=best["w"].tolist(), kappa=best["kappa"], alpha=best["alpha"],
        validation_nll=best["loss"], trajectory=trajectory, optimizer=optimizer,
        complete_seconds=seconds, first_threshold_seconds=first[0] if first else None,
        threshold=threshold,
    )


def run(seed, alpha):
    rng = np.random.default_rng(seed)
    w = rng.normal(size=PLAN["dimension"])
    w *= PLAN["weight_norm"]/np.linalg.norm(w)
    def dataset(n):
        return sample(rng, n, PLAN["steps"], w, PLAN["true_kappa"], alpha, PLAN["tau"])
    train = dataset(PLAN["training_samples"])
    validation = dataset(PLAN["validation_samples"])
    test = dataset(PLAN["test_samples"])
    val_oracle = configured(validation, 128).metrics(w, PLAN["true_kappa"], alpha)
    test_oracle = configured(test, 128).metrics(w, PLAN["true_kappa"], alpha)
    threshold = val_oracle["nll"]+PLAN["validation_oracle_allowance"]
    names = PLAN["methods"]
    offset = seed % len(names)
    records = []
    for name in names[offset:]+names[:offset]:
        record = fit(train, validation, name, threshold)
        guess, kappa, persistence = np.array(record["w"]), record["kappa"], record["alpha"]
        record["test"] = configured(test, 128).metrics(guess, kappa, persistence)
        diagnostic = tuple(a[:64] for a in test)
        low, high = configured(diagnostic, 128), configured(diagnostic, 256)
        f, g = low.objective_gradient(guess, kappa, persistence, True, True)
        ff, gg = high.objective_gradient(guess, kappa, persistence, True, True)
        record["resolution_128_256"] = dict(
            samples=64, mean_nll_difference=abs(f-ff)/64,
            mean_gradient_max_difference=float(np.max(abs(g-gg)))/64,
        )
        records.append(record)
    return dict(seed=seed, true_alpha=alpha, oracle_validation=val_oracle,
                oracle_test=test_oracle, results=records)


if __name__ == "__main__":
    import torch
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default="results")
    args = parser.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=False)
    environment = dict(
        python=platform.python_version(), numpy=np.__version__, scipy=scipy.__version__,
        torch=torch.__version__, machine=platform.machine(), system=platform.system(),
        threads={key: os.environ.get(key) for key in [
            "OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "VECLIB_MAXIMUM_THREADS"]},
    )
    sources = {name: hashlib.sha256(Path(name).read_bytes()).hexdigest()
               for name in ["renewal.py", "check.py", "torch_check.py", "fit.py"]}
    plan = dict(PLAN, environment=environment, source_sha256=sources)
    (out/"plan.json").write_text(json.dumps(plan, indent=2, allow_nan=False)+"\n")
    for seed in PLAN["seeds"]:
        for alpha in PLAN["persistence"]:
            record = run(seed, alpha)
            filename = "seed_%s_alpha_%s.json" % (seed, alpha)
            (out/filename).write_text(json.dumps(record, indent=2, allow_nan=False)+"\n")
            print(json.dumps(dict(
                file=filename,
                results=[{k: r[k] for k in [
                    "method", "kappa", "alpha", "test", "complete_seconds",
                    "first_threshold_seconds", "resolution_128_256",
                ]} for r in record["results"]],
            )), flush=True)
