"""Read-only staged diagnosis of retained adjoint directional-FD differences.

Uses only saved states and their two frozen directional perturbations.
No primal root solve, no adjoint/forward linear solve, no qualification rerun.
The original eight strict audit failures remain unchanged.
"""
import argparse
import ast
import hashlib
import importlib
import json
import math
from pathlib import Path
import platform
import sys
import time
import traceback

sys.dont_write_bytecode = True
import numpy as np
import scipy

EXPECTED_ARCHIVE = "b9f382800df0ea218446cefaf0930da93153a4050dbda11d3d290358233cb743"
STAGES = ("frozen_producer_local", "independent_original",
          "shared_parent_boundary", "shared_parent_rule_only",
          "shared_parent_boundary_and_rule",
          "shared_parent_history_and_boundary", "frozen_scalar_residual_path")

def identity(path):
    raw = path.read_bytes()
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "git_blob": hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()}

def save_json(path, obj):
    with path.open("x", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2, allow_nan=False)
        f.write("\n")

def maxabs(a):
    return float(np.max(np.abs(a), initial=0))

def setup_references(original):
    sys.path.insert(0, str(original))
    producer = importlib.import_module("implicit_adjoint")
    parent = importlib.import_module("coupled_renewal")
    for module, name in ((producer, "implicit_adjoint.py"), (parent, "coupled_renewal.py")):
        if Path(module.__file__).resolve() != (original/name).resolve():
            raise RuntimeError("Unexpected imported source path")
    attempts = []
    def forbidden(*args, **kwargs):
        attempts.append("forbidden_primal_or_linear_solve")
        raise RuntimeError("Diagnostic must not solve primal roots or linear systems")
    producer.root = forbidden
    producer.solve = forbidden
    producer.original_solve = forbidden
    parent.root = forbidden
    parent.solve = forbidden
    np.linalg.solve = forbidden
    tree = ast.parse((original/"verify_adjoint_saved.py").read_text())
    selected = {"boundary", "affine", "controller", "rule", "history", "residual"}
    defs = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name in selected]
    if {n.name for n in defs} != selected:
        raise RuntimeError("Independent reference function inventory differs")
    context = {"np": np, "math": math}
    context["GX"], context["GW"] = np.polynomial.legendre.leggauss(producer.PROTOCOL["gauss_order"])
    exec(compile(ast.Module(body=defs, type_ignores=[]), "original_auditor_functions_only", "exec"), context)
    initial = {n: context[n] for n in selected}

    def parent_boundary(points, knots, velocity, b0):
        points = np.atleast_1d(np.asarray(points, dtype=float))
        if len(knots) == 1:
            # The only such residual call is n=0: the integrated velocity is zero.
            if not np.all(points == knots[0]):
                raise ValueError("Singleton boundary adapter is only defined at its initial knot")
            return np.full(points.shape, b0, dtype=float)
        return np.atleast_1d(parent.boundary_at(points, knots, velocity, b0))

    def parent_rule(t, cuts):
        return parent._age_rule(t, cuts, producer.PROTOCOL["gauss_order"])

    def parent_history(t, knots, flux, velocity, parameters):
        return parent.history_rhs(t, knots, flux, velocity, parameters, producer.PROTOCOL["gauss_order"])

    def scalar_producer(times, flux, velocity, parameters):
        # Exact scalar residual arithmetic from frozen producer, omitting its
        # unused Jacobian assembly. This is a reference residual, not a solve.
        out = np.zeros(2*len(times))
        for n, t in enumerate(times):
            knots = times[:n+1]
            basis = producer.boundary_matrix([t], knots)[0]
            b = parameters["b0"]+float(basis@velocity[:n+1])
            val = producer.control(t, b, flux[n], parameters)[0]
            out[2*n] = (flux[n] if n == 0 else
                        flux[n]-parent_history(t, knots, flux[:n+1], velocity[:n+1], parameters))
            out[2*n+1] = velocity[n]-val
        return out

    def residual(stage, times, flux, velocity, parameters):
        if stage == "frozen_producer_local":
            return producer.residual_and_jacobian(times, flux, velocity, parameters)[0]
        if stage == "frozen_scalar_residual_path":
            return scalar_producer(times, flux, velocity, parameters)
        context.update(initial)
        if stage in ("shared_parent_boundary", "shared_parent_boundary_and_rule",
                     "shared_parent_history_and_boundary"):
            context["boundary"] = parent_boundary
        if stage in ("shared_parent_rule_only", "shared_parent_boundary_and_rule"):
            context["rule"] = parent_rule
        if stage == "shared_parent_history_and_boundary":
            context["history"] = parent_history
        return context["residual"](times, flux, velocity, parameters)

    return producer, residual, attempts

def run(original, output, archive):
    start = time.perf_counter()
    output.mkdir(exist_ok=False, parents=True)
    paths = sorted(p for p in original.rglob("*") if p.is_file())
    before = {str(p.relative_to(original)): identity(p) for p in paths}
    if identity(archive)["sha256"] != EXPECTED_ARCHIVE:
        raise ValueError("Original archive hash differs")
    manifest = json.loads((original/"bundle_manifest.json").read_text())
    for entry in manifest["files"]:
        ident = before[entry["path"]]
        if ident["bytes"] != entry["bytes"] or ident["sha256"] != entry["sha256"]:
            raise ValueError("Original member identity differs: "+entry["path"])
    execution = json.loads((original/"execution_v1.json").read_text())
    old_audit = json.loads((original/"raw_audit_v1/audit.json").read_text())
    retained = [c for c in old_audit["checks"] if not c["passed"]]
    if len(retained) != 8:
        raise ValueError("Expected the original eight retained failures")
    protocol = json.loads((original/"results_v1/protocol.json").read_text())
    plan = {"schema": "hcsn.adjoint.local-saved-fd-diagnostic.protocol.v1",
            "source_archive": identity(archive), "original_environment": execution["environment"],
            "local_environment": {"python": platform.python_version(), "numpy": np.__version__,
                                  "scipy": scipy.__version__, "machine": platform.machine()},
            "stages": list(STAGES), "cases": protocol["cases"], "grids": protocol["grids"],
            "state_step": protocol["state_jacobian_step"],
            "original_jvp_absolute_tolerance": protocol["matrix_absolute_tolerance"],
            "original_jvp_relative_tolerance": protocol["matrix_relative_tolerance"],
            "strict_cross_arithmetic_atol": 1e-9, "strict_cross_arithmetic_rtol": 1e-8,
            "fd_algebra_identity_allowance": "50*float64_eps*max(1,max_abs_FD_for_pair)",
            "max_original_mutations": 0, "max_primal_or_linear_solves": 0,
            "qualification_panel_repeated": False, "automatic_retries": 0,
            "old_failures_remain": retained,
            "scope": "Staged residual arithmetic only; no assumptions that local replay or any proposed explanation will match."}
    save_json(output/"DIAGNOSTIC_PROTOCOL.json", plan)
    save_json(output/"ORIGINAL_INPUT_IDENTITIES.json", before)
    producer, residual, attempts = setup_references(original)
    if producer.PROTOCOL != protocol:
        raise ValueError("Frozen source and saved protocol differ")
    rows, checks, calls = [], [], {name: 0 for name in STAGES}
    def check(name, passed, **details):
        checks.append({"name": name, "passed": bool(passed), **details})
    compute_started = time.perf_counter()
    for p in protocol["cases"]:
        for intervals in protocol["grids"]:
            tag = p["name"]+"_n"+str(intervals)
            with np.load(original/"results_v1"/(tag+"_adjoint.npz"), allow_pickle=False) as f:
                raw = {k: f[k] for k in f.files}
            t, j, w, direction = [raw[k] for k in ("times", "flux", "velocity", "state_direction")]
            h = protocol["state_jacobian_step"]
            states = {}
            for sign, label in ((1., "plus"), (-1., "minus")):
                jj = j+sign*h*direction[::2]
                ww = w+sign*h*direction[1::2]
                jj.setflags(write=False)
                ww.setflags(write=False)
                states[label] = (jj, ww)
            values, finite = {}, {}
            for stage in STAGES:
                values[stage] = {}
                for sign in ("plus", "minus"):
                    values[stage][sign] = residual(stage, t, *states[sign], p)
                    calls[stage] += 1
                finite[stage] = (values[stage]["plus"]-values[stage]["minus"])/(2*h)
                check(tag+"/"+stage+"/finite", np.isfinite(finite[stage]).all())
            frozen = finite["frozen_producer_local"]
            analytic = raw["analytic_state_direction"]
            limit = (protocol["matrix_absolute_tolerance"]
                     +protocol["matrix_relative_tolerance"]*maxabs(analytic))
            npz = {"times": t, "flux": j, "velocity": w, "state_direction": direction,
                   "step": np.asarray(h), "saved_fd": raw["finite_state_direction"],
                   "saved_analytic_jvp": analytic,
                   "plus_flux": states["plus"][0], "plus_velocity": states["plus"][1],
                   "minus_flux": states["minus"][0], "minus_velocity": states["minus"][1]}
            stage_rows = []
            for stage in STAGES:
                dplus = values[stage]["plus"]-values["frozen_producer_local"]["plus"]
                dminus = values[stage]["minus"]-values["frozen_producer_local"]["minus"]
                fd_gap = finite[stage]-frozen
                reconstructed_gap = (dplus-dminus)/(2*h)
                allowance = 50*np.finfo(float).eps*max(1., maxabs(frozen), maxabs(finite[stage]))
                identity_error = maxabs(fd_gap-reconstructed_gap)
                triangle_bound = (maxabs(dplus)+maxabs(dminus))/(2*h)
                check(tag+"/"+stage+"/fd_arithmetic_identity", identity_error <= allowance,
                      maximum_difference=identity_error, allowed_roundoff=allowance)
                check(tag+"/"+stage+"/fd_triangle_bound", maxabs(fd_gap) <= triangle_bound+allowance,
                      observed=maxabs(fd_gap), bound=triangle_bound, allowed_roundoff=allowance)
                error_saved = maxabs(finite[stage]-raw["finite_state_direction"])
                strict_limits = 1e-9+1e-8*abs(finite[stage])
                strict_passed = bool(np.all(abs(finite[stage]-raw["finite_state_direction"]) <= strict_limits))
                jvp_error = maxabs(finite[stage]-analytic)
                original_passed = jvp_error <= limit
                check(tag+"/"+stage+"/unchanged_original_jvp_gate", original_passed,
                      error=jvp_error, original_limit=limit)
                coordinate = int(np.argmax(abs(fd_gap))) if fd_gap.size else 0
                stage_rows.append({
                    "stage": stage,
                    "plus_residual_difference_from_local_producer": maxabs(dplus),
                    "minus_residual_difference_from_local_producer": maxabs(dminus),
                    "fd_difference_from_local_producer": maxabs(fd_gap),
                    "fd_difference_from_original_saved": error_saved,
                    "strict_original_audit_identity_currently_passes": strict_passed,
                    "fd_difference_bound_from_residuals": triangle_bound,
                    "fd_identity_roundoff_error": identity_error,
                    "fd_identity_roundoff_allowance": allowance,
                    "maximum_gap_coordinate": coordinate,
                    "maximum_gap_channel": "flux" if coordinate % 2 == 0 else "velocity",
                    "jvp_error_against_original_saved_analytic": jvp_error,
                    "unchanged_original_jvp_limit": limit,
                    "original_jvp_gate_passed": original_passed})
                npz.update({stage+"_plus": values[stage]["plus"],
                            stage+"_minus": values[stage]["minus"],
                            stage+"_fd": finite[stage],
                            stage+"_delta_plus": dplus, stage+"_delta_minus": dminus,
                            stage+"_fd_gap_from_residuals": reconstructed_gap})
            exact_scalar = all(np.array_equal(values["frozen_scalar_residual_path"][sign],
                                              values["frozen_producer_local"][sign])
                               for sign in ("plus", "minus"))
            check(tag+"/scalar_producer_path_exact_local_parity", exact_scalar)
            old = next(c for c in retained if c["name"] == tag+":finite_state_direction")
            row = {"case": p["name"], "intervals": intervals, "step": h,
                   "source_saved_npz": identity(original/"results_v1"/(tag+"_adjoint.npz")),
                   "retained_original_strict_failure": old,
                   "stages": stage_rows, "scalar_producer_path_exact_local_parity": exact_scalar}
            with (output/(tag+".npz")).open("xb") as f:
                np.savez_compressed(f, **npz)
            save_json(output/(tag+".json"), row)
            rows.append(row)
    compute_seconds = time.perf_counter()-compute_started
    check("no_primal_or_linear_solve_attempts", not attempts, attempts=attempts)
    after_paths = sorted(p for p in original.rglob("*") if p.is_file())
    after = {str(p.relative_to(original)): identity(p) for p in after_paths}
    check("all_original_files_unchanged", before == after)
    check("eight_original_strict_failures_retained", len(retained) == 8
          and json.loads((original/"raw_audit_v1/audit.json").read_text()) == old_audit)
    maxima = {}
    for stage in STAGES:
        entries = [next(v for v in row["stages"] if v["stage"] == stage) for row in rows]
        maxima[stage] = {
            "residual_plus": max(v["plus_residual_difference_from_local_producer"] for v in entries),
            "residual_minus": max(v["minus_residual_difference_from_local_producer"] for v in entries),
            "fd_from_local_producer": max(v["fd_difference_from_local_producer"] for v in entries),
            "fd_from_original_saved": max(v["fd_difference_from_original_saved"] for v in entries),
            "original_jvp_error": max(v["jvp_error_against_original_saved_analytic"] for v in entries),
            "strict_identity_pass_count_current_environment": sum(v["strict_original_audit_identity_currently_passes"] for v in entries),
            "original_jvp_pass_count": sum(v["original_jvp_gate_passed"] for v in entries)}
    observations = []
    replay_error = maxima["frozen_producer_local"]["fd_from_original_saved"]
    if replay_error == 0:
        observations.append("Frozen producer FD exactly matches the saved FD in all eight cases in the current runtime.")
    else:
        observations.append("Frozen producer FD does not exactly match original saved FD in the current runtime; runtime/build arithmetic remains an additional difference.")
    if all(row["scalar_producer_path_exact_local_parity"] for row in rows):
        observations.append("The scalar frozen residual path exactly matches the local original producer residual, including the initial node.")
    if all(c["passed"] for c in checks if c["name"].endswith("/fd_arithmetic_identity")):
        observations.append("For every stage and case, the observed FD difference agrees with the signed residual-difference divided by 2h within the preregistered floating arithmetic allowance.")
    if all(v["original_jvp_pass_count"] == 8 for v in maxima.values()):
        observations.append("Every saved-state residual arithmetic stage satisfies the unchanged original directional-JVP gate.")
    report = {"schema": "hcsn.adjoint.local-saved-fd-diagnostic.result.v1",
              "passed_diagnostic_consistency_checks": all(c["passed"] for c in checks),
              "check_count": len(checks), "failed_checks": [c for c in checks if not c["passed"]],
              "rows": rows, "stage_maxima": maxima, "checks": checks,
              "observations": observations, "residual_evaluations": calls,
              "primal_or_linear_solve_attempts": attempts,
              "original_environment": execution["environment"],
              "local_environment": plan["local_environment"],
              "retained_original_strict_failures": retained,
              "original_gate_thresholds_modified": False,
              "original_source_or_arrays_modified": before != after,
              "qualification_panel_repeated": False, "automatic_retries": 0,
              "compute_seconds": compute_seconds, "elapsed_before_summary_seconds": time.perf_counter()-start,
              "source_identity": identity(Path(__file__)),
              "limitations": [
                  "This is a new local arithmetic diagnosis; it is not a replay of the historical remote launch_unknown request.",
                  "Current Python/SciPy environment differs from the original run. Local staged attribution does not identify which runtime component explains cross-environment differences.",
                  "The eight original strict cross-arithmetic audit failures remain failures in the original report.",
                  "Only one frozen state direction and its two saved perturbations per case are examined.",
                  "These data do not prove a tighter true derivative error or continuous-gradient convergence."
              ]}
    save_json(output/"DIAGNOSTIC.json", report)
    return report

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--original", type=Path, required=True)
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Output exists; do not overwrite diagnosis evidence")
    try:
        result = run(args.original, args.output, args.archive)
    except Exception as exc:
        failure = {"type": type(exc).__name__, "message": str(exc),
                   "traceback": traceback.format_exc(), "originals_not_intentionally_modified": True}
        args.output.mkdir(parents=True, exist_ok=True)
        save_json(args.output/"failure.json", failure)
        sys.stderr.write(failure["traceback"])
        return 1
    print(json.dumps({k: result[k] for k in ("passed_diagnostic_consistency_checks",
          "check_count", "failed_checks", "stage_maxima", "observations",
          "residual_evaluations", "compute_seconds", "elapsed_before_summary_seconds")},
          ensure_ascii=False, allow_nan=False))
    return 0 if result["passed_diagnostic_consistency_checks"] else 1

if __name__ == "__main__":
    raise SystemExit(main())

