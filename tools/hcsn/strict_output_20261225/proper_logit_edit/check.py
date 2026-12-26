"""Independent primal epigraph solves, derivative checks and failure accounting."""
import json
from pathlib import Path
from time import perf_counter

import numpy as np
from scipy.optimize import minimize
from scipy.special import logsumexp, softmax

from logit_edit import ProtectedLogit


class BinaryIntervals:
    """Exact two-class polytope projection/oracle, independent of paired code."""
    def __init__(self, lower, upper):
        self.lower, self.upper = np.asarray(lower), np.asarray(upper)
        if not np.all((0 <= self.lower) & (self.lower <= self.upper) & (self.upper <= 1)):
            raise ValueError("empty binary probability domain")

    def project(self, value):
        first = np.clip((value[:, 0] - value[:, 1] + 1) / 2, self.lower, self.upper)
        return np.column_stack((first, 1 - first))

    def linear(self, value):
        first = np.where(value[:, 0] <= value[:, 1], self.upper, self.lower)
        return np.column_stack((first, 1 - first))

    def check(self, value):
        error = float(max(np.max(abs(value.sum(1) - 1)), np.max(self.lower - value[:, 0]),
                          np.max(value[:, 0] - self.upper), 0.))
        if error > 1e-12:
            raise ArithmeticError("binary target feasibility")
        return error


def independent_epigraph(x, w0, columns, domain, lam):
    n, d = x.shape
    c = w0.shape[1]
    size = d * c
    base = x @ w0
    endpoints = [np.column_stack((first, 1 - first)) for first in (domain.lower, domain.upper)]
    constraint = np.zeros((2 * n, size + n))
    constants = np.empty(2 * n)
    for side, endpoint in enumerate(endpoints):
        for i in range(n):
            row = side * n + i
            constraint[row, :size] = (x[i, :, None] * endpoint[i]).ravel()
            constraint[row, size + i] = 1
            constants[row] = endpoint[i] @ base[i]

    def objective(value):
        delta = value[:size].reshape(d, c)
        logits = base + x @ delta
        loss = lam / 2 * np.sum(delta**2) + np.sum(logsumexp(logits, axis=1)) + np.sum(value[size:])
        gradient = np.concatenate(((lam * delta + x.T @ softmax(logits, axis=1)).ravel(), np.ones(n)))
        return float(loss), gradient

    constraints = [dict(type="ineq", fun=lambda value: constraint @ value + constants,
                        jac=lambda value: constraint)]
    if columns.shape[1]:
        equality = np.zeros((columns.shape[1] * c, size + n))
        equality[:, :size] = np.kron(columns.T, np.eye(c))
        constraints.append(dict(type="eq", fun=lambda value: equality @ value, jac=lambda value: equality))
    start = np.concatenate((np.zeros(size), np.maximum(*[-np.sum(endpoint * base, axis=1) for endpoint in endpoints])))
    solved = minimize(objective, start, jac=True, constraints=constraints, method="SLSQP",
                      options=dict(maxiter=1000, ftol=1e-12))
    if not solved.success:
        raise ArithmeticError("independent primal solver failed: " + solved.message)
    return solved


def run():
    started = perf_counter()
    rng = np.random.default_rng(2026122587)
    cases = []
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
        model = ProtectedLogit(x, w0, columns, lam=.5)
        delta, audit = model.solve(domain, max_outer=1024, max_seconds=10., tol=1e-9)
        independent = independent_epigraph(x, w0, columns, domain, .5)
        error = abs(audit["upper"] - independent.fun)
        assert error < 2e-8
        assert audit["lower"] <= independent.fun + 2e-8
        assert np.max(abs(columns.T @ delta), initial=0.) < 1e-12
        cases.append(dict(case=case, upper=audit["upper"], lower=audit["lower"], gap=audit["gap"],
                          independent_value=float(independent.fun), objective_error=float(error),
                          outer=len(audit["history"])-1, counters=audit["counters"]))

    model = ProtectedLogit(rng.normal(size=(4, 3)), rng.normal(size=(3, 2)) * .2, lam=.4)
    target = BinaryIntervals(np.full(4, .6), np.full(4, .8)).project(np.zeros((4, 2)))
    coefficients = rng.normal(size=(model.z.shape[1], 2)) * .1
    evaluated = model.fixed_target(coefficients, target, hessian=True)
    numerical_gradient = np.zeros_like(coefficients)
    numerical_hessian = np.empty_like(evaluated["hessian"])
    epsilon = 1e-4
    for j in range(coefficients.size):
        direction = np.zeros_like(coefficients)
        direction.ravel()[j] = epsilon
        values = [model.fixed_target(coefficients + scale * direction, target) for scale in (-2, -1, 1, 2)]
        numerical_gradient.ravel()[j] = (values[0]["value"] - 8 * values[1]["value"] +
                                         8 * values[2]["value"] - values[3]["value"]) / (12 * epsilon)
        numerical_hessian[:, j] = ((values[0]["gradient"] - 8 * values[1]["gradient"] +
                                    8 * values[2]["gradient"] - values[3]["gradient"]) / (12 * epsilon)).ravel()
    gradient_error = float(np.max(abs(numerical_gradient - evaluated["gradient"])))
    hessian_error = float(np.max(abs(numerical_hessian - evaluated["hessian"])))
    assert gradient_error < 2e-10 and hessian_error < 2e-10
    eigenvalue = float(np.linalg.eigvalsh(evaluated["hessian"]).min())
    assert eigenvalue >= .4 - 1e-12

    domain = BinaryIntervals(np.full(4, .1), np.full(4, .9))
    _, capped = model.solve(domain, max_outer=0, require_convergence=False)
    assert not capped["converged"] and capped["status"] == "outer_budget" and capped["history"]

    class FailingDomain:
        def __init__(self):
            self.calls = 0

        def project(self, value):
            return domain.project(value)

        def check(self, value):
            return domain.check(value)

        def linear(self, value):
            answer = domain.linear(value)
            self.calls += 1
            if self.calls == 2:
                raise RuntimeError("deliberate failure after actual target-oracle work")
            return answer

    _, failed = model.solve(FailingDomain(), require_convergence=False)
    assert failed["status"] == "execution_failure" and len(failed["history"]) == 1
    assert failed["counters"]["target_linear"]["attempted"] == 2
    assert failed["counters"]["target_linear"]["completed"] == 1
    assert failed["counters"]["target_linear"]["seconds"] > 0 and failed["upper"] is not None

    frozen = ProtectedLogit(np.eye(3), np.zeros((3, 2)), np.eye(3))
    delta, frozen_audit = frozen.solve(BinaryIntervals(np.full(3, .7), np.full(3, .8)))
    assert np.array_equal(delta, np.zeros((3, 2))) and frozen_audit["converged"]
    return dict(status="passed", independent_epigraph_cases=cases,
                maximum_primal_oracle_error=max(case["objective_error"] for case in cases),
                gradient_error=gradient_error, hessian_error=hessian_error,
                hessian_minimum_eigenvalue=eigenvalue, capped=capped, failure_injection=failed,
                full_protection=frozen_audit, elapsed_seconds=perf_counter()-started)


if __name__ == "__main__":
    result = run()
    (Path(__file__).parent / "CHECKS.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(json.dumps({key: value for key, value in result.items()
                      if key not in ("independent_epigraph_cases", "capped", "failure_injection", "full_protection")}, indent=2))
