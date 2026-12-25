"""Copy the exact closed v1 cache inputs to a new owned Cargo home; zero network."""
from hashlib import sha256
from pathlib import Path
import json
import os
from byte_inputs import (SOURCE, IO, require, check_time, stamp, read_file, raw_file,
                         file_identity, pinned_json, safe_relative, close_one)
import worker_inputs as inputs

OLD_ROOT = Path("/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v1")
OLD_DEPS = OLD_ROOT / "dependency_run_v1"
OLD_CACHE = OLD_DEPS / "cargo_home"
OLD_AUTH = OLD_ROOT / "transport_v1/BUILD_AUTH.json"
AUTH_PIN = {"bytes": 658, "sha256": "61ec87aca05b7301e5fa8c95db8b3b8fe6b11dc2637463b6be0a26135b18f524"}
RESULT_PIN = {"bytes": 3767560, "sha256": "f67d5e09f3954d63ede5c87b617fcca673fb52f532ae9c01ef9071d36eb663cf"}
MANIFEST_PIN = {"bytes": 378211, "sha256": "d762324f374a96e8388cac45540c7e2ce79ec11e7de7a0d16f657a33139c50c1"}
FREEZE_PIN = {"bytes": 7030, "sha256": "2406b6a6d89381e1f4e5ee899ecc146fb8928552263b152f399abbfc18614070"}
FAILURE_PIN = {"bytes": 3595166, "sha256": "9713d92e81c4bc94186132f8a41de343962dc4daf0f965e65a8229481efbbcbc"}
ORIGINAL_H = {"job_id": "1a2abd2ccb1-d253-23a86",
    "request_digest": "2b8b737e545706a24ebaea8ffd28da3b9f0b2c24d902dca4b71ff46c09588ae5",
    "exit_code": 0, "complete": True, "durable": True, "terminal_confirmed": True,
    "stdout_eof": True, "stderr_eof": True, "timed_out": False, "cancelled": False}
STATE = {"schema": "ndu.worker.closed-cache-readonly-copy.v1", "copy_complete": False,
    "source_after_complete": False, "active": None, "copied_files": 0, "payload_bytes": 0,
    "source_metadata": {}, "first_error": None, "IO_delta": None, "new_GETs": 0}


def old_metadata(deadline):
    authority = pinned_json(OLD_AUTH, AUTH_PIN, deadline)
    require(authority["schema"] == "ndu.worker.build.authorization.v1" and
            authority["source_freeze_sha256"] == FREEZE_PIN["sha256"] and
            authority["dependency_result"] == RESULT_PIN and
            authority["dependency_H"] == ORIGINAL_H, "original_actual_dependency_authority")
    inputs.closed_h(authority["dependency_H"])
    result = pinned_json(OLD_DEPS / "RESULT.json", RESULT_PIN, deadline)
    require(result["schema"] == "ndu.worker.dependency-copy.v1" and
            result["passed"] is True and result["first_error"] is None and
            result["cleanup_errors"] == [] and
            result["source_before"] == result["source_after"] and
            result["source_freeze_sha256"] == FREEZE_PIN["sha256"] and
            result["cache_root"] == str(OLD_CACHE) and result["cache_manifest"] == MANIFEST_PIN and
            result["registry_packages"] == 1087 and result["copied_files"] == 2268 and
            result["model_calls"] == result["compiler_calls"] == 0 and
            result["lock_sha256"] == "71937635d074a715049bac1a4bbbfd042423414f91c2652e0d758849739dd756",
            "original_complete_2268_cache_inputs")
    require(not os.path.lexists(OLD_DEPS / "FINALIZATION_FAILED.json"), "old_dependency_no_late_failure")
    require(file_identity(OLD_ROOT / "source_v1/SOURCE_FREEZE.json", deadline) == FREEZE_PIN,
            "original_dependency_freeze_preserved")
    manifest = pinned_json(OLD_DEPS / "CACHE_MANIFEST.json", MANIFEST_PIN, deadline)
    plan_raw = raw_file(SOURCE / "DEPENDENCY_PLAN.json", deadline)
    plan = json.loads(plan_raw)
    require(manifest["schema"] == "ndu.worker.fixed-cache-files.v1" and
            manifest["cache_root"] == str(OLD_CACHE) and
            manifest["plan_sha256"] == sha256(plan_raw).hexdigest() and
            set(manifest["files"]) == set(plan["copied_files"]) and
            len(manifest["files"]) == 2268 and
            sum(r["bytes"] for r in manifest["files"].values()) == 343508292,
            "same_complete_manifest_and_locked_plan")
    for relative, pin in manifest["files"].items():
        safe_relative(relative)
        wanted = plan["copied_files"][relative]
        require(type(pin["bytes"]) is int and 0 <= pin["bytes"] <= 64 * 1024 ** 2 and
                pin["sha256"] == wanted["sha256"] and
                (wanted.get("bytes") is None or wanted["bytes"] == pin["bytes"]),
                "original_complete_cache_member_pin")
    failure = pinned_json(OLD_ROOT / "validation_run_v1/RESULT.json", FAILURE_PIN, deadline)
    require(failure["schema"] == "ndu.worker.observed-path-real-eight.v1" and
            failure["passed"] is False and failure["passed_cases"] == 0 and
            failure["source_freeze_sha256"] == FREEZE_PIN["sha256"] and
            failure["first_error"] == {"type": "RuntimeError", "message": "actual_expected_exit"} and
            len(failure["commands"]) == 1 and
            failure["commands"][0]["name"] == "compile_real_worker_host" and
            failure["commands"][0]["receipt"]["returncode"] == -9 and
            failure["commands"][0]["receipt"]["first_error"] ==
                {"type": "RuntimeError", "message": "aggregate_old_assets_plus_new_root_2GiB"} and
            failure["commands"][0]["receipt"]["process_group_absent"] is False and
            failure["phases"]["borrow"] == failure["phases"]["runtime"] == "not_run",
            "original_failed_build_preserved_not_closed")
    inputs.INPUTS["old_dependency"] = {"authority": AUTH_PIN, "result": RESULT_PIN,
        "manifest": MANIFEST_PIN, "source_freeze": FREEZE_PIN, "actual_H": ORIGINAL_H,
        "failed_build_result": FAILURE_PIN, "historical_process_group_absent": False}
    return manifest


def source_member(relative, pin, pairs, deadline, dest=None, remaining=384 * 1024 ** 2):
    path = OLD_CACHE / relative
    st = path.lstat()
    single = st.st_nlink == 1
    if not single:
        require(relative in pairs and st.st_nlink == 2, "only_fixed_old_pack_alias")
        alias = OLD_CACHE / pairs[relative]
        require(alias.resolve(strict=True) == alias and stamp(alias.lstat()) == stamp(st),
                "old_pack_two_exact_names")
        require(read_file(alias, deadline, pin["bytes"], single=False)[0] == pin,
                "old_pack_alias_full_bytes")
    actual, _, identity = read_file(path, deadline,
        min(pin["bytes"], 64 * 1024 ** 2, remaining), dest=dest, single=single)
    require(actual == pin, "original_input_full_bytes:" + relative)
    return identity


def prepare(authority, deadline):
    require(authority["dependency_H"] == ORIGINAL_H and
            authority["dependency_result"] == RESULT_PIN and
            authority["dependency_manifest"] == MANIFEST_PIN and
            authority["old_failed_result"] == FAILURE_PIN, "successor_exact_retained_inputs")
    require(inputs.RUN_ROOT != OLD_ROOT and inputs.CACHE != OLD_CACHE, "new_cache_only")
    before = dict(IO)
    inputs.INPUTS["dependency_reuse"] = STATE
    try:
        manifest = old_metadata(deadline)
        pairs = {r["primary"]: r["alias"] for r in
                 json.loads(raw_file(SOURCE / "CACHE_LINK_PAIRS.json", deadline))["pairs"]}
        inputs.DEPS.mkdir(mode=0o700)
        inputs.CACHE.mkdir(mode=0o700)
        for relative, pin in manifest["files"].items():
            check_time(deadline)
            STATE["active"] = relative
            remaining = 384 * 1024 ** 2 - STATE["payload_bytes"]
            require(pin["bytes"] <= remaining, "reused_input_copy_payload_reservation")
            dest = inputs.CACHE / relative
            dest.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            require(dest.parent.resolve(strict=True) == dest.parent, "new_copy_parent_canonical")
            stream, primary = dest.open("xb"), None
            try:
                identity = source_member(relative, pin, pairs, deadline, stream, remaining)
                stream.flush()
                os.fsync(stream.fileno())
            except BaseException as exc:
                primary = exc
                raise
            finally:
                close_one(stream, primary)
            STATE["source_metadata"][relative] = identity
            STATE["copied_files"] += 1
            STATE["payload_bytes"] += pin["bytes"]
        require(STATE["copied_files"] == 2268 and STATE["payload_bytes"] == 343508292,
                "complete_original_inputs_copied")
        new_manifest = {"schema": "ndu.worker.reused-cache-files.v1",
            "cache_root": str(inputs.CACHE), "files": manifest["files"],
            "plan_sha256": manifest["plan_sha256"], "source_cache_root": str(OLD_CACHE),
            "original_manifest": MANIFEST_PIN, "original_result": RESULT_PIN,
            "original_dependency_H": ORIGINAL_H, "new_dependency_H": None}
        pin = inputs.metadata(inputs.DEPS / "CACHE_MANIFEST.json", new_manifest)
        require(pinned_json(inputs.DEPS / "CACHE_MANIFEST.json", pin, deadline) == new_manifest,
                "complete_reuse_manifest_readback")
        inputs.INPUTS["cache_reuse_manifest_pin"] = pin
        STATE.update(copy_complete=True, active=None)
        return new_manifest
    except BaseException as exc:
        STATE["first_error"] = {"type": type(exc).__name__, "message": str(exc)}
        raise
    finally:
        STATE["IO_delta"] = {k: IO[k] - before[k] for k in before}


def source_after(deadline):
    before = dict(IO)
    try:
        manifest = old_metadata(deadline)
        pairs = {r["primary"]: r["alias"] for r in
                 json.loads(raw_file(SOURCE / "CACHE_LINK_PAIRS.json", deadline))["pairs"]}
        require(STATE["copy_complete"], "readonly_copy_completed_before_second_pass")
        for relative, pin in manifest["files"].items():
            require(source_member(relative, pin, pairs, deadline) == STATE["source_metadata"][relative],
                    "original_cache_same_run_identity")
        STATE["source_after_complete"] = True
    finally:
        STATE["source_after_IO"] = {k: IO[k] - before[k] for k in before}
