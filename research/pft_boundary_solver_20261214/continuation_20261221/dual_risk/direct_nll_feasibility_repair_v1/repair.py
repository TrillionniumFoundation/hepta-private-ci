"""One preregistered algebraic feasibility correction; importing does not execute it."""
import argparse
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import re
import time
import traceback
import numpy as np

BASE = Path(__file__).resolve().parent
PARENT_SHA = "cf5231e13ba4278741b7c5550474f36a302eaf1730f5a8f2084aa1b46450d3bc"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def array_id(value):
    return dict(shape=list(value.shape), dtype=str(value.dtype),
        sha256=hashlib.sha256(np.ascontiguousarray(value).tobytes()).hexdigest())


def load_helper(path):
    spec = importlib.util.spec_from_file_location("frozen_direct_nll_fit", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def validate(expected):
    manifest_path = BASE/"SOURCE_MANIFEST.json"
    if not re.fullmatch("[0-9a-f]{64}", expected) or sha(manifest_path) != expected:
        raise ValueError("frozen source-manifest identity differs")
    manifest = json.loads(manifest_path.read_text())
    for section in ("sources", "frozen_sources", "inputs"):
        for name, record in manifest[section].items():
            path = (BASE/record["path"]).resolve()
            if path.stat().st_size != record["bytes"] or sha(path) != record["sha256"]:
                raise ValueError("frozen identity differs: "+section+"/"+name)
    return manifest, json.loads((BASE/"PROTOCOL.json").read_text())


def chol_solve(lower, rhs):
    return np.linalg.solve(lower.T, np.linalg.solve(lower, rhs))


def minimum_correction(null, gradients, rhs):
    """Minimize ||N DeltaZ||^2/2 subject to two reduced linear equalities."""
    metric = null.T@null
    lower = np.linalg.cholesky(metric)
    reduced = [null.T@g for g in gradients]
    jacobian = np.stack([g.ravel() for g in reduced])
    inverse_times_jt = np.column_stack([chol_solve(lower, g).ravel() for g in reduced])
    gram_raw = jacobian@inverse_times_jt
    gram = .5*(gram_raw+gram_raw.T)
    eigenvalues = np.linalg.eigvalsh(gram)
    cutoff = 64*np.finfo(float).eps*max(gram.shape)*max(0., float(eigenvalues[-1]))
    if not np.isfinite(eigenvalues).all() or eigenvalues[0] <= cutoff:
        raise ValueError("two-gradient Gram matrix is numerically rank deficient")
    coefficients = chol_solve(np.linalg.cholesky(gram), np.asarray(rhs))
    delta_z = (inverse_times_jt@coefficients).reshape(reduced[0].shape)
    delta_u = null@delta_z
    if not np.isfinite(delta_u).all():
        raise ValueError("nonfinite correction")
    diagnostics = dict(metric_eigenvalues=np.linalg.eigvalsh(metric).tolist(),
        two_gradient_gram=gram.tolist(), gram_eigenvalues=eigenvalues.tolist(),
        gram_rank_cutoff=cutoff, gram_asymmetry=float(np.max(np.abs(gram_raw-gram_raw.T))),
        linear_rhs=np.asarray(rhs).tolist(),
        linear_equality_residual=(jacobian@delta_z.ravel()-rhs).tolist(),
        correction_energy=.5*float(np.sum(delta_u**2)))
    return delta_u, delta_z, diagnostics


def repair_once(manifest, protocol, output, result):
    def load(role):
        with np.load((BASE/manifest["inputs"][role]["path"]).resolve(), allow_pickle=False) as archive:
            return {name:archive[name].copy() for name in archive.files}
    parent, archived = load("parent_statistics"), load("failed_candidate")
    original = archived["direct_nll_update"]
    comparator = archived["design951_update"]
    for value, key in ((original, "failed_update_raw_sha256"), (comparator, "unchanged_design951_raw_sha256")):
        if value.dtype != np.float64 or value.shape != (128, 28) or not np.isfinite(value).all():
            raise ValueError("registered update dtype, shape or finiteness differs")
        if array_id(value)["sha256"] != protocol[key]:
            raise ValueError("registered raw update identity differs: "+key)
    for name in ("parent_rows", "writable"):
        if array_id(archived[name]) != array_id(parent[name]):
            raise ValueError("candidate parent identity differs: "+name)
    helper = load_helper((BASE/manifest["frozen_sources"]["fit"]["path"]).resolve())
    original_protocol = json.loads((BASE/manifest["frozen_sources"]["protocol"]["path"]).read_text())
    for key in ("design_path_probability", "design_exposed64_mean_delta_nll_max"):
        if protocol[key] != original_protocol[key]:
            raise ValueError("original design limit changed")
    panels = {name:helper.panel(parent, name, parent["writable"]) for name in helper.PANELS}
    if np.count_nonzero(panels["fresh64"]["label_columns"] < 0) != 44:
        raise ValueError("registered frozen-label count differs")
    p = panels["protection"]["hidden"]
    r = np.vstack((panels["calibration"]["hidden"], panels["transfer"]["hidden"]))
    equality = np.vstack((p, r))
    _, singular, right = np.linalg.svd(equality, full_matrices=True)
    cutoff = 64*np.finfo(float).eps*max(equality.shape)*singular[0]
    rank = int(np.count_nonzero(singular > cutoff))
    null = right[rank:].T
    if rank != 112 or null.shape != (128, 16):
        raise ValueError("registered rank112/null16 geometry differs")
    if np.linalg.norm(equality@null) > 1e-9 or np.linalg.norm(null.T@null-np.eye(16)) > 1e-10:
        raise ValueError("original nullspace residual gate rejected")
    result["input_identities"] = dict(failed_update=array_id(original), design951_comparator=array_id(comparator),
        parent_rows=array_id(parent["parent_rows"]), writable=array_id(parent["writable"]))
    result["geometry"] = dict(rank=rank, null_shape=list(null.shape), cutoff=cutoff,
        null_residual=float(np.linalg.norm(equality@null)), null_basis=array_id(null))
    loss0, gl = helper.values_gradient(panels["teacher"], original, "path")
    delta0, gd = helper.values_gradient(panels["fresh64"], original)
    alpha = -math.log(protocol["design_path_probability"])
    limit = protocol["design_exposed64_mean_delta_nll_max"]
    margin = protocol["linear_interior_margin_each"]
    rhs = np.array([alpha-margin-loss0, limit-margin-delta0])
    result["initial"] = dict(energy=.5*float(np.sum(original**2)), path_loss=loss0,
        mean_delta_nll=delta0, failed_update_raw_sha256=array_id(original)["sha256"])
    result["counts"]["repair_step_attempts"] += 1
    correction, delta_z, algebra = minimum_correction(null, (gl, gd), rhs)
    result["algebra"] = algebra
    update = np.ascontiguousarray(original+correction, dtype=np.float64)
    actual_correction = np.ascontiguousarray(update-original)
    requested_residual = np.array([np.sum(gl*correction), np.sum(gd*correction)])-rhs
    path_linear = float(np.sum(gl*actual_correction))
    delta_linear = float(np.sum(gd*actual_correction))
    actual_residual = np.array([path_linear, delta_linear])-rhs
    linear_limit = protocol["linear_equality_residual_relative_max"]*max(
        float(np.max(np.abs(rhs))), protocol["linear_equality_rhs_norm_floor"])
    requested_max, actual_max = float(np.max(np.abs(requested_residual))), float(np.max(np.abs(actual_residual)))
    algebra.update(requested_original_coordinate_linear_equality_residual=requested_residual.tolist(),
        stored_candidate_original_coordinate_linear_equality_residual=actual_residual.tolist(),
        requested_linear_residual_max=requested_max, stored_candidate_linear_residual_max=actual_max,
        linear_residual_limit=linear_limit, linear_equality_gate=bool(max(requested_max, actual_max) <= linear_limit))
    path_quadratic = .25*float(np.sum((panels["teacher"]["hidden"]@actual_correction)**2))
    delta_quadratic = .25*float(np.sum((panels["fresh64"]["hidden"]@actual_correction)**2))/64
    path_upper, delta_upper = loss0+path_linear+path_quadratic, delta0+delta_linear+delta_quadratic
    ideal, ideal_arrays = helper.measure(parent, panels, update, original_protocol)
    parent_rows = parent["parent_rows"]
    if parent_rows.dtype != np.float32:
        raise ValueError("parent rows must remain exact F32")
    installed_rows = (parent_rows.astype(float)+update.T).astype(np.float32)
    effective = np.ascontiguousarray((installed_rows.astype(float)-parent_rows.astype(float)).T)
    stored, stored_arrays = helper.measure(parent, panels, effective, original_protocol)
    actual_delta = ideal["panels"]["fresh64"]["mean_delta_nll"]
    taylor_gates = dict(path=path_upper <= alpha, exposed64=delta_upper <= limit)
    design_gates = dict(path=ideal["path_loss"] <= alpha and ideal["path_probability"] >= protocol["design_path_probability"],
        exposed64=actual_delta <= limit,
        protection=ideal["panels"]["protection"]["max_abs_writable_logit_change"] <= original_protocol["ideal_null_protection_max"],
        zero_old_risk=ideal["old_risk"] <= original_protocol["ideal_old_risk_max"])
    passed = bool(algebra["linear_equality_gate"] and all(taylor_gates.values()) and all(design_gates.values())
        and ideal["all_original_cached_gates_passed"] and stored["all_original_cached_gates_passed"])
    result.update(taylor=dict(path=dict(base=loss0, linear=path_linear, quadratic_upper=path_quadratic,
            upper=path_upper, actual=ideal["path_loss"], limit=alpha),
        exposed64=dict(base=delta0, linear=delta_linear, quadratic_upper=delta_quadratic,
            upper=delta_upper, actual=actual_delta, limit=limit), ordinary_F64_diagnostics=True),
        taylor_gates=taylor_gates, design_gates=design_gates, ideal_candidate=ideal, fp32_cache_candidate=stored,
        correction=dict(array=array_id(correction), norm=float(np.linalg.norm(correction)), energy=algebra["correction_energy"],
            actual_difference_array=array_id(actual_correction), actual_difference_energy=.5*float(np.sum(actual_correction**2)),
            addition_rounding_max_abs_difference=float(np.max(np.abs(actual_correction-correction))),
            initial_inner_product_with_actual_difference=float(np.sum(original*actual_correction)),
            requested_equality_residual=float(np.linalg.norm(equality@correction)),
            actual_difference_equality_residual=float(np.linalg.norm(equality@actual_correction)),
            total_equality_residual=float(np.linalg.norm(equality@update))),
        retained_probability_and_nll_multipliers=protocol["retained_probability_and_nll_multipliers"],
        optimality=dict(accepted=False, claim=False, multiplier_fit_performed=False),
        candidate_status="feasibility_repaired_no_optimality_claim" if passed else "failed_one_step_repair_gates",
        cache_joint_gate_before_final_identity_check=passed)
    result["actual_admission"]["update_array"] = array_id(update)
    np.savez(output/"CANDIDATES.npz", direct_nll_update=update, design951_update=comparator,
        parent_rows=parent_rows, writable=parent["writable"])
    arrays = dict(failed_update=original, correction=correction, actual_correction=actual_correction, delta_z=delta_z, null_basis=null,
        effective_update=effective, installed_rows=installed_rows,
        retained_probability_and_nll_multipliers=np.asarray(protocol["retained_probability_and_nll_multipliers"]))
    for prefix, source in (("ideal", ideal_arrays), ("fp32", stored_arrays)):
        arrays.update({prefix+"_"+name:value for name, value in source.items()})
    for name, stats in panels.items():
        for key in ("selected_logits", "frozen_logmass", "label_logits", "labels", "old_partition_grouped",
                    "log_partition", "frozen_max_logit", "frozen_top1_token"):
            arrays[name+"_parent_"+key] = stats[key]
    np.savez_compressed(output/"CACHED_STATISTICS.npz", **arrays)
    return passed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--frozen-commit", required=True)
    parser.add_argument("--expected-source-manifest-sha256", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    started = time.monotonic()
    result = dict(schema="hepta.pft.direct-nll-diagnostic.results.v1", operation="one_step_feasibility_repair_v1",
        frozen_commit=args.frozen_commit, source_manifest_sha256=args.expected_source_manifest_sha256,
        completed=False, error=None, candidate_status="failed_before_completion",
        counts=dict(repair_step_attempts=0, optimizer_calls=0, line_searches=0, retries=0, model_calls=0),
        actual_admission=dict(all_cached_joint_gates_passed=False, update_array=None,
            parent_statistics_sha256=PARENT_SHA, next64_tokenization_or_evaluation_used=False),
        exposed160_refitting_only=True, unseen_quality_claim=False,
        normalization_arithmetic="Unchanged frozen F64 grouped full-vocabulary arithmetic; every panel reports its parent grouped-versus-archived partition discrepancy")
    try:
        if not re.fullmatch("[0-9a-f]{40}", args.frozen_commit):
            raise ValueError("published 40-character freeze commit required")
        manifest, protocol = validate(args.expected_source_manifest_sha256)
        result.update(source_manifest=manifest, protocol=protocol)
        passed = repair_once(manifest, protocol, output, result)
        validate(args.expected_source_manifest_sha256)
        result["completed"] = True
        result["source_and_inputs_unchanged"] = True
        result["actual_admission"]["all_cached_joint_gates_passed"] = passed
    except Exception as exc:
        result.update(completed=False, error=type(exc).__name__+": "+str(exc),
            candidate_status="failed_execution_preserved")
        result["actual_admission"]["all_cached_joint_gates_passed"] = False
        (output/"FAILURE_TRACEBACK.txt").write_text(traceback.format_exc())
    result["wall_seconds"] = time.monotonic()-started
    temporary = output/"RESULTS.json.tmp"
    with temporary.open("x") as stream:
        json.dump(result, stream, indent=2, allow_nan=False)
        stream.write("\n")
    temporary.replace(output/"RESULTS.json")
    print(json.dumps({key:result[key] for key in ("completed", "candidate_status", "actual_admission", "wall_seconds")}, indent=2))
    return 0 if result["completed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
