#!/usr/bin/env python3
"""Verify saved Frozen-J JSON evidence only; never import a model or read NPZ/J arrays."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import re

HEX = re.compile(r"[0-9a-f]{64}\Z")
EXPECTED = {
    "FROZEN_J_CORRECTION_RESULT.json": "fcb775933a6baaa2a8aa6201c189c5a874f2d4828b541b0d448ccc8169984eb5",
    "FROZEN_J_CORRECTION_OUTER_RESULT.json": "a29b8fad67a2689aa69709d043d562b6aa16ee21598d9b1f374a06e7df7774d7",
    "FULL_PARAMETER_INVERSE_RESULT.json": "ad2d6ba62ba031f6e453c173a59c5c66a91a7ee8adf5100bcb343652cbfb831d",
}
CORE_SHA = "84a092c6a7609193b70073b963fed49dedddeacee5a6c98c74b74504948d922e"

def require(ok, message):
    if not ok:
        raise ValueError(message)

def digest(path):
    raw = path.read_bytes()
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def read(path):
    return json.loads(path.read_bytes())

def exact_artifact(base, record):
    path = base / record["filename"]
    require(not Path(record["filename"]).is_absolute() and ".." not in Path(record["filename"]).parts, "unsafe artifact path")
    require(digest(path) == {"bytes": record["file_bytes"], "sha256": record["sha256"]}, "artifact identity: " + str(path))
    return path

def check(audit):
    identities = {}
    for filename, expected in EXPECTED.items():
        identities[filename] = digest(audit / filename)
        require(identities[filename]["sha256"] == expected, "fixed input SHA: " + filename)
    main = read(audit / "FROZEN_J_CORRECTION_RESULT.json")
    outer = read(audit / "FROZEN_J_CORRECTION_OUTER_RESULT.json")
    old = read(audit / "FULL_PARAMETER_INVERSE_RESULT.json")
    manifest_path = audit / "FROZEN_J_COMPLETE_JSON_EVIDENCE_MANIFEST_RECOVERED.json"
    manifest = read(manifest_path)
    base = audit / "frozen_j_actual"
    run = base / "frozen_j_correction_run_v1"
    members = manifest["members"]
    require(len(members) == manifest["member_count"] == 95, "95 archive members")
    require(len({x["path"] for x in members}) == 95, "unique archive members")
    for item in members:
        name = Path(item["path"])
        require(not name.is_absolute() and ".." not in name.parts and name.suffix != ".npz", "JSON-only archive member")
        require(digest(base / name) == {"bytes": item["bytes"], "sha256": item["sha256"]}, "archive member: " + str(name))
    require(sum(x["bytes"] for x in members) == manifest["raw_member_bytes"] == 3576917, "archive raw byte total")
    require((run / "FROZEN_J_CORRECTION_RESULT.json").read_bytes() == (audit / "FROZEN_J_CORRECTION_RESULT.json").read_bytes(), "archived compact result")
    core_path = exact_artifact(run, main["correction_result_artifact"])
    require(digest(core_path)["sha256"] == CORE_SHA, "fixed full core SHA")
    core = read(core_path)
    identities["full_core"] = digest(core_path)
    identities["archive_manifest"] = digest(manifest_path)
    archive_path = audit.parent / "deliverables/Hepta_PFT_Frozen_J_Complete_JSON_Evidence_20261219.zip"
    if archive_path.is_file():
        identities["archive_zip"] = digest(archive_path)
        require(identities["archive_zip"] == {"bytes": manifest["bytes"], "sha256": manifest["sha256"]}, "original archive ZIP")
    parent = core["parent_parameter_buffer_sha256"]
    require(core["initial_parameter_buffer_sha256"] == parent and HEX.fullmatch(parent), "parent state identities")
    require(core["protocol_completed"] and not core["complete"] and not core["all_targets_solved"], "completed protocol with unsolved arms")
    require(core["status"] == "protocol_finished_unsolved_arms", "core status")
    require(not core["RN32_contraction_proved"] and not core["global_optimum_or_training_speed_claim"], "claim limits")
    require(main["summary"]["status"] == core["status"] and main["protocol_completed"] and not main["all_targets_solved"], "compact status")
    require(main["reference_result_sha256"] == core["reference_result_sha256"] == EXPECTED["FULL_PARAMETER_INVERSE_RESULT.json"], "old reference")
    require(core["success_absolute_l2_residual"] == 1e-6 and core["maximum_points_per_arm"] == 12, "fixed point and residual limits")
    jadmission = read(run / "JACOBIAN_ADMISSION.json")
    jrecords = jadmission["jacobian_files"]
    original_j = old["experiment"]["jacobian_artifacts"]
    require(len(jrecords) == len(original_j) == 76, "76 original J metadata records")
    for current, original in zip(jrecords, original_j):
        for key in ("name", "shape", "file_bytes", "sha256", "array_sha256"):
            require(current[key] == original[key], "J metadata: " + key)
        require(current["dtype"] == "float64" and current["filename"].endswith("/" + original["filename"]), "J dtype/path metadata")
    names = [x["name"] for x in jrecords]
    sizes = [math.prod(x["shape"][1:]) for x in jrecords]
    require(len(set(names)) == 76 and sum(sizes) == 14067712, "J parameter coordinate metadata")
    require(jadmission["F64_array_bytes"] == 225083392 == 2 * 8 * sum(sizes), "J byte metadata")
    summation = {}
    sqrt_errors = {}
    vector_identity_errors = []
    point_rows = []
    observations = []
    installed_states = []
    integer_keys = ("elements", "changed_numeric_elements", "changed_storage_words")
    float_keys = ("ideal_norm_squared", "effective_norm_squared", "installation_error_norm_squared")
    vector_keys = ("ideal_linear_change", "effective_linear_change", "installation_linear_error")

    def check_sum(label, values, reported):
        require(all(math.isfinite(x) for x in values) and math.isfinite(reported), label + " finite")
        expected = math.fsum(values)
        u = 2.0 ** -53
        gamma = (len(values) - 1) * u / (1.0 - (len(values) - 1) * u)
        bound = gamma * math.fsum(abs(x) for x in values) + math.ulp(expected)
        error = abs(reported - expected)
        require(error <= bound, label + " exceeds sequential F64 summation bound")
        row = summation.setdefault(label, {"checks": 0, "maximum_absolute_error": 0.0, "maximum_bound_fraction": 0.0})
        row["checks"] += 1
        row["maximum_absolute_error"] = max(row["maximum_absolute_error"], error)
        row["maximum_bound_fraction"] = max(row["maximum_bound_fraction"], error / bound if bound else 0.0)

    for arm_name, arm in sorted(core["arms"].items(), key=lambda kv: kv[1]["epsilon"]):
        require(read(run / "correction" / (arm_name + ".json")) == arm, "standalone arm equality")
        require(arm["evaluated_points"] == len(arm["points"]) == 12 and arm["status"] == "point_limit" and not arm["solved"], "fixed arm completion")
        compact_arm = main["summary"]["arms"][arm_name]
        for key in compact_arm:
            if key != "points":
                require(compact_arm[key] == arm[key], "compact arm " + key)
        for index, (point, compact_point) in enumerate(zip(arm["points"], compact_arm["points"])):
            require(point["index"] == index and read(run / "correction" / (point["label"] + ".json")) == point, "standalone point equality")
            for key, value in compact_point.items():
                if key == "observation_artifact":
                    expected = dict(point["observation"]["artifact"])
                    expected["filename"] = "correction/" + expected["filename"]
                elif key == "installation_details_artifact":
                    expected = dict(point[key])
                    expected["filename"] = "correction/" + expected["filename"]
                else:
                    expected = point[key]
                require(value == expected, "compact point " + point["label"] + ":" + key)
            require(point["parent_restored"] and point["restored_parameter_buffer_sha256"] == parent and point["state_before_install"] == parent, "point restoration metadata")
            require(point["admitted"] and point["finite"] and point["model_forward_completed"] and point["model_forward_attempted"], "point completed flags")
            require(point["residual_l2"] > point["threshold"] == 1e-6 and not point["satisfies_fixed_threshold"], "unsolved threshold")
            installed_states.append(point["installed_parameter_buffer_sha256"])
            detail_path = exact_artifact(run / "correction", point["installation_details_artifact"])
            detail = read(detail_path)
            require(detail["arm"] == point["label"] and detail["installed_parameter_buffer_sha256"] == point["installed_parameter_buffer_sha256"], "installation point identity")
            require(detail["restoration_verified"] and detail["status"] == "installed", "installation restoration metadata")
            summary = detail["summary"]
            rows = summary["per_parameter"]
            require({k: v for k, v in summary.items() if k != "per_parameter"} == point["installation"], "full installation vs core aggregate")
            require(len(rows) == summary["parameter_tensors"] == 76 and [x["name"] for x in rows] == names, "complete ordered tensor inventory")
            require([x["elements"] for x in rows] == sizes, "parameter element counts")
            for row in rows:
                require(row["exact_word_readback_verified"], "recorded word readback flag")
                require(0 <= row["changed_numeric_elements"] <= row["changed_storage_words"] <= row["elements"], "changed word bounds")
                for key in ("ideal_delta_sha256", "effective_delta_sha256", "installed_words_sha256"):
                    require(bool(HEX.fullmatch(row[key])), "word SHA format")
                for key in (*float_keys, "maximum_installation_error"):
                    require(math.isfinite(row[key]) and row[key] >= 0, "nonnegative finite metric")
                for key in vector_keys:
                    require(len(row[key]) == 2 and all(math.isfinite(x) for x in row[key]), "finite two-coordinate vector")
            for key in integer_keys:
                require(sum(x[key] for x in rows) == summary[key], "integer tensor sum " + key)
            require(sum(x["changed_storage_words"] > 0 for x in rows) == summary["changed_parameter_tensors"], "changed tensor count")
            head = sum(x["changed_storage_words"] for x in rows if x["name"] == "embed_out.weight")
            require(head == summary["head_changed_storage_words"] and summary["changed_storage_words"] - head == summary["backbone_changed_storage_words"], "head/backbone word counts")
            require(max(x["maximum_installation_error"] for x in rows) == summary["maximum_installation_error"], "maximum installation error")
            for key in float_keys:
                check_sum(key, [x[key] for x in rows], summary[key])
            for key in vector_keys:
                for component in range(2):
                    check_sum(key + ":" + str(component), [x[key][component] for x in rows], summary[key][component])
            for key in ("ideal_norm", "effective_norm", "installation_error_norm"):
                expected = math.sqrt(summary[key + "_squared"])
                error = abs(summary[key] - expected)
                require(error <= 2 * math.ulp(expected), "sqrt aggregation " + key)
                sqrt_errors[key] = max(sqrt_errors.get(key, 0.0), error)
            vector_identity_errors.extend(abs(summary["effective_linear_change"][j] - summary["ideal_linear_change"][j] - summary["installation_linear_error"][j]) for j in range(2))
            obs = point["observation"]
            require(obs["mode"] == "inference" and obs["parameter_buffer_sha256"] == point["installed_parameter_buffer_sha256"], "observation state metadata")
            observations.append(obs["artifact"])
        point_rows.append({"arm": arm_name, "epsilon": arm["epsilon"], "points": len(arm["points"]), "status": arm["status"], "first_residual_l2": arm["points"][0]["residual_l2"], "last_residual_l2": arm["points"][-1]["residual_l2"]})
    require(len(installed_states) == 36 and len(set(installed_states + [parent])) == core["observed_unique_states"] == 37, "state identity uniqueness")
    restorations = core["restoration_records"]
    require(len(restorations) == 37, "37 restoration records")
    expected_reasons = {"after_arm:" + p["label"] for a in core["arms"].values() for p in a["points"]} | {"frozen_j_correction_finally"}
    require({x["reason"] for x in restorations} == expected_reasons, "restoration reason coverage")
    for record in restorations:
        require(record["verified"] and record["errors"] == [] and record["full_parameter_buffer_sha256"] == parent, "restoration record")
    started = read(run / "PARENT_STATE_STARTED.json")
    finished = read(run / "PARENT_STATE_FINISHED.json")
    require(started["full_parameter_buffer_sha256"] == finished["full_parameter_buffer_sha256"] == parent and finished["verified"] and finished["restorations"] == 37, "parent start/finish")
    require(started["canonical_parameter_tensors"] == 76 and started["canonical_parameter_elements"] == 14067712 and started["buffer_tensors"] == 1, "parent inventory")
    stages = core["counts"]["forward_stages"]
    require(len(stages) == 38, "38 forward stage records")
    for stage in stages.values():
        require(stage["calls_started"] == stage["calls_completed"] == 1 and stage["prompts_started"] == 2 and stage["input_token_visits_started"] == 256 and not stage["autograd_graph"], "per-stage forward counts")
    for key in ("calls_started", "calls_completed", "prompts_started", "input_token_visits_started"):
        require(sum(x[key] for x in stages.values()) == core["ordinary_totals"][key] == main["counts"]["ordinary"][key], "forward count sum " + key)
    require({k: v for k, v in core["counts"].items() if k != "forward_stages"} == main["counts"]["section_and_installation"], "installation and solve counts")
    require(core["counts"]["new_jvp_calls"] == core["counts"]["new_reverse_autograd_calls"] == 0, "no new derivative counts")
    for key in ("parent_before", "parent_after"):
        control = core[key]
        require(control["parameter_buffer_sha256"] == parent and control["mode"] == "inference", "parent control state")
        require(main["summary"][key + "_log_probs"] == control["log_probs"], "compact parent values")
        observations.append(control["artifact"])
    require(core["parent_before"]["log_probs"] == core["parent_after"]["log_probs"] and core["parent_before"]["artifact"]["sha256"] == core["parent_after"]["artifact"]["sha256"] and core["parent_control_exact_repeat"], "parent control repeat metadata")
    excluded = {x["path"]: x for x in manifest["excluded_npz_retained_on_rog"]}
    require(len(observations) == len(excluded) == 38, "38 NPZ references")
    for record in observations:
        relative = "frozen_j_correction_run_v1/correction/" + record["filename"]
        require(record["array_bytes"] == 402448 and record["exact_readback_verified"] and HEX.fullmatch(record["sha256"]), "observation metadata shape and SHA")
        require(relative in excluded and excluded[relative]["bytes"] == record["file_bytes"], "NPZ exclusion byte metadata")
        require(not (base / relative).exists(), "do not claim local NPZ verification")
    require(outer["result_sha256"] == EXPECTED["FROZEN_J_CORRECTION_RESULT.json"] and outer["execution"]["returncode"] == 2 and outer["execution"]["owned_process_group_stopped"], "outer known unsolved completion")
    return {
        "schema": "pft.frozen-j.full-json-independent-addendum.v1",
        "status": "passed_saved_json_consistency_checks",
        "independent_model_execution": False,
        "new_forward_or_derivative_or_linear_solve": False,
        "identities": identities,
        "archive_members_verified": 95,
        "archive_member_bytes_verified": 3576917,
        "standalone_arm_objects_exactly_equal": 3,
        "standalone_point_objects_exactly_equal": 36,
        "installation_detail_files_verified": 36,
        "per_parameter_records_checked": 2736,
        "parameter_tensors_per_point": 76,
        "canonical_parameter_elements": 14067712,
        "registered_buffer_tensors_from_saved_inventory": 1,
        "jacobian_metadata_records_matched_to_original": 76,
        "full_parameter_or_J_arrays_rehashed_locally": False,
        "observation_npz_bytes_rehashed_locally": False,
        "excluded_npz_metadata_matched": 38,
        "recorded_runtime_word_readback_flags_all_true": True,
        "recorded_restore_count": 37,
        "recorded_restore_metadata_consistent": True,
        "recorded_distinct_parent_and_installed_states": 37,
        "ordinary_forward_counts": core["ordinary_totals"],
        "loader_probes_included_in_ordinary_counts": False,
        "summation_comparison": summation,
        "summation_bound_scope": "JSON binary64 values only: gamma_75 times sum(abs(values)) plus ulp(fsum); not a bound for original tensor/J dot products.",
        "sqrt_comparison_maximum_absolute_error": sqrt_errors,
        "maximum_effective_minus_ideal_minus_error_linear_roundoff": max(vector_identity_errors),
        "linear_identity_roundoff_is_not_tensor_array_verification": True,
        "arms": point_rows,
        "protocol_completed": True,
        "all_targets_solved": False,
        "observed_RN32_contraction_proved": False,
        "outer_returncode": 2,
        "known_reason": "All three fixed arms reached the pre-registered 12-point limit without residual <= 1e-6.",
        "limitations": [
            "This supplement verifies saved JSON bytes, identities, coverage and arithmetic; it does not repeat installations or forward evaluations.",
            "The 38 observation NPZ files remain on ROG and were not read or rehashed locally.",
            "No raw parameter words, original J arrays, buffers or promoted model arrays were loaded.",
            "Per-tensor readback and full-state restoration SHA values are consistent recorded evidence, not independently regenerated model states.",
            "The previous compact actual-result review and original experiment results were not modified.",
        ],
    }

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--audit", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    report = check(args.audit)
    report["verifier"] = digest(Path(__file__))
    raw = (json.dumps(report, indent=2, ensure_ascii=False, allow_nan=False) + "\n").encode()
    with args.output.open("xb") as handle:
        handle.write(raw)
    print(json.dumps({"status": report["status"], "output": str(args.output), **digest(args.output)}, ensure_ascii=False))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())

