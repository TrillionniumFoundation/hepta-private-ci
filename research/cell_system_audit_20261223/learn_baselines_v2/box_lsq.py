"""One fixed SciPy BVLS solve, independent projected-gradient admission, one grid projection."""
import math
import time
import traceback
from baseline_common import (LAMBDA, LOWER, Q, UPPER, WIDTH, feature_rows,
                             fraction_float64_rows, independent_float_gradient,
                             project_float64, require, target_values, theta_values)

def admit_solution(phi64, targets, parent64, x, success, status, iterations):
    """Pure numerical gate. It neither calls a solver nor grants adoption authority."""
    result = {"status": "FAILED_NO_CANDIDATE", "theta_q24": None, "adoption_authority": False}
    if type(success) is not bool or type(status) is not int or type(iterations) is not int:
        return dict(result, reason="invalid solver status types")
    # SciPy 1.16.3 counts up to 25 BVLS initialization iterations in addition to max_iter=500.
    if not success or status not in (1, 2, 3) or not 0 <= iterations <= 525:
        return dict(result, reason="solver did not report bounded successful convergence")
    if type(x) is not list or len(x) != WIDTH or not all(type(v) is float and math.isfinite(v) for v in x):
        return dict(result, reason="nonfinite or malformed raw solution")
    violation = max([0.0] + [lo - v for lo, v in zip(LOWER, x)] + [v - hi for v, hi in zip(x, UPPER)])
    result["raw_primal_violation"] = violation
    if violation > 1e-12:
        return dict(result, reason="raw solution outside declared primal tolerance")
    check = independent_float_gradient(phi64, targets, x, parent64)
    result["independent_kkt"] = check
    if not math.isfinite(check["objective"]) or check["projected_gradient_inf"] > 1e-8:
        return dict(result, reason="independently recomputed projected gradient exceeds threshold")
    # Never clip raw x before the KKT check. This is the single final grid projection.
    result.update(status="NUMERIC_CANDIDATE_ONLY", theta_q24=project_float64(x),
                  reason="solver success, primal and independent KKT gates passed")
    return result

def json_solver_value(value, np, depth=0):
    """Retain all bounded raw solver fields, including explicit nonfinite failure tokens."""
    require(depth <= 5, "bounded solver result nesting")
    if isinstance(value, np.ndarray):
        require(value.size <= 1024, "bounded solver array")
        return json_solver_value(value.tolist(), np, depth + 1)
    if isinstance(value, np.generic):
        return json_solver_value(value.item(), np, depth + 1)
    if value is None or type(value) in (bool, int):
        return value
    if type(value) is float:
        return value if math.isfinite(value) else {"nonfinite": repr(value)}
    if type(value) is str:
        require(len(value) <= 1024, "bounded solver text")
        return value
    if type(value) in (tuple, list):
        require(len(value) <= 1024, "bounded solver sequence")
        return [json_solver_value(v, np, depth + 1) for v in value]
    if type(value) is dict:
        require(len(value) <= 32 and all(type(k) is str for k in value), "bounded solver fields")
        return {k: json_solver_value(v, np, depth + 1) for k, v in value.items()}
    raise ValueError("unsupported solver result type")

def has_nonfinite_token(value):
    if type(value) is dict:
        return "nonfinite" in value or any(has_nonfinite_token(v) for v in value.values())
    if type(value) is list:
        return any(has_nonfinite_token(v) for v in value)
    return False

def fit_box(dependencies, exact_phi, targets, parent_q24):
    started, cpu = time.perf_counter_ns(), time.process_time_ns()
    phi = feature_rows(exact_phi, 256)
    y = target_values(targets, 256)
    parent = theta_values(parent_q24)
    np = dependencies.numpy
    phi64 = fraction_float64_rows(phi)
    matrix = np.asarray(phi64, dtype=np.float64)
    target = np.asarray(y, dtype=np.float64)
    reference = np.asarray(parent, dtype=np.float64) / Q
    # sqrt(256)=16 and sqrt(lambda)=1/32 are both exact binary64 values.
    design = np.concatenate((matrix / 16.0, np.eye(WIDTH, dtype=np.float64) / 32.0), axis=0)
    response = np.concatenate((target / 16.0, reference / 32.0))
    lower, upper = np.asarray(LOWER, dtype=np.float64), np.asarray(UPPER, dtype=np.float64)
    require(design.shape == (281, WIDTH) and design.dtype == np.dtype("float64")
            and response.shape == (281,) and bool(np.all(np.isfinite(design)))
            and bool(np.all(np.isfinite(response))), "finite dense fixed BVLS input")
    report = {
        "schema": "hepta.learn.baselines.bvls-fit.v1",
        "status": "FAILED_NO_CANDIDATE", "theta_q24": None,
        "fixed_generation_parent_q24": list(parent),
        "phi_float64_hex": [[v.hex() for v in row] for row in phi64],
        "targets": list(y), "solver_attempts": 1, "solver_returns": 0,
        "solver_arguments": {"method": "bvls", "lsq_solver": "exact", "tol": 1e-10,
                             "max_iter": 500, "verbose": 0},
        "new_training_reader_calls": 0, "new_hia_f0_calls": 0, "adoption_authority": False,
        "scope": "continuous fixed-head numerical least squares; V/E utility still requires actual Reader/Cell"}
    try:
        raw = dependencies.lsq_linear(design, response, bounds=(lower, upper),
                                      method="bvls", lsq_solver="exact", tol=1e-10,
                                      max_iter=500, verbose=0)
        report["solver_returns"] = 1
        report["raw_solver_result"] = json_solver_value(dict(raw), np)
        if has_nonfinite_token(report["raw_solver_result"]):
            report["reason"] = "actual solver returned nonfinite numeric evidence"
            return report
        if not (isinstance(raw.x, np.ndarray) and raw.x.shape == (WIDTH,)
                and raw.x.dtype == np.dtype("float64")):
            report["reason"] = "actual solver solution dtype or shape"
            return report
        integer_types = (int, np.integer)
        if (not isinstance(raw.status, integer_types) or isinstance(raw.status, (bool, np.bool_))
                or not isinstance(raw.nit, integer_types) or isinstance(raw.nit, (bool, np.bool_))
                or not isinstance(raw.success, (bool, np.bool_))):
            report["reason"] = "actual solver status type"
            return report
        admission = admit_solution(phi64, y, [float(v) for v in reference],
                                   [float(v) for v in raw.x], bool(raw.success),
                                   int(raw.status), int(raw.nit))
        report.update(admission)
        return report
    except Exception:
        report["error"] = traceback.format_exc()
        return report
    finally:
        report["wall_ns"] = time.perf_counter_ns() - started
        report["process_cpu_ns"] = time.process_time_ns() - cpu
        report["wall_scope"] = "function entry through result preparation; caller also accounts serialization, dependency activation, phase orchestration and actual V/E consumption"
