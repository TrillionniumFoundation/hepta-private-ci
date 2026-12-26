"""Hessian-vector, PCG, and matched complete dense/MF solver comparisons."""
import json
from pathlib import Path
import sys
from time import perf_counter

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from check import BinaryIntervals, independent_epigraph
from logit_edit import ProtectedLogit
from mf_logit import MatrixFreeLogit
from pcg import solve_pcg


def run():
    started = perf_counter()
    rng = np.random.default_rng(2026122587)
    cases = []
    hvp_error = 0.
    for case in range(8):
        n, d = 2 + case % 4, 3 + case % 3
        x = rng.normal(size=(n, d)) / np.sqrt(d)
        w0 = rng.normal(size=(d, 2)) * .3
        columns = np.eye(d)[:, :case % 2]
        if case % 2:
            lower = rng.uniform(.1, .25, n)
            upper = rng.uniform(.7, .9, n)
        else:
            lower = rng.uniform(.55, .7, n)
            upper = np.minimum(lower + .15, .95)
        domain = BinaryIntervals(lower, upper)
        dense, matrix_free = [solver(x, w0, columns, lam=.5) for solver in (ProtectedLogit, MatrixFreeLogit)]
        times = []
        results = []
        for solver in (dense, matrix_free):
            at = perf_counter()
            delta, audit = solver.solve(domain, max_outer=1024, max_seconds=10., tol=1e-9)
            times.append(perf_counter() - at)
            results.append((delta, audit))
        independent = independent_epigraph(x, w0, columns, domain, .5)
        dense_delta, dense_audit = results[0]
        mf_delta, mf_audit = results[1]
        assert abs(mf_audit["upper"] - independent.fun) < 2e-8
        assert abs(dense_audit["upper"] - mf_audit["upper"]) < 2e-8
        assert np.max(abs(dense_delta - mf_delta)) < 2e-5
        fixed = dense.fixed_target(np.zeros_like(dense.v.T @ dense_delta), domain.project(np.zeros_like(dense.base)), hessian=True)
        local = np.random.default_rng(1200 + case)
        for _ in range(3):
            direction = local.normal(size=(dense.z.shape[1], dense.base.shape[1]))
            reference = (fixed["hessian"] @ direction.ravel()).reshape(direction.shape)
            actual = matrix_free.hessian_vector(direction, fixed["q"])
            error = float(np.max(abs(actual-reference), initial=0.))
            hvp_error = max(hvp_error, error)
            assert error < 2e-12
        cases.append(dict(case=case, dense_upper=dense_audit["upper"], mf_upper=mf_audit["upper"],
                          independent_value=float(independent.fun), mf_gap=mf_audit["gap"],
                          maximum_delta_difference=float(np.max(abs(dense_delta-mf_delta))),
                          dense_seconds=times[0], mf_seconds=times[1],
                          dense_outer=len(dense_audit["history"])-1, mf_outer=len(mf_audit["history"])-1,
                          pcg_solves=len(mf_audit["linear_solves"]),
                          pcg_iterations=sum(row["iterations"] for row in mf_audit["linear_solves"]),
                          fallback_count=sum(row["gradient_fallback"] for row in mf_audit["linear_solves"])))

    pcg_cases = []
    for dimension in (4, 8, 16, 32):
        a = rng.normal(size=(dimension, dimension))
        h = a.T @ a + .5*np.eye(dimension)
        rhs = rng.normal(size=(dimension, 1))
        answer, audit = solve_pcg(lambda value: h @ value, rhs, np.diag(h)[:, None], rtol=1e-11, maxiter=128)
        oracle = np.linalg.solve(h, rhs)
        error = float(np.max(abs(answer-oracle)))
        assert audit["converged"] and error < 2e-9
        pcg_cases.append(dict(dimension=dimension, maximum_error=error, audit=audit))
    _, capped = solve_pcg(lambda value: h @ value, rhs, np.diag(h)[:, None], rtol=1e-12, maxiter=1)
    assert not capped["converged"] and capped["status"] == "iteration_budget"
    progress = {}
    calls = 0

    def failing_hvp(value):
        nonlocal calls
        result = h @ value
        calls += 1
        if calls == 2:
            raise RuntimeError("deliberate failure after actual Hessian-vector work")
        return result

    try:
        solve_pcg(failing_hvp, rhs, np.diag(h)[:, None], progress=progress)
    except RuntimeError:
        pass
    else:
        raise AssertionError("expected real-work failure")
    assert progress["status"] == "execution_failure" and progress["matvec_attempts"] == 2
    assert progress["matvec_completed"] == 1 and progress["seconds"] > 0
    return dict(status="passed", matched_cases=cases, maximum_hvp_error=hvp_error,
                dense_pcg_cases=pcg_cases, pcg_budget=capped, fault_cost=progress,
                elapsed_seconds=perf_counter()-started)


if __name__ == "__main__":
    result = run()
    (Path(__file__).parent/"CHECKS.json").write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
    print(json.dumps(dict(status=result["status"], cases=len(result["matched_cases"]),
                         maximum_hvp_error=result["maximum_hvp_error"], seconds=result["elapsed_seconds"])))
