"""Analytic and independent primal SLSQP checks; no SHD or query labels."""
import hashlib
import itertools
import json
import math
from pathlib import Path
import platform
from time import perf_counter

import numpy as np
import scipy
from scipy.optimize import minimize

from strict_output import OutputInfeasible, StrictOutput
from target_domain import ProbabilityTargets, paired


def primal_oracle(model, vertices):
    """Independent primal epigraph solve; no nonnegative-dual formulation."""
    c, rank = model.c, model.rank
    contrast = np.linalg.qr(np.ones((c, 1)), mode="complete")[0][:, 1:]
    offset = model.mass_delta * np.ones((1, c))
    size = rank*(c-1)
    direction = model.x @ model.vt.T

    def unpack(flat):
        return offset+model.vt.T @ flat[:size].reshape(rank, c-1) @ contrast.T

    def values(flat):
        delta = unpack(flat); prediction = model.x @ delta
        return np.array([2*np.sum(t*prediction)-model.energy(delta) for t in vertices])

    def constraints(flat):
        return np.concatenate(((model.base+model.x @ unpack(flat)).ravel(), values(flat)-flat[-1]))

    def jacobian(flat):
        delta = unpack(flat); prediction = model.x @ delta
        linear = np.kron(direction, contrast)
        gradients = [2*(model.vt @ (model.x.T @ (t-prediction)-model.lam*delta)) @ contrast
                     for t in vertices]
        return np.vstack((np.column_stack((linear, np.zeros(model.n*c))),
                          np.array([np.r_[g.ravel(), -1.] for g in gradients])))

    start = np.r_[(model.vt @ (model.feasible_delta-offset) @ contrast).ravel(), 0.]
    start[-1] = min(values(start))-1.
    gradient = np.r_[np.zeros(size), -1.]
    solved = minimize(lambda flat: -flat[-1], start, jac=lambda _: gradient,
        constraints={"type":"ineq", "fun":constraints, "jac":jacobian},
        method="SLSQP", options={"ftol":1e-12, "maxiter":4096})
    minimum = float(constraints(solved.x).min())
    if not solved.success or minimum < -2e-8:
        raise AssertionError((solved.message, minimum))
    return unpack(solved.x), float(solved.x[-1]), int(solved.nit)


def interval_domain(base, low, high):
    root = math.sqrt(2.)
    lo = np.column_stack((np.full(len(low), 1/root), (2*low-1)/root))
    hi = np.column_stack((np.full(len(low), 1/root), (2*high-1)/root))
    domain = ProbabilityTargets(base, lo, hi)
    vertices = [np.column_stack((v, 1-np.array(v)))-base for v in itertools.product(*zip(low, high))]
    return domain, vertices


def run():
    at = perf_counter(); records = []
    s = 1/math.sqrt(2.); x = np.ones((1, 1)); w = paired(np.array([[s, 2.]]))
    for lam in (.25, 2.):
        model = StrictOutput(x, w, lam=lam)
        domain, vertices = interval_domain(model.base, np.array([0.]), np.array([1.]))
        delta, _, report = model.solve(domain, tol=1e-10)
        expected = (1-lam)*(2-s)**2
        assert np.max(abs(paired(delta)-np.array([[0., s-2]]))) < 1e-10
        assert abs(report["lower"]-expected) < 1e-10
        assert not report["zero_is_feasible"] and not report["fallback"]
        oracle, value, _ = primal_oracle(model, vertices)
        assert np.max(abs(oracle-delta)) < 2e-7 and abs(value-expected) < 2e-8
        records.append(dict(case="analytic_negative_output", ridge=lam, expected=expected,
                            lower=report["lower"], gap=report["gap"], output=report["output"]))
        if lam == .25:
            fixture = dict(schema="hcsn-analytic-edit-source-v1",
                evidence_kind="synthetic_analytic_fixture", production_claim=False,
                method="protected_strict_output_robust_edit", feature_dimension=1, classes=2,
                features=x.tolist(), weights_before=w.tolist(), delta=delta.tolist(),
                weights_after=(w+delta).tolist(), protected_columns=[[]], ridge=lam,
                target_encoding="absolute paired coordinates; orthogonal sum/difference order",
                target_lower=[[s, -s]], target_upper=[[s, s]],
                robust_primal_lower=report["lower"], robust_dual_upper=report["upper"],
                robust_gap=report["gap"], output_probability=(model.base+x@delta).tolist(),
                output_tolerance=model.tol, independent_primal_value=value,
                query_features_used=False, query_labels_used=False,
                limitations=["One synthetic support point; no SHD or production quality evidence",
                             "FP64 numerical residuals; not an interval proof or global probability guarantee"])
    frozen = StrictOutput(x, np.array([[.4, .6]]), protected_columns=np.eye(1))
    assert frozen.rank == 0 and frozen.feasibility["zero_is_feasible"]
    cases = [
        (x, np.array([[2., -1.]]), np.eye(1), "infeasible_frozen_output"),
        (x, np.array([[.3, .6]]), np.eye(1), "infeasible_mass_in_declared_subspace"),
        (np.array([[1., 1.], [1., -1.]]), np.array([[2., -1.], [0., 0.]]),
         np.array([[1.], [0.]]), "infeasible_nonnegative_output_in_declared_subspace"),
        (np.array([[1., 1.], [1., -1.]]), np.array([[.3, .6], [0., 0.]]),
         np.array([[1.], [0.]]), "infeasible_mass_in_declared_subspace")]
    for x, w, columns, status in cases:
        try:
            StrictOutput(x, w, columns)
        except OutputInfeasible as err:
            assert err.report["status"] == status
            records.append(dict(case="infeasible", status=status, report=err.report))
        else:
            raise AssertionError("an impossible K was accepted")

    rng = np.random.default_rng(20261225)
    fixed_errors, outer_errors, observed_failures = [], [], []
    for index in range(12):
        n, d, c = 3, 5, 4
        x = np.column_stack((np.ones(n), rng.normal(size=(n, d-1))))
        columns = np.eye(d)[:, :1]
        model = StrictOutput(x, rng.normal(size=(d, c)), columns)
        target = rng.normal(size=(n, c))
        result = model.inner(target, tol=1e-12)
        oracle, value, iterations = primal_oracle(model, [target])
        discrepancy = abs(value-result.value)
        assert result.feasible and result.converged
        assert discrepancy < 2e-7 and np.max(abs(oracle-result.delta)) < 2e-5
        fixed_errors.append(dict(index=index, value_error=discrepancy,
            delta_error=float(np.max(abs(oracle-result.delta))), gap=result.gap,
            dual_iterations=result.iterations, primal_iterations=iterations))
    # Feasible rank deficiency: only the slope can be edited; the intercept
    # remains protected. Some original probabilities are negative.
    model = StrictOutput(np.array([[1., -1.], [1., 0.], [1., 1.]]),
        np.array([[.5, .5], [.8, -.8]]), np.array([[1.], [0.]]))
    result = model.inner(rng.normal(size=(3, 2)), tol=1e-12)
    assert result.feasible and model.rank == 1 and not model.feasibility["zero_is_feasible"]
    records.append(dict(case="feasible_rank_deficient", feasibility=model.feasibility))
    for index in range(8):
        x = np.column_stack((np.ones(2), rng.normal(size=(2, 2))))
        model = StrictOutput(x, rng.normal(size=(3, 2)), np.eye(3)[:, :1])
        low = rng.uniform(0., .4, 2); high = rng.uniform(.6, 1., 2)
        domain, vertices = interval_domain(model.base, low, high)
        delta, _, report = model.solve(domain, maxiter=512, tol=2e-8, inner_tol=1e-12)
        oracle, value, iterations = primal_oracle(model, vertices)
        discrepancy = abs(report["lower"]-value)
        assert report["converged"] and discrepancy < 2e-6
        assert np.max(abs(oracle-delta)) < 2e-3
        outer_errors.append(dict(index=index, value_error=discrepancy,
            delta_error=float(np.max(abs(oracle-delta))), gap=report["gap"],
            outer_steps=report["outer_steps"], primal_iterations=iterations,
            output=report["output"]))
        try:
            model.solve(domain, maxiter=1, tol=1e-14, inner_maxiter=1)
        except ArithmeticError as err:
            report = model.last_solve
            assert report is not None and not report["converged"]
            delta, _, diagnostic = model.solve(domain, maxiter=1, tol=1e-14,
                inner_maxiter=1, require_convergence=False)
            assert not diagnostic["converged"] and model._validate_update(delta)[2]
            observed_failures.append(dict(index=index, error=str(err),
                diagnostic_gap=diagnostic["gap"], output=diagnostic["output"],
                fallback=diagnostic["fallback"]))
    assert observed_failures
    return dict(status="passed", scope="Small analytic and independent primal-oracle checks, not SHD",
        python=platform.python_version(), numpy=np.__version__, scipy=scipy.__version__,
        seconds=perf_counter()-at, analytic_and_feasibility=records,
        fixed_target_oracle=fixed_errors, robust_oracle=outer_errors,
        budget_failures=observed_failures, analytic_fixture=fixture,
        sha256={p.name:hashlib.sha256(p.read_bytes()).hexdigest()
                for p in Path(__file__).parent.glob("*.py")})


if __name__ == "__main__":
    result = run()
    fixture = result.pop("analytic_fixture")
    fixture["implementation_sha256"] = result["sha256"]
    fixture_path = Path(__file__).parent/"analytic_fixture.json"
    fixture_path.write_text(json.dumps(fixture, indent=2)+"\n")
    path = Path(__file__).parent/"cpu_checks.json"
    path.write_text(json.dumps(result, indent=2)+"\n")
    print(json.dumps({key:result[key] for key in ("status", "scope", "seconds")}))
