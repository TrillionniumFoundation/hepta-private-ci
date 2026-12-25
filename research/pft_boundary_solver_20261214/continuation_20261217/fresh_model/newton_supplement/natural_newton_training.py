"""Frozen training-only supplementary Newton grid. No calibration/test/model loading."""
import argparse
import hashlib
import json
import pathlib
import sys
import time
import traceback
import numpy as np

ORIGINAL_FREEZE_SHA256 = "ce7543fa51df8ec93caa5b76aaedd9d88370eae8eec3d71e5aed8e1b7aad1c91"
INPUT_MANIFEST_SHA256 = "793add3cdab303f79082c033ebb512a5d89e3cd78492c9f42db59b79f14e8e74"
PROFILE = "pft.pythia14m.natural-readout.newton-training-supplement.v1"

def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()

def json_new(path, value):
    with open(path, "x", encoding="utf-8") as handle:
        json.dump(value, handle, sort_keys=True, indent=2, allow_nan=False)
        handle.write("\n")

def source_check(manifest_path, manifest_sha):
    if sha(manifest_path) != manifest_sha:
        raise ValueError("supplement source manifest SHA mismatch")
    manifest = json.loads(pathlib.Path(manifest_path).read_text())
    if manifest["profile"] != PROFILE:
        raise ValueError("supplement source profile mismatch")
    if set(manifest["files"]) != {"ce_newton_reference.py", "natural_newton_training.py"}:
        raise ValueError("supplement executable source list differs")
    root = pathlib.Path(__file__).resolve().parent
    for name,pin in manifest["files"].items():
        if sha(root / name) != pin["sha256"]:
            raise ValueError("supplement source mismatch: " + name)
    return manifest

def run(args):
    start = time.perf_counter()
    manifest = source_check(args.supplement_manifest, args.supplement_manifest_sha256)
    selection_path = pathlib.Path(args.selection).resolve()
    old_root = selection_path.parent
    if sha(selection_path) != args.selection_sha256:
        raise ValueError("original sealed selection mismatch")
    original = json.loads(selection_path.read_text())
    if sha(args.original_source_freeze) != ORIGINAL_FREEZE_SHA256:
        raise ValueError("original v5 runnable freeze changed")
    if original["input_manifest_sha256"] != INPUT_MANIFEST_SHA256 or not original["no_final_test_loaded"]:
        raise ValueError("original training stage/input pin differs")
    if sha(args.original_selection_audit) != args.original_selection_audit_sha256:
        raise ValueError("original selection audit SHA mismatch")
    audit = json.loads(pathlib.Path(args.original_selection_audit).read_text())
    if not audit["passed"] or audit["selection_sha256"] != args.selection_sha256 or audit["final_test_split_loaded"]:
        raise ValueError("original sealed selection audit not passed")
    frozen = json.loads(pathlib.Path(args.original_source_freeze).read_text())
    worker = pathlib.Path(args.worker_source).resolve()
    for name,pin in frozen["files"].items():
        if sha(worker / name) != pin["sha256"]:
            raise ValueError("original worker source mismatch: " + name)
    sys.path.insert(0, str(worker))
    from natural_runtime import set_threads, verify_sources, save_npz
    from natural_objectives import statistics, CrossEntropy, ridge_value_gradient
    from ce_newton_reference import FullVocabularyNewton
    set_threads()
    original_sources = verify_sources(args.original_source_freeze)
    if original_sources != original["sources"]:
        raise ValueError("original environment/source differs")
    out = pathlib.Path(args.out)
    out.mkdir(parents=True, exist_ok=False)
    observations = old_root / "TRAINING_OBSERVATIONS.npz"
    if sha(observations) != original["training_observations_sha256"]:
        raise ValueError("original training observations changed")
    start_record = {"profile": PROFILE, "supplement_source_manifest_sha256": args.supplement_manifest_sha256,
        "original_selection_sha256": args.selection_sha256,
        "original_selection_audit_sha256": args.original_selection_audit_sha256,
        "original_source_freeze_sha256": ORIGINAL_FREEZE_SHA256,
        "input_manifest_sha256": INPUT_MANIFEST_SHA256,
        "training_observations_sha256": sha(observations),
        "grid": {"rho": [1e-6,1e-3,.1], "beta": [1,16,256]},
        "initialization": "zero for each independent candidate",
        "threads": 4, "device": "CPU FP64", "training_cache_reused": True,
        "calibration_tensor_cache_loaded": False,
        "old_selection_calibration_metadata_read": True,
        "old_calibration_metadata_used_to_tune_new_solver": False,
        "final_test_loaded": False, "new_model_forwards": 0}
    json_new(out / "TRAINING_SUPPLEMENT_STARTED.json", start_record)
    shared_start = time.perf_counter()
    with np.load(observations, allow_pickle=False) as data:
        h = data["hidden"].copy(); protected = data["protected_hidden"].copy()
        z = data["class_logits"].copy(); rest = data["rest_logsumexp"].copy()
        labels = data["labels"].copy(); classes = data["classes"].copy()
        maximum = data["maximum_logits"].copy(); own = data["own_logits"].copy()
        parent_nll = data["parent_nll"].copy(); parent_gradient = data["parent_gradient"].copy()
    stats = statistics(h, protected, labels, maximum, own)
    if not np.array_equal(classes, stats["classes"]) or not np.array_equal(classes, original["classes"]):
        raise ValueError("training class union changed")
    ce = CrossEntropy(stats, z, rest)
    oracle = ce.verify_parent(parent_nll, parent_gradient)
    external_denominator = max(1.0, float(np.linalg.norm(parent_gradient)))
    shared_seconds = time.perf_counter() - shared_start
    schedule = [(rho,beta) for rho in (1e-6,1e-3,.1) for beta in (1,16,256)]
    np.random.default_rng(20261217).shuffle(schedule)
    records = []
    for ordinal,(rho,beta) in enumerate(schedule):
        key = "N_rho" + format(rho, ".0e") + "_beta" + str(beta)
        candidate_start = time.perf_counter()
        record = {"id": key, "rho": rho, "beta": beta, "converged": False,
                  "original_objective_postchecks_consumed": 0,
                  "remaining_reserved_installed_objective_postchecks": 1,
                  "constructor_completed": False, "fit_invoked": False,
                  "all_actual_oracle_calls_so_far": 0}
        try:
            regularizer = rho * stats["variance_scale"]
            solver = FullVocabularyNewton(stats["h"], z, rest, stats["columns"],
                                          stats["protected_gram"], regularizer, beta)
            record["constructor_completed"] = True
            record["fit_invoked"] = True
            record["all_actual_oracle_calls_so_far"] = None
            delta,fit = solver.fit(maximum_iterations=2000, maximum_oracles=10000,
                maximum_cg_iterations=4096, maximum_backtracks=60, tolerance=1e-7)
            record["fit"] = fit
            record["original_objective_postchecks_consumed"] += 1
            jb,gb,external_regularizer = ce.evaluate(delta, rho, beta)
            jd,gd,_ = ridge_value_gradient(stats, delta, rho, beta)
            relative = float(np.linalg.norm(gb)) / external_denominator
            if not np.isfinite(delta).all() or not math_finite(jb, jd, relative, external_regularizer):
                raise ValueError("nonfinite independent original-objective diagnostics")
            if external_regularizer != regularizer:
                raise ValueError("regularizer changed")
            diagnostic = {"JD": jd, "JB": jb,
                "gradient_D_frobenius": float(np.linalg.norm(gd)),
                "gradient_B_frobenius": float(np.linalg.norm(gb)),
                "relative_original_B_gradient": relative,
                "fixed_zero_gradient_denominator": external_denominator,
                "B_suboptimality_bound": float(np.sum(gb*gb))/(2*regularizer),
                "D_suboptimality_bound": float(np.sum(gd*gd))/(2*regularizer),
                "lambda": regularizer}
            record["ideal_diagnostics"] = diagnostic
            agreement = (fit["final_objective"] is not None and fit["gradient_frobenius"] is not None
                and abs(jb-fit["final_objective"]) <= 1e-10*max(1.,abs(jb))
                and abs(float(np.linalg.norm(gb))-fit["gradient_frobenius"]) <= 1e-10*max(1.,fit["initial_gradient_frobenius"]))
            record["core_vs_original_objective_agreement"] = bool(agreement)
            record["converged"] = bool(fit["converged"] and agreement and relative <= 1e-7)
            peers = {r["method"]:r for r in original["records"] if r["rho"]==rho and r["beta"]==beta}
            comparison = {}
            for name in ("D","B"):
                if "ideal_diagnostics" in peers[name]:
                    prior = peers[name]["ideal_diagnostics"]
                    comparison[name] = {
                        "original_id": peers[name]["id"],
                        "original_converged": peers[name]["fit"]["converged"],
                        "original_JB": prior["JB"],
                        "new_minus_original_JB": jb-prior["JB"],
                        "new_strong_convexity_bound_residual": jb-prior["JB"]-diagnostic["B_suboptimality_bound"],
                        "floating_diagnostic_not_interval_certificate": True}
            record["training_objective_comparisons"] = comparison
            count = fit["core_oracle_calls"] + record["original_objective_postchecks_consumed"]
            record["all_actual_oracle_calls_so_far"] = count
            if count + record["remaining_reserved_installed_objective_postchecks"] > 10000:
                raise ValueError("shared oracle budget exceeded")
            artifact = out / (key + ".npz")
            record["artifact"] = {"file": artifact.name,
                "sha256": save_npz(artifact,delta=delta,classes=classes)}
        except (RuntimeError,ValueError,np.linalg.LinAlgError) as error:
            record["failure"] = type(error).__name__ + ": " + str(error)
            record["traceback"] = traceback.format_exc()
            record["converged"] = False
        if "fit" in record:
            record["all_actual_oracle_calls_so_far"] = (
                record["fit"]["core_oracle_calls"] + record["original_objective_postchecks_consumed"])
        elif not record["fit_invoked"]:
            record["all_actual_oracle_calls_so_far"] = 0
            record["oracle_accounting_note"] = "constructor/setup failed before any optimizer oracle"
        else:
            record["all_actual_oracle_calls_so_far"] = None
            record["oracle_accounting_note"] = "unexpected escaped fit exception; oracle count unavailable, not represented as zero"
        record["training_candidate_seconds"] = time.perf_counter() - candidate_start
        json_new(out / (key + ".json"), record)
        record["report_sha256"] = sha(out / (key + ".json"))
        records.append(record)
        print(json.dumps({"candidate_complete": ordinal+1, "id": key,
                          "converged": record["converged"],
                          "training_seconds": record["training_candidate_seconds"]}),flush=True)
    if sha(selection_path) != args.selection_sha256 or sha(observations) != original["training_observations_sha256"]:
        raise ValueError("immutable original input changed during supplementary fitting")
    if verify_sources(args.original_source_freeze) != original_sources:
        raise ValueError("original environment or source changed")
    if source_check(args.supplement_manifest, args.supplement_manifest_sha256) != manifest:
        raise ValueError("supplement source manifest changed")
    result = dict(start_record)
    result.update({"records": records,
        "all_nine_supplementary_newton_converged": all(r["converged"] for r in records),
        "shared_reconstruction_and_parent_oracle_seconds": shared_seconds,
        "cached_parent_oracle": oracle,
        "supplement_training_candidate_seconds": sum(r["training_candidate_seconds"] for r in records),
        "original_B_search_seconds_preserved": original["method_search_seconds"]["B"],
        "original_all_nine_B_converged_preserved": original["all_nine_B_converged"],
        "original_chosen_preserved": original["chosen"],
        "calibration_selection_performed": False, "candidates_physically_installed": False,
        "total_training_supplement_seconds": time.perf_counter()-start,
        "cost_scope": "Training-only supplement using the original fresh-forward cache. Includes this run's statistics/oracle, penalty factorization, repeated triangular solves, all successful and failed Newton/HVP/line-search/independent-gradient work and candidate serialization. Original feature acquisition, original failed B search, dependency setup, future actual-head calibration and final inference remain separate and must not be discarded. Mixed oracle counts are workload categories, not equal-cost objective evaluations.",
        "conclusion_scope": "Training solver convergence on the same objective/grid only. This seal does not establish held-out quality, calibration eligibility, FP32 installed convergence, or a complete standalone training-time advantage."})
    json_new(out / "NEWTON_TRAINING_FROZEN.json", result)
    print(json.dumps({"training_supplement_sha256": sha(out / "NEWTON_TRAINING_FROZEN.json"),
                      "all_nine_converged": result["all_nine_supplementary_newton_converged"],
                      "new_model_forwards": 0, "calibration_selection_performed": False}),flush=True)

def math_finite(*values):
    return all(np.isfinite(float(value)) for value in values)

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("selection","selection-sha256","original-selection-audit","original-selection-audit-sha256",
                 "original-source-freeze","worker-source","supplement-manifest","supplement-manifest-sha256","out"):
        parser.add_argument("--"+name,required=True)
    run(parser.parse_args())
