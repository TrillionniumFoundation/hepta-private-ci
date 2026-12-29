"""Identity joins for one original cohort run; no tree valuation in this module."""
import hashlib
from pathlib import Path
import re
import stat
import struct

from .config import (COHORT_ROOT, COHORT_KEY, SOURCE_BUNDLE, OWNER_BUNDLE, OWNER_REQUEST,
    INPUT_SCHEMA, PROVENANCE_SCHEMA, SOURCE_SCHEMA, PROFILE, INPUT_FILES, SNAPSHOTS,
    TEMPLATE_AMPLITUDE_HEX, TEMPLATE_SHA256, MODES)
from .io_bound import strict_json, read_pinned, sha


def require(condition, message):
    if not condition:
        raise ValueError(message)


def valid_pin(pin, git=False):
    require(type(pin) is dict and type(pin.get("bytes")) is int and pin["bytes"] > 0
        and type(pin.get("sha256")) is str and re.fullmatch(r"[0-9a-f]{64}", pin["sha256"]) is not None,
        "complete_actual_bytes_sha_required")
    if git:
        require(type(pin.get("git_blob")) is str and re.fullmatch(r"[0-9a-f]{40}", pin["git_blob"]) is not None,
                "complete_actual_immutable_origin_required")


def same_pin(first, second):
    return all(first.get(k) == second.get(k) for k in ("bytes", "sha256"))


def verify_provenance(value):
    require(value.get("schema") == PROVENANCE_SCHEMA and value.get("status") == "ROOT_REVIEWED_ORIGINAL",
            "actual_original_provenance_not_ready")
    require(value.get("reviewed_by") == "/root" and value.get("host") == "rog"
        and value.get("idempotency_key") == COHORT_KEY and value.get("cohort_root") == COHORT_ROOT,
        "one_original_cohort_owner_required")
    require(value.get("owner_request") == OWNER_REQUEST and value.get("owner_workflow") == OWNER_BUNDLE
        and value.get("source_bundle") == SOURCE_BUNDLE, "provenance_source_request_join")
    handle = value.get("original_H_handle")
    require(type(handle) is str and re.fullmatch(r"rog/[A-Za-z0-9_.-]+", handle) is not None,
            "original_H_handle_required")
    require(type(value.get("request_digest")) is str and re.fullmatch(r"[0-9a-f]{64}", value["request_digest"]) is not None,
            "original_request_digest_required")
    fingerprint = value.get("fingerprint_string")
    require(type(fingerprint) is str and re.fullmatch(r"[0-9]+", fingerprint) is not None,
            "fingerprint_must_remain_original_string")
    require(value.get("H_exit_status") == 0 and type(value.get("H_exit_status")) is int
        and value.get("full_stdout_EOF") is True and value.get("full_stderr_EOF") is True
        and value.get("automatic_retries") == 0, "original_complete_H_recovery_required")
    for name in ("original_start_response", "original_terminal_response", "full_binary_recovery_receipt"):
        valid_pin(value.get(name), git=True)
    valid_pin(value.get("outer_result_original_pin"))
    require(value["outer_result_original_pin"].get("path") == COHORT_ROOT + "/OUTER_RESULT.json",
            "original_outer_result_physical_pin_required")
    return value


def verify_input_freeze(value, source_pin):
    require(value.get("schema") == INPUT_SCHEMA and value.get("status") == "FROZEN_ACTUAL_COHORT_INPUTS",
            "input_freeze_unbound_or_wrong_schema")
    require(value.get("profile") == PROFILE and same_pin(value.get("analysis_source_freeze", {}), source_pin),
            "analysis_source_or_profile_join")
    verify_provenance(value["provenance"])
    rows = value["files"]
    require(len(rows) == len(INPUT_FILES) and [r.get("name") for r in rows] == [n for n, _ in INPUT_FILES],
            "exact_twenty_input_files")
    for row, (name, maximum) in zip(rows, INPUT_FILES):
        valid_pin(row)
        require(row["bytes"] <= maximum and row.get("relative_path") == name,
                "input_name_or_byte_cap:" + name)
        expected_remote = COHORT_ROOT + ("/" if name in {"OUTER_RESULT.json", "ARTIFACT_INDEX.json"} else "/result/") + name
        require(row.get("original_remote_path") == expected_remote, "input_original_path:" + name)
    require(same_pin(rows[0], value["provenance"]["outer_result_original_pin"]),
            "outer_result_full_original_byte_pin")
    return rows


def read_sources(root, freeze, budget):
    root = Path(root).resolve(strict=True)
    require(freeze.get("schema") == SOURCE_SCHEMA and freeze.get("profile") == PROFILE,
            "analysis_source_freeze_schema_or_profile")
    rows, seen, contents = [], set(), {}
    for row in freeze["source_files"]:
        name = row["path"]
        require(type(name) is str and not Path(name).is_absolute() and ".." not in Path(name).parts
            and name not in seen, "analysis_source_path_domain")
        valid_pin(row)
        seen.add(name)
        raw = read_pinned(root / name, row, budget)
        rows.append({"path": name, "bytes": len(raw), "sha256": sha(raw)})
        if name.endswith(".json"):
            contents[name] = strict_json(raw)
    expected_modules = {"public_tree/" + name for name in (
        "__init__.py", "config.py", "io_bound.py", "binding.py", "math_profile.py",
        "validate.py", "analysis.py", "run.py", "freeze_inputs.py",
        "COHORT_OWNER_CONFIG.json", "DATA_LAW.json")}
    require(seen == expected_modules, "exact_analysis_source_domain")
    require(Path(__file__).resolve() == root / "public_tree/binding.py", "executing_binding_source_root")
    return rows, contents


def original_public_roots():
    amplitude = float.fromhex(TEMPLATE_AMPLITUDE_HEX)
    raw = struct.pack("<768d", *[amplitude if i % 2 == 0 else -amplitude for i in range(768)])
    require(sha(raw) == TEMPLATE_SHA256, "public_template_bytes_pin")
    return [sha(b"mode-only-v1\0" + name.encode() + b"\0" + raw) for name in MODES]


def verify_collection(documents, pins, owner, law):
    """Metadata joins only. Tree, loss, probability and DP calculations occur later."""
    outer, index, run = (documents[n] for n in ("OUTER_RESULT.json", "ARTIFACT_INDEX.json", "RUN_RESULT.json"))
    require(outer.get("schema") == "ndu.public-cohort.original-outer.v1"
        and outer.get("complete") is True and outer.get("first_error") is None
        and not outer.get("cleanup_errors") and outer.get("child_start_attempts") == 1
        and outer.get("child_returned") is True and outer.get("child_returncode") == 0
        and outer.get("candidate_complete") is True and outer.get("automatic_retries") == 0,
        "complete_original_cohort_owner")
    require(outer["source_bundle"] == owner["source_bundle"]
        and owner["source_bundle"] == {"blob_sha": SOURCE_BUNDLE["git_blob"],
            "bytes": SOURCE_BUNDLE["bytes"], "sha256": SOURCE_BUNDLE["sha256"]},
        "original_source_bundle_binding")
    require(owner["root"] == COHORT_ROOT and outer["runtime_before"] == outer["runtime_after"]
        == owner["original_runtime_identity"], "original_runtime_identity")
    before = outer["source_before"]
    expected = {COHORT_ROOT + "/" + r["path"]: r for r in owner["deployment_files"] + owner["feature_copies"]}
    require(len(before) == len(expected) == 31 and len({r["path"] for r in before}) == 31
        and outer["source_after"] == before, "original_full_source_domain")
    require(all(r["path"] in expected and same_pin(r, expected[r["path"]]) for r in before),
            "original_input_pins")
    original_features = [r["original_identity"] for r in owner["feature_copies"]]
    require(outer["feature_source_before"] == outer["feature_source_after"] == original_features
        and len(outer["feature_copy_prefix"]) == 16
        and all(r["complete"] for r in outer["feature_copy_prefix"]), "original_feature_copy_binding")
    require(set(outer["streams"]) == {"stdout", "stderr"}
        and all(r["eof"] and r["close_complete"] and not r["overflow_bytes"] for r in outer["streams"].values()),
        "original_child_full_streams")
    require(same_pin(outer["artifact_index"], pins["ARTIFACT_INDEX.json"]), "physical_index_pin_in_outer")
    require(index.get("schema") == "ndu.public-cohort.physical-output-index.v1"
        and index.get("complete") is True and index.get("candidate_complete") is True
        and index.get("first_error") is None, "complete_original_physical_index")
    artifacts = {r["name"]: r for r in index["files"]}
    require(len(artifacts) == len(index["files"]) <= 1600, "physical_artifact_unique_domain")
    for name, row in artifacts.items():
        valid_pin(row)
        require(type(name) is str and "/" not in name and "\\" not in name
            and row["path"] == COHORT_ROOT + "/result/" + name,
            "same_original_result_root:" + name)
        md = row["metadata_decimal"]
        require(int(md["size"]) == row["bytes"] and int(md["nlink"]) == 1
            and stat.S_ISREG(int(md["mode"])), "original_artifact_metadata:" + name)
    for name, pin in pins.items():
        if name not in {"OUTER_RESULT.json", "ARTIFACT_INDEX.json"}:
            require(name in artifacts and same_pin(pin, artifacts[name]), "saved_input_index_join:" + name)
    require(same_pin(outer["candidate_result_file"], pins["RUN_RESULT.json"]), "original_RUN_RESULT_join")
    require(run.get("complete") is True and run.get("first_error") is None and not run.get("cleanup_errors")
        and run.get("scientific_entry_attempted") is True
        and run["schema"] == run["profile"]["schema"] == "ndu.public-cohort-c7fa.run.v1"
        and run["profile"] == owner["profile"] and run["exact_entry_counts"] == owner["exact_counts"],
        "original_cohort_complete_profile")
    require(run["budget"] == outer["candidate_budget"]
        and run["budget"].get("first_error") is None and not run["budget"].get("cleanup_errors")
        and all(run["budget"]["counts"][k] == v for k, v in owner["exact_counts"].items()),
        "original_actual_exact_counters")
    require(run["final_source_identity"] == owner["source_identity"]
        and run["final_feature_pins_unchanged"] is True, "original_candidate_final_inputs")
    prefix = {r["name"]: r for r in run["output_prefix"]}
    require(len(prefix) == len(run["output_prefix"]) and set(prefix) | {"RUN_RESULT.json"} == set(artifacts),
        "original_complete_output_prefix")
    for name, row in prefix.items():
        require(row["complete"] is True and row["first_error"] is None
            and row["written_bytes"] == row["bytes"] and same_pin(row, artifacts[name]),
            "original_output_prefix_pin:" + name)
    binary_names = {r["name"] + ".f64le" for r in owner["checkpoints"]} | {"MEAN_FEATURE_BASELINE.f64le"}
    require({name for name in artifacts if name.endswith(".f64le")} == binary_names
        and sum(artifacts[r["name"] + ".f64le"]["bytes"] for r in owner["checkpoints"]) == 8071552
        and artifacts["MEAN_FEATURE_BASELINE.f64le"]["bytes"] == 24576,
        "original_eight_weight_plus_baseline_domain")
    baseline = documents["MEAN_FEATURE_BASELINE.json"]
    require(baseline == run["mean_feature_baseline"] and baseline["schema"] == "ndu.public-cohort.mean-stop.v1"
        and baseline["model_entries"] == 0
        and baseline["fit_world_context_indices"] == law["world_context_indices"]["train"]
        and same_pin(baseline["prediction_file"], artifacts["MEAN_FEATURE_BASELINE.f64le"]),
        "same_run_train_mean_STOP_baseline")
    require([[a["seed"], a["arm"]] for a in run["arms"]] == owner["arm_order"]
        and all(a["complete"] and a["steps"] == 32 for a in run["arms"]), "six_original_completed_arms")
    initials = {v["label"]: v for v in run["initial_evaluations"]}
    finals = {a["final"]["label"]: a["final"] for a in run["arms"]}
    require(len(initials) == 2 and len(finals) == 6, "eight_snapshot_result_domain")
    references = []
    for seed, phase, arm, label in SNAPSHOTS:
        summary = documents[label + "-evaluation.json"]
        expected_summary = initials[label] if phase == "shared-initial" else finals[label]
        require(summary == expected_summary and summary["label"] == label and summary["arm"] == arm,
                "snapshot_summary_same_original_result:" + label)
        attempt_pin = pins[label + "-attempt.json"]
        require(summary["source_attempt"]["name"] == label + "-attempt.json"
            and summary["source_attempt"]["complete"] is True
            and same_pin(summary["source_attempt"], attempt_pin), "snapshot_attempt_same_original_pin:" + label)
        references.append({"seed": seed, "phase": phase, "arm": arm, "label": label,
            "attempt_file": artifacts[label + "-attempt.json"],
            "evaluation_file": artifacts[label + "-evaluation.json"],
            "weight_file_reference": artifacts[label + ".f64le"],
            "weight_manifest_reference": artifacts[label + "-manifest.json"],
            "weight_contents_loaded_by_this_analyzer": False})
    require(law["data_freeze"] == {k: next(r for r in owner["deployment_files"]
        if r["path"] == "DATA_FREEZE.json")[k] for k in ("bytes", "sha256")}, "original_world_law_pin")
    return {"original_source_bundle": SOURCE_BUNDLE, "original_owner": OWNER_BUNDLE,
        "original_request": OWNER_REQUEST, "snapshot_references": references,
        "baseline_file_reference": artifacts["MEAN_FEATURE_BASELINE.f64le"],
        "input_scope": "20 selected saved JSON artifacts; original binary checkpoint identities referenced from accepted physical index"}
