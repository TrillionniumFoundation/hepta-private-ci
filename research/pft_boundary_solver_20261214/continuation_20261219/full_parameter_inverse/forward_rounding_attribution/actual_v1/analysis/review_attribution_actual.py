"""Independent JSON arithmetic/provenance review; never imports or runs a model."""
import argparse
import hashlib
import json
import math
from pathlib import Path

import numpy as np

BASE = Path(__file__).resolve().parent.parent
AUDIT = BASE / "audit"
SOURCE = BASE / "repo/research/pft_boundary_solver_20261214/continuation_20261219/full_parameter_inverse/forward_rounding_attribution"
PINS = {
    "FORWARD_ROUNDING_ATTRIBUTION_RESULT.json": (109457, "5d27a9f9d7bd2388f01e9385232f74fdc9002b9ec7e6b498b32ec966207092b0"),
    "FORWARD_ROUNDING_ATTRIBUTION_OUTER_RESULT.json": (17398, "7c24e3c85b713d2aff18b2060cda9d506a2db78eaa7e5d235491360381d709f1"),
    "FROZEN_J_CORRECTION_RESULT.json": (74340, "fcb775933a6baaa2a8aa6201c189c5a874f2d4828b541b0d448ccc8169984eb5"),
    "FULL_PARAMETER_INVERSE_RESULT.json": (1338443, "ad2d6ba62ba031f6e453c173a59c5c66a91a7ee8adf5100bcb343652cbfb831d"),
}


def checked_json(path, length=None, digest=None):
    raw = path.read_bytes()
    actual = hashlib.sha256(raw).hexdigest()
    if length is not None:
        assert len(raw) == length, (path.name, len(raw), length)
    if digest is not None:
        assert actual == digest, (path.name, actual, digest)
    return json.loads(raw), {"file": str(path.relative_to(BASE)), "bytes": len(raw), "sha256": actual}


def norm(values):
    return math.hypot(*map(float, values))


def difference(a, b):
    return [float(x) - float(y) for x, y in zip(a, b)]


def word_audit(records):
    rows = records["parameter"] + records["buffer"] + records.get("plain_tensor_attributes", [])
    assert len(records["parameter"]) == 76 and len(records["buffer"]) == 1
    assert sum(row["elements"] for row in records["parameter"]) == 14067712
    assert all(row["exact_word_readback_verified"] is True and row["unequal_storage_words"] == 0
               and row["actual_array_sha256"] == row["expected_array_sha256"] for row in rows)
    return {"parameters": 76, "parameter_elements": 14067712, "buffers": 1,
            "plain_tensors": len(records.get("plain_tensor_attributes", [])),
            "all_recorded_word_comparisons_match": True}


def review(archive_directory=None):
    files, values = [], {}
    for name, pin in PINS.items():
        values[name], item = checked_json(AUDIT / name, *pin)
        files.append(item)
    result = values["FORWARD_ROUNDING_ATTRIBUTION_RESULT.json"]
    outer = values["FORWARD_ROUNDING_ATTRIBUTION_OUTER_RESULT.json"]
    correction = values["FROZEN_J_CORRECTION_RESULT.json"]
    inverse = values["FULL_PARAMETER_INVERSE_RESULT.json"]["experiment"]
    freeze, freeze_item = checked_json(SOURCE / "SOURCE_FREEZE.json", 3665,
        "ff49f83180df7f8d60365b931f8511558c31ff90ed8ca322f64df71fce67fe2c")
    files.append(freeze_item)
    for relative, digest in freeze["files"].items():
        assert hashlib.sha256((SOURCE / relative).read_bytes()).hexdigest() == digest
    for item in freeze["installed_runtime_source_pins"]:
        raw = (AUDIT / "promoted_forward_source" / Path(item["path"]).name).read_bytes()
        assert len(raw) == item["bytes"] and hashlib.sha256(raw).hexdigest() == item["sha256"]
    protocol = json.loads((SOURCE / "PROTOCOL.json").read_text())
    correction_root = AUDIT / "frozen_j_actual/frozen_j_correction_run_v1"
    old_core, item = checked_json(correction_root / "correction/CORRECTION_RESULT.json",
        protocol["correction_core_result_bytes"], protocol["correction_core_result_sha256"])
    files.append(item)
    parent_sha = inverse["state_identity"]["full_parameter_buffer_sha256"]
    parameter_names = [row["name"] for row in inverse["jacobian_artifacts"]]
    history, installation_rows, states = {}, 0, set()
    shared_keys = ("index", "label", "section_z", "dual_coefficients", "actual_log_probs",
                   "installed_parameter_buffer_sha256", "model_forward_completed", "parent_restored")
    historical_identity_rows = []
    for arm in protocol["old_inverse_arm_names"]:
        records = old_core["arms"][arm]["points"]
        compact = correction["summary"]["arms"][arm]["points"]
        assert len(records) == len(compact) == 12
        for index, (point, summary) in enumerate(zip(records, compact)):
            assert all(point[key] == summary[key] for key in shared_keys)
            assert point["index"] == index and point["label"] == arm + "__point_%02d" % index
            assert point["model_forward_completed"] is True and point["parent_restored"] is True
            assert point["restored_parameter_buffer_sha256"] == point["state_before_install"] == parent_sha
            persisted = json.loads((correction_root / "correction" / (point["label"] + ".json")).read_text())
            assert persisted == point
            entry = point["installation_details_artifact"]
            details, unused = checked_json(correction_root / "correction" / entry["filename"],
                                           entry["file_bytes"], entry["sha256"])
            assert details["arm"] == point["label"] and details["status"] == "installed"
            assert details["restoration_verified"] is True
            assert details["installed_parameter_buffer_sha256"] == point["installed_parameter_buffer_sha256"]
            parameters = details["summary"]["per_parameter"]
            assert [row["name"] for row in parameters] == parameter_names
            assert len(parameters) == 76 and all(row["exact_word_readback_verified"] is True for row in parameters)
            installation_rows += len(parameters)
            states.add(point["installed_parameter_buffer_sha256"])
            history[(arm, index)] = (point, details)
            historical_identity_rows.append({"label": point["label"],
                "installed_parameter_buffer_sha256": point["installed_parameter_buffer_sha256"],
                "installation_sha256": entry["sha256"], "source_point_and_compact_summary_equal": True})
    assert len(history) == len(states) == 36
    assert [(p["arm"], p["index"]) for p in result["points"]] == [
        (arm, index) for arm in protocol["old_inverse_arm_names"] for index in [0, 11]]
    old_parent = old_core["parent_before"]["log_probs"]
    promoted_parent = result["parent_controls"]["promoted_parent_before"]["log_probs"]
    gram = np.asarray(inverse["gram"], dtype=np.float64)
    rows, max_vector_error, max_norm_error = [], 0.0, 0.0
    for point in result["points"]:
        historic, details = history[(point["arm"], point["index"])]
        assert point["historical_F32_log_probs"] == historic["actual_log_probs"]
        assert point["section_z"] == historic["section_z"]
        assert point["stored_dual_coefficients"] == historic["dual_coefficients"]
        target = [float(x) + point["epsilon"] for x in inverse["parent_log_probs"]]
        assert point["target_log_probs"] == target
        assert point["status"] == "evaluated" and point["clone_parent_restored"] and point["original_parent_unchanged"]
        old = point["historical_F32_log_probs"]
        a = point["branches"]["rounded_F32_lifted"]["log_probs"]
        b = point["branches"]["ideal_F64"]["log_probs"]
        linear = np.sum([row["ideal_linear_change"] for row in details["summary"]["per_parameter"]],
                        axis=0, dtype=np.float64).tolist()
        vectors = {
            "historical_F32_target_residual": difference(old, target),
            "promoted_ideal_target_residual": difference(b, target),
            "weight_rounding_effect_under_promoted_path": difference(a, b),
            "historical_F32_minus_promoted_rounded_path": difference(old, a),
            "parent_historical_F32_minus_promoted_path": difference(old_parent, promoted_parent),
            "historical_F32_change_minus_old_J_prediction": difference(difference(old, old_parent), linear),
            "promoted_ideal_change_minus_old_J_prediction": difference(difference(b, promoted_parent), linear),
            "parent_centered_historical_minus_promoted_path": difference(difference(old, a), difference(old_parent, promoted_parent)),
        }
        norms = {key: norm(value) for key, value in vectors.items()}
        for key, vector in vectors.items():
            max_vector_error = max(max_vector_error, norm(difference(vector, point["attribution"]["vectors"][key])))
            max_norm_error = max(max_norm_error, abs(norms[key] - point["attribution"]["norms"][key]))
        direct = [sum([vectors[k][i] for k in ["promoted_ideal_target_residual",
            "weight_rounding_effect_under_promoted_path", "historical_F32_minus_promoted_rounded_path"]]) for i in range(2)]
        centered = [sum([vectors[k][i] for k in ["promoted_ideal_change_minus_old_J_prediction",
            "weight_rounding_effect_under_promoted_path", "parent_centered_historical_minus_promoted_path"]]) for i in range(2)]
        errors = {"target_residual": norm(difference(direct, vectors["historical_F32_target_residual"])),
                  "parent_centered": norm(difference(centered, vectors["historical_F32_change_minus_old_J_prediction"]))}
        assert max(errors.values()) < 1e-15
        gram_error = (gram @ np.asarray(point["stored_dual_coefficients"]) - np.asarray(point["section_z"])).tolist()
        assert gram_error == point["stored_K_times_dual_minus_z"]
        rows.append({"arm": point["arm"], "index": point["index"], "epsilon": point["epsilon"],
            "O": old, "A": a, "B": b, "target": target, "old_nominal_J_delta": linear,
            "vectors_recomputed": vectors, "norms_recomputed": norms, "identity_errors_recomputed": errors,
            "stored_coefficient_residual_norm": norm(gram_error),
            "historical_installed_state_sha256": historic["installed_parameter_buffer_sha256"]})
    assert max_vector_error < 1e-15 and max_norm_error < 1e-15
    counts = result["counts"]
    assert counts["ordinary_calls"] == 16 and counts["ordinary_prompts"] == 32 and counts["ordinary_input_token_visits"] == 4096
    assert counts["clone_installations_started"] == counts["clone_installations_completed"] == 12
    assert counts["original_model_candidate_installations"] == 0
    assert all(value == 0 for value in counts["new_derivative_and_solve_calls"].values())
    assert counts["forward_totals"]["clone"]["calls_completed"] == 14
    assert counts["forward_totals"]["original_f32"]["calls_completed"] == 2
    assert result["loader"]["actual_internal_probes"]["backbone_calls"] == 2
    assert result["loader"]["actual_internal_probes"]["input_token_visits"] == 32
    assert result["parent_state"]["restorations"] == 0 and result["parent_state"]["full_parameter_buffer_sha256"] == parent_sha
    assert result["complete"] and result["protocol_completed"] and outer["complete"]
    assert outer["execution"]["returncode"] == 0 and outer["execution"]["owned_process_group_stopped"]
    assert outer["result_sha256"] == PINS["FORWARD_ROUNDING_ATTRIBUTION_RESULT.json"][1]
    clone_words = word_audit(result["clone_identity"]["full_promoted_parent_word_audit"])
    extra = review_archive(Path(archive_directory).resolve(), result) if archive_directory else {"read": False}
    return {"schema": "pft.independent-attribution-actual-review.v1", "model_runs": 0,
        "existing_test_suites_rerun": 0, "inputs": files, "source_files_hash_checked": 24,
        "installed_source_copies_hash_checked": 2, "historical_points_identity_checked": 36,
        "historical_per_parameter_metadata_records_checked": installation_rows,
        "historical_identity_rows": historical_identity_rows, "six_fixed_points": rows,
        "maximum_vector_recomputation_error": max_vector_error, "maximum_norm_recomputation_error": max_norm_error,
        "counts": counts, "loader_separate": result["loader"], "parent_controls": result["control_consistency"],
        "clone_initial_recorded_word_audit": clone_words, "original_parent_restoration_writes": 0,
        "main_cost": result["cost"], "outer_wall_seconds": outer["wall_seconds"],
        "wait4_child_cpu_seconds": outer["execution"]["wait4_cpu_user_seconds"] + outer["execution"]["wait4_cpu_system_seconds"],
        "outer_supervisor_cpu_seconds": outer["supervisor_cpu_seconds"],
        "sampled_group_rss_peak_bytes": outer["execution"]["sampled_group_rss_peak_bytes"],
        "outer_exit_code": 0, "owned_process_group_stopped": True, "additional_archive": extra,
        "scope": {"npz_arrays_read": False, "parameter_arrays_read": False, "old_jacobian_arrays_read": False,
            "norm_ratios_are_contribution_percentages": False, "promoted_path_is_all_F64": False,
            "promoted_remainder_is_pure_curvature": False, "new_training_quality_or_speed_claim": False}}


def review_archive(directory, result):
    manifest = json.loads((AUDIT / "FORWARD_ROUNDING_ATTRIBUTION_JSON_EVIDENCE_MANIFEST.json").read_text())
    assert manifest["member_count"] == len(manifest["members"]) == 46
    member_checks = []
    for item in manifest["members"]:
        path = directory / item["path"]
        raw = path.read_bytes()
        assert len(raw) == item["bytes"] and hashlib.sha256(raw).hexdigest() == item["sha256"]
        member_checks.append({"file": item["path"], "bytes": len(raw), "sha256": item["sha256"]})
    run = directory / "forward_rounding_attribution_run_v1"
    for field in ("core_result_artifact", "historical_admission_artifact", "jacobian_admission_artifact", "runtime_binding_artifact"):
        item = result[field]
        checked_json(run / item["filename"], item["file_bytes"], item["sha256"])
    core = json.loads((run / result["core_result_artifact"]["filename"]).read_text())
    assert core["complete"] and core["protocol_completed"] and core["restoration_errors"] == []
    assert core["points"] == result["points"]
    assert core["parent_controls"] == result["parent_controls"]
    assert core["control_consistency"] == result["control_consistency"]
    assert core["precision_before"] == core["precision_after"]
    stages = list(core["counts"]["forward_stages"].values())
    assert len(stages) == 16 and all(s["calls_started"] == s["calls_completed"] == 1 for s in stages)
    assert sum(s["prompts_started"] for s in stages) == 32
    assert sum(s["input_token_visits_started"] for s in stages) == 4096
    assert all(s["mode"] == "inference" and s["autograd_graph"] is False for s in stages)
    assert sum(s["path"] == "clone" for s in stages) == 14
    assert sum(s["path"] == "original_f32" for s in stages) == 2
    original_before = json.loads((run / "attribution/ORIGINAL_PARENT_WORD_AUDIT_BEFORE.json").read_text())
    original_after = json.loads((run / "attribution/ORIGINAL_PARENT_WORD_AUDIT_AFTER.json").read_text())
    assert original_before == original_after
    word_audit(original_before)
    clone_parent_words = result["clone_identity"]["full_promoted_parent_word_audit"]
    names = [row["name"] for row in original_before["parameter"]]

    def state_hash(parameters, buffers, key):
        digest = hashlib.sha256()
        for kind, rows in (("parameter", parameters), ("buffer", buffers)):
            for row in sorted(rows, key=lambda value: value["name"]):
                digest.update((kind + ":" + row["name"] + "\0" + row[key] + "\n").encode())
        return digest.hexdigest()

    assert state_hash(original_before["parameter"], original_before["buffer"], "actual_array_sha256") == result["parent_state"]["full_parameter_buffer_sha256"]
    installation_checks = []
    for point in core["points"]:
        saved_point, unused = checked_json(run / point["artifact"]["filename"], point["artifact"]["file_bytes"], point["artifact"]["sha256"])
        assert saved_point == {key: value for key, value in point.items() if key != "artifact"}
        old_path = AUDIT / "frozen_j_actual/frozen_j_correction_run_v1/correction/INSTALLATION_DETAILS" / (point["label"] + ".json")
        old = json.loads(old_path.read_text())
        old_parameters = old["summary"]["per_parameter"]
        for branch, observed in point["branches"].items():
            artifact = observed["installation_artifact"]
            details, unused = checked_json(run / artifact["filename"], artifact["file_bytes"], artifact["sha256"])
            assert details["branch"] == branch and details["label"] == point["label"] + "__" + branch
            assert details["status"] == "installed" and details["restoration_verified"] is True
            assert details["post_forward_state_unchanged"] and details["original_parent_verified_unchanged"]
            assert details["installed_promoted_state_sha256"] == observed["installed_promoted_state_sha256"] == observed["parameter_buffer_sha256"]
            parameters, buffers = details["per_parameter"], details["per_buffer"]
            assert [row["name"] for row in parameters] == names and len(parameters) == 76 and len(buffers) == 1
            assert sum(row["elements"] for row in parameters) == details["parameter_elements"] == 14067712
            assert details["total_unequal_storage_words"] == 0
            word_audit({"parameter": parameters, "buffer": buffers, "plain_tensor_attributes": details["plain_tensor_attributes"]})
            assert all(row["dtype"] == "float64" for row in parameters + buffers)
            for current, previous in zip(parameters, old_parameters):
                assert current["ideal_delta_sha256"] == previous["ideal_delta_sha256"]
                assert current["historical_F32_words_sha256"] == previous["installed_words_sha256"]
                assert current["nominal_linear_change"] == previous["ideal_linear_change"]
                expected_key = "lifted_F32_words_sha256" if branch == "rounded_F32_lifted" else "ideal_F64_words_sha256"
                assert current["expected_array_sha256"] == current[expected_key]
            historical_buffers = [{**row, "historical_F32_words_sha256": row["actual_array_sha256"]} for row in original_before["buffer"]]
            assert state_hash(parameters, historical_buffers, "historical_F32_words_sha256") == old["installed_parameter_buffer_sha256"] == details["reconstructed_historical_F32_state_sha256"]
            assert state_hash(parameters, buffers, "actual_array_sha256") == details["installed_promoted_state_sha256"]
            restoration = details["restoration"]
            assert restoration["verified"] and restoration["clone_parent_sha256"] == result["clone_identity"]["clone_parent_sha256"]
            assert restoration["full_word_audit"] == clone_parent_words
            word_audit(restoration["full_word_audit"])
            installation_checks.append({"label": details["label"], "sha256": artifact["sha256"],
                "parameters": 76, "buffers": 1, "reconstructed_historical_state_matches": True,
                "installed_state_hash_reconstructed_from_word_metadata": True, "recorded_restoration_exact": True})
    restorations = core["clone_restoration_records"]
    assert len(restorations) == len(installation_checks) == 12
    assert all(item["verified"] and item["reason"].startswith("after_promoted_branch:") for item in restorations)
    assert all(item["full_word_audit"] == clone_parent_words for item in restorations)
    historical_admission = json.loads((run / "HISTORICAL_ADMISSION.json").read_text())
    assert historical_admission["selected_labels"] == [p["label"] for p in result["points"]]
    assert historical_admission["fixed_point_selection"] == [0, 11]
    return {"read": True, "archive_manifest_bytes": manifest["bytes"], "archive_manifest_sha256": manifest["sha256"],
        "members_checked": member_checks, "core_bytes": result["core_result_artifact"]["file_bytes"],
        "installation_checks": installation_checks, "recorded_clone_restorations": 12,
        "original_before_after_word_metadata_equal": True, "core_forward_stage_records": 16,
        "core_cost": core["cost"], "runtime_precision_before_after_equal": True,
        "historical_admission_selected_points": 6, "npz_arrays_read": False,
        "promoted_after_metadata_caches_initial_word_audit": True,
        "restoration_evidence": "12 live restoration full_word_audit records and final source-enforced check_parent; metadata() AFTER file alone is not a new thirteenth word snapshot"}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive-directory")
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    report = review(args.archive_directory)
    output = Path(args.output)
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True, allow_nan=False) + "\n")
    print(json.dumps({"output": str(output), "bytes": output.stat().st_size,
        "sha256": hashlib.sha256(output.read_bytes()).hexdigest(),
        "points": len(report["six_fixed_points"]), "historical_points": report["historical_points_identity_checked"],
        "max_vector_error": report["maximum_vector_recomputation_error"],
        "max_norm_error": report["maximum_norm_recomputation_error"], "archive_read": report["additional_archive"]["read"]}))
