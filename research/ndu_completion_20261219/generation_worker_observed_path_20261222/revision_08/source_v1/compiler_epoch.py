"""Explicit new host-runtime epoch; the original compiler profile remains historical."""
from hashlib import sha256
from pathlib import Path
import json
import byte_inputs as bio
from byte_inputs import SOURCE, require, raw_file, check_time
import build_profile
import worker_inputs as inputs

DIAGNOSTIC = Path("/home/qian-qi/.cache/ndu-worker-compiler-profile-diagnostic-282018167c22-v1/diagnostic_run_v1")
NAMES = ("ORIGINAL_PROFILE.json", "CURRENT_PROFILE_1.json", "CURRENT_PROFILE_2.json",
         "DIFFERENCES.json", "RESULT.json", "OUTPUT_MANIFEST.json")
STATE = {"schema": "ndu.worker.host-runtime-epoch-observation.v8", "admitted": False,
    "historical_v7_gate_passed": False, "old_environment_reproduced": False,
    "system_libraries_written": False, "snapshots": {}, "input_pins": {},
    "difference_rows_attempted": 0, "difference_rows_returned": 0,
    "first_error": None, "IO": []}


def pin(raw):
    return {"bytes": len(raw), "sha256": sha256(raw).hexdigest()}


def admit(historical_compiler, authority, deadline):
    before_io = dict(bio.IO)
    try:
        raw_plan = raw_file(SOURCE / "HOST_RUNTIME_EPOCH.json", deadline, 65536)
        plan = json.loads(raw_plan)
        require(plan["schema"] == "ndu.worker.host-runtime-epoch.v8" and
                plan["new_root"] == str(inputs.RUN_ROOT) and
                plan["diagnostic_root"] == str(DIAGNOSTIC) and
                set(plan["files"]) == set(NAMES), "fixed_new_host_runtime_epoch_plan")
        require(authority["host_runtime_epoch"] == plan["authorization"],
                "explicit_new_runtime_epoch_authority")
        inputs.closed_h(plan["authorization"]["diagnostic_H"])
        raw = {}
        for name in NAMES:
            expected = plan["files"][name]
            require(set(expected) == {"bytes", "sha256"} and
                    type(expected["bytes"]) is int and 0 < expected["bytes"] <= 65536,
                    "bounded_fixed_epoch_evidence")
            raw[name] = raw_file(DIAGNOSTIC / name, deadline, expected["bytes"])
            found = pin(raw[name])
            STATE["input_pins"][name] = found
            require(found == expected, "epoch_actual_evidence:" + name)
        manifest = json.loads(raw["OUTPUT_MANIFEST.json"])
        require(manifest["schema"] == "ndu.worker.compiler-profile-output.v1" and
                manifest["files"] == {n: plan["files"][n] for n in NAMES[:-1]},
                "complete_six_epoch_evidence_members")
        diagnostic = json.loads(raw["RESULT.json"])
        require(diagnostic["schema"] == "ndu.worker.compiler-profile-diagnostic.v1" and
                diagnostic["diagnostic_complete"] is True and diagnostic["first_error"] is None and
                diagnostic["cleanup_errors"] == diagnostic["original_reader_cleanup"] == [] and
                diagnostic["source_before_after_equal"] is True and
                diagnostic["source_before"] == diagnostic["source_after"] and
                diagnostic["compiler_invocations"] == diagnostic["Cargo_invocations"] ==
                diagnostic["new_model_calls"] == 0 and
                diagnostic["historical_v7_gate_passed"] is False and
                diagnostic["failed_snapshot_reconstructed"] is False and
                diagnostic["current_observations_are_after_failed_v7"] is True,
                "actual_readonly_diagnostic_not_old_gate_pass")
        auth = plan["authorization"]
        require(auth["original_profile"] == plan["files"]["ORIGINAL_PROFILE.json"] and
                auth["current_profile"] == plan["files"]["CURRENT_PROFILE_1.json"] and
                auth["diagnostic_result"] == plan["files"]["RESULT.json"] and
                auth["diagnostic_manifest"] == plan["files"]["OUTPUT_MANIFEST.json"] and
                auth["differences"] == plan["files"]["DIFFERENCES.json"] and
                diagnostic["artifacts_before_result"] ==
                {n: plan["files"][n] for n in NAMES[:4]},
                "epoch_authority_and_actual_artifact_join")
        original = json.loads(raw["ORIGINAL_PROFILE.json"])
        require(original == historical_compiler, "original_built_parent_profile_preserved")
        require(raw["CURRENT_PROFILE_1.json"] == raw["CURRENT_PROFILE_2.json"] and
                plan["files"]["CURRENT_PROFILE_1.json"] == plan["files"]["CURRENT_PROFILE_2.json"],
                "two_actual_current_profiles_same_whole_bytes")
        expected = json.loads(raw["CURRENT_PROFILE_1.json"])
        require(original != expected and expected["schema"] == original["schema"] ==
                "ndu.owner.compiler-profile.v1" and
                expected["snapshot_executes_compiler"] is False and
                len(expected["rows"]) == len(expected["objects"]) == 97,
                "explicit_changed_named_runtime_epoch")
        differences = json.loads(raw["DIFFERENCES.json"])
        pairs = differences["pairs"]
        require(differences["schema"] == "ndu.worker.compiler-profile-differences.v1" and
                differences["omitting_metadata_is_diagnostic_only"] is True and
                set(pairs) == {"old_to_current_1", "old_to_current_2", "current_1_to_current_2"} and
                pairs["current_1_to_current_2"] ==
                {"whole_profile_equal": True, "without_metadata_equal": True, "differences": []} and
                pairs["old_to_current_1"] == pairs["old_to_current_2"] and
                pairs["old_to_current_1"]["whole_profile_equal"] is False and
                pairs["old_to_current_1"]["without_metadata_equal"] is False,
                "same_actual_epoch_difference_report")
        rows = pairs["old_to_current_1"]["differences"]
        require(type(rows) is list and len(rows) == 44, "exact_44_epoch_difference_rows")
        rebuilt, seen = json.loads(raw["ORIGINAL_PROFILE.json"]), set()
        for row in rows:
            STATE["difference_rows_attempted"] += 1
            check_time(deadline)
            path = row["path"]
            require(type(path) is list and len(path) == 4 and path[0] in ("rows", "objects") and
                    type(path[1]) is str and type(path[2]) is str and
                    type(path[3]) in (str, int) and tuple(path) not in seen and
                    len(row["before_json"]) <= 256 and len(row["after_json"]) <= 256,
                    "fixed_unique_epoch_leaf")
            seen.add(tuple(path))
            target = rebuilt[path[0]][path[1]][path[2]]
            before, after = json.loads(row["before_json"]), json.loads(row["after_json"])
            require(type(target[path[3]]) is type(before) and target[path[3]] == before and
                    type(before).__name__ == row["before_type"] and
                    type(after).__name__ == row["after_type"], "epoch_original_leaf_identity")
            target[path[3]] = after
            STATE["difference_rows_returned"] += 1
        require(rebuilt == expected, "complete_epoch_leaf_reconstruction")
        require(diagnostic["comparison"] == {
            k: {n: v for n, v in row.items() if n != "differences"} for k, row in pairs.items()},
            "diagnostic_summary_same_full_difference_report")
        check_time(deadline)
        STATE.update(admitted=True, plan_pin=pin(raw_plan), authorization=auth,
            historical_compiler_profile_pin=auth["original_profile"],
            current_compiler_profile_pin=auth["current_profile"],
            exact_current_profile_differs_from_historical=True,
            closing_identity_policy="All six exact inputs remain in the outer source freeze.")
        return expected
    except BaseException as exc:
        STATE["first_error"] = {"phase": "admission", "type": type(exc).__name__, "message": str(exc)}
        raise
    finally:
        STATE["IO"].append({k: bio.IO[k] - before_io[k] for k in before_io})


def check_current(phase, expected, deadline):
    require(phase in ("before", "after") and phase not in STATE["snapshots"],
            "one_snapshot_per_epoch_phase")
    row = {"started": True, "returned": False, "profile": None, "equal_expected": None, "error": None}
    STATE["snapshots"][phase] = row
    before_io = dict(bio.IO)
    try:
        observed = build_profile.snapshot(deadline)
        row.update(returned=True, profile=observed, equal_expected=observed == expected)
        require(row["equal_expected"], "current_host_runtime_epoch_" + phase)
        check_time(deadline)
    except BaseException as exc:
        row["error"] = {"phase": phase, "type": type(exc).__name__, "message": str(exc)}
        STATE["first_error"] = STATE["first_error"] or row["error"]
        raise
    finally:
        row["IO"] = {k: bio.IO[k] - before_io[k] for k in before_io}
