"""Independent numerical review, isolated from producer result files.

Checks the active-set compiler against a generic convex constrained solver,
then checks its actual same-budget runtime handoff. This does not rerun or
claim task-learning performance, and the random problems do not prove the
global mathematical theorem.
"""
from pathlib import Path
import hashlib
import importlib.util
import json
import sys

import numpy as np
from scipy.optimize import minimize, LinearConstraint

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "weight_work"))
sys.path.insert(0, str(ROOT / "math_work/implicit_dual"))
from closed_loop_compiler import compile_controller, CompilationRefused
from controller import Controller


def main():
    rng = np.random.default_rng(802612081)
    rows = []
    for case in range(24):
        dimension = 4 + case % 5
        rank = 1 + case % (dimension - 2)
        h = np.exp(rng.uniform(-1., 1., 2))
        budget = .35 + .5 * rng.random()
        witness = rng.normal(size=dimension)
        witness[-2:] *= .3 * budget / (h @ abs(witness[-2:]))
        matrix = rng.normal(size=(rank, dimension))
        target = matrix @ witness
        original = rng.normal(0., 3., size=dimension)
        compiled = compile_controller(matrix, target, original, *h,
                                      maximum_contraction=budget)
        inequalities = np.zeros((4, dimension))
        inequalities[:, -2:] = np.array([[1, 1], [1, -1], [-1, 1], [-1, -1]]) * h
        optimum = minimize(lambda x: .5 * np.sum((x - original) ** 2), witness,
                           jac=lambda x: x - original, method="SLSQP",
                           constraints=[LinearConstraint(matrix, target, target),
                                        LinearConstraint(inequalities, -np.inf,
                                                         compiled.optimization_contraction_budget)],
                           options={"ftol": 1e-12, "maxiter": 200})
        reference_feasibility = max(float(np.max(abs(matrix @ optimum.x - target))),
                                    float(np.max(inequalities @ optimum.x - compiled.optimization_contraction_budget)))
        error = float(np.max(abs(compiled.parameters - optimum.x)))
        assert reference_feasibility < 1e-9
        assert error < 1e-7
        assert compiled.contraction_bound <= budget
        rows.append(dict(case=case, dimension=dimension, rank=rank,
                         generic_solver_success=bool(optimum.success),
                         reference_constraint_error=reference_feasibility,
                         parameter_max_error=error,
                         norm_error=float(abs(compiled.minimum_delta_l2 - np.linalg.norm(optimum.x-original))),
                         actual_contraction=compiled.contraction_bound,
                         requested_budget=budget))

    ctl = Controller(budget=.79)
    matrix = np.array([[1., 0., 0., 0., 0.]])
    original = np.array([0., 3., -2., 5., -4.])
    compiled = compile_controller(matrix, np.array([2.]), original,
                                  *ctl.value_derivative_bounds, maximum_contraction=.79)
    handoff = ctl.solve(compiled.parameters[0], ctl.reset_law, compiled.parameters[-2:])
    assert handoff["contraction_bound"] <= .79

    # Redundant rows must have the same Euclidean solution as independent rows.
    redundant = compile_controller(np.repeat(matrix, 3, axis=0), np.full(3, 2.), original,
                                    *ctl.value_derivative_bounds, maximum_contraction=.79)
    redundancy_error = float(np.max(abs(redundant.parameters - compiled.parameters)))
    assert redundancy_error < 1e-10

    refusals = {}
    for key, args in {
        "inconsistent_rows": (np.repeat(matrix, 2, axis=0), np.array([2., 3.]), original),
        "impossible_gain_target": (np.eye(5), np.array([0., 0., 0., 5., 5.]), np.zeros(5)),
    }.items():
        try:
            compile_controller(*args, *ctl.value_derivative_bounds, maximum_contraction=.79)
            refusals[key] = False
        except CompilationRefused:
            refusals[key] = True
    assert all(refusals.values())
    paths = [Path(__file__), ROOT / "weight_work/closed_loop_compiler.py",
             ROOT / "math_work/implicit_dual/controller.py"]
    report = dict(
        scope="Independent convex projection and runtime handoff check, not task learning",
        seed=802612081, random_cases=rows,
        maximum_parameter_discrepancy=max(r["parameter_max_error"] for r in rows),
        maximum_norm_discrepancy=max(r["norm_error"] for r in rows),
        same_budget_handoff=dict(requested=.79, optimization=compiled.optimization_contraction_budget,
                                 actual=handoff["contraction_bound"],
                                 residual=handoff["residual"], accepted=True),
        redundant_row_parameter_discrepancy=redundancy_error, refused=refusals,
        source_sha256={str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in paths},
        limitation="Finite numerical checks; active-set proof and analytic bounds reviewed separately; no interval arithmetic")
    output = HERE / "IMPLICIT_COMPILER_REVIEW.json"
    output.write_text(json.dumps(report, indent=2)+"\n")
    print(json.dumps({k:v for k,v in report.items() if k not in ("random_cases", "source_sha256")}, indent=2))


if __name__ == "__main__":
    main()
