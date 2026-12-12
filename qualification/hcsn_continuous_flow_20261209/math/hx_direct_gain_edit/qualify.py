#!/usr/bin/env python3
"""Frozen finite QP and actual-feedback qualification; create-only evidence.

No numerical dependency is imported before manifest verification. Candidate
solves, high-precision references, failed rows and all declared costs are saved.
"""
import argparse
import ast
from datetime import datetime, timezone
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path
import sys
import time
import traceback


PACKAGE = Path(__file__).resolve().parent
ROOT = PACKAGE.parent
FORBIDDEN_FRAMEWORKS = ("torch", "tensorflow", "jax", "autograd")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify_sources():
    path = PACKAGE/"SOURCE_MANIFEST.json"
    manifest = json.loads(path.read_text())
    records = []
    for relative, expected in manifest["source_sha256"].items():
        source = ROOT/relative
        actual = digest(source)
        records.append({"path": relative, "expected_sha256": expected,
                        "actual_sha256": actual, "passed": actual == expected})
    if not all(item["passed"] for item in records):
        failure = RuntimeError("Frozen source identity mismatch; no numerical imports performed")
        failure.evidence = records
        raise failure
    return {"manifest_sha256": digest(path), "manifest": manifest, "source_checks": records}


def source_no_backward_audit():
    records = []
    for relative in ("hx_direct_gain_edit/qp.py", "hx_direct_gain_edit/feedback.py"):
        parsed = ast.parse((ROOT/relative).read_text())
        imports, backward_calls = [], []
        for node in ast.walk(parsed):
            if isinstance(node, ast.Import):
                imports.extend(alias.name for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module:
                imports.append(node.module)
            elif isinstance(node, ast.Call):
                name = node.func.attr if isinstance(node.func, ast.Attribute) else (
                    node.func.id if isinstance(node.func, ast.Name) else "")
                if name in ("backward", "value_and_grad", "backward_function"):
                    backward_calls.append({"name": name, "line": node.lineno})
        prohibited = [name for name in imports if name.split(".")[0] in FORBIDDEN_FRAMEWORKS]
        records.append({"path": relative, "imports": imports,
                        "forbidden_framework_imports": prohibited,
                        "backward_api_calls_in_ast": backward_calls,
                        "passed": not prohibited and not backward_calls})
    return {"records": records, "passed": all(item["passed"] for item in records),
            "basis": "Source inspection plus runtime module audit; not an instrumentation profiler. Frozen pricing uses analytic/forward-mode sensitivities, not a backward fit."}


def serializable(value):
    if value is None or isinstance(value, (str, bool, int)):
        return value
    if isinstance(value, float):
        return value if math.isfinite(value) else {"nonfinite_float": repr(value)}
    if isinstance(value, dict):
        return {str(k): serializable(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [serializable(v) for v in value]
    if "mp" in globals() and isinstance(value, mp.mpf):
        return mp.nstr(value, 120)
    if "np" in globals() and isinstance(value, np.generic):
        return serializable(value.item())
    if "np" in globals() and isinstance(value, np.ndarray):
        return serializable(value.tolist())
    raise TypeError("Unsupported evidence value type: "+type(value).__name__)


def failure_record(exc):
    return {"type": type(exc).__name__, "message": str(exc),
            "traceback": traceback.format_exc(), "partial_evidence": getattr(exc, "evidence", None),
            "operations": getattr(exc, "operations", None)}


def boolean_check(checks, name, condition, detail=None):
    checks.append({"name": name, "relation": "is_true", "passed": bool(condition),
                   "value": bool(condition), "detail": detail})


def metric_check(checks, name, value, limit, relation="<="):
    actual, threshold = mp.mpf(value), mp.mpf(limit)
    finite = bool(mp.isfinite(actual) and mp.isfinite(threshold))
    compare = {"<=": lambda: actual <= threshold, ">=": lambda: actual >= threshold,
               "<": lambda: actual < threshold, ">": lambda: actual > threshold}
    passed = finite and bool(compare[relation]())
    checks.append({"name": name, "value": actual, "limit": threshold,
                   "relation": relation, "finite": finite, "passed": passed})


def all_checks(value, prefix=""):
    if isinstance(value, dict):
        for key, child in value.items():
            path = prefix+"/"+str(key)
            if key == "checks" and isinstance(child, list):
                for check in child:
                    yield path+"/"+check["name"], check
            else:
                yield from all_checks(child, path)
    elif isinstance(value, list):
        for index, child in enumerate(value):
            yield from all_checks(child, prefix+"/"+str(index))


def synthetic_inputs(roster):
    basis = roster["synthetic_basis"]
    h, one, be, bn = (np.array(basis[key], dtype=np.float64)
                      for key in ("h", "one", "b_E", "b_N"))
    B = np.column_stack((be, bn))
    rows = []
    for spec in roster["geometry_cases"]:
        lam = float(spec["lambda"])
        w0, w1 = spec["w_unconstrained"]
        u0, u1 = spec["u_unconstrained"]
        z = ((4+lam)/4*w0*h+(6+lam)/6*w1*one
             +(4+lam)/4*u0*be+(12+lam)/12*u1*bn)
        rows.append({"name": spec["name"], "H": np.column_stack((h, one)).tolist(),
                     "B": B.tolist(), "z": z.tolist(), "lambda": lam,
                     "expected_active": spec["expected_active"], "kind": "geometry"})
    spec = roster["rank_deficient_case"]
    lam, (u0, u1) = float(spec["lambda"]), spec["u_unconstrained"]
    z = (spec["z_h_coefficient"]*h+spec["z_constant_coefficient"]*one
         +(4+lam)/4*u0*be+(12+lam)/12*u1*bn)
    rows.append({"name": spec["name"], "H": np.column_stack((h, 2*h, one)).tolist(),
                 "B": B.tolist(), "z": z.tolist(), "lambda": lam,
                 "expected_active": spec["expected_active"], "kind": "rank_deficient"})
    return rows


def qualify_qp(inputs, epsilon, candidate=None):
    began, cpu_began = time.perf_counter(), time.process_time()
    result = {"inputs": inputs, "checks": []}
    checks = result["checks"]
    try:
        H, B, z, lam = (inputs[key] for key in ("H", "B", "z", "lambda"))
        if candidate is None:
            candidate = solve_gain_qp(H, B, z, lam, epsilon)
        result["candidate"] = candidate
        oracle_started, oracle_cpu = time.perf_counter(), time.process_time()
        reference80 = solve_full_kkt(H, B, z, lam, epsilon, digits=80)
        result["reference80"] = reference80
        reference110 = solve_full_kkt(H, B, z, lam, epsilon, digits=110)
        result["reference110"] = reference110
        result["oracle_cost"] = {"wall_seconds": time.perf_counter()-oracle_started,
                                 "process_cpu_seconds": time.process_time()-oracle_cpu}
        with mp.workdps(110):
            parameter_errors = [abs(mp.mpf(a)-b)/(1+abs(b))
                                for a, b in zip(candidate["theta"], reference80["theta"])]
            precision_errors = [abs(a-b)/(1+abs(b))
                                for a, b in zip(reference80["theta"], reference110["theta"])]
            objective_error = abs(mp.mpf(candidate["objective"])-reference80["objective"])/(1+abs(reference80["objective"]))
            precision_objective_error = abs(reference80["objective"]-reference110["objective"])/(1+abs(reference110["objective"]))
            result["parameter_errors_normalized"] = parameter_errors
            result["reference_precision_parameter_errors"] = precision_errors
            for index, error in enumerate(parameter_errors):
                metric_check(checks, "candidate_parameter_"+str(index), error, "2e-10")
            metric_check(checks, "candidate_full_objective", objective_error, "2e-11")
            metric_check(checks, "reference_precision_parameters", max(precision_errors), "1e-60")
            metric_check(checks, "reference_precision_objective", precision_objective_error, "1e-60")
        inspector = inspect_candidate_kkt(H, B, z, lam, epsilon, candidate["theta"],
                                          reference80["multipliers"], digits=80)
        result["independent_candidate_kkt"] = inspector
        metric_check(checks, "candidate_kkt_stationarity", inspector["stationarity_scaled"], "5e-10")
        metric_check(checks, "candidate_kkt_complementarity", inspector["complementarity_scaled"], "2e-10")
        metric_check(checks, "candidate_objective_reporting",
                     abs(mp.mpf(candidate["objective"])-inspector["objective"])/(1+abs(inspector["objective"])), "2e-11")
        for digits, reference in ((80, reference80), (110, reference110)):
            for name in ("stationarity_scaled", "complementarity_scaled", "primal_violation", "dual_violation"):
                metric_check(checks, "reference_"+str(digits)+"_"+name, reference[name], "1e-60")
        e = Fraction.from_float(float(epsilon))
        u = [Fraction.from_float(float(v)) for v in candidate["u"]]
        exact_feasible = u[0] >= e and u[1] >= e and u[0]+u[1] <= 1-e
        boolean_check(checks, "exact_binary_triangle_feasibility", exact_feasible,
                      {"u_fraction": [str(v) for v in u], "epsilon_fraction": str(e)})
        raw = candidate["raw_coordinates"]["raw_gain_logits"]
        boolean_check(checks, "finite_raw_gain_coordinates", all(math.isfinite(v) for v in raw))
        exponentials = [mp.mpf(1), mp.exp(mp.mpf(raw[0])), mp.exp(mp.mpf(raw[1]))]
        recovered = [v/mp.fsum(exponentials) for v in exponentials]
        true_u = [mp.mpf(1)-mp.mpf(candidate["u"][0])-mp.mpf(candidate["u"][1])]
        true_u.extend(mp.mpf(v) for v in candidate["u"])
        result["independent_softmax_roundtrip"] = recovered
        metric_check(checks, "raw_gain_softmax_roundtrip", max(abs(a-b) for a, b in zip(recovered, true_u)), "5e-15")
        if "expected_active" in inputs:
            boolean_check(checks, "declared_geometry_active_set", reference80["active_constraints"] == inputs["expected_active"])
        boolean_check(checks, "candidate_active_set_matches_reference",
                      candidate["active_constraints"] == reference80["active_constraints"])
        boolean_check(checks, "three_edge_minima_retained",
                      [r["edge_index"] for r in candidate["candidates"] if "edge_index" in r] == [0, 1, 2])
        for candidate_index, point in enumerate(candidate["candidates"]):
            uv = [Fraction.from_float(float(v)) for v in point["u"]]
            boolean_check(checks, "candidate_"+str(candidate_index)+"_exact_feasible",
                          uv[0] >= e and uv[1] >= e and uv[0]+uv[1] <= 1-e)
        boolean_check(checks, "one_large_factorization",
                      candidate["operations"]["large_cholesky_attempts"] == 1
                      and candidate["operations"]["large_cholesky_completed"] == 1)
        boolean_check(checks, "zero_candidate_backward_calls", candidate["operations"]["backward_calls"] == 0)
        result["status"] = "passed" if all(item["passed"] for item in checks) else "failed"
    except Exception as exc:
        result["exception"] = failure_record(exc)
        boolean_check(checks, "qp_completed_without_exception", False)
        result["status"] = "failed"
    result["wall_seconds"] = time.perf_counter()-began
    result["process_cpu_seconds"] = time.process_time()-cpu_began
    return result


def domain_checks(feedback, oracle):
    reference = oracle.analytic_domain(feedback.bounds)
    checks = []
    for name in ("q_raw_exact_shape", "rho_lower_exact_shape", "N_upper_exact_shape",
                 "M_N_upper_exact_shape", "M_b_upper_exact_shape", "binary_sigmoid_low_margin",
                 "binary_sigmoid_high_margin", "returned_Q_min_slack", "returned_N_max_slack",
                 "returned_M_N_slack", "returned_M_b_slack"):
        metric_check(checks, name, reference[name], 0, ">")
    metric_check(checks, "binary_float_upper_endpoint_inside_exact_wide_domain",
                 reference["wide_cost_high_exact_shape"]-mp.mpf(feedback.cost_high), 0, ">")
    metric_check(checks, "wide_minimum_active_gap",
                 mp.mpf(feedback.x_interval[0])-oracle.wide[1], mp.mpf(feedback.minimum_gap), ">=")
    boolean_check(checks, "all_returned_bounds_positive_finite",
                  all(math.isfinite(feedback.bounds[k]) and feedback.bounds[k] > 0
                      for k in ("Q_min", "rho_positive_intermediate", "N_max", "M_N", "M_b")))
    return {"returned_bounds": feedback.bounds, "reference80": reference, "checks": checks,
            "status": "passed" if all(item["passed"] for item in checks) else "failed"}


def qualify_fixed_point(feedback, oracle, targets, edit, gains, q_info, index, domain):
    began, cpu_began = time.perf_counter(), time.process_time()
    row = {"index": index, "checks": []}
    checks = row["checks"]
    try:
        H = targets["H"][index]
        B = targets["B"][index]
        target = targets["records"][index]
        x, c_target = mp.mpf(target["active_state"]), mp.mpf(target["supplied_threshold"])
        w, u = edit["w"], edit["u"]
        row["actual"] = actual = feedback.solve_record(H, float(x), w, gains)
        final = actual["final"]
        c_ret = mp.mpf(final["state"]["solution"]["threshold"])
        row["true_at_target"] = at_target = oracle.controller(H, w, gains, c_target, x)
        row["true_at_returned_threshold"] = at_returned = oracle.controller(H, w, gains, c_ret, x)
        row["true_edited_fixed_point"] = exact = oracle.solve_fixed_point(H, w, gains, x)
        Kstar = at_target["state"]["cost"]
        Khat, Keff = mp.mpf(actual["returned_cost"]), at_returned["state"]["cost"]
        Kfixed = exact["final"]["state"]["cost"]
        probability_star = (Kstar-oracle.cost_low)/oracle.delta
        if not 0 < probability_star < 1:
            raise ArithmeticError("True supplied target is outside the stored sigmoid window")
        zstar = mp.log(probability_star)-mp.log1p(-probability_star)
        zdesign = mp.mpf(targets["z"][index])
        e_design = (mp.fsum(mp.mpf(a)*mp.mpf(b) for a, b in zip(H, w))
                    +mp.fsum(mp.mpf(a)*mp.mpf(b) for a, b in zip(B, u))-zdesign)
        e_true = at_target["logit"]-zstar
        delta_e = e_true-e_design
        gnum = mp.mpf(final["controller_cost"])
        eps_ret = abs(Keff-Khat)
        eps_forward = abs(at_returned["controller_cost"]-gnum)
        r_fp = abs(Khat-gnum)
        Breturned = mp.mpf(final["state"]["solution"]["physical_boundary"])
        Btarget, Beff = at_target["state"]["physical_boundary"], at_returned["state"]["physical_boundary"]
        eps_boundary = abs(Breturned-Beff)
        q = mp.mpf(q_info["q_safe"])
        common_bound = (oracle.lipschitz_sigmoid*(abs(e_design)+abs(delta_e))
                        +eps_ret+eps_forward+r_fp)/(1-q)
        physical_bound = mp.mpf(feedback.bounds["M_b"])*common_bound+eps_boundary
        oracle_root_residual = abs(exact["final"]["cost_minus_controller"])
        true_target_bound = (oracle.lipschitz_sigmoid*abs(e_true)+oracle_root_residual)/(1-q)
        numeric_scale = 1+abs(Khat)+oracle.delta
        target_scale = 1+abs(Kstar)+oracle.delta
        delta_scale = (1+abs(zstar)+abs(mp.mpf(gains["g_E"])*at_target["state"]["value"])
                       +abs(mp.mpf(gains["g_N"])*at_target["state"]["risk"]))
        numeric_target_state = target["actual_target_state"]
        logit_at_stored_target = math.fsum((actual["linear_logit_float"],
            gains["g_E"]*numeric_target_state["value"], -gains["g_N"]*numeric_target_state["risk"]))
        design_identity_error = abs(mp.mpf(logit_at_stored_target)-(zdesign+e_design))
        budget = {
            "K_target_true": Kstar, "K_hat": Khat, "K_effective": Keff,
            "K_true_edited_fixed_point": Kfixed, "B_target_true": Btarget,
            "B_returned": Breturned, "B_effective_true": Beff,
            "z_target_true": zstar, "e_design": e_design, "e_true": e_true,
            "delta_e": delta_e, "eps_ret": eps_ret, "eps_forward": eps_forward,
            "r_fp": r_fp, "eps_boundary": eps_boundary, "q_safe": q,
            "common_cost_error_bound": common_bound, "physical_error_bound": physical_bound,
            "oracle_root_residual": oracle_root_residual,
            "true_model_target_bound_including_oracle_residual": true_target_bound,
            "actual_cost_target_error": abs(Khat-Kstar), "effective_cost_target_error": abs(Keff-Kstar),
            "actual_physical_target_error": abs(Breturned-Btarget),
            "true_model_cost_target_error": abs(Kfixed-Kstar),
            "numerical_cost_error_vs_true_fixed_point": abs(Khat-Kfixed),
            "numerical_cost_error_normalized": abs(Khat-Kfixed)/(1+abs(Kfixed)+oracle.delta),
            "eps_ret_normalized": eps_ret/numeric_scale,
            "eps_forward_normalized": eps_forward/numeric_scale,
            "eps_boundary_normalized": eps_boundary/(1+abs(Beff)),
            "delta_e_normalized": abs(delta_e)/delta_scale,
            "design_identity_error": design_identity_error,
            "design_identity_error_normalized": design_identity_error/(1+abs(zdesign)+abs(e_design)),
            "actual_cost_bound_excess_normalized": max(mp.mpf(0), abs(Khat-Kstar)-common_bound)/target_scale,
            "effective_cost_bound_excess_normalized": max(mp.mpf(0), abs(Keff-Kstar)-common_bound)/target_scale,
            "physical_bound_excess_normalized": max(mp.mpf(0), abs(Breturned-Btarget)-physical_bound)/(1+abs(Btarget)),
            "true_model_target_bound_excess_normalized": max(mp.mpf(0), abs(Kfixed-Kstar)-true_target_bound)/target_scale,
            "target_cost_materialization_difference": mp.mpf(target["cost_target_float"])-Kstar,
            "stored_target_controller_logit": logit_at_stored_target,
        }
        row["error_budget"] = budget
        boolean_check(checks, "actual_outer_root_converged", actual["root_converged"])
        metric_check(checks, "actual_root_residual", actual["root_residual_normalized"], "2e-12")
        boolean_check(checks, "independent_root_converged", exact["converged"])
        metric_check(checks, "independent_root_residual", exact["residual_normalized"], "1e-55")
        boolean_check(checks, "independent_initial_signs",
                      exact["initial_left"]["cost_minus_controller"] > 0
                      and exact["initial_right"]["cost_minus_controller"] < 0)
        limits = {"numerical_cost_error_normalized": "2e-9", "eps_ret_normalized": "2e-11",
                  "eps_forward_normalized": "2e-9", "eps_boundary_normalized": "2e-11",
                  "delta_e_normalized": "2e-9", "design_identity_error_normalized": "5e-12",
                  "actual_cost_bound_excess_normalized": "2e-10", "effective_cost_bound_excess_normalized": "2e-10",
                  "physical_bound_excess_normalized": "2e-10", "true_model_target_bound_excess_normalized": "2e-10"}
        for name, limit in limits.items():
            metric_check(checks, name, budget[name], limit)
        metric_check(checks, "target_inverse_threshold_error", target["inverse_threshold_error"], "2e-12")
        low, high = (domain["reference80"][name] for name in
                     ("wide_cost_low_exact_shape", "wide_cost_high_exact_shape"))
        for name, value in (("target", Kstar), ("returned", Khat), ("effective", Keff), ("true_fixed_point", Kfixed)):
            boolean_check(checks, name+"_cost_in_exact_wide_domain", low < value < high)
        boolean_check(checks, "returned_threshold_in_wide_domain", oracle.wide[0] < c_ret < oracle.wide[1])
        metric_check(checks, "returned_active_gap", x-c_ret, mp.mpf(feedback.minimum_gap), ">=")
        metric_check(checks, "true_fixed_point_active_gap", exact["final"]["state"]["active_gap"],
                     mp.mpf(feedback.minimum_gap), ">=")
        for trace_index, entry in enumerate(actual["trace"]):
            metric_check(checks, "actual_slope_"+str(trace_index), abs(mp.mpf(entry["actual_controller_derivative"])), q+mp.mpf("1e-12"))
            boolean_check(checks, "actual_active_branch_"+str(trace_index),
                          entry["state"]["risk_derivative_status"] == "continuation"
                          and entry["state"]["state_minus_threshold"] >= feedback.minimum_gap)
        for name, record in (("target", at_target), ("returned", at_returned), ("true_fixed_point", exact["final"])):
            metric_check(checks, name+"_exact_slope", abs(record["controller_cost_derivative"]), q+mp.mpf("1e-12"))
        # Independent sigmoid target bound, before contraction amplification.
        metric_check(checks, "true_target_sigmoid_residual_bound_excess",
                     max(mp.mpf(0), abs(at_target["controller_cost"]-Kstar)-oracle.lipschitz_sigmoid*abs(e_true))/target_scale,
                     "2e-10")
        row["status"] = "passed" if all(item["passed"] for item in checks) else "failed"
    except Exception as exc:
        row["exception"] = failure_record(exc)
        boolean_check(checks, "fixed_point_completed_without_exception", False)
        row["status"] = "failed"
    row["wall_seconds"] = time.perf_counter()-began
    row["process_cpu_seconds"] = time.process_time()-cpu_began
    return row


def build_summary(result):
    checks = list(all_checks(result))
    physical = result.get("physical", {})
    edits = physical.get("edits", [])
    fixed = [row for edit in edits for row in edit.get("fixed_points", [])]
    qp_rows = list(result.get("synthetic", []))+[edit["qp"] for edit in edits if "qp" in edit]
    budgets = [row["error_budget"] for row in fixed if "error_budget" in row]
    maxima = {}
    for name in ("actual_cost_target_error", "actual_physical_target_error", "true_model_cost_target_error",
                 "numerical_cost_error_normalized", "eps_ret_normalized", "eps_forward_normalized",
                 "eps_boundary_normalized", "delta_e_normalized", "actual_cost_bound_excess_normalized",
                 "effective_cost_bound_excess_normalized", "physical_bound_excess_normalized",
                 "true_model_target_bound_excess_normalized"):
        maxima[name] = max((row[name] for row in budgets), default=None)
    candidates = [row["candidate"] for row in qp_rows if "candidate" in row]
    candidate_cost = {key: math.fsum(item[key] for item in candidates)
                      for key in ("wall_seconds", "process_cpu_seconds")}
    candidate_cost["large_cholesky_attempts"] = sum(item["operations"]["large_cholesky_attempts"] for item in candidates)
    candidate_cost["large_cholesky_completed"] = sum(item["operations"]["large_cholesky_completed"] for item in candidates)
    candidate_cost["edge_minimizations"] = sum(item["operations"]["edge_minimizations"] for item in candidates)
    candidate_cost["backward_calls"] = sum(item["operations"]["backward_calls"] for item in candidates)
    return {"check_count": len(checks), "passed_check_count": sum(check["passed"] for _, check in checks),
            "failed_checks": [{"path": path, **check} for path, check in checks if not check["passed"]],
            "synthetic_qp_count": len(result.get("synthetic", [])), "physical_edit_count": len(edits),
            "actual_fixed_point_count": len(fixed), "qp_completed_count": len(candidates),
            "qp_passed_count": sum(row.get("status") == "passed" for row in qp_rows),
            "fixed_point_passed_count": sum(row.get("status") == "passed" for row in fixed),
            "maxima": maxima, "candidate_qp_total_cost": candidate_cost,
            "actual_fixed_point_total_cost": {
                key: math.fsum(row["actual"][key] for row in fixed if "actual" in row)
                for key in ("wall_seconds", "process_cpu_seconds")},
            "oracle_fixed_point_total_cost": {
                key: math.fsum(row["true_edited_fixed_point"][key] for row in fixed if "true_edited_fixed_point" in row)
                for key in ("wall_seconds", "process_cpu_seconds")},
            "interpretation": "Supplied internal targets; positive ridge may leave target error. No external-label training, generalization or BP speed comparison."}


def execute(result):
    global mp, np, solve_gain_qp, solve_full_kkt, inspect_candidate_kkt
    global FixedFeedback, PhysicalOracle
    result["source_identity"] = verify_sources()
    result["source_no_backward_audit"] = source_no_backward_audit()
    sys.path.insert(0, str(ROOT))
    import mpmath as mp
    import numpy as np
    import scipy
    from hx_direct_gain_edit.qp import solve_gain_qp
    from hx_direct_gain_edit.oracle_qp import solve_full_kkt, inspect_candidate_kkt
    from hx_direct_gain_edit.feedback import FixedFeedback
    from hx_direct_gain_edit.oracle_physical import PhysicalOracle
    result["versions"] = {"python": sys.version, "numpy": np.__version__, "scipy": scipy.__version__,
                          "mpmath": mp.__version__}
    roster = json.loads((PACKAGE/"ROSTER.json").read_text())
    source_cases = json.loads((ROOT/"hx_cost_boundary/cases.json").read_text())
    result["roster"] = roster
    result["checks"] = []
    boolean_check(result["checks"], "source_no_backward_audit", result["source_no_backward_audit"]["passed"])
    result["synthetic"] = []
    with mp.workdps(80):
        for inputs in synthetic_inputs(roster):
            result["synthetic"].append(qualify_qp(inputs, roster["epsilon"]))
        physical = result["physical"] = {"edits": [], "data_sets": []}
        try:
            feedback = FixedFeedback(source_cases, roster)
            physical["initialization_cost"] = feedback.initialization_cost
            physical["financial_parameters"] = dict(vars(feedback.parameters))
            physical["frozen_configuration"] = feedback.config
            oracle = PhysicalOracle(feedback.parameters, feedback.config, feedback.bounds)
            physical["oracle_initialization_cost"] = oracle.initialization_cost
            physical["domain"] = domain = domain_checks(feedback, oracle)
            if domain["status"] != "passed":
                raise ArithmeticError("Registered analytic domain was not established; no adaptation permitted")
            for data_spec in roster["controller_data_sets"]:
                target_record = {"name": data_spec["name"]}
                physical["data_sets"].append(target_record)
                try:
                    targets = feedback.prepare_targets(data_spec)
                    target_record.update(targets)
                except Exception as exc:
                    target_record["exception"] = failure_record(exc)
                    target_record["checks"] = []
                    boolean_check(target_record["checks"], "target_construction_completed", False)
                    continue
                for lam in roster["controller_lambdas"]:
                    edit_record = {"name": data_spec["name"]+"/lambda="+str(lam),
                                   "lambda": lam, "fixed_points": [], "checks": []}
                    physical["edits"].append(edit_record)
                    try:
                        candidate = feedback.edit(targets, lam)
                        inputs = {"name": edit_record["name"], "H": targets["H"], "B": targets["B"],
                                  "z": targets["z"], "lambda": lam, "kind": "supplied_internal_threshold_controller"}
                        edit_record["qp"] = qualify_qp(inputs, roster["epsilon"], candidate=candidate)
                        edit_record["gains"] = gains = feedback.materialize_gains(candidate["u"])
                        q_materialized = oracle.q_materialized(gains, feedback.bounds)
                        q_safe = math.nextafter(max(feedback.bounds["q_bar"], float(q_materialized)), math.inf)
                        q_info = {"q_materialized_exact_binary": q_materialized,
                                  "q_bar": feedback.bounds["q_bar"], "q_safe": q_safe}
                        edit_record["contraction"] = q_info
                        metric_check(edit_record["checks"], "materialized_gain_budget", q_materialized,
                                     mp.mpf(feedback.bounds["q_bar"])+mp.mpf("1e-12"))
                        metric_check(edit_record["checks"], "outward_contraction_bound", mp.mpf(q_safe), q_materialized, ">=")
                        metric_check(edit_record["checks"], "contraction_strictly_below_one", mp.mpf(q_safe), 1, "<")
                        boolean_check(edit_record["checks"], "all_linear_and_constant_coefficients_edited",
                                      len(candidate["w"]) == len(targets["features"][0])+1
                                      and candidate["constant_column_regularized"])
                        if not all(check["passed"] for check in edit_record["checks"]):
                            raise ArithmeticError("Edited materialized controller did not establish the fixed domain budget")
                        for index in range(len(targets["records"])):
                            edit_record["fixed_points"].append(qualify_fixed_point(
                                feedback, oracle, targets, candidate, gains, q_info, index, domain))
                    except Exception as exc:
                        edit_record["exception"] = failure_record(exc)
                        boolean_check(edit_record["checks"], "edit_completed_without_exception", False)
                    edit_record["status"] = "passed" if all(
                        check["passed"] for _, check in all_checks(edit_record)) else "failed"
            physical["operation_receipt"] = feedback.operation_receipt()
            physical["oracle_operations"] = oracle.operations
        except Exception as exc:
            physical["exception"] = failure_record(exc)
            physical["checks"] = []
            boolean_check(physical["checks"], "physical_phase_completed_without_exception", False)
            if "feedback" in locals():
                physical["operation_receipt"] = feedback.operation_receipt()
            if "oracle" in locals():
                physical["oracle_operations"] = oracle.operations
        imported = sorted(name for name in sys.modules if name.split(".")[0] in FORBIDDEN_FRAMEWORKS)
        result["runtime_framework_audit"] = {"forbidden_imported_modules": imported,
            "backward_calls": 0,
            "count_basis": "The frozen entrypoints have no backward API or optimizer and no autodiff framework was imported; finite solves/analytic forward sensitivities remain computational work."}
        boolean_check(result["checks"], "no_autodiff_framework_imported", not imported)
        boolean_check(result["checks"], "all_eight_synthetic_cases_retained", len(result["synthetic"]) == 8)
        boolean_check(result["checks"], "all_four_physical_edits_retained", len(physical["edits"]) == 4)
        boolean_check(result["checks"], "all_twenty_four_fixed_points_retained",
                      sum(len(row["fixed_points"]) for row in physical["edits"]) == 24)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True)
    arguments = parser.parse_args()
    output = Path(arguments.output).resolve()
    if output.exists():
        raise FileExistsError("Create-only output already exists: "+str(output))
    result = {"schema": "hepta.hcsn.direct-gain-edit.result.v1",
              "started_utc": datetime.now(timezone.utc).isoformat(),
              "scope": "8 finite geometry/rank QPs, 4 supplied-internal-target controller edits and 24 actual fixed points"}
    began, cpu_began = time.perf_counter(), time.process_time()
    try:
        execute(result)
    except Exception as exc:
        result["fatal_exception"] = failure_record(exc)
    try:
        result["summary"] = build_summary(result)
        passed = (not result.get("fatal_exception") and result["summary"]["check_count"] > 0
                  and not result["summary"]["failed_checks"])
        result["status"] = "passed" if passed else "failed"
    except Exception as exc:
        result["summary_exception"] = failure_record(exc)
        result["status"] = "failed"
    result["wall_seconds"] = time.perf_counter()-began
    result["process_cpu_seconds"] = time.process_time()-cpu_began
    result["finished_utc"] = datetime.now(timezone.utc).isoformat()
    # Even a summary/import failure retains the already accumulated evidence.
    encoded = serializable(result)
    with output.open("x", encoding="utf-8") as handle:
        json.dump(encoded, handle, indent=2, allow_nan=False)
        handle.write("\n")
    print(json.dumps({"status": result["status"], "result_sha256": digest(output),
                      "check_count": result.get("summary", {}).get("check_count"),
                      "failed_check_count": len(result.get("summary", {}).get("failed_checks", [])),
                      "wall_seconds": result["wall_seconds"]}, allow_nan=False))
    return 0 if result["status"] == "passed" else 2


if __name__ == "__main__":
    raise SystemExit(main())
