"""One explicitly new BVLS fit; dependency activation and evidence custody stay external."""
import math
import time
import traceback
from moment_numeric import (METHOD, Q, WIDTH, LOWER, UPPER, inputs, require,
                            scale_from_T1, project_raw, exact_bounds,
                            actual_augmented_diagnostics)


def json_solver_value(value, np, depth=0):
    require(depth <= 5, "bounded actual solver result nesting")
    if isinstance(value, np.ndarray):
        require(value.size <= 1024, "bounded actual solver array")
        return json_solver_value(value.tolist(), np, depth + 1)
    if isinstance(value, np.generic):
        return json_solver_value(value.item(), np, depth + 1)
    if value is None or type(value) in (bool, int):
        return value
    if type(value) is float:
        return value if math.isfinite(value) else {"nonfinite": repr(value)}
    if type(value) is str:
        require(len(value) <= 1024, "bounded actual solver text")
        return value
    if type(value) in (list, tuple):
        require(len(value) <= 1024, "bounded actual solver sequence")
        return [json_solver_value(v, np, depth + 1) for v in value]
    if type(value) is dict:
        require(len(value) <= 32 and all(type(k) is str for k in value), "bounded actual result fields")
        return {k: json_solver_value(v, np, depth + 1) for k, v in value.items()}
    raise ValueError("unsupported raw solver result type")


def nonfinite(value):
    if type(value) is dict:
        return "nonfinite" in value or any(nonfinite(v) for v in value.values())
    return type(value) is list and any(map(nonfinite, value))


class OneShotMomentFit:
    def __init__(self):
        self.started = False
        self.solver_attempts = 0
        self.solver_returns = 0

    def fit(self, dependencies, exact_phi, targets, parent_q24, *, input_sink, raw_sink):
        require(not self.started, "one fit invocation in this independent method scope")
        require(callable(input_sink) and callable(raw_sink), "durable actual-input and raw-return sinks required")
        self.started = True
        began, cpu = time.monotonic_ns(), time.process_time_ns()
        report = {
            "schema": "hepta.learn.T1-moment-scaled-fit.v1", "method": METHOD,
            "status": "FAILED_NO_CANDIDATE", "theta_q24": None,
            "solver_attempts": 0, "solver_returns": 0, "automatic_retries": 0,
            "is_original_fixed_A4_box_lsq_method": False,
            "new_training_Reader_calls": 0, "new_hia_f0_calls": 0,
            "V1_or_E_payload_reads": 0, "adoption_authority": False,
        }
        try:
            inputs(exact_phi, targets, parent_q24)
            diagonal, scale = scale_from_T1(exact_phi)
            report.update(scale=scale, fixed_parent_q24=list(parent_q24),
                          targets=list(targets), method_proposed_after_prior_V1=True)
            if diagonal[0] == 0:
                report.update(status="NOOP_PARENT_ETA_ZERO", theta_q24=list(parent_q24),
                              reason="predeclared zero-Schur-scale no-op; bias optimality is not asserted")
                return report
            np = dependencies.numpy
            require(dependencies.lsq_linear is dependencies.scipy.optimize.lsq_linear,
                    "actual qualified SciPy entry; no replacement optimizer")
            phi64 = [[float(v) for v in row] for row in exact_phi]
            d64 = [float(v) for v in diagonal]
            require(all(math.isfinite(v) and v > 0 for v in d64),
                    "new rational diagonal has positive finite binary64 representation")
            scales = [math.sqrt(v) for v in d64]
            matrix = np.asarray(phi64, dtype=np.float64)
            parent64 = np.asarray(parent_q24, dtype=np.float64) / Q
            scale_array = np.asarray(scales, dtype=np.float64)
            design = np.concatenate((matrix / 16.0, np.diag(scale_array)), axis=0)
            response = np.concatenate((np.asarray(targets, dtype=np.float64) / 16.0,
                                       scale_array * parent64))
            require(design.shape == (281, WIDTH) and response.shape == (281,)
                    and design.dtype == response.dtype == np.dtype("float64")
                    and bool(np.all(np.isfinite(design))) and bool(np.all(np.isfinite(response))),
                    "one actual finite dense augmented problem")
            top = design[:256, :].tolist()
            top_response = response[:256].tolist()
            actual_scale = [float(design[256 + j, j]) for j in range(WIDTH)]
            actual_bottom = response[256:].tolist()
            report.update(
                phi_float64_hex=[[v.hex() for v in row] for row in phi64],
                actual_binary64_top_design_hex=[[v.hex() for v in row] for row in top],
                actual_binary64_top_response_hex=[v.hex() for v in top_response],
                intended_diagonal_float64_hex=[v.hex() for v in d64],
                actual_binary64_ridge_scale_hex=[v.hex() for v in actual_scale],
                actual_binary64_ridge_response_hex=[v.hex() for v in actual_bottom],
                solver_arguments={"method": "bvls", "lsq_solver": "exact", "tol": 1e-10,
                                  "max_iter": 500, "verbose": 0})
            lower = np.asarray(list(map(float, LOWER)), dtype=np.float64)
            upper = np.asarray(list(map(float, UPPER)), dtype=np.float64)
            report["durable_actual_solver_inputs"] = input_sink({
                "schema": "hepta.learn.T1-moment-actual-solver-inputs.v1",
                "method": METHOD, "status": "DURABLE_BEFORE_SOLVER_CALL",
                "scale": scale, "fixed_parent_q24": list(parent_q24), "targets": list(targets),
                "actual_binary64_top_design_hex": report["actual_binary64_top_design_hex"],
                "actual_binary64_top_response_hex": report["actual_binary64_top_response_hex"],
                "intended_diagonal_float64_hex": report["intended_diagonal_float64_hex"],
                "actual_binary64_ridge_scale_hex": report["actual_binary64_ridge_scale_hex"],
                "actual_binary64_ridge_response_hex": report["actual_binary64_ridge_response_hex"],
                "lower_float64_hex": [float(v).hex() for v in lower],
                "upper_float64_hex": [float(v).hex() for v in upper],
                "solver_arguments": report["solver_arguments"],
                "solver_calls_completed": 0, "adoption_authority": False})
            self.solver_attempts = report["solver_attempts"] = 1
            raw = dependencies.lsq_linear(design, response, bounds=(lower, upper),
                                          method="bvls", lsq_solver="exact", tol=1e-10,
                                          max_iter=500, verbose=0)
            self.solver_returns = report["solver_returns"] = 1
            original = json_solver_value(dict(raw), np)
            report["original_raw_solver_result"] = original
            report["durable_raw_solver_return"] = raw_sink({
                "schema": "hepta.learn.T1-moment-raw-solver-return.v1",
                "method": METHOD, "status": "RAW_RETURN_BEFORE_NUMERIC_GATES",
                "actual_solver_inputs": report["durable_actual_solver_inputs"],
                "original_raw_solver_result": original,
                "solver_attempts": 1, "solver_returns": 1,
                "numeric_admission_has_run": False, "exact_Fraction_bounds_have_run": False,
                "adoption_authority": False})
            if nonfinite(original):
                report["reason"] = "nonfinite token in actual solver return"
                return report
            if (not isinstance(raw.x, np.ndarray) or raw.x.shape != (WIDTH,)
                    or raw.x.dtype != np.dtype("float64")):
                report["reason"] = "raw solution dtype or shape"
                return report
            if (not isinstance(raw.success, (bool, np.bool_))
                    or not isinstance(raw.status, (int, np.integer)) or isinstance(raw.status, (bool, np.bool_))
                    or not isinstance(raw.nit, (int, np.integer)) or isinstance(raw.nit, (bool, np.bool_))
                    or not bool(raw.success) or int(raw.status) not in (1, 2, 3)
                    or not 0 <= int(raw.nit) <= 525):
                report["reason"] = "solver status or iteration gate failed"
                return report
            x = [float(v) for v in raw.x]
            if not all(math.isfinite(v) for v in x):
                report["reason"] = "raw solution not finite"
                return report
            violation = max([0.0] + [float(lo) - v for lo, v in zip(LOWER, x)]
                            + [v - float(hi) for v, hi in zip(x, UPPER)])
            report["raw_primal_violation_float_diagnostic"] = violation
            if violation > 1e-12:
                report["reason"] = "raw solution outside unchanged primal tolerance"
                return report
            q24 = project_raw(x)
            report["exact_intended_objective_bounds"] = exact_bounds(
                exact_phi, targets, parent_q24, diagonal, x, q24)
            report["actual_augmented_binary64_diagnostics"] = actual_augmented_diagnostics(
                top, top_response, actual_scale, actual_bottom, x, original["fun"])
            cost_consistent = (type(original["cost"]) is float
                               and abs(original["cost"] - 0.5 * math.fsum(v * v for v in original["fun"])) <= 1e-12)
            report["raw_cost_consistent_with_recorded_fun_1e_minus_12"] = cost_consistent
            if (not cost_consistent or not report["actual_augmented_binary64_diagnostics"][
                    "raw_fun_consistency_within_1e_minus_12"]):
                report["reason"] = "raw augmented residual/cost consistency check failed"
                return report
            if not report["exact_intended_objective_bounds"]["q24_gap_gate_passed"]:
                report["reason"] = "new diagonal-ridge exact Q24 gap exceeds fixed 2^-30 gate"
                return report
            report.update(status="NEW_METHOD_NUMERIC_CANDIDATE_ONLY", theta_q24=q24,
                          reason="single actual solve; original-domain primal and new exact diagonal-ridge gap gates")
            return report
        except Exception:
            report["error"] = traceback.format_exc()
            report["reason"] = "new method failed without retry or replacement scale"
            return report
        finally:
            report["wall_ns"] = time.monotonic_ns() - began
            report["process_cpu_ns"] = time.process_time_ns() - cpu
            report["cost_window"] = "fit entry through report preparation; excludes dependency activation and final serialization/fsync/outer exit"

