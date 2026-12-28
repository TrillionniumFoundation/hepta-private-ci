"""Direct Clarabel solve with independent primal, dual, and cone checks."""

import time

import numpy as np
from scipy import sparse

from .cone import maximum_abs


def cone_error(vector, cones, dual=False):
    offset, worst = 0, 0.0
    for cone in cones:
        part = vector[offset:offset + cone["dimension"]]
        offset += cone["dimension"]
        if cone["kind"] == "zero":
            error = 0.0 if dual else maximum_abs(part)
        elif cone["kind"] == "nonnegative":
            error = max(0.0, -float(np.min(part)))
        elif cone["kind"] == "soc":
            error = max(0.0, float(np.linalg.norm(part[1:]) - part[0]))
        else:
            raise ValueError("unknown cone")
        worst = max(worst, error)
    if offset != vector.size:
        raise ValueError("cone dimension mismatch")
    return worst


def solve(problem, settings_record, ledger):
    import clarabel

    cone_types = {"zero": clarabel.ZeroConeT, "nonnegative": clarabel.NonnegativeConeT,
                  "soc": clarabel.SecondOrderConeT}
    cones = [cone_types[item["kind"]](item["dimension"]) for item in problem["cones"]]
    settings = clarabel.DefaultSettings()
    for key, value in settings_record.items():
        setattr(settings, key, value)
    setup_started = time.perf_counter()
    solver = clarabel.DefaultSolver(sparse.csc_matrix((problem["variables"], problem["variables"])),
                                   problem["q"], problem["matrix"], problem["b"], cones, settings)
    setup_seconds = time.perf_counter() - setup_started
    ledger.add_time("solver_setup", setup_seconds)
    ledger.count("solver_setups")
    with ledger.measure("solver_solve"):
        solution = solver.solve()
        ledger.count("solver_calls")
    scalar_keys = ["obj_val", "obj_val_dual", "r_prim", "r_dual", "solve_time"]
    scalars = np.asarray([float(getattr(solution, key, np.nan)) for key in scalar_keys])
    record = {"status": str(solution.status), "iterations": int(solution.iterations),
              "reported_scalars": {key: float(value) if np.isfinite(value) else None
                                   for key, value in zip(scalar_keys, scalars)},
              "reported_scalar_keys": scalar_keys, "settings": settings_record,
              "setup_seconds": setup_seconds}
    arrays = {"solver_x": np.asarray(solution.x, dtype=np.float64),
              "solver_s": np.asarray(solution.s, dtype=np.float64),
              "solver_z": np.asarray(solution.z, dtype=np.float64),
              "solver_reported_scalars": scalars}
    return record, arrays


def validate_solution(problem, result, arrays, protocol):
    tolerance = protocol["checks"]["solver_relative_tolerance"]
    A, b, q = problem["matrix"], problem["b"], problem["q"]
    x, s, z = (arrays["solver_" + name] for name in ("x", "s", "z"))
    status = result["status"]
    if z.shape != b.shape or not np.isfinite(z).all():
        return {"validated": False, "reason": "nonfinite_or_wrong_shape_dual"}, {}
    if status == "PrimalInfeasible":
        separation = -float(b @ z)
        if not np.isfinite(separation) or separation <= 0:
            return {"validated": False, "reason": "missing_dual_separation"}, {}
        witness = z / separation
        scale = max(1.0, float(np.linalg.norm(witness)))
        metrics = {
            "stationarity_relative": maximum_abs(A.T @ witness) / max(1.0, maximum_abs(A.data) * scale),
            "dual_cone_relative": cone_error(witness, problem["cones"], dual=True) / scale,
            "normalized_separation_error": abs(float(b @ witness) + 1.0)}
        passed = all(value <= tolerance for value in metrics.values())
        return {"validated": bool(passed), "kind": "primal_infeasibility",
                "raw_separation": separation, "metrics": metrics}, {"dual_separation_vector": witness}
    if status != "Solved":
        return {"validated": False, "reason": "status_not_solved_or_primal_infeasible"}, {}
    if (x.shape != q.shape or s.shape != b.shape or not np.isfinite(x).all()
            or not np.isfinite(s).all()):
        return {"validated": False, "reason": "nonfinite_or_wrong_shape_primal"}, {}
    computed_slack = b - A @ x
    primal_scale = max(1.0, maximum_abs(b), maximum_abs(A @ x), maximum_abs(s))
    dual_scale = max(1.0, maximum_abs(q), maximum_abs(A.T @ z))
    slack_scale = max(1.0, float(np.linalg.norm(computed_slack)), float(np.linalg.norm(s)))
    z_scale = max(1.0, float(np.linalg.norm(z)))
    objective_scale = max(1.0, abs(float(q @ x)), abs(float(b @ z)))
    metrics = {
        "primal_equation_relative": maximum_abs(A @ x + s - b) / primal_scale,
        "computed_primal_cone_relative": cone_error(computed_slack, problem["cones"]) / slack_scale,
        "returned_primal_cone_relative": cone_error(s, problem["cones"]) / slack_scale,
        "dual_stationarity_relative": maximum_abs(A.T @ z + q) / dual_scale,
        "dual_cone_relative": cone_error(z, problem["cones"], dual=True) / z_scale,
        "duality_gap_relative": abs(float(q @ x + b @ z)) / objective_scale,
        "complementarity_relative": abs(float(s @ z)) / max(1.0, float(np.linalg.norm(s)) * float(np.linalg.norm(z)))}
    passed = all(np.isfinite(value) and value <= tolerance for value in metrics.values())
    return {"validated": bool(passed), "kind": "optimal_solution", "metrics": metrics}, {
        "computed_cone_slack": computed_slack}
