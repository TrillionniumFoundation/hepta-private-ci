"""Explain the frozen fresh64 result using existing arrays only.

Stored-F32 modular minors certify ranks. All spectra, risks and residuals are
ordinary F64 diagnostics, not interval certificates. No model is imported and
no candidate is fitted, changed, selected or installed by this program.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path
import time

import numpy as np

import coverage_geometry

EXPECTED_PUBLIC_MANIFEST = "3af3baede63192f27785f34910ab2fb9fed121c86c05f5c0106680f435658f1e"
EXPECTED_SEAL = "06a2484e613d533c1e82ea7d3dd4f96993f42e58ea70fe30a2e634387e5971eb"
EXPECTED_PARENT = "ebb22308c7b862665b14e718abd8c2e8d5552a48fbd00ce421dd05ea0aa19f51"
FIXED_ARMS = ("design951", "lp", "kappa10")
NEAR_NULL_RELATIVE = 1e-9


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def same_words(a, b):
    return a.shape == b.shape and a.dtype == b.dtype and a.tobytes() == b.tobytes()


def archive(path):
    with np.load(path, allow_pickle=False) as z:
        return {k: z[k].copy() for k in z.files}


def lse(values):
    values = np.asarray(values, dtype=np.float64)
    maximum = np.max(values, axis=1)
    return maximum + np.log(np.sum(np.exp(values-maximum[:, None]), axis=1))


def grouped_full_vocabulary(parent, actual_selected, prefix="fresh64"):
    """Exact grouping identity when every unwritable logit stays unchanged.

    A frozen label keeps its individual stored logit; the frozen aggregate is
    used only in the partition and KL, never as a replacement target label.
    """
    selected = parent[prefix+"_selected_logits"].astype(np.float64)
    actual = np.asarray(actual_selected, dtype=np.float64)
    mass = parent[prefix+"_frozen_logmass"].astype(np.float64)
    labels = parent[prefix+"_labels"]
    writable = parent["writable"]
    if actual.shape != selected.shape or mass.shape != (len(selected),):
        raise ValueError("grouped shape mismatch")
    old_group = np.column_stack((selected, mass))
    new_group = np.column_stack((actual, mass))
    old_z, new_z = lse(old_group), lse(new_group)
    old_label = parent[prefix+"_label_logits"].astype(np.float64)
    new_label = old_label.copy()
    lookup = {int(label): i for i, label in enumerate(writable)}
    outside = 0
    for i, label in enumerate(labels):
        column = lookup.get(int(label))
        if column is None:
            outside += 1
        else:
            if selected[i, column] != old_label[i]:
                raise ValueError("writable true-label identity mismatch")
            new_label[i] = actual[i, column]
    old_nll, new_nll = old_z-old_label, new_z-new_label
    old_logp, new_logp = old_group-old_z[:, None], new_group-new_z[:, None]
    kl = np.sum(np.exp(old_logp)*(old_logp-new_logp), axis=1)
    change = new_nll-old_nll
    return dict(parent_nll=old_nll, candidate_nll=new_nll, nll_changes=change,
                forward_kl=kl, mean_nll_change=float(np.mean(change)),
                mean_absolute_nll_change=float(np.mean(np.abs(change))),
                mean_forward_kl=float(np.mean(kl)), labels_outside_writable=outside,
                partition_reconstruction_max_error=float(np.max(np.abs(
                    old_z-parent[prefix+"_log_partition"]))))


def risk(shift):
    shift = np.asarray(shift, dtype=np.float64)
    return float(np.sum(shift*shift)/(2*len(shift)))


def source_geometry(p, r, s):
    joined = np.vstack((p, r)).astype(np.float64)
    _, singular, right = np.linalg.svd(joined, full_matrices=True)
    cutoff = 64*np.finfo(np.float64).eps*max(joined.shape)*singular[0]
    rank = int(np.count_nonzero(singular > cutoff))
    null = right[rank:].T
    image = np.asarray(s, dtype=np.float64) @ null
    gram = image.T @ image/len(s)
    gram = (gram+gram.T)/2
    eigenvalues, eigenvectors = np.linalg.eigh(gram)
    return null, dict(scope="ordinary F64 diagnostics; not interval bounds",
        numerical_source_rank=rank, null_width=null.shape[1], svd_cutoff=float(cutoff),
        source_singular_values=singular.tolist(),
        source_null_residual_fro=float(np.linalg.norm(joined @ null)),
        source_null_residual_relative=float(np.linalg.norm(joined @ null)/np.linalg.norm(joined)),
        null_orthogonality_residual_fro=float(np.linalg.norm(null.T@null-np.eye(null.shape[1]))),
        fresh_on_null_fro=float(np.linalg.norm(image)), eigenvalues=eigenvalues.tolist(),
        lambda_min=float(eigenvalues[0]), lambda_max=float(eigenvalues[-1]),
        eigen_residual_fro=float(np.linalg.norm(gram@eigenvectors-eigenvectors*eigenvalues))), {
            "source_null_basis": null, "fresh_on_source_null": image,
            "restricted_covariance": gram, "eigenvalues": eigenvalues,
            "eigenvectors": eigenvectors, "source_singular_values": singular}


def bind_public(actual, seal, candidates):
    manifest_path = actual/"PUBLIC_ARTIFACTS.json"
    if sha(manifest_path) != EXPECTED_PUBLIC_MANIFEST or sha(seal) != EXPECTED_SEAL:
        raise ValueError("frozen public/seal identity mismatch")
    manifest = json.loads(manifest_path.read_text())
    expected_names = {"PUBLIC_RESULTS.json", "FRESH64_INPUTS.npz", "PARENT_STATISTICS.npz"}
    expected_names.update(arm+"/ACTUAL_EVIDENCE.npz" for arm in FIXED_ARMS)
    if set(manifest["files"]) != expected_names:
        raise ValueError("public whitelist differs from the frozen study")
    bound = {manifest_path: EXPECTED_PUBLIC_MANIFEST, seal: EXPECTED_SEAL,
             Path(__file__).resolve(): sha(__file__),
             Path(coverage_geometry.__file__).resolve(): sha(coverage_geometry.__file__)}
    for name, identity in manifest["files"].items():
        path = actual/name
        if path.is_symlink() or path.stat().st_size != identity["bytes"] or sha(path) != identity["sha256"]:
            raise ValueError("public artifact identity mismatch: "+name)
        bound[path] = identity["sha256"]
    result = json.loads((actual/"PUBLIC_RESULTS.json").read_text())
    frozen = json.loads(seal.read_text())
    if (not result["complete"] or not result["final_parent_restored"] or result["integrity_errors"]
            or result.get("error") or result["manifest_sha256"] != EXPECTED_SEAL
            or result["final_parent_state_sha256"] != EXPECTED_PARENT
            or result["source_commit"] != frozen["source_commit"]
            or tuple(a["id"] for a in result["arms"]) != FIXED_ARMS):
        raise ValueError("actual completion/restoration/identity gate failed")
    for arm in result["arms"]:
        if (not arm["evaluated"] or not arm["parent_restored"] or arm["errors"]
                or not arm["gates"]["frozen_logits"] or not arm["gates"]["features"]):
            raise ValueError("arm restoration or exact compression gate failed")
    candidate_sha = result["bound_files"]["input/candidate_archive"]
    if sha(candidates) != candidate_sha:
        raise ValueError("frozen candidate archive mismatch")
    bound[candidates] = candidate_sha
    return result, bound


def diagnose_arm(arm, data, parent, sealed, p, r, s, null, geometry):
    identifier = arm["id"]
    ideal, effective = data["update"], data["effective_update"]
    if not same_words(ideal, sealed[identifier+"_update"]):
        raise ValueError("candidate was changed")
    for key in ("parent_rows", "writable"):
        if not same_words(data[key], parent[key]) or not same_words(data[key], sealed[key]):
            raise ValueError("candidate parent identity differs")
    installed = (parent["parent_rows"].astype(np.float64)+ideal.T).astype(np.float32)
    computed_effective = (installed.astype(np.float64)-parent["parent_rows"].astype(np.float64)).T
    if (not same_words(installed, data["installed_rows"])
            or not same_words(installed, data["observed_rows_before_restore"])
            or not same_words(computed_effective, effective)):
        raise ValueError("F64-add/F32-round installation identity differs")
    fresh_ideal = s @ ideal
    fresh_effective = s @ effective
    actual_logits = data["fresh64_writable_logits"]
    actual_shift = actual_logits.astype(np.float64)-parent["fresh64_selected_logits"].astype(np.float64)
    metrics = grouped_full_vocabulary(parent, actual_logits)
    original = arm["metrics"]["fresh64"]
    row_error = float(np.max(np.abs(metrics["nll_changes"]-original["nll_changes"])))
    kl_error = float(np.max(np.abs(metrics["forward_kl"]-original["forward_kl"])))
    if row_error > 2e-12 or kl_error > 2e-12 or metrics["partition_reconstruction_max_error"] > 2e-12:
        raise ValueError("independent grouped full-vocabulary statistics differ")
    actual_risk = risk(actual_shift)
    nll_upper_bound = 2*math.sqrt(actual_risk)
    max_row_bound_violation = float(np.max(np.abs(metrics["nll_changes"])
                                          -math.sqrt(2)*np.linalg.norm(actual_shift, axis=1)))
    if metrics["mean_absolute_nll_change"] > nll_upper_bound+1e-10 or max_row_bound_violation > 1e-10:
        raise ValueError("full-vocabulary NLL Lipschitz bound failed")
    joined = np.vstack((p, r))
    projected = null @ (null.T @ ideal)
    residual = ideal-projected
    norm = float(np.linalg.norm(ideal))
    residual_relative = float(np.linalg.norm(residual)/max(norm, np.finfo(float).tiny))
    source_relative = float(np.linalg.norm(joined@ideal)
                            /max(np.linalg.norm(joined)*norm, np.finfo(float).tiny))
    near_null = residual_relative <= NEAR_NULL_RELATIVE and source_relative <= NEAR_NULL_RELATIVE
    energy = float(np.sum(ideal*ideal)/2)
    energy_diagnostic = None
    if near_null:
        projected_energy = float(np.sum(projected*projected)/2)
        projected_risk = risk(s@projected)
        residual_risk_sqrt = float(np.linalg.norm(s@residual)/math.sqrt(2*len(s)))
        low, high = projected_energy*geometry["lambda_min"], projected_energy*geometry["lambda_max"]
        energy_diagnostic = dict(
            scope="F64 diagnostic for ideal near-null candidate only; no interval certificate or NLL lower bound",
            ideal_energy=energy,
            ideal_energy_times_lambda_min=energy*geometry["lambda_min"],
            ideal_energy_times_lambda_max=energy*geometry["lambda_max"],
            ideal_energy_products_assume_exact_null_membership=True,
            projected_energy=projected_energy, projected_fresh_risk=projected_risk,
            projected_energy_times_lambda_min=low, projected_energy_times_lambda_max=high,
            residual_image_risk_sqrt=residual_risk_sqrt,
            residual_corrected_risk_lower=max(0., math.sqrt(max(0., low))-residual_risk_sqrt)**2,
            residual_corrected_risk_upper=(math.sqrt(max(0., high))+residual_risk_sqrt)**2,
            interpretation="Energy-eigenvalue inequalities apply to the null projection; residual triangle terms describe the original ideal update. All reported endpoints are unvalidated F64 estimates.")
    discrepancy = actual_shift-fresh_effective
    result = dict(id=identifier, unchanged_sealed_candidate=True,
        ideal_energy=energy, effective_energy=float(np.sum(effective*effective)/2),
        ideal_fresh_logit_risk=risk(fresh_ideal), effective_fresh_logit_risk=risk(fresh_effective),
        actual_fresh_logit_risk=actual_risk,
        ideal_protection_residual_fro=float(np.linalg.norm(p@ideal)),
        ideal_exposed96_residual_fro=float(np.linalg.norm(r@ideal)),
        ideal_source_residual_relative=source_relative,
        ideal_distance_from_source_null_fro=float(np.linalg.norm(residual)),
        ideal_distance_from_source_null_relative=residual_relative,
        effective_distance_from_source_null_fro=float(np.linalg.norm(effective-null@(null.T@effective))),
        near_null_relative_threshold=NEAR_NULL_RELATIVE,
        ideal_numerically_near_zero_source_risk=near_null,
        ideal_source_risk96=risk(r@ideal), effective_source_risk96=risk(r@effective),
        gemm_actual_minus_effective_prediction_max_abs=float(np.max(np.abs(discrepancy))),
        gemm_actual_minus_effective_prediction_fro=float(np.linalg.norm(discrepancy)),
        gemm_actual_minus_effective_prediction_rms=float(np.sqrt(np.mean(discrepancy**2))),
        mean_nll_change=metrics["mean_nll_change"],
        mean_absolute_nll_change=metrics["mean_absolute_nll_change"],
        mean_forward_kl=metrics["mean_forward_kl"],
        labels_outside_writable=metrics["labels_outside_writable"],
        grouped_nll_max_error_vs_actual_receipt=row_error,
        grouped_kl_max_error_vs_actual_receipt=kl_error,
        parent_partition_reconstruction_max_error=metrics["partition_reconstruction_max_error"],
        full_vocabulary_nll_bound=dict(
            expression="mean(abs(delta NLL)) <= 2 sqrt(actual fresh logit risk)",
            mean_absolute_nll_change=metrics["mean_absolute_nll_change"],
            rhs=nll_upper_bound, slack=nll_upper_bound-metrics["mean_absolute_nll_change"],
            row_lipschitz_max_violation=max_row_bound_violation,
            proof="NLL gradient p-e_y has Euclidean norm at most sqrt(2); integrate over the actual logit segment and apply Cauchy-Schwarz across rows. Frozen logits are bit-identical, so selected-logit risk equals full-vocabulary risk.",
            no_nll_lower_bound=True, small_risk_is_sufficient_not_necessary=True),
        ideal_energy_spectrum_diagnostic=energy_diagnostic,
        original_scientific_success=arm["scientific_success"],
        original_failed_gates=[k for k, value in arm["gates"].items() if not value])
    arrays = {identifier+"_"+k: metrics[k] for k in ("parent_nll", "candidate_nll", "nll_changes", "forward_kl")}
    arrays.update({identifier+"_"+k: v for k, v in dict(
        ideal_fresh_shift=fresh_ideal, effective_fresh_shift=fresh_effective,
        actual_fresh_shift=actual_shift, gemm_discrepancy=discrepancy).items()})
    return result, arrays


def run(actual, seal, candidates, output):
    started, cpu_started = time.monotonic(), time.process_time()
    actual, seal, candidates, output = map(lambda p: Path(p).resolve(), (actual, seal, candidates, output))
    if output.exists():
        raise ValueError("new output directory required")
    observed, bound = bind_public(actual, seal, candidates)
    parent, sealed = archive(actual/"PARENT_STATISTICS.npz"), archive(candidates)
    p = parent["protection_hidden"]
    r = np.vstack((parent["calibration_hidden"], parent["transfer_hidden"]))
    s = parent["fresh64_hidden"]
    if p.shape != (16, 128) or r.shape != (96, 128) or s.shape != (64, 128):
        raise ValueError("frozen panel dimensions differ")
    source = np.vstack((p, r))
    labels = ["protection:"+str(i) for i in range(16)]+["exposed96:"+str(i) for i in range(96)]
    source_rank = coverage_geometry.rank_lower_bound_f32(source, labels)
    combined_rank = coverage_geometry.rank_lower_bound_f32(np.vstack((source, s)),
                    labels+["fresh64:"+str(i) for i in range(64)])
    null, geometry, arrays = source_geometry(p, r, s)
    if source_rank["exact_real_rank_if_saturated"] != 112 or geometry["numerical_source_rank"] != 112:
        raise ValueError("old exact112/numerical112 compatibility failed")
    p64, r64, s64 = (value.astype(np.float64) for value in (p, r, s))
    arm_reports = []
    for arm in observed["arms"]:
        report, evidence = diagnose_arm(arm, archive(actual/(arm["id"]+"/ACTUAL_EVIDENCE.npz")),
                                       parent, sealed, p64, r64, s64, null, geometry)
        arm_reports.append(report)
        arrays.update(evidence)
    unchanged = all(sha(path) == digest for path, digest in bound.items())
    if not unchanged:
        raise ValueError("bound input/source changed during diagnosis")
    result = dict(schema="hepta.pft.fresh64.read-only-coverage-diagnostic.v1", complete=True,
        input_public_manifest_sha256=EXPECTED_PUBLIC_MANIFEST, manifest_sha256=EXPECTED_SEAL,
        source_commit_of_actual=observed["source_commit"],
        source_sha256=sha(__file__), coverage_geometry_sha256=sha(coverage_geometry.__file__),
        candidate_archive_sha256=sha(candidates), public_files=json.loads((actual/"PUBLIC_ARTIFACTS.json").read_text())["files"],
        actual_complete_and_restored_checked=True, actual_scientific_success=observed["scientific_success"],
        old_source_rank_certificate=source_rank, source_plus_fresh_rank_certificate=combined_rank,
        exact_geometry_conclusions=dict(
            full_column_rank=combined_rank["real_rank_lower_bound"] == 128,
            only_exact_simultaneous_logit_preservation_update_is_zero=combined_rank["real_rank_lower_bound"] == 128,
            no_finite_source_to_fresh_risk_factor=combined_rank["real_rank_lower_bound"] > 112,
            factor_domain="All updates U with P U = 0; source risk ||R U||_F^2/(2*96), fresh risk ||S U||_F^2/(2*64)",
            factor_criterion="A finite k exists iff ker([P;R]) is included in ker(S). Equivalent: rank([P;R;S]) = rank([P;R]). Rank growth beyond the exact old112 disproves inclusion.",
            exactness_scope="Real-linear action on these exact stored F32 hidden rational values; not a proof about rounded FP32 kernel coincidences or all model weight fields.",
            limitations="This does not rule out positive-risk or small-NLL edits. It supplies no NLL lower bound and does not establish population coverage."),
        numerical_geometry=geometry, candidates=arm_reports,
        fresh64_status="already exposed; explanatory diagnosis only, never fresh validation for any later candidate",
        new_model_calls=0, candidate_fits=0, new_candidates=0, candidate_selection=False,
        model_file_writes=0, input_files_unchanged=unchanged,
        numpy_version=np.__version__, wall_seconds=time.monotonic()-started,
        cpu_seconds=time.process_time()-cpu_started)
    output.mkdir(parents=True, exist_ok=False)
    np.savez_compressed(output/"EVIDENCE.npz", **arrays)
    result["evidence"] = dict(file="EVIDENCE.npz", bytes=(output/"EVIDENCE.npz").stat().st_size,
                              sha256=sha(output/"EVIDENCE.npz"))
    (output/"RESULTS.json").write_text(json.dumps(result, indent=2, allow_nan=False)+"\n")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--actual", required=True)
    parser.add_argument("--seal", required=True)
    parser.add_argument("--candidates", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    result = run(args.actual, args.seal, args.candidates, args.output)
    print(json.dumps(dict(complete=result["complete"],
        rank_old=result["old_source_rank_certificate"]["exact_real_rank_if_saturated"],
        rank_with_fresh=result["source_plus_fresh_rank_certificate"]["exact_real_rank_if_saturated"],
        lambda_min=result["numerical_geometry"]["lambda_min"],
        lambda_max=result["numerical_geometry"]["lambda_max"],
        fresh64_status=result["fresh64_status"], new_model_calls=0, candidate_fits=0), indent=2))
