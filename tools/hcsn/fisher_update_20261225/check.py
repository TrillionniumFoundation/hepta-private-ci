"""Independent QP, probability-difference and failure-cost checks."""
import hashlib
import json
from pathlib import Path
import sys
import time
import numpy as np
from scipy.optimize import minimize

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent/"coupled_force_20261225"))
from fit import generate, model, P
from natural import observed_fisher, box_quadratic_step, fit_fisher


def run():
    started = time.perf_counter()
    rng = np.random.default_rng(149017)
    qp_rows = []
    for i in range(24):
        dim = 2+i%5
        matrix = rng.normal(size=(dim, dim))
        h = matrix.T @ matrix+.3*np.eye(dim)
        g = rng.normal(size=dim)
        lo, hi = -rng.uniform(.02, 1, dim), rng.uniform(.02, 1, dim)
        step, audit = box_quadratic_step(g, h, lo, hi)
        oracle = minimize(lambda x: float(g @ x+.5*x @ h @ x), np.zeros(dim),
                          jac=lambda x: g+h @ x, method="SLSQP", bounds=list(zip(lo, hi)),
                          options={"ftol": 1e-13, "maxiter": 300})
        error = abs(float(g @ step+.5*step @ h @ step)-float(oracle.fun))
        assert oracle.success and error < 2e-9
        qp_rows.append({"dimension": dim, "objective_error": error, **audit})
    current = model(generate(16701, 16))
    probability_rows = []
    for weights in [np.array([.4, .1, -.1, .3, .3]), np.array([.6, -.2, .2, .7, .5])]:
        loss, gradient, information = observed_fisher(current, weights)
        f, grad = current.objective_gradient(weights)
        assert abs(loss-f) < 1e-12 and np.max(abs(gradient-grad)) < 1e-10
        def probabilities(w):
            value, _, _ = current.state(w)
            return value[:, 1, :].sum(axis=1)/value.sum(axis=(1, 2))
        p = probabilities(weights)
        fd = np.empty((current.n, current.dim))
        eps = 1e-4
        for j in range(current.dim):
            shift = eps*np.eye(current.dim)[j]
            fd[:, j] = (-probabilities(weights+2*shift)+8*probabilities(weights+shift)
                        -8*probabilities(weights-shift)+probabilities(weights-2*shift))/(12*eps)
        active = ~np.all(current.symbols == current.symbols[:, :1], axis=1)
        reference = fd[active].T @ (fd[active]/(p[active]*(1-p[active]))[:, None])+current.lam*np.eye(current.dim)
        error = float(np.max(np.abs(reference-information)))
        assert error < 1e-7
        probability_rows.append({"finite_difference_fisher_error": error,
                                  "minimum_regularized_eigenvalue": float(np.linalg.eigvalsh(information).min())})
    lower, upper = np.array(P["lower"]), np.array(P["upper"])
    fit = fit_fisher(current, P["initializations"][0]["parameters"], lower, upper, max_calls=40, max_seconds=15)
    assert fit["failure"] is None and fit["full_filter_attempts"] <= 40
    for update in fit["updates"]:
        if update["accepted"]:
            assert update["new_loss"] <= update["old_loss"]

    class FaultModel:
        """Declared injected numerical failure; actual model runs before it."""
        def __init__(self, original):
            self.original, self.calls = original, 0
        def __getattr__(self, name):
            return getattr(self.original, name)
        def state(self, weights, *, gradient=False):
            self.calls += 1
            if self.calls == 2:
                raise ArithmeticError("declared injected second sensitivity failure")
            return self.original.state(weights, gradient=gradient)
    fault = fit_fisher(FaultModel(current), P["initializations"][0]["parameters"], lower, upper)
    assert fault["status"] == "execution_failure" and fault["full_filter_attempts"] > fault["full_filter_completed"]
    assert fault["history"][-1]["status"] == "failed" and fault["training_seconds"] > 0 and fault["parameters"] is not None
    result = {"schema": "hcsn.explicit_fisher.checks.v1", "qp_independent_oracle": qp_rows,
              "probability_finite_differences": probability_rows, "monotone_fit": fit,
              "injected_failure": fault, "elapsed_seconds": time.perf_counter()-started,
              "source_sha256": {name: hashlib.sha256((HERE/name).read_bytes()).hexdigest()
                                 for name in ("natural.py", "check.py", "PROTOCOL.json")}}
    (HERE/"CHECKS.json").write_text(json.dumps(result, indent=2, allow_nan=False)+"\n")
    print(json.dumps({"qp_cases": len(qp_rows), "qp_max_error": max(r["objective_error"] for r in qp_rows),
        "fisher_max_error": max(r["finite_difference_fisher_error"] for r in probability_rows),
        "fit_status": fit["status"], "failure_cost_preserved": True, "seconds": result["elapsed_seconds"]}, indent=2))


if __name__ == "__main__":
    run()
