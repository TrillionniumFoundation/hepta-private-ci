"""Warm use of exact v6 generated state; original source/evidence stay read-only."""
from pathlib import Path
from hashlib import sha256
import json
import os
import stat
import byte_inputs as bio
from byte_inputs import require, check_time, read_file, raw_file, pinned_json, tree_identities, stamp
import worker_inputs as inputs
import worker_cache_reuse as retained
import compile_resources

PREVIOUS = Path("/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v6")
PREVIOUS_OUTPUT = PREVIOUS / "validation_run_v1"
ACTIVE_TARGET = PREVIOUS / "target_v1"
ACTIVE_CACHE = PREVIOUS / "dependency_run_v1/cargo_home"
RESULT_PIN = {"bytes": 4019941, "sha256": "6072960c53356779ad19a3db1379f817b5a4015b69d5d567022899f0c7a47e24"}
MANIFEST_PIN = {"bytes": 1629, "sha256": "b695dc2ecf0510827ab653a67c5aa4b538bd21175dfd7e9b743066da32f1ea63"}
FREEZE_PIN = {"bytes": 16192, "sha256": "bab9f0ca809dd0ebe525e5a8983ffb0edf212450c29c5b3149d331a9373b6bbd"}
ORIGINAL_H = {"job_id": "1a2acd38444-d253-25d05",
    "request_digest": "7c8cf3e885fd28a5f9a7004459e9b7265400fe826779c5064f8d0425365e5e51",
    "exit_code": 1, "complete": True, "durable": True, "terminal_confirmed": True,
    "stdout_eof": True, "stderr_eof": True, "timed_out": False, "cancelled": False}
STATE = {"schema": "ndu.worker.v7.warm-state.v1", "before_complete": False,
    "after_complete": False, "active_generated_root": str(PREVIOUS),
    "active_target": str(ACTIVE_TARGET), "active_cache": str(ACTIVE_CACHE),
    "historical_v6_passed": False, "historical_group_absent": False,
    "new_cache_copies": 0, "new_source_tree_copies": 0, "new_GETs": 0,
    "source_pins_before": None, "source_pins_after": None,
    "protected_before": None, "protected_after_equal": None,
    "retained_input_passes": [], "first_error": None, "IO": []}
PINS = None
EXPECTED = None


def fixed_sources(pins, deadline):
    actual = {}
    require(len(pins) == 100, "v6_complete_source_pin_map")
    for path, pin in pins.items():
        require(set(pin) == {"bytes", "sha256"} and Path(path).is_absolute(),
                "v6_fixed_source_record")
        found, _, _ = read_file(Path(path), deadline, pin["bytes"])
        require(found == pin, "v6_original_source_bytes:" + path)
        actual[path] = found
    return actual


def retained_inputs(deadline):
    manifest = retained.old_metadata(deadline)
    pairs = {r["primary"]: r["alias"] for r in
        json.loads(raw_file(bio.SOURCE / "CACHE_LINK_PAIRS.json", deadline))["pairs"]}
    row = {"complete": False, "active": None, "files": {}, "bytes": 0}
    require(len(STATE["retained_input_passes"]) < 2, "two_readonly_original_input_passes")
    STATE["retained_input_passes"].append(row)
    prior = None if len(STATE["retained_input_passes"]) == 1 else STATE["retained_input_passes"][0]
    require(prior is None or prior["complete"], "retained_first_pass_complete")
    for relative, pin in manifest["files"].items():
        row["active"] = relative
        identity = retained.source_member(relative, pin, pairs, deadline,
            remaining=384 * 1024 ** 2 - row["bytes"])
        if prior is not None:
            require(identity == prior["files"][relative], "retained_inputs_same_run_identity")
        row["files"][relative] = identity
        row["bytes"] += pin["bytes"]
    require(len(row["files"]) == 2268 and row["bytes"] == 343508292,
            "retained_complete_original_2268")
    row.update(complete=True, active=None)


def protected_snapshot(expected_pins, deadline):
    # Only these two generated trees may change. Checkout is independently exact-hashed.
    excluded = {"checkout_v1", "target_v1", "dependency_run_v1/cargo_home"}
    row = {"complete": False, "files": {}, "directories": {}, "bytes": 0}
    require(PREVIOUS.resolve(strict=True) == PREVIOUS, "canonical_previous_root")
    def walk_error(exc):
        raise exc

    for directory, dirs, files in os.walk(PREVIOUS, followlinks=False, onerror=walk_error):
        check_time(deadline)
        directory = Path(directory)
        rel_dir = directory.relative_to(PREVIOUS).as_posix()
        require(directory.resolve(strict=True) == directory and
                len(directory.relative_to(PREVIOUS).parts) <= 64,
                "protected_directory_canonical_depth")
        before = directory.lstat()
        require(stat.S_ISDIR(before.st_mode) and len(row["directories"]) < 1024,
                "protected_directory_type_count")
        row["directories"][rel_dir] = list(stamp(before))
        for name in list(dirs):
            path = directory / name
            rel = path.relative_to(PREVIOUS).as_posix()
            require(not path.is_symlink(), "protected_no_directory_link")
            if rel in excluded:
                require(path.resolve(strict=True) == path and path.is_dir(),
                        "canonical_existing_warm_subtree")
                dirs.remove(name)
        dirs.sort()
        for name in sorted(files):
            check_time(deadline)
            path = directory / name
            rel = path.relative_to(PREVIOUS).as_posix()
            require(rel in expected_pins and len(row["files"]) < 512,
                    "fixed_protected_member_only:" + rel)
            pin = expected_pins[rel]
            require(pin["bytes"] <= 64 * 1024 ** 2 - row["bytes"],
                    "protected_read_reservation")
            actual, _, identity = read_file(path, deadline,
                min(pin["bytes"], 32 * 1024 ** 2, 64 * 1024 ** 2 - row["bytes"]))
            require(actual == pin, "unchanged_v6_protected_bytes:" + rel)
            row["files"][rel] = {"pin": actual, "metadata": identity}
            row["bytes"] += actual["bytes"]
        require(stamp(before) == stamp(directory.lstat()), "stable_protected_directory")
    require(set(row["files"]) == set(expected_pins), "complete_protected_inventory")
    row["complete"] = True
    return row


def admit(authority, prior, deadline):
    global PINS, EXPECTED
    before_io = dict(bio.IO)
    inputs.INPUTS["warm_state"] = STATE
    try:
        require(authority["warm_parent_H"] == ORIGINAL_H and
                authority["warm_parent_result"] == RESULT_PIN and
                authority["warm_parent_manifest"] == MANIFEST_PIN and
                authority["warm_parent_freeze"] == FREEZE_PIN,
                "exact_failed_v6_warm_authority")
        require(inputs.TREE == PREVIOUS / "checkout_v1" and inputs.CACHE == ACTIVE_CACHE and
                inputs.OUTPUT.is_relative_to(inputs.RUN_ROOT) and
                inputs.RUN_ROOT != PREVIOUS, "unchanged_canonical_build_and_new_output")
        failed = pinned_json(PREVIOUS_OUTPUT / "RESULT.json", RESULT_PIN, deadline)
        manifest = pinned_json(PREVIOUS_OUTPUT / "OUTPUT_MANIFEST.json", MANIFEST_PIN, deadline)
        require(failed["schema"] == "ndu.worker.joint-original17-audio23.v6" and
                failed["passed"] is False and failed["passed_cases"] == 6 and
                failed["source_freeze_sha256"] == FREEZE_PIN["sha256"] and
                failed["source_before"] == failed["source_after"] and
                failed["first_error"] == {"type": "RuntimeError", "message": "actual_expected_exit"} and
                failed["cleanup_errors"] == [{"phase": "disk", "type": "RuntimeError",
                    "message": "retained_failed_root_unchanged"}] and
                failed["phases"] == dict(admission="completed", copy="completed",
                    profile="completed", compile="incomplete", borrow="not_run",
                    runtime="not_run", memory="not_run", audio="not_run"),
                "v6_failure_preserved_not_upgraded")
        require(len(failed["commands"]) == 2 and
                failed["commands"][1]["name"] == "compile_real_worker_host",
                "v6_actual_compile_attempt")
        receipt = failed["commands"][1]["receipt"]
        require(receipt["returncode"] == -9 and receipt["passed"] is False and
                receipt["wait_returned"] is True and receipt["waitpid_ECHILD"] is True and
                receipt["process_group_absent"] is False and
                receipt["eof"] == {"stdout": True, "stderr": True} and
                receipt["first_error"] == {"type": "RuntimeError",
                    "message": "retained_failed_root_unchanged"},
                "v6_owned_failure_not_group_absence")
        STATE["source_pins_before"] = fixed_sources(failed["source_after"], deadline)
        require(STATE["source_pins_before"][str(PREVIOUS / "source_v1/SOURCE_FREEZE.json")] ==
                FREEZE_PIN, "same_original_v6_freeze")
        PINS = {str(Path(path).relative_to(PREVIOUS)): pin
                for path, pin in failed["source_after"].items()
                if Path(path).is_relative_to(PREVIOUS)}
        require(set(manifest) == {"files"} and len(manifest["files"]) == 12,
                "v6_complete_output_manifest")
        for rel, pin in manifest["files"].items():
            bio.safe_relative(rel)
            PINS["validation_run_v1/" + rel] = pin
        PINS["validation_run_v1/OUTPUT_MANIFEST.json"] = MANIFEST_PIN
        late_path = PREVIOUS_OUTPUT / "FINALIZATION_FAILED.json"
        late_pin, late_raw, _ = read_file(late_path, deadline, 4096, keep=True)
        require(json.loads(late_raw) == {"passed": False, "prior_result_preserved": True,
            "first_error": failed["first_error"], "late_error":
            {"type": "RuntimeError", "message": "retained_failed_root_unchanged"}},
            "preserved_actual_late_failure_body")
        PINS["validation_run_v1/FINALIZATION_FAILED.json"] = late_pin
        # The late file and transport are first pinned here; no fabricated historical hash.
        auth_pin, auth_raw, _ = read_file(PREVIOUS / "transport_v1/BUILD_AUTH.json", deadline, 65536, keep=True)
        old_auth = json.loads(auth_raw)
        require(old_auth["schema"] == "ndu.worker.build.authorization.v6" and
                old_auth["source_freeze_sha256"] == FREEZE_PIN["sha256"],
                "v6_retained_transport_source_binding")
        PINS["transport_v1/BUILD_AUTH.json"] = auth_pin
        cache_pin = failed["inputs"]["cache_reuse_manifest_pin"]
        cache = pinned_json(inputs.DEPS / "CACHE_MANIFEST.json", cache_pin, deadline)
        require(cache["schema"] == "ndu.worker.reused-cache-files.v1" and
                cache["cache_root"] == str(ACTIVE_CACHE) and len(cache["files"]) == 2268 and
                sum(v["bytes"] for v in cache["files"].values()) == 343508292 and
                cache["files"] == {k:v["pin"] for k,v in failed["new_cache_checks"][1]["files"].items()},
                "exact_v6_warm_cache_content_inputs")
        PINS["dependency_run_v1/CACHE_MANIFEST.json"] = cache_pin
        inputs.INPUTS["cache_reuse_manifest_pin"] = cache_pin
        EXPECTED = pinned_json(PREVIOUS_OUTPUT / "PATCHED_TREE_MANIFEST.json",
            manifest["files"]["PATCHED_TREE_MANIFEST.json"], deadline)
        require(len(EXPECTED) == 10460 and sum(v["bytes"] for v in EXPECTED.values()) == 110331776,
                "same_10460_source_tree")
        EXPECTED = compile_resources.compose(prior, EXPECTED, deadline)
        tree_identities(inputs.TREE, EXPECTED, deadline)
        for directory in inputs.TREE.parents:
            for suffix in (".cargo/config", ".cargo/config.toml"):
                require(not os.path.lexists(directory / suffix),
                        "warm_checkout_ancestor_config_absent")
        retained_inputs(deadline)
        STATE["protected_before"] = protected_snapshot(PINS, deadline)
        STATE["before_complete"] = True
        return cache, EXPECTED
    except BaseException as exc:
        STATE["first_error"] = {"type": type(exc).__name__, "message": str(exc)}
        raise
    finally:
        STATE["IO"].append({k:bio.IO[k]-before_io[k] for k in before_io})


def after(deadline):
    before_io = dict(bio.IO)
    try:
        require(STATE["before_complete"] and PINS is not None, "warm_before_complete")
        STATE["source_pins_after"] = fixed_sources(STATE["source_pins_before"], deadline)
        retained_inputs(deadline)
        current = protected_snapshot(PINS, deadline)
        require(current == STATE["protected_before"], "all_v6_protected_first_last_equal")
        STATE.update(after_complete=True, protected_after_equal=True)
    except BaseException as exc:
        STATE["first_error"] = STATE["first_error"] or {"type": type(exc).__name__, "message": str(exc)}
        raise
    finally:
        STATE["IO"].append({k:bio.IO[k]-before_io[k] for k in before_io})
