"""Compare two optimizers on byte-identical sufficient CellHead edit constraints."""

import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import platform
import time
from types import SimpleNamespace

import numpy as np
import scipy
from scipy.optimize import linprog, minimize

import q24_policy_lp as lp
from gradient_feedback_baseline import assess


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write(path, value):
    with Path(path).open("x") as stream:
        json.dump(value, stream, sort_keys=True, separators=(",", ":"), allow_nan=False)
        stream.write("\n")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--request", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    started = time.perf_counter()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=False)
    request = json.loads(Path(args.request).read_text())
    head, mask = request["parent"], request["plan"]["mask"]
    construction_started = time.perf_counter()
    problem = lp.build_problem(head, mask, request["guards"], request["targets"])
    construction_seconds = time.perf_counter() - construction_started
    names = ("objective", "a_ub", "b_ub", "bounds")
    c, a, b, bounds = (problem[k] for k in names)
    n = len(c)

    # This is boundary instrumentation only: the retained v1 source builds its
    # original matrix and its solver call is intercepted without running a solver.
    # No production native path is replaced and no optimization is counted here.
    old_path = Path(__file__).parent / "frozen_sources" / "q24_policy_lp_v1.py"
    spec = importlib.util.spec_from_file_location("frozen_executed_v1", old_path)
    old = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(old)
    captured = {}

    def capture(objective, A_ub, b_ub, bounds, **unused):
        captured.update(objective=np.array(objective), a_ub=np.array(A_ub),
                        b_ub=np.array(b_ub), bounds=np.array(bounds))
        return SimpleNamespace(success=False, status=999,
                               message="matrix capture only; no optimizer executed")

    old.linprog = capture
    old.solve_proposal(head, mask, request["guards"], request["targets"])
    identical = {key: bool(np.array_equal(problem[key], captured[key])) for key in names}
    if not all(identical.values()):
        write(out / "CONSTRAINT_IDENTITY_FAILED.json", identical)
        raise ValueError("refactored constraints differ from executed v1")
    np.savez_compressed(out / "PROBLEM.npz", **{key: problem[key] for key in names})
    protocol = {
        "schema": "hepta-q24-paired-exact-constraint-solvers-v1",
        "request_sha256": sha(args.request), "problem_npz_sha256": sha(out / "PROBLEM.npz"),
        "source_sha256": {Path(p).name: sha(p) for p in
                          [__file__, lp.__file__, Path(__file__).with_name("gradient_feedback_baseline.py"), old_path]},
        "matrix_shapes": {key: list(problem[key].shape) for key in names},
        "matrix_bytes_sha256": {key: hashlib.sha256(np.asarray(problem[key], dtype="<f8").tobytes(order="C")).hexdigest() for key in names},
        "v1_matrix_equality_control": identical,
        "declared_after_lp_and_adam_results": True, "fresh_holdout": False,
        "optimizer_order": [["highs", "slsqp"], ["slsqp", "highs"]],
        "objective": "min Linf of the same masked real delta via common epigraph variable",
        "constraint_policy": "same frozen sufficient rounding margins, guards, score bounds and parameter boxes",
        "highs_options": {"time_limit": 30.0, "primal_feasibility_tolerance": 1e-9},
        "slsqp_options": {"maxiter": 200, "ftol": 1e-12},
        "slsqp_initial_point": "all-zero delta and epigraph, independent of every other trial",
        "slsqp_derivatives": "exact objective gradient c and cached constraint Jacobian -A",
        "common_float_gate": "successful solver and max primal/bounds violation <= 1e-8",
        "common_final_gate": "identical nearest-even integer delta, exact integer-reference check; native materialization still required",
        "termination_budgets_are_not_equivalent": True,
        "selection": "first passing candidate for each optimizer; preserve every trial",
        "scientific_scope": "One exposed feedback correction and 15 exposed guards, exact affine subproblem; no deep-network BP comparison, new users or speedup estimate",
        "platform": platform.platform(), "python": platform.python_version(),
        "numpy_version": np.__version__, "scipy_version": scipy.__version__,
        "thread_environment": {key: os.environ.get(key) for key in
                               ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS")},
        "problem_construction_wall_seconds": construction_seconds,
    }
    write(out / "PROTOCOL.json", protocol)
    rows, trials, selected = len(problem["rows"]), [], {}
    total_reference = 2 * rows  # refactored and original matrix constructors
    for pair, order in enumerate(protocol["optimizer_order"]):
        for position, method in enumerate(order):
            counters = {"objective_value_calls": 0, "objective_gradient_calls": 0,
                        "constraint_value_calls": 0, "constraint_jacobian_calls": 0,
                        "iteration_callbacks": 0}

            def objective(x):
                counters["objective_value_calls"] += 1
                return float(c @ x)

            def gradient(x):
                counters["objective_gradient_calls"] += 1
                return c

            def constraint(x):
                counters["constraint_value_calls"] += 1
                return b - a @ x

            def jacobian(x):
                counters["constraint_jacobian_calls"] += 1
                return -a

            def callback(x):
                counters["iteration_callbacks"] += 1

            begin = time.perf_counter()
            cpu_begin = time.process_time()
            if method == "highs":
                result = linprog(c, A_ub=a, b_ub=b, bounds=bounds, method="highs",
                                 options=protocol["highs_options"])
            else:
                result = minimize(objective, np.zeros(n), method="SLSQP", jac=gradient,
                                  bounds=bounds, constraints={"type": "ineq", "fun": constraint, "jac": jacobian},
                                  callback=callback, options=protocol["slsqp_options"])
            solver_cpu, solver_wall = time.process_time() - cpu_begin, time.perf_counter() - begin
            trial = {"pair": pair, "position": position, "method": method,
                     "solver_success": bool(result.success), "status": int(result.status),
                     "message": str(result.message), "iterations": int(result.nit),
                     "solver_wall_seconds": solver_wall, "solver_cpu_seconds": solver_cpu,
                     "python_boundary_counters": counters, "lp_internal_callbacks_not_observed": method == "highs",
                     "accepted_reference": False}
            if result.x is not None and np.isfinite(result.x).all():
                x = result.x
                primal = max(0.0, float(np.max(a @ x - b)))
                box = max(0.0, float(np.max(bounds[:, 0] - x)), float(np.max(x - bounds[:, 1])))
                trial.update(raw_solution=x.tolist(), raw_objective=float(c @ x),
                             raw_primal_max_violation=primal, raw_bounds_max_violation=box)
                actions, count = problem["actions"], problem["count"]
                updates = [[lp.rounded_delta(float(x[act * count + k])) for k in range(count)]
                           for act in range(actions)]
                gate_started = time.perf_counter()
                check = assess(head, mask, updates, request)
                trial.update(integer_assessment=check, updates_q24=updates,
                             integer_gate_wall_seconds=time.perf_counter() - gate_started)
                total_reference += check["reference_head_forwards"]
                trial["accepted_reference"] = bool(result.success and primal <= 1e-8 and box <= 1e-8 and check["passed"])
                if trial["accepted_reference"] and method not in selected:
                    chosen = json.loads(json.dumps(request))
                    chosen["plan"]["action_updates"] = [[{"numerator": str(v), "denominator": str(lp.Q)} for v in row]
                                                         for row in updates]
                    path = out / (method.upper() + "_REQUEST.json")
                    write(path, chosen)
                    selected[method] = {"trial_index": len(trials), "request_sha256": sha(path)}
            write(out / ("RUN_%02d.json" % len(trials)), trial)
            trials.append(trial)
    result = {"schema": "hepta-q24-paired-solvers-result-v1", "complete": True,
              "protocol_sha256": sha(out / "PROTOCOL.json"), "selected": selected,
              "trials": [{k: v for k, v in t.items() if k not in ("raw_solution", "updates_q24", "integer_assessment")} for t in trials],
              "reference_head_forwards": total_reference, "native_head_forwards": 0,
              "fresh_encoder_forwards": 0, "teacher_calls": 0, "deep_network_backward_calls": 0,
              "gradient_solver_calls": 2, "linear_program_solver_calls": 2,
              "total_wall_seconds": time.perf_counter() - started,
              "new_generalization_evidence": False, "stable_speedup_claim": False}
    write(out / "RESULT.json", result)
    print(json.dumps({"complete": True, "selected": selected,
                      "trials": [{k: t[k] for k in ("method", "accepted_reference", "iterations", "solver_wall_seconds")} for t in trials],
                      "total_wall_seconds": result["total_wall_seconds"]}))


if __name__ == "__main__":
    main()
