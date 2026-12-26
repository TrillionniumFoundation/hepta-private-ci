"""Read-only independent verification of a frozen local-field actual observation.

No model, tokenizer, fitting, execution runner, field, or fit module is imported.
"""
import argparse
import json
from pathlib import Path
import sys
import time
import numpy as np
from verification_records import Audit, array_record, read_json, safe_json, sha256
from verification_observations import verify_observation, verify_path, verify_rollout
from verification_execution import PANELS, verify_sources, verify_inputs, verify_state, verify_cost

sys.dont_write_bytecode = True
EXPECTED_MANIFEST = "a1568e825cadb79e7324d4094e5864a430d26d24a6a25b55266cab365ca70dba"
CORE_GATES = {"path_floor": 0.95, "protection_max_logit_drift": 1e-5,
    "protection_max_abs_nll_change": 2e-5, "protection_top1_changes": 0,
    "old96_risk_half_mean_squared": 2.5e-5, "panel_mean_nll_increase": 0.01,
    "maximum_generation_steps": 33, "eos_token": 0, "output_bytes": 134217728,
    "model_observation_max_seconds": 540, "fitting_allowed": False,
    "third_panel_replacement_allowed": False}


def inspect(args, audit, review):
    study, root = args.study_root, args.artifacts
    manifest = read_json(args.manifest)
    audit.require("manifest.external_sha", sha256(args.manifest) == args.expected_manifest_sha256)
    audit.equal("manifest.frozen_identity", args.expected_manifest_sha256, EXPECTED_MANIFEST)
    public_path = root/"PUBLIC_ARTIFACTS.json"
    audit.require("public.external_sha", sha256(public_path) == args.expected_public_artifacts_sha256)
    public = read_json(public_path)
    required = {args.results_name, "COMPLETION.json", "THIRD64_INPUTS.npz",
        "EVALUATION_INPUTS.npz", "teacher.npz", "baseline_greedy.npz", "field_greedy.npz"}
    required.update(name+".npz" for name in PANELS)
    audit.require("public.core_whitelist_present", required.issubset(public["files"]))
    bound_public = {}
    for name, entry in public["files"].items():
        path = audit.file(root, name, entry)
        bound_public[name] = sha256(path)
    audit.check("public.output_byte_limit", sum((root/name).stat().st_size for name in public["files"]) <= 134217728)
    result = read_json(root/args.results_name)
    review["execution_completed"] = result.get("completed")
    review["reported_scientific_success"] = result.get("all_scientific_checks")
    if "failure" in result:
        review["retained_execution_failure"] = result["failure"]
    audit.equal("result.schema", result["schema"], "pft.local-field.actual.v1")
    audit.equal("result.seal", result["manifest_sha256"], args.expected_manifest_sha256)
    completion = read_json(root/"COMPLETION.json")
    audit.equal("completion.exact_projection", completion, {key: result[key] for key in
        ("schema", "completed", "all_scientific_checks", "manifest_sha256")})
    audit.require("result.completed_for_full_numerical_review", result["completed"] is True)
    candidate = verify_sources(audit, study, args.candidate_dir, manifest, result)
    protocol = read_json(study/"local_parameter_field_v1/PROTOCOL.json")
    gates = read_json(study/"local_parameter_field_v1/actual_v1/ACTUAL_PROTOCOL.json")
    profile = read_json(study/"fresh64/RUNTIME_PROFILE.json")
    audit.equal("result.protocol_exact", result["protocol"], gates)
    for key, value in CORE_GATES.items():
        audit.equal("protocol."+key, gates[key], value)
    audit.equal("candidate.protocol_sha", manifest["candidate_sha256"]["FIELD.npz"],
                gates["candidate_field_sha256"])
    audit.equal("fit_result.protocol_sha", manifest["candidate_sha256"]["RESULTS.json"],
                gates["fit_result_sha256"])
    evaluation, expected, cached = verify_inputs(audit, study, result, root, candidate, protocol)
    writable, prompt, targets = (evaluation[k] for k in ("writable", "prompt", "targets"))
    audit.require("panels.exact_names", set(result["panels"]) == set(PANELS))
    measured, details, arrays = {}, {}, {}
    for name, count in PANELS.items():
        data, metrics, diagnostics = verify_observation(
            audit, root, name, result["panels"][name], writable, candidate, extras=("contexts",))
        audit.shaped(name+".contexts", data["contexts"], (count, 128), "int64")
        audit.words(name+".frozen_context_identity", data["contexts"], expected[name][0])
        audit.words(name+".frozen_label_identity", data["labels"], expected[name][1])
        audit.equal(name+".expected_rows", metrics["rows"], count)
        arrays[name], measured[name], details[name] = data, metrics, diagnostics
    teacher, tm, td = verify_observation(audit, root, "teacher", result["teacher"], writable, candidate)
    audit.words("teacher.exact_targets", teacher["labels"], targets)
    path = verify_path(audit, "teacher.path", result["teacher"]["path"], tm, gates["path_floor"])
    parent_path = verify_path(audit, "teacher.parent_path", result["teacher"]["parent_path"], tm,
                              gates["path_floor"], candidate=False)
    all_top1 = bool(np.array_equal(tm["candidate_top1"], targets))
    audit.equal("teacher.all_target_top1", result["teacher"]["all_target_top1"], all_top1)
    hidden_words = teacher["hidden"].tobytes() == cached["teacher_hidden"].tobytes()
    audit.equal("teacher.cached_hidden_words", result["teacher"]["cached_hidden_bitwise_equal"], hidden_words)
    audit.near("teacher.cached_hidden_error", result["teacher"]["max_abs_cached_hidden_difference"],
        np.max(np.abs(teacher["hidden"].astype(float)-cached["teacher_hidden"].astype(float))))
    audit.near("teacher.cached_selected_error", result["teacher"]["max_abs_cached_selected_logit_difference"],
        np.max(np.abs(teacher["selected_logits"].astype(float)-cached["teacher_selected_logits"].astype(float))))
    baseline_data, bm, bd = verify_observation(audit, root, "baseline_greedy",
        result["baseline_greedy"], writable, candidate, field=False,
        extras=("prefix_flat", "prefix_offsets", "generated"))
    baseline = verify_rollout(audit, "baseline_greedy", result["baseline_greedy"], baseline_data, bm,
        prompt, targets, False, gates)
    greedy_data, gm, gd = verify_observation(audit, root, "field_greedy",
        result["field_greedy"], writable, candidate, extras=("prefix_flat", "prefix_offsets", "generated"))
    greedy = verify_rollout(audit, "field_greedy", result["field_greedy"], greedy_data, gm,
        prompt, targets, True, gates)
    state = verify_state(audit, result, manifest, profile)
    costs = verify_cost(audit, result, baseline, greedy)
    p = measured["protection16"]
    risk = (64*measured["calibration64"]["actual_logit_risk"]+
            32*measured["transfer32"]["actual_logit_risk"])/96
    audit.near("old96.risk", result["old96_risk_half_mean_squared_logit_change"], risk, atol=1e-12)
    scientific = {
        "teacher_path_probability_at_least_floor": path["passed"],
        "teacher_target_is_full_vocabulary_top1": all_top1,
        "protection_full_logit_drift": p["max_logit_drift"] <= gates["protection_max_logit_drift"],
        "protection_max_abs_nll_change": p["max_abs_nll_change"] <= gates["protection_max_abs_nll_change"],
        "protection_top1_unchanged": p["top1_changes"] == 0,
        "old96_risk_half_mean_squared": risk <= gates["old96_risk_half_mean_squared"],
        "all_zero_gate_rows_bitwise_equal": all(v["zero_gate_bitwise_equal"] for v in result["panels"].values()),
        "all_nonselected_logits_bitwise_reconstruct": all(
            v["reconstruction"]["exact_reconstruction"] for v in result["panels"].values()),
        "field_free_greedy_exact_including_eos": greedy["exact_sequence_including_eos"],
        "no_field_failures": result["field_cost"]["failed_calls"] == 0,
        "parent_all_tensor_bytes_unchanged": state["all_tensor_bytes_unchanged"],
        "module_route_and_gradient_metadata_unchanged": state["routing_and_metadata_unchanged"],
        "post_execution_file_bytes_unchanged": all(
            v["confirmed"] for v in result["post_execution_integrity"].values()),
        "finalization_observations_completed": not result.get("finalization_errors")}
    scientific.update({name+"_mean_nll_increase": m["mean_nll_change"] <= gates["panel_mean_nll_increase"]
                       for name, m in measured.items()})
    audit.equal("scientific.exact_check_names", sorted(result["checks"]), sorted(scientific))
    for key, passed in scientific.items():
        audit.equal("scientific."+key, result["checks"][key], bool(passed))
    success = bool(result["completed"] and all(scientific.values()))
    audit.equal("scientific.success", result["all_scientific_checks"], success)
    for name, digest in bound_public.items():
        audit.equal("unchanged_after_review:"+name, sha256(root/name), digest)
    for key, base in (("source_sha256", study), ("input_sha256", study),
                       ("candidate_sha256", args.candidate_dir)):
        for name, digest in manifest[key].items():
            audit.equal("unchanged_after_review:"+key+":"+name, sha256(base/name), digest)
    review.update(scientific_checks={k: bool(v) for k, v in scientific.items()},
        independent_scientific_success=success, panels=details, teacher=td,
        actual_path=path, parent_path=parent_path, baseline_free_greedy=baseline,
        field_free_greedy=greedy, field_free_greedy_metrics=gd, state=state,
        costs=costs, old96_risk_half_mean_squared=risk, public_files=bound_public,
        parent_statistics_feature_scope="Actual same-call hidden arrays; global backbone correctness is conditional on frozen runner/model identities and execution records.",
        full_vocabulary_scope="Independent complete-vocabulary-equivalent NLL/KL/top1 from compressed sufficient statistics. All frozen raw logits and per-row zero full bytes rely on retained full-array comparisons/hashes.",
        third_data_scope="Validates fixed saved offsets, token range, corpus/tokenizer identities and duplicate contexts. Does not reopen, retokenize, or prove semantic independence of the third corpus.",
        model_family_scope="Frozen backbone/head plus state-dependent local field; not a solution of the old fixed-head inverse problem.",
        cloud_fit_scope="Numerical child cache checks passed; original provider failed and post-input verification remains unconfirmed.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--study-root", required=True, type=Path)
    parser.add_argument("--candidate-dir", required=True, type=Path)
    parser.add_argument("--manifest", required=True, type=Path)
    parser.add_argument("--expected-manifest-sha256", default=EXPECTED_MANIFEST)
    parser.add_argument("--artifacts", required=True, type=Path)
    parser.add_argument("--expected-public-artifacts-sha256", required=True)
    parser.add_argument("--results-name", choices=("RESULTS.json", "PUBLIC_RESULTS.json"), default="RESULTS.json")
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError("review output already exists; no overwrite")
    started, cpu = time.monotonic(), time.process_time()
    audit = Audit()
    review = {"schema": "pft.local-field.independent-actual-review.v1",
        "manifest_sha256": args.expected_manifest_sha256,
        "public_artifacts_sha256": args.expected_public_artifacts_sha256,
        "model_calls": 0, "fitting_calls": 0, "tokenizer_calls": 0,
        "new_candidates": 0, "gate_changes": 0, "completed": False}
    try:
        inspect(args, audit, review)
        review["completed"] = True
    except Exception as exc:
        message = str(exc)
        for path in (args.study_root, args.candidate_dir, args.manifest, args.artifacts, args.output):
            message = message.replace(str(path), "<bound-path>")
        review["verification_failure"] = {"type": type(exc).__name__, "message": message}
        audit.check("verification_completed_without_exception", False)
    source_dir = Path(__file__).resolve().parent
    source_names = ("verify_actual.py", "verification_records.py", "verification_math.py",
                    "verification_observations.py", "verification_execution.py")
    review.update(summary=audit.summary(), records=audit.records,
        verifier_source_sha256={name: sha256(source_dir/name) for name in source_names},
        wall_seconds=time.monotonic()-started, cpu_seconds=time.process_time()-cpu)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(safe_json(review), stream, indent=2, allow_nan=False)
        stream.write("\n")
    print(json.dumps({"completed": review["completed"], **audit.summary(),
        "independent_scientific_success": review.get("independent_scientific_success"),
        "review_sha256": sha256(args.output)}, allow_nan=False))
    return 0 if review["completed"] and audit.summary()["all_checks_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
