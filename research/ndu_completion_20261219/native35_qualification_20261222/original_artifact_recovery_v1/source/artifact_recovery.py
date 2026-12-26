"""Fixed Native29 artifact recovery facts; no build, copy, deletion, or test dispatch here."""
from pathlib import Path
from hashlib import sha256
import os
import stat
import byte_inputs as bio
from byte_inputs import require, check_time
import native35_tests as original

ROOT = Path("/home/qian-qi/.cache/ndu-native35-qualification-282018167c22-v1")
UNIT = ROOT / "unit29_v5"
FAILED = ROOT / "cli6_v7"
TMP = UNIT / "tmp"
EXPECTED = {
    "codex-hepta-infer-core": {
        "path": "/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v6/target_v1/x86_64-unknown-linux-gnu/ci-test/deps/codex_hepta_infer_core-2bf027ef2bfe15a2",
        "pin": {
            "bytes": 6977848,
            "sha256": "ecddacc570fadb5c91558777dc81a6457fe21b287553bb30ebad2f0d4c8ec016"
        }
    },
    "codex-hepta-infer-worker-host": {
        "path": "/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v6/target_v1/x86_64-unknown-linux-gnu/ci-test/deps/codex_hepta_infer_worker_host-cbbaf184d36f8d3c",
        "pin": {
            "bytes": 482243800,
            "sha256": "8664a4ef064e102e1b4a9dc876e7ada387fac60f5ee81264ddeee6967c1bbd99"
        }
    },
    "codex-hepta-ndu": {
        "path": "/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v6/target_v1/x86_64-unknown-linux-gnu/ci-test/deps/codex_hepta_ndu-ce0a5eeb1c5ae47f",
        "pin": {
            "bytes": 7508864,
            "sha256": "0183da1a173e437bcd7849ae1c552ce7c41d7dd010d7a7606298c4686ba183e3"
        }
    }
}
UNIT_FILES = [
    "COMPILER_AFTER.json",
    "COMPILER_BEFORE.json",
    "RESULT.json",
    "SOURCE_TREE.json",
    "commands/compile_native35_three_lib_tests.argv.json",
    "commands/compile_native35_three_lib_tests.receipt.json",
    "commands/compile_native35_three_lib_tests.stderr.bin",
    "commands/compile_native35_three_lib_tests.stdin.bin",
    "commands/compile_native35_three_lib_tests.stdout.bin",
    "commands/infer_core4_list.argv.json",
    "commands/infer_core4_list.receipt.json",
    "commands/infer_core4_list.stderr.bin",
    "commands/infer_core4_list.stdin.bin",
    "commands/infer_core4_list.stdout.bin",
    "commands/infer_core4_run.argv.json",
    "commands/infer_core4_run.receipt.json",
    "commands/infer_core4_run.stderr.bin",
    "commands/infer_core4_run.stdin.bin",
    "commands/infer_core4_run.stdout.bin",
    "commands/ndu_continuation8_list.argv.json",
    "commands/ndu_continuation8_list.receipt.json",
    "commands/ndu_continuation8_list.stderr.bin",
    "commands/ndu_continuation8_list.stdin.bin",
    "commands/ndu_continuation8_list.stdout.bin",
    "commands/ndu_continuation8_run.argv.json",
    "commands/ndu_continuation8_run.receipt.json",
    "commands/ndu_continuation8_run.stderr.bin",
    "commands/ndu_continuation8_run.stdin.bin",
    "commands/ndu_continuation8_run.stdout.bin",
    "commands/worker_binding13_list.argv.json",
    "commands/worker_binding13_list.receipt.json",
    "commands/worker_binding13_list.stderr.bin",
    "commands/worker_binding13_list.stdin.bin",
    "commands/worker_binding13_list.stdout.bin",
    "commands/worker_binding13_run.argv.json",
    "commands/worker_binding13_run.receipt.json",
    "commands/worker_binding13_run.stderr.bin",
    "commands/worker_binding13_run.stdin.bin",
    "commands/worker_binding13_run.stdout.bin",
    "commands/worker_opt_in4_list.argv.json",
    "commands/worker_opt_in4_list.receipt.json",
    "commands/worker_opt_in4_list.stderr.bin",
    "commands/worker_opt_in4_list.stdin.bin",
    "commands/worker_opt_in4_list.stdout.bin",
    "commands/worker_opt_in4_run.argv.json",
    "commands/worker_opt_in4_run.receipt.json",
    "commands/worker_opt_in4_run.stderr.bin",
    "commands/worker_opt_in4_run.stdin.bin",
    "commands/worker_opt_in4_run.stdout.bin",
    "source_backup/S00"
]
UNIT_MANIFEST_PIN = {"bytes": 6759, "sha256": "75e0a4aba14579db9cea197100dc48989f265ee4936c31aa578567a54c7c2878"}
FAILED_RESULT_PIN = {"bytes": 1291488, "sha256": "1291da2b391c675aa54820ca12b1c4f2f9e22ccb748c3517bfa2500f0f71a6bc"}
FAILED_H = {"job_id": "1a2b0602144-d253-2bb46",
    "request_digest": "ac50ee4ea842247dc63e56bf5988c79b1c178021a563b855fc9a947d2ec4a400",
    "exit_code": 1, "complete": True, "durable": True, "terminal_confirmed": True,
    "stdout_eof": True, "stderr_eof": True}
SHORT_IDENTITIES = {
    "retained_cli6_v6_short_tmp": (66306, 47633450, 16832, 1000, 1000),
    "retained_cli6_v7_short_tmp": (66306, 47710550, 16832, 1000, 1000),
}
STATE = {"expected_artifacts": EXPECTED, "artifact_observations": {},
         "restored_by_original_bytes": False, "compiler_row_comparisons": {},
         "old_tmp": {"path": str(TMP), "identity": None, "observations": [],
                     "mkdir_calls": 0, "remove_calls": 0},
         "unit29_original_evidence": [], "retained_cli7": None}


def known_artifacts(artifacts):
    require(set(artifacts) == set(EXPECTED) == set(original.PACKAGES),
            "exact_three_saved_native29_artifacts")
    for name, expected in EXPECTED.items():
        require({k: artifacts[name][k] for k in ("path", "pin")} == expected,
                "fixed_original_native29_artifact_pin")


def retained_failure(failed, unit, profile, authorization):
    known_artifacts(unit["artifacts"])
    require(failed["schema"] == "hepta.native35.stage.v1" and failed["stage"] == "cli6" and
            failed["passed"] is False and failed["passed_cases"] == 0 and
            failed["Cargo_calls"] == failed["actual_owner_attempts"] == 0 and
            failed["commands"] == [] and failed["cleanup_errors"] == failed["python_cleanup"] == [] and
            failed["source_before"] == failed["source_after"] and
            failed["inputs_before"] == failed["inputs_after"] and failed["tree_after_complete"] is True and
            failed["unit29_parent"] == authorization and failed["artifacts"] == unit["artifacts"] and
            failed["phases"] == {"admission": "completed", "install": "not_run",
                                 "compile": "not_run", "tests": "incomplete"},
            "retained_cli7_zero_commands_missing_artifact_failure")
    first_path = EXPECTED["codex-hepta-infer-core"]["path"]
    error = {"type": "FileNotFoundError",
             "message": "[Errno 2] No such file or directory: '" + first_path + "'"}
    require(failed["first_error"] == failed["tests"]["first_error"] == error,
            "retained_cli7_exact_first_missing_artifact")
    tests = failed["tests"]
    require(tests["passed"] is False and tests["passed_cases"] == 0 and
            tests["artifact_before"] == tests["artifact_after"] == {} and
            tests["CLI_before"] is tests["CLI_after"] is None and
            [row["artifact"] for row in tests["after_errors"]] == list(EXPECTED),
            "retained_cli7_no_inventory_or_case_started")
    for row in tests["after_errors"]:
        require(row == {"artifact": row["artifact"], "type": "FileNotFoundError",
                "message": "[Errno 2] No such file or directory: '" +
                           EXPECTED[row["artifact"]]["path"] + "'"},
                "retained_cli7_three_exact_missing_paths")
    for group in tests["groups"].values():
        require(group["list_status"] == group["run_status"] == "not_run" and
                group["listed_names"] == group["actual_names"] == group["passed_names"] == [] and
                all(state == "not_run" for state in group["cases"].values()),
                "retained_cli7_all_case_states_not_run")
    require(len(failed["cache_snapshots"]) == 2 and
            failed["cache_snapshots"][0] == failed["cache_snapshots"][1] and
            all(row["complete"] is True and row["bytes"] == 343508292 and len(row["files"]) == 2268
                for row in failed["cache_snapshots"]),
            "retained_cli7_complete_equal_cache")
    expected_profile = {"bytes": 64682,
        "sha256": "76838ac4a887583ed26d785d22e16ccd753a23a59ba40fd8c6b860de63116ee4"}
    require(failed["compiler_snapshots"] == {"before": expected_profile, "after": expected_profile},
            "retained_cli7_same_compiler_profile_pins")
    short = failed["short_tmp"]
    require(short["path"] == "/home/qian-qi/.cache/n35c6-282018167c22-v2" and short["created"] is True and
            short["identity"] == list(SHORT_IDENTITIES["retained_cli6_v7_short_tmp"]) and
            [row["label"] for row in short["observations"]] == ["created_empty", "final_empty"] and
            all(row["complete"] is True and row["remaining_entries"] == [] and row["first_error"] is None
                for row in short["observations"]), "retained_cli7_original_short_root")
    STATE["retained_cli7"] = {"result": FAILED_RESULT_PIN, "H": FAILED_H,
        "all_three_missing_at_that_run": True, "current_artifact_presence_not_inferred": True,
        "old_failure_changed": False}


def bind_unit_files(manifest, evidence, before_raw):
    require(set(manifest["files"]) == set(UNIT_FILES) and len(UNIT_FILES) == 50 and
            sum(row["bytes"] for row in manifest["files"].values()) == 5687093,
            "complete_original_fifty_unit29_output_files")
    for name in UNIT_FILES:
        path, pin = UNIT / name, manifest["files"][name]
        require(not path.is_relative_to(TMP) and path.is_relative_to(UNIT),
                "only_original_unit29_evidence_not_tmp")
        if str(path) in before_raw:
            raw = before_raw[str(path)]
            require({"bytes": len(raw), "sha256": sha256(raw).hexdigest()} == pin,
                    "same_already_read_unit29_original")
        else:
            evidence(path, pin)
        STATE["unit29_original_evidence"].append({"relative": name, "pin": pin})


def observe_tmp(label, deadline):
    check_time(deadline)
    state = STATE["old_tmp"]
    require(label == ("before_compile" if not state["observations"] else "after_compile") and
            len(state["observations"]) < 2, "two_original_tmp_observations")
    row = {"label": label, "complete": False, "entries": [], "first_error": None}
    state["observations"].append(row)
    try:
        before = TMP.lstat()
        identity = [before.st_dev, before.st_ino, before.st_mode, before.st_uid, before.st_gid]
        require(TMP.resolve(strict=True) == TMP and stat.S_ISDIR(before.st_mode) and
                stat.S_IMODE(before.st_mode) == 0o700 and
                before.st_uid == os.getuid() == os.geteuid() == 1000 and before.st_gid == os.getegid(),
                "existing_original_unit29_tmp_owned_0700")
        if state["identity"] is None:
            state["identity"] = identity
        require(state["identity"] == identity, "same_original_unit29_tmp_identity")
        row["metadata_before"] = list(bio.stamp(before))
        scan, primary = os.scandir(TMP), None
        try:
            for entry in scan:
                check_time(deadline)
                require(len(row["entries"]) < 128, "original_tmp_entry_observation_cap")
                row["entries"].append(entry.name)
        except BaseException as exc:
            primary = exc
            raise
        finally:
            bio.close_one(scan, primary)
        after = TMP.lstat()
        row["metadata_after"] = list(bio.stamp(after))
        require(row["metadata_after"] == row["metadata_before"] and not row["entries"],
                "original_tmp_stable_and_completely_empty")
        row["complete"] = True
    except BaseException as exc:
        row["first_error"] = {"type": type(exc).__name__, "message": str(exc)}
        raise
    return row


def observe_artifacts(label, artifacts, tree, target, deadline, allow_absent):
    known_artifacts(artifacts)
    require(label not in STATE["artifact_observations"] and label in ("before", "after"),
            "two_fixed_artifact_observations")
    rows, errors = {}, []
    STATE["artifact_observations"][label] = rows
    for name, artifact in artifacts.items():
        check_time(deadline)
        path = Path(artifact["path"])
        row = {"path": str(path), "expected": artifact["pin"], "present": None,
               "actual": None, "matches": False, "error": None}
        rows[name] = row
        try:
            require(path.parent.resolve(strict=True) == path.parent and path.parent.is_dir(),
                    "existing_fixed_artifact_parent")
            try:
                path.lstat()
            except FileNotFoundError as exc:
                if not allow_absent:
                    raise
                row["present"] = False
                row["error"] = {"type": type(exc).__name__, "message": str(exc)}
                continue
            row["present"] = True
            row["actual"] = original._artifact(artifact, name, tree, target, deadline)
            row["matches"] = True
        except BaseException as exc:
            row["error"] = {"type": type(exc).__name__, "message": str(exc)}
            errors.append(row["error"])
    if errors:
        raise RuntimeError("fixed_original_artifact_observation_failed:" + errors[0]["message"])
    return rows


def match_compiled(actual, expected):
    known_artifacts(expected)
    require(set(actual) == set(expected), "same_three_compiled_recovery_packages")
    for name in expected:
        new, old = actual[name], expected[name]
        row = {"path_equal": new["path"] == old["path"], "pin_equal": new["pin"] == old["pin"],
               "compiler_row_equal_except_fresh": False,
               "old_fresh": old["compiler_artifact"].get("fresh"),
               "actual_fresh": new["compiler_artifact"].get("fresh")}
        STATE["compiler_row_comparisons"][name] = row
        left, right = dict(new["compiler_artifact"]), dict(old["compiler_artifact"])
        require(type(left.pop("fresh")) is bool and type(right.pop("fresh")) is bool,
                "actual_Cargo_fresh_flags_recorded")
        row["compiler_row_equal_except_fresh"] = left == right
        require(row["path_equal"] and row["pin_equal"] and row["compiler_row_equal_except_fresh"],
                "three_original_native29_bytes_and_compiler_contract")
    STATE["restored_by_original_bytes"] = True
