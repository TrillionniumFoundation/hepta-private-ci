"""Fixed original inputs; v9 reads the canonical v6 checkout/cache without copying."""
from hashlib import sha256
from pathlib import Path
import json
import os
import stat
from byte_inputs import (ROOT, SOURCE, require, raw_file, read_file, file_identity,
                         tree_identities, pinned_json, write_new, exact_patch, safe_relative,
                         check_time, stamp, close_one)

BASE_TREE = ROOT / "checkout_v1"
RUN_ROOT = Path("/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v16")
WARM_ROOT = Path("/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v6")
TREE = WARM_ROOT / "checkout_v1"
OUTPUT = RUN_ROOT / "validation_run_v1"
DEPS = WARM_ROOT / "dependency_run_v1"
CACHE = DEPS / "cargo_home"
PRIOR = Path("/home/qian-qi/.cache/ndu-generation-owner-rust-build-282018167c22-v5/build_run_v1/RESULT.json")
PRIOR_PIN = {"bytes": 6025693, "sha256": "fd2e634383493b093d08a1d05bd1315740102445738d65adc7763eb1db2e2bdd"}
MAT = ROOT / "materialization_v1"
META_BYTES = 8 * 1024 ** 2
META_WRITTEN = 0
CACHE_PASSES = []
INPUTS = {}


def metadata(path, value):
    global META_WRITTEN
    raw = (json.dumps(value, sort_keys=True, separators=(",", ":")) + "\n").encode()
    require(len(raw) <= META_BYTES - META_WRITTEN, "cumulative_new_metadata_limit")
    META_WRITTEN += len(raw)
    write_new(path, raw)
    return {"bytes": len(raw), "sha256": sha256(raw).hexdigest()}


def closed_h(h):
    require(type(h.get("exit_code")) is int and h["exit_code"] == 0 and
            all(h.get(k) is True for k in
                ("complete", "durable", "terminal_confirmed", "stdout_eof", "stderr_eof")) and
            h.get("timed_out") is False and h.get("cancelled") is False and
            type(h.get("job_id")) is str and type(h.get("request_digest")) is str,
            "actual_closed_dependency_H")


def actual_parent(deadline):
    prior = pinned_json(PRIOR, PRIOR_PIN, deadline)
    INPUTS["prior_result"] = PRIOR_PIN
    require(prior["passed"] is True and prior["first_error"] is None and
            prior["source_tree_before"] == prior["source_tree_after"] and
            len(prior["source_tree_after"]) == 10453 and
            prior["source_before"] == prior["source_after"], "original_actual_v5_success")
    mat_pin = prior["lineage"]["materialization_result"]
    mat = pinned_json(MAT / "RESULT.json", mat_pin, deadline)
    require(mat["passed"] is True and mat["first_error"] is None and
            mat["tree_root"] == str(BASE_TREE), "actual_materialized_parent")
    compiler = pinned_json(MAT / "COMPILER_PROFILE.json", mat["artifacts"]["COMPILER_PROFILE.json"], deadline)
    cache = pinned_json(MAT / "CACHE_MANIFEST.json", mat["artifacts"]["CACHE_MANIFEST.json"], deadline)
    INPUTS["materialization_result"] = mat_pin
    INPUTS["materialization_artifacts"] = mat["artifacts"]
    return prior, compiler, cache


RETAINED_V2 = Path("/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v2")
V2_RESULT = {"bytes": 2387061, "sha256": "5c84ff5f4c263c86adeefa94fade375a83a1edf0143d6577ef50162a59268d48"}
V2_MANIFEST = {"bytes": 120, "sha256": "452494fa684efb28994aed96886d0586f40b150a9d9e754360f837eb2c0fee00"}
V2_H = {"job_id": "1a2ac34f445-d253-24746",
    "request_digest": "aaac638ca4187cc272f7b61e1f41f60b610225a04da198db6e7b56ea1ca83e3e",
    "exit_code": 1, "complete": True, "durable": True, "terminal_confirmed": True,
    "stdout_eof": True, "stderr_eof": True, "timed_out": False, "cancelled": False}


def retained_v2_failure(authority, deadline):
    require(authority["retained_v2_H"] == V2_H and
            authority["retained_v2_result"] == V2_RESULT and
            authority["retained_v2_manifest"] == V2_MANIFEST, "exact_closed_v2_failure_authority")
    manifest = pinned_json(RETAINED_V2 / "validation_run_v1/OUTPUT_MANIFEST.json", V2_MANIFEST, deadline)
    require(manifest == {"files": {"RESULT.json": V2_RESULT}}, "complete_original_v2_manifest")
    failure = pinned_json(RETAINED_V2 / "validation_run_v1/RESULT.json", V2_RESULT, deadline)
    require(failure["schema"] == "ndu.worker.observed-path-real-fourteen.v2" and
            failure["passed"] is False and failure["passed_cases"] == 0 and failure["commands"] == [] and
            failure["source_freeze_sha256"] == "67bf8fc153fdd6b19c6c012763c9181d961fcd3a3b931d350136a7ed93f40c38" and
            failure["source_before"] == failure["source_after"] and
            failure["phases"] == dict(admission="incomplete", copy="not_run", profile="not_run",
                compile="not_run", borrow="not_run", runtime="not_run") and
            failure["first_error"] == {"type": "PermissionError",
                "message": "[Errno 13] Permission denied: '/proc/2433/cwd'"},
            "original_v2_admission_failure_no_child")
    rows = failure["current_old_process_observations"]
    require(len(rows) == 1 and rows[0]["complete"] is False and
            rows[0]["historical_process_group_absent"] is False and
            rows[0]["readlink_attempts"] == 1 and rows[0]["readlink_returns"] == 0,
            "v2_incomplete_observation_preserved")
    return {"root": str(RETAINED_V2), "result": V2_RESULT, "manifest": V2_MANIFEST,
            "actual_H": V2_H, "actual_cases": 0, "historical_process_group_absent": False}


RETAINED_V3 = Path("/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v3")
V3_RESULT = {"bytes": 3964518, "sha256": "33fd97d51f869cb8e17cee2821135d2ef074c6fb4aeb85aa621b1bac714b5e02"}
V3_MANIFEST = {"bytes": 939, "sha256": "042ced77f9567024b6084ff4de1658b976bc288da39b6500b90fdd4ba9d98158"}
V3_H = {"job_id": "1a2ac571375-d253-24c04",
    "request_digest": "888518352c4862afc00cdde13bea87b591706176e89ee09f87e53cd6fce8f65e",
    "exit_code": 1, "complete": True, "durable": True, "terminal_confirmed": True,
    "stdout_eof": True, "stderr_eof": True, "timed_out": False, "cancelled": False}


def retained_v3_failure(authority, deadline):
    require(authority["retained_v3_H"] == V3_H and
            authority["retained_v3_result"] == V3_RESULT and
            authority["retained_v3_manifest"] == V3_MANIFEST, "exact_closed_v3_failure_authority")
    output = RETAINED_V3 / "validation_run_v1"
    manifest = pinned_json(output / "OUTPUT_MANIFEST.json", V3_MANIFEST, deadline)
    require(len(manifest["files"]) == 7 and manifest["files"]["RESULT.json"] == V3_RESULT,
            "complete_original_v3_manifest")
    failure = pinned_json(output / "RESULT.json", V3_RESULT, deadline)
    require(failure["schema"] == "ndu.worker.observed-path-real-seventeen.v3" and
            failure["passed"] is False and failure["passed_cases"] == 0 and
            failure["source_freeze_sha256"] == "db98d772304c66691b8b678cdf3216a407ee72df6570bc815e0898902c0b09e7" and
            failure["source_before"] == failure["source_after"] and
            failure["phases"] == dict(admission="completed", copy="completed", profile="incomplete",
                compile="not_run", borrow="not_run", runtime="not_run", memory="not_run") and
            failure["first_error"] == {"type": "RuntimeError", "message": "actual_expected_exit"} and
            failure["cleanup_errors"] == [] and failure["python_cleanup"] == [] and
            len(failure["commands"]) == 1, "original_v3_profile_failure_preserved")
    command = failure["commands"][0]
    name = "commands/six_explicit_profile_tests.receipt.json"
    receipt_pin = manifest["files"][name]
    receipt = pinned_json(output / name, receipt_pin, deadline)
    require(command["name"] == "six_explicit_profile_tests" and command["expected_exit"] == 0 and
            command["receipt_pin"] == receipt_pin and command["receipt"] == receipt and
            type(receipt["returncode"]) is int and receipt["returncode"] == 101 and
            all(receipt[k] is True for k in
                ("started", "wait_returned", "waitpid_ECHILD", "process_group_absent")) and
            receipt["eof"] == {"stdout": True, "stderr": True} and receipt["cleanup_error"] is None,
            "v3_single_closed_nonzero_profile_command")
    return {"root": str(RETAINED_V3), "result": V3_RESULT, "manifest": V3_MANIFEST,
            "receipt": receipt_pin, "actual_H": V3_H, "framework_completed_cases": 0,
            "profile_command_exit": 101, "v3_command_process_group_absent": True,
            "v1_historical_process_group_absent": False}


RETAINED_V4 = Path("/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v4")
V4_RESULT = {"bytes": 3969682, "sha256": "2f0fe412d6b4dbdf1f514a155cebb79870a2a79b6ef849326aaa72169dd271ec"}
V4_MANIFEST = {"bytes": 938, "sha256": "78f315f5558551e471235e11a8255b9dd71075fe57f8a2d3aaf53af2463635fd"}
V4_H = {"job_id": "1a2ac7d69b3-d253-25131",
    "request_digest": "00b58dd820a9a647639ff4b19d739b27572cd4be2dab3adab4908be160ae12b1",
    "exit_code": 1, "complete": True, "durable": True, "terminal_confirmed": True,
    "stdout_eof": True, "stderr_eof": True, "timed_out": False, "cancelled": False}


def retained_v4_failure(authority, deadline):
    require(authority["retained_v4_H"] == V4_H and
            authority["retained_v4_result"] == V4_RESULT and
            authority["retained_v4_manifest"] == V4_MANIFEST, "exact_closed_v4_failure_authority")
    output = RETAINED_V4 / "validation_run_v1"
    manifest = pinned_json(output / "OUTPUT_MANIFEST.json", V4_MANIFEST, deadline)
    require(len(manifest["files"]) == 7 and manifest["files"]["RESULT.json"] == V4_RESULT,
            "complete_original_v4_manifest")
    failure = pinned_json(output / "RESULT.json", V4_RESULT, deadline)
    require(failure["schema"] == "ndu.worker.observed-path-real-seventeen.v4" and
            failure["passed"] is False and failure["passed_cases"] == 0 and
            failure["source_freeze_sha256"] == "6c3bbd56b87bb4c709ef3563796ffb6fb899b30dfa4fa50f33bea1a6e42e4f34" and
            failure["source_before"] == failure["source_after"] and
            failure["phases"] == dict(admission="completed", copy="completed", profile="incomplete",
                compile="not_run", borrow="not_run", runtime="not_run", memory="not_run") and
            failure["first_error"] == {"type": "RuntimeError",
                "message": "returned_and_persisted_command_same"} and
            failure["cleanup_errors"] == [] and failure["python_cleanup"] == [] and
            len(failure["commands"]) == 1, "original_v4_receipt_comparison_failure_preserved")
    command = failure["commands"][0]
    name = "commands/six_explicit_profile_tests.receipt.json"
    receipt_pin = manifest["files"][name]
    receipt = pinned_json(output / name, receipt_pin, deadline)
    require(command["name"] == "six_explicit_profile_tests" and command["expected_exit"] == 0 and
            command["receipt_pin"] == receipt_pin and command["receipt"] == receipt and
            type(receipt["returncode"]) is int and receipt["returncode"] == 0 and
            all(receipt[k] is True for k in
                ("started", "passed", "wait_returned", "waitpid_ECHILD", "process_group_absent")) and
            receipt["eof"] == {"stdout": True, "stderr": True} and
            receipt["first_error"] is None and receipt["cleanup_error"] is None,
            "v4_single_successful_closed_profile_command_not_framework_success")
    for stream in ("stdout", "stderr"):
        name = "commands/six_explicit_profile_tests." + stream + ".bin"
        pin = manifest["files"][name]
        raw = raw_file(output / name, deadline, pin["bytes"])
        require({"bytes": len(raw), "sha256": sha256(raw).hexdigest()} == pin == command[stream + "_pin"] and
                receipt["observed_bytes"][stream] == pin["bytes"] and
                receipt["retained_log_bytes"][stream] == pin["bytes"] and
                receipt["observed_sha256"][stream] == pin["sha256"],
                "complete_original_v4_profile_stream")
    return {"root": str(RETAINED_V4), "result": V4_RESULT, "manifest": V4_MANIFEST,
            "receipt": receipt_pin, "actual_H": V4_H, "framework_completed_cases": 0,
            "native_profile_tests_passed": 6, "profile_command_exit": 0,
            "v4_command_process_group_absent": True, "v1_historical_process_group_absent": False}



RETAINED_V5 = Path("/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v5")
V5_RESULT = {"bytes": 3984772, "sha256": "9381775a103b30c8576080abdb1646613ebff1d05c15458927676a5bb8533703"}
V5_MANIFEST = {"bytes":1739,"sha256":"7280c20256aeff637ed0330b6216f271f2e092fbe7c32150f803bb28a065e0e8"}
V5_H = {"job_id":"1a2ac9afafe-d253-255a5","request_digest":"3a09aed7aa49b9487dcdd7d91bc6a04ae5ff2499b9250ee338d43d006c414180","exit_code":1,"complete":True,"durable":True,"terminal_confirmed":True,"stdout_eof":True,"stderr_eof":True,"timed_out":False,"cancelled":False}


def retained_v5_failure(authority, deadline):
    require(authority["retained_v5_H"] == V5_H and
            authority["retained_v5_result"] == V5_RESULT and
            authority["retained_v5_manifest"] == V5_MANIFEST, "exact_closed_v5_failure_authority")
    output = RETAINED_V5 / "validation_run_v1"
    manifest = pinned_json(output / "OUTPUT_MANIFEST.json", V5_MANIFEST, deadline)
    require(len(manifest["files"]) == 13 and manifest["files"]["RESULT.json"] == V5_RESULT,
            "complete_original_v5_manifest")
    failure = pinned_json(output / "RESULT.json", V5_RESULT, deadline)
    require(failure["schema"] == "ndu.worker.observed-path-real-seventeen.v5" and
            failure["passed"] is False and failure["passed_cases"] == 6 and
            failure["source_freeze_sha256"] == "64ab0bdc91db301295c0dd7aca8d32dae95ea2258f71ba9bb1e91e91749ccee9" and
            failure["source_before"] == failure["source_after"] and
            failure["phases"] == dict(admission="completed", copy="completed", profile="completed",
                compile="incomplete", borrow="not_run", runtime="not_run", memory="not_run") and
            failure["first_error"] == {"type":"RuntimeError","message":"owned_command_failed:compile_real_worker_host"} and
            failure["cleanup_errors"] == [] and failure["python_cleanup"] == [] and
            len(failure["commands"]) == 2, "original_v5_six_then_deadline_preserved")
    command = failure["commands"][1]
    require(command["name"] == "compile_real_worker_host" and command["complete"] is False and
            command["receipt"] is None and command["receipt_pin"] is None and
            command["validation_error"] == {"type":"RuntimeError","message":"absolute_deadline"},
            "v5_caller_could_not_read_receipt_before_deadline")
    name = "commands/compile_real_worker_host.receipt.json"
    receipt_pin = manifest["files"][name]
    receipt = pinned_json(output / name, receipt_pin, deadline)
    require(receipt["returncode"] == -9 and receipt["passed"] is False and
            receipt["first_error"] == {"type":"RuntimeError","message":"absolute_deadline"} and
            receipt["process_group_absent"] is False and
            all(receipt[k] is True for k in ("started","wait_returned","waitpid_ECHILD")) and
            receipt["eof"] == {"stdout":True,"stderr":True} and receipt["cleanup_error"] is None,
            "v5_actual_owner_failure_not_closed_group_absence")
    for stream in ("stdout","stderr"):
        name = "commands/compile_real_worker_host." + stream + ".bin"
        pin = manifest["files"][name]
        raw = raw_file(output / name, deadline, pin["bytes"])
        require({"bytes":len(raw),"sha256":sha256(raw).hexdigest()} == pin and
                receipt["observed_bytes"][stream] == receipt["retained_log_bytes"][stream] == pin["bytes"] and
                receipt["observed_sha256"][stream] == pin["sha256"], "v5_complete_compile_stream")
    return {"root":str(RETAINED_V5),"result":V5_RESULT,"manifest":V5_MANIFEST,
            "receipt":receipt_pin,"actual_H":V5_H,"framework_completed_cases":6,
            "worker_compile_passed":False,"v5_command_process_group_absent":False,
            "v1_historical_process_group_absent":False}



CADENCE_ROOT = Path("/home/qian-qi/.cache/ndu-worker-disk-cadence-282018167c22-v1")
CADENCE_FREEZE = {"bytes":632,"sha256":"c7168ea2fb2fd0f5ae2516bfe67aed7b3c8ba95aa1db3ae804f14159f51ecd3c"}
CADENCE_NAMES = ("D01_original_prescan_clock_stalls_large_pipe",
    "D02_completion_clock_drains_same_large_pipes",
    "D03_two_full_samples_have_ten_second_completion_gap",
    "D04_next_command_carries_sample_without_new_peak",
    "D05_actual_command_deadline_reaches_meter",
    "D06_invalid_carried_clock_rejects_before_child")


def cadence_qualification(authority, deadline):
    closed_h(authority["cadence_H"])
    require(all(type(authority[k]["bytes"]) is int and 0 < authority[k]["bytes"] <= 1024**2
                for k in ("cadence_result","cadence_manifest")), "cadence_metadata_extent")
    require(file_identity(CADENCE_ROOT / "source_v1/SOURCE_FREEZE.json", deadline) == CADENCE_FREEZE,
            "fixed_cadence_qualification_source")
    output = CADENCE_ROOT / "fixture_run_v1"
    manifest = pinned_json(output / "OUTPUT_MANIFEST.json", authority["cadence_manifest"], deadline)
    result = pinned_json(output / "RESULT.json", authority["cadence_result"], deadline)
    require(result["schema"] == "ndu.worker-disk-cadence-fixture.v1" and result["passed"] is True and
            result["first_error"] is None and result["cleanup_errors"] == [] and result["not_run"] == 0 and
            result["source_before_after_equal"] is True and result["python_before_after_equal"] is True and
            result["historical_v5_reclassified"] is False and
            [r["name"] for r in result["cases"]] == list(CADENCE_NAMES) and
            all(r["passed"] is True and r["status"] == "passed" for r in result["cases"]) and
            {k:result["work"][k] for k in ("owner_calls_started","owner_calls_returned","actual_child_starts")} ==
            {"owner_calls_started":6,"owner_calls_returned":3,"actual_child_starts":5},
            "actual_six_cadence_cases_and_original_failure_preserved")
    expected = {"RESULT.json"}
    for i,name in enumerate(CADENCE_NAMES):
        expected.update(name + "/" + suffix for suffix in
                        ("scan-marker.bin","owned.argv.json","owned.stdin.bin","owned.receipt.json"))
        if i < 5:
            expected.update(name + "/owned." + stream + ".bin" for stream in ("stdout","stderr"))
    rows = manifest["files"]
    require(len(rows) == len(expected) == 35 and {r["path"] for r in rows} == expected and
            all(r["kind"] == "regular" and type(r["bytes"]) is int and 0 <= r["bytes"] <= 3*1024**2
                for r in rows) and sum(r["bytes"] for r in rows) == manifest["bytes"] <= 16*1024**2 and
            manifest["manifest_excludes_itself"] is True, "complete_cadence_35_originals")
    for row in rows:
        raw = raw_file(output / row["path"], deadline, row["bytes"])
        require({"bytes":len(raw),"sha256":sha256(raw).hexdigest()} ==
                {k:row[k] for k in ("bytes","sha256")}, "cadence_original_full_bytes")
        if row["path"].endswith("/owned.receipt.json"):
            name = row["path"].split("/")[0]
            case = result["cases"][CADENCE_NAMES.index(name)]
            require(json.loads(raw) == case["receipt"] and
                    case["receipt_pin"] == {k:row[k] for k in ("bytes","sha256")},
                    "same_actual_cadence_case_receipt")
    return {"root":str(CADENCE_ROOT),"source_freeze":CADENCE_FREEZE,
            "result":authority["cadence_result"],"manifest":authority["cadence_manifest"],
            "actual_H":authority["cadence_H"],"complete_original_files":35,"actual_cases":6}


def dependent_cache(authority, deadline):
    from worker_cache_reuse import prepare
    return prepare(authority, deadline)


def cache_snapshot(manifest, deadline):
    require(len(CACHE_PASSES) < 2, "two_new_cache_boundary_reads")
    state = {"complete": False, "files": {}, "bytes": 0}
    CACHE_PASSES.append(state)
    pairs = {r["primary"]: r["alias"] for r in
             json.loads(raw_file(SOURCE / "CACHE_LINK_PAIRS.json", deadline))["pairs"]}
    before = None if len(CACHE_PASSES) == 1 else CACHE_PASSES[0]
    require(before is None or before["complete"], "new_cache_first_pass_complete")
    for rel, pin in manifest["files"].items():
        safe_relative(rel)
        require(pin["bytes"] <= 384 * 1024 ** 2 - state["bytes"], "fixed_cache_payload_cap")
        path = CACHE / rel
        st = path.lstat()
        if rel in pairs and st.st_nlink == 2:
            alias = CACHE / pairs[rel]
            require(alias.resolve(strict=True) == alias and stamp(alias.lstat()) == stamp(st),
                    "two_exact_owned_git_pack_names")
            require(file_identity_for_pair(alias, deadline) == pin, "new_owned_pack_alias_bytes")
        else:
            require(st.st_nlink == 1, "single_new_cache_file")
        actual, _, identity = read_file(path, deadline, single=(st.st_nlink == 1))
        if before is not None and rel not in pairs:
            require(identity == before["files"][rel]["metadata"], "new_cache_same_run_metadata")
        require(actual == pin, "new_cache_input_bytes:" + rel)
        state["files"][rel] = {"pin": actual, "metadata": identity}
        state["bytes"] += actual["bytes"]
    for suffix in ("config", "config.toml", "credentials", "credentials.toml"):
        require(not os.path.lexists(CACHE / suffix), "no_undeclared_cargo_home_configuration")
    state["complete"] = True
    return state


def file_identity_for_pair(path, deadline):
    return read_file(path, deadline, single=False)[0]


def copy_parent(prior, deadline):
    expected = prior["source_tree_after"]
    tree_identities(BASE_TREE, expected, deadline)
    wrapper = json.loads(raw_file(SOURCE / "WRAPPER_BINDINGS.json", deadline))
    changes = {
        wrapper["production"]["path"]: ("model_worker_generation.rs", "OBSERVED_PATH.patch"),
        wrapper["validation_overlay"]["parent_test_path"]: ("generation_execution.rs", "TEST_ATTACH.patch"),
    }
    profile = json.loads(raw_file(SOURCE / "PROFILE_OVERLAY.json", deadline))
    require(profile["schema"] == "ndu.worker.explicit-profile-overlay.v1" and
            len(profile["files"]) == 5, "five_fixed_profile_overlays")
    for row in profile["files"]:
        rel = row["path"]
        require(rel in expected and rel not in changes and
                {k: expected[rel][k] for k in ("bytes", "sha256")} == row["parent"],
                "profile_overlay_exact_built_parent")
        require(file_identity(SOURCE / row["name"], deadline) == row["candidate"],
                "profile_overlay_fixed_full_source")
        changes[rel] = (row["name"], row["patch"].encode("utf-8"))
    memory = json.loads(raw_file(SOURCE / "MEMORY_OVERLAY.json", deadline))
    require(memory["schema"] == "ndu.worker.ordinary-total-memory-overlay.v1" and
            len(memory["files"]) == 2, "two_fixed_memory_overlays")
    for row in memory["files"]:
        rel = row["path"]
        require(rel in expected and rel not in changes and
                {k: expected[rel][k] for k in ("bytes", "sha256")} == row["parent"],
                "memory_overlay_exact_built_parent")
        require(file_identity(SOURCE / row["name"], deadline) == row["candidate"],
                "memory_overlay_fixed_full_source")
        changes[rel] = (row["name"], row["patch"].encode("utf-8"))
    audio = json.loads(raw_file(SOURCE / "AUDIO_OVERLAY.json", deadline))
    require(audio["schema"] == "ndu.worker.audio-twenty-three-overlay.v1" and
            len(audio["files"]) == 7 and
            {k:audio["built_parent_result"][k] for k in ("bytes","sha256")} == PRIOR_PIN,
            "seven_audio_sources_same_actual_built_parent")
    audio_added, audio_seen = [], set()
    for row in audio["files"]:
        rel = row["path"]
        safe_relative(rel)
        require(rel not in changes and rel not in audio_seen and row["mode"] == "100644",
                "distinct_fixed_audio_source")
        audio_seen.add(rel)
        require(file_identity(SOURCE / row["name"], deadline) ==
                {k:row[k] for k in ("bytes","sha256")}, "audio_fixed_full_source")
        if row["patch"] is None:
            require(rel not in expected and row["parent"] ==
                    {"absent_in_complete_built_parent_required":True}, "audio_new_path_absent")
            audio_added.append(row)
        else:
            require(rel == "codex-rs/hepta-infer-worker-host/src/lib.rs" and
                    {k:expected[rel][k] for k in ("mode","bytes","sha256")} ==
                    {k:row["parent"][k] for k in ("mode","bytes","sha256")},
                    "audio_lib_exact_actual_built_parent")
            patch = raw_file(SOURCE / row["patch"]["name"], deadline)
            require({"bytes":len(patch),"sha256":sha256(patch).hexdigest()} ==
                    {k:row["patch"][k] for k in ("bytes","sha256")}, "audio_lib_literal_patch_pin")
            changes[rel] = (row["name"], patch)
    require(len(audio_added) == 6 and len(audio_seen) == 7, "audio_one_existing_six_added")
    observed = {}
    INPUTS["copy_progress"] = {"complete": False, "active": None, "files": 0, "bytes": 0}
    TREE.mkdir(mode=0o700)
    for rel, pin in expected.items():
        safe_relative(rel)
        INPUTS["copy_progress"]["active"] = rel
        old, dest = BASE_TREE / rel, TREE / rel
        dest.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        check_time(deadline)
        if pin["mode"] == "120000":
            before = old.lstat()
            require(stat.S_ISLNK(before.st_mode), "parent_link_kind")
            raw = os.readlink(old).encode()
            require(len(raw) == pin["bytes"] and sha256(raw).hexdigest() == pin["sha256"] and
                    stamp(before) == stamp(old.lstat()), "parent_link_bytes")
            os.symlink(raw.decode("utf-8", "strict"), dest)
            observed[rel] = pin
            INPUTS["copy_progress"]["files"] += 1
            INPUTS["copy_progress"]["bytes"] += pin["bytes"]
            continue
        if rel in changes:
            name, patch = changes[rel]
            original = raw_file(old, deadline)
            candidate = raw_file(SOURCE / name, deadline)
            patch_raw = patch if isinstance(patch, bytes) else raw_file(SOURCE / patch, deadline)
            require(exact_patch(original, patch_raw, rel) == candidate,
                    "literal_original_overlay_bytes")
            write_new(dest, candidate)
            actual = {"bytes": len(candidate), "sha256": sha256(candidate).hexdigest()}
        else:
            stream, primary = dest.open("xb"), None
            try:
                actual, _, _ = read_file(old, deadline, dest=stream)
                require(actual == {k: pin[k] for k in ("bytes", "sha256")}, "copied_parent_full_identity")
                stream.flush()
                os.fsync(stream.fileno())
            except BaseException as exc:
                primary = exc
                raise
            finally:
                close_one(stream, primary)
        os.chmod(dest, 0o755 if pin["mode"] == "100755" else 0o644)
        observed[rel] = dict(actual, mode=pin["mode"])
        INPUTS["copy_progress"]["files"] += 1
        INPUTS["copy_progress"]["bytes"] += actual["bytes"]
    rel = wrapper["validation_overlay"]["new_module_path"]
    require(rel not in expected, "new_only_test_module")
    dest = TREE / rel
    dest.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    raw = raw_file(SOURCE / "observed_path_tests.rs", deadline)
    write_new(dest, raw)
    os.chmod(dest, 0o644)
    observed[rel] = {"mode": "100644", "bytes": len(raw), "sha256": sha256(raw).hexdigest()}
    INPUTS["copy_progress"]["files"] += 1
    INPUTS["copy_progress"]["bytes"] += len(raw)
    for row in audio_added:
        rel = row["path"]
        require(rel not in observed, "audio_create_only_target")
        raw = raw_file(SOURCE / row["name"], deadline)
        require({"bytes":len(raw),"sha256":sha256(raw).hexdigest()} ==
                {k:row[k] for k in ("bytes","sha256")}, "audio_copy_exact_source")
        dest = TREE / rel
        write_new(dest, raw)
        os.chmod(dest, 0o644)
        observed[rel] = {"mode":"100644","bytes":len(raw),"sha256":sha256(raw).hexdigest()}
        INPUTS["copy_progress"]["files"] += 1
        INPUTS["copy_progress"]["bytes"] += len(raw)
    require(len(observed) == 10460 and sum(r["bytes"] for r in observed.values()) == 110331776,
            "exact_joint_successor_tree_count_bytes")
    tree_identities(TREE, observed, deadline)
    for directory in TREE.parents:
        for suffix in (".cargo/config", ".cargo/config.toml"):
            require(not os.path.lexists(directory / suffix), "new_checkout_ancestor_config_absent")
    metadata(OUTPUT / "PATCHED_TREE_MANIFEST.json", observed)
    INPUTS["copy_progress"].update(complete=True, active=None, files=len(observed),
                                  bytes=sum(r["bytes"] for r in observed.values()))
    return observed


RETAINED_V7 = Path("/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v7")
V7_RESULT = {"bytes": 1186251, "sha256": "da8f5311c56f941c02542f918df75af586a1ae64b3f268333c7c2d664ed6b4da"}
V7_MANIFEST = {"bytes": 120, "sha256": "d05facb159d585b633cade75329ada9e2048b517220233878c5301d0fe314b4c"}
V7_H = {"job_id": "1a2ad0c387d-d253-262d4",
    "request_digest": "89be0ea9772a91cf0b36fe6e127b7bfbdceaf3636203aafb8c7682c9eef19e3d",
    "exit_code": 1, "complete": True, "durable": True, "terminal_confirmed": True,
    "stdout_eof": True, "stderr_eof": True, "timed_out": False, "cancelled": False}


def retained_v7_failure(authority, deadline):
    require(authority["retained_v7_H"] == V7_H and
            authority["retained_v7_result"] == V7_RESULT and
            authority["retained_v7_manifest"] == V7_MANIFEST, "exact_closed_v7_failure_authority")
    output = RETAINED_V7 / "validation_run_v1"
    manifest = pinned_json(output / "OUTPUT_MANIFEST.json", V7_MANIFEST, deadline)
    require(manifest == {"files": {"RESULT.json": V7_RESULT}}, "complete_original_v7_manifest")
    failure = pinned_json(output / "RESULT.json", V7_RESULT, deadline)
    require(failure["schema"] == "ndu.worker.joint-original17-audio23.warm.v7" and
            failure["passed"] is False and failure["passed_cases"] == 0 and
            failure["commands"] == [] and failure["current_old_process_observations"] == [] and
            failure["source_freeze_sha256"] == "dac4aee0b447ae31d3c8e718b4698eb2ce0d0523d62962ae28ebb0f9be0a167f" and
            failure["source_before"] == failure["source_after"] and
            len(failure["source_before"]) == 104 and
            failure["phases"] == dict(admission="incomplete", warm="not_run", profile="not_run",
                compile="not_run", borrow="not_run", runtime="not_run", memory="not_run", audio="not_run") and
            failure["first_error"] == {"type": "RuntimeError", "message": "original_installed_compiler_profile"} and
            failure["cleanup_errors"] == [{"phase": "compiler", "type": "RuntimeError", "message": "compiler_after"}] and
            failure["python_cleanup"] == [], "original_v7_epoch_failure_no_commands_preserved")
    return {"root": str(RETAINED_V7), "result": V7_RESULT, "manifest": V7_MANIFEST,
            "actual_H": V7_H, "framework_completed_cases": 0, "Cargo_commands": 0,
            "historical_profile_gate_passed": False, "failed_current_snapshots_saved": False,
            "historical_v1_v5_v6_process_group_absent": False}


RETAINED_V8 = Path("/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v8")
V8_RESULT = {"bytes": 4581793, "sha256": "819f2d431f09630bc6e015b58b79290cdf57fbb4160de26f6b5dae835b091cdd"}
V8_MANIFEST = {"bytes": 1506, "sha256": "a7f0729bcb5a140607dccc95f614ed7cd34e5016217b8220c23c15e2520f86c3"}
V8_H = {"job_id": "1a2ad3eda56-d253-266e8",
    "request_digest": "98ac58f399149d130fa8ccc144b81a8a6ed46f147f5f45b18c8d0173d1e0b8db",
    "exit_code": 1, "complete": True, "durable": True, "terminal_confirmed": True,
    "stdout_eof": True, "stderr_eof": True, "timed_out": False, "cancelled": False}


def retained_v8_failure(authority, deadline):
    require(authority["retained_v8_H"] == V8_H and
            type(authority["retained_v8_H"]["exit_code"]) is int and
            authority["retained_v8_result"] == V8_RESULT and
            authority["retained_v8_manifest"] == V8_MANIFEST,
            "exact_closed_v8_compile_failure_authority")
    output = RETAINED_V8 / "validation_run_v1"
    manifest = pinned_json(output / "OUTPUT_MANIFEST.json", V8_MANIFEST, deadline)
    require(set(manifest) == {"files"} and len(manifest["files"]) == 11 and
            manifest["files"]["RESULT.json"] == V8_RESULT and
            sum(p["bytes"] for p in manifest["files"].values()) == 6266695,
            "complete_original_v8_manifest")
    failure = pinned_json(output / "RESULT.json", V8_RESULT, deadline)
    require(failure["schema"] == "ndu.worker.joint-original17-audio23.warm-epoch.v8" and
            failure["passed"] is False and failure["passed_cases"] == 6 and
            failure["source_freeze_sha256"] == "12975a788d74eb6e8bbddaf59ae31cc47a7566641b34beef71e6be28b7015ef3" and
            len(failure["source_before"]) == 115 and failure["source_before"] == failure["source_after"] and
            failure["first_error"] == {"type": "RuntimeError", "message": "actual_expected_exit"} and
            failure["cleanup_errors"] == [] and failure["python_cleanup"] == [] and
            failure["phases"] == dict(admission="completed", warm="completed",
                profile="completed", compile="incomplete", borrow="not_run", runtime="not_run",
                memory="not_run", audio="not_run") and len(failure["commands"]) == 2,
            "v8_six_passed_compile_failed_remaining_not_run")
    rows = {"RESULT.json": V8_RESULT}
    receipt = None
    for relative, pin in manifest["files"].items():
        if relative == "RESULT.json":
            continue
        safe_relative(relative)
        keep = relative == "commands/compile_real_worker_host.receipt.json"
        found, raw, _ = read_file(output / relative, deadline, pin["bytes"], keep=keep)
        require(found == pin, "unchanged_v8_original_output:" + relative)
        rows[relative] = found
        if keep:
            receipt = json.loads(raw)
    command = failure["commands"][1]
    require(command["name"] == "compile_real_worker_host" and command["complete"] is False and
            command["expected_exit"] == 0 and command["validation_error"] == failure["first_error"] and
            command["receipt"] == receipt and command["receipt_pin"] ==
            rows["commands/compile_real_worker_host.receipt.json"] and
            type(receipt["returncode"]) is int and receipt["returncode"] == 101 and
            receipt["first_error"] == {"type": "RuntimeError", "message": "child_exit_nonzero"} and
            receipt["passed"] is False and receipt["cleanup_error"] is None and
            all(receipt[k] is True for k in
                ("started", "wait_returned", "waitpid_ECHILD", "process_group_absent")) and
            receipt["eof"] == {"stdout": True, "stderr": True},
            "v8_real_nonzero_compile_receipt_preserved")
    epoch = failure["host_runtime_epoch"]
    require(epoch["admitted"] is True and epoch["first_error"] is None and
            all(epoch["snapshots"][side]["equal_expected"] is True and
                epoch["snapshots"][side]["error"] is None for side in ("before", "after")) and
            epoch["snapshots"]["before"]["profile"] == epoch["snapshots"]["after"]["profile"],
            "v8_new_epoch_closed_but_compile_failed")
    return {"root": str(RETAINED_V8), "result": V8_RESULT, "manifest": V8_MANIFEST,
            "actual_H": V8_H, "files": rows, "framework_completed_cases": 6,
            "remaining_34_not_run": True, "this_compile_process_group_absent": True,
            "historical_v1_v5_v6_process_group_absent": False}


RETAINED_V11 = Path("/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v11")
V11_RESULT = {"bytes":1232451,"sha256":"08579b7f8a1993da4d0ce187bdcc245106522402b4c8088d1fda70a525a7aa50"}
V11_MANIFEST = {"bytes":120,"sha256":"8bfc95e23680cc7ab9f15fc70d58a9c969e926ef18ad8b9a00b480453428d83c"}
V11_H = {"job_id":"1a2ae1653c2-d253-28017","request_digest":"40b7f526992cc50ee97e04ff08a9189c89a53457c54b3903b58129ecb240fb99","exit_code":1,"complete":True,"durable":True,"terminal_confirmed":True,"stdout_eof":True,"stderr_eof":True,"timed_out":False,"cancelled":False}


def retained_v11_failure(authority, deadline):
    slot = ("retained_v11_failure_after" if "retained_v11_failure_before" in INPUTS
            else "retained_v11_failure_before")
    require(slot not in INPUTS, "two_v11_failure_passes")
    row = {"root": str(RETAINED_V11), "result": V11_RESULT, "manifest": V11_MANIFEST,
           "actual_H": V11_H, "complete": False, "observations": {}, "facts": None,
           "first_error": None}
    INPUTS[slot] = row
    try:
        require(authority["retained_v11_H"] == V11_H and
                type(authority["retained_v11_H"]["exit_code"]) is int and
                authority["retained_v11_result"] == V11_RESULT and
                authority["retained_v11_manifest"] == V11_MANIFEST,
                "exact_closed_v11_epoch_plan_failure_authority")
        if slot.endswith("_after"):
            require(INPUTS["retained_v11_failure_before"]["complete"], "complete_v11_failure_before")
        data = {}
        for name, wanted in (("OUTPUT_MANIFEST.json", V11_MANIFEST), ("RESULT.json", V11_RESULT)):
            path = RETAINED_V11 / "validation_run_v1" / name
            found, raw, metadata_before = read_file(path, deadline, wanted["bytes"], keep=True)
            row["observations"][str(path)] = {"pin": found, "metadata": metadata_before}
            require(found == wanted, "exact_v11_original:" + name)
            data[name] = json.loads(raw)
        require(data["OUTPUT_MANIFEST.json"] == {"files": {"RESULT.json": V11_RESULT}},
                "complete_original_v11_single_result_manifest")
        failed = data["RESULT.json"]
        expected_error = {"type": "RuntimeError", "message": "fixed_new_host_runtime_epoch_plan"}
        require(failed["schema"] == "ndu.worker.joint-original17-audio23.repaired-cache-macro.v11" and
                failed["passed"] is False and failed["passed_cases"] == 0 and failed["commands"] == [] and
                failed["source_freeze_sha256"] == "d054e9da9cbf9b27dd03059230f2f845232d3324f2e14dfd0b5a991a4cf10083" and
                len(failed["source_before"]) == 121 and failed["source_before"] == failed["source_after"] and
                failed["first_error"] == expected_error and
                failed["cleanup_errors"] == failed["python_cleanup"] == [] and
                failed["phases"] == dict(admission="incomplete", warm="not_run", profile="not_run",
                    compile="not_run", borrow="not_run", runtime="not_run", memory="not_run", audio="not_run"),
                "v11_plan_root_failure_not_worker_pass")
        epoch, repair = failed["host_runtime_epoch"], failed["inputs"]["cache_repair_epoch"]
        require(epoch["admitted"] is False and epoch["input_pins"] == epoch["snapshots"] == {} and
                epoch["difference_rows_attempted"] == epoch["difference_rows_returned"] == 0 and
                epoch["first_error"] == dict(phase="admission", **expected_error) and
                epoch["IO"] == [{"read_bytes":5056,"read_calls":2,"write_bytes":0,"write_calls":0}] and
                all(repair[k] is True for k in ("admitted", "after_complete",
                    "rules_admitted", "rules_after_complete")) and
                failed["current_old_process_observations"] == [] and failed["disk_accounting"] is None,
                "v11_prior_repairs_closed_current_warm_not_reached")
        row["facts"] = {"framework_passed": 0, "command_count": 0, "first_error": expected_error,
            "phases": failed["phases"], "source_count": 121, "source_before_after_equal": True,
            "epoch_admitted": False, "epoch_snapshots": 0, "epoch_evidence_files_read": 0,
            "r2_and_r3_closed": True, "warm_or_macro_reached_by_this_program": False,
            "global_filesystem_or_writer_absence_proved": False,
            "historical_process_group_absent_false_preserved": True}
        require(len(json.dumps(row, sort_keys=True, separators=(",", ":")).encode()) <= 8192,
                "compact_v11_failure_summary_not_embedded_RESULT")
        row["complete"] = True
        return row
    except BaseException as exc:
        row["first_error"] = {"type": type(exc).__name__, "message": str(exc)}
        raise


RETAINED_V12 = Path("/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v12")
V12_RESULT = {"bytes":4646628,"sha256":"becf7456bdf0662195f190bc7e46a23a954cf795fb53f0562a5d95b153dd17a2"}
V12_MANIFEST = {"bytes":1736,"sha256":"18e6148e7df9ff9eadc6689255b57da9143ee5ae7c69af1febef447d36e43208"}
V12_TREE = {"bytes":1782434,"sha256":"a404b0ba10577b3eca486eacc680e5f185dc7a447d0d1397e7372505badcdea3"}
V12_H = {"job_id":"1a2ae4441ed-d253-28524","request_digest":"bdeefa030c2bbec313e51a586a07bfb414e27fccbd1d63321c62ddef4f217ed8","exit_code":1,"complete":True,"durable":True,"terminal_confirmed":True,"stdout_eof":True,"stderr_eof":True,"timed_out":False,"cancelled":False}


def retained_v12_failure(authority, deadline):
    slot = ("retained_v12_failure_after" if "retained_v12_failure_before" in INPUTS
            else "retained_v12_failure_before")
    require(slot not in INPUTS, "two_v12_failure_passes")
    row = {"root":str(RETAINED_V12),"result":V12_RESULT,"manifest":V12_MANIFEST,
           "tree":V12_TREE,"actual_H":V12_H,"complete":False,"observations":{},
           "facts":None,"first_error":None}
    INPUTS[slot] = row
    try:
        require(authority["retained_v12_H"] == V12_H and
                type(authority["retained_v12_H"]["exit_code"]) is int and
                authority["retained_v12_result"] == V12_RESULT and
                authority["retained_v12_manifest"] == V12_MANIFEST and
                authority["retained_v12_tree"] == V12_TREE,
                "exact_closed_v12_compile_failure_authority")
        if slot.endswith("_after"):
            require(INPUTS["retained_v12_failure_before"]["complete"], "complete_v12_failure_before")
        data = {}
        for name, wanted in (("OUTPUT_MANIFEST.json",V12_MANIFEST),("RESULT.json",V12_RESULT)):
            path = RETAINED_V12/"validation_run_v1"/name
            found, raw, metadata_before = read_file(path,deadline,wanted["bytes"],keep=True)
            row["observations"][str(path)] = {"pin":found,"metadata":metadata_before}
            require(found == wanted, "exact_v12_original:"+name)
            data[name] = json.loads(raw)
        files = data["OUTPUT_MANIFEST.json"]["files"]
        names = ("six_explicit_profile_tests","compile_real_worker_host")
        require(set(data["OUTPUT_MANIFEST.json"]) == {"files"} and set(files) ==
                {"RESULT.json","PATCHED_TREE_MANIFEST.json","MACRO_BEFORE.rs"} |
                {"commands/"+n+"."+s for n in names for s in
                 ("argv.json","receipt.json","stderr.bin","stdin.bin","stdout.bin")} and
                files["RESULT.json"] == V12_RESULT and files["PATCHED_TREE_MANIFEST.json"] == V12_TREE,
                "complete_original_v12_thirteen_member_manifest")
        failed = data["RESULT.json"]
        expected_error = {"type":"RuntimeError","message":"actual_expected_exit"}
        require(failed["schema"] == "ndu.worker.joint-original17-audio23.root-joined-epoch.v12" and
                failed["passed"] is False and failed["passed_cases"] == 6 and
                failed["source_freeze_sha256"] == "5bc5c5fb7afa0d7bf7fe854b9a5a03d73e651626978d84b424e944cf3ecbebb7" and
                len(failed["source_before"]) == 123 and failed["source_before"] == failed["source_after"] and
                failed["first_error"] == expected_error and
                failed["cleanup_errors"] == failed["python_cleanup"] == [] and
                failed["phases"] == dict(admission="completed",warm="completed",profile="completed",
                    compile="incomplete",borrow="not_run",runtime="not_run",memory="not_run",audio="not_run") and
                [c["name"] for c in failed["commands"]] == list(names),
                "v12_six_pass_compile_101_not_forty_pass")
        summaries = []
        for index, command in enumerate(failed["commands"]):
            receipt = command["receipt"]
            require(command["expected_exit"] == 0 and command["complete"] is (index == 0) and
                    command["validation_error"] == (None if index == 0 else expected_error) and
                    command["receipt_pin"] == files["commands/"+command["name"]+".receipt.json"] and
                    receipt["returncode"] == (0 if index == 0 else 101) and
                    receipt["passed"] is (index == 0) and receipt["cleanup_error"] is None and
                    receipt["first_error"] == (None if index == 0 else
                        {"type":"RuntimeError","message":"child_exit_nonzero"}) and
                    all(receipt[k] is True for k in
                        ("started","wait_returned","waitpid_ECHILD","process_group_absent")) and
                    receipt["eof"] == {"stdout":True,"stderr":True},
                    "v12_actual_command_outcomes_and_closure")
            summaries.append({"name":command["name"],"receipt":command["receipt_pin"],
                "returncode":receipt["returncode"],"complete":command["complete"],
                "wait_returned":True,"waitpid_ECHILD":True,"process_group_absent":True,
                "stdout_eof":True,"stderr_eof":True})
        epoch, warm, resource = (failed["host_runtime_epoch"],failed["inputs"]["warm_state"],
                                 failed["inputs"]["compile_resource"])
        require(failed["profile_cases"]["passed"] is True and
                len(set(failed["profile_cases"]["passed_expected_names"])) == 6 and
                set(failed["profile_cases"]["passed_expected_names"]) ==
                set(failed["profile_cases"]["actual_names"]) and
                failed["groups"] == {"original17":{"expected":17,"observed_passed_cases":6},
                                     "audio23":{"expected":23,"observed_passed_cases":0}} and
                epoch["admitted"] is True and epoch["first_error"] is None and
                all(epoch["snapshots"][side]["equal_expected"] is True and
                    epoch["snapshots"][side]["error"] is None for side in ("before","after")) and
                epoch["snapshots"]["before"]["profile"] == epoch["snapshots"]["after"]["profile"] and
                warm["before_complete"] is True and warm["after_complete"] is True and
                warm["protected_after_equal"] is True and
                all(resource[k] is True for k in ("readback_completed","macro_write_completed",
                    "rename_returned","directory_synced","full_tree_checked","after_completed")) and
                resource["first_error"] is None and resource["tree_manifest"] == V12_TREE and
                resource["after_tree_files"] == 10461 and resource["after_tree_bytes"] == 110391927 and
                resource["macro_final"]["pin"] == {"bytes":6810,
                    "sha256":"e59078f53ce239d8d9ad4ea12f1fbca636ce3584c3c94ac2685bd9a07fdfea87"} and
                failed["new_GETs"] == failed["new_cache_copies"] == failed["new_source_tree_copies"] == 0,
                "v12_actual_warm_macro_and_epoch_closed_no_replay")
        row["facts"] = {"framework_passed":6,"remaining_34_not_run":True,"command_count":2,
            "commands":summaries,"first_error":expected_error,"phases":failed["phases"],
            "source_count":123,"source_before_after_equal":True,"current_epoch_closed":True,
            "warm_completed":True,"installed_macro_bytes":6810,"tree_files":10461,
            "tree_bytes":110391927,"new_GETs":0,"new_cache_copies":0,"new_source_tree_copies":0,
            "past_six_not_counted_as_current":True,"historical_group_absent_false_preserved":True,
            "global_filesystem_or_writer_absence_proved":False}
        require(len(json.dumps(row,sort_keys=True,separators=(",",":")).encode()) <= 8192,
                "compact_v12_facts_not_embedded_RESULT")
        row["complete"] = True
        return row
    except BaseException as exc:
        row["first_error"] = {"type":type(exc).__name__,"message":str(exc)}
        raise


RETAINED_V13 = Path("/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v13")
V13_H = {"job_id":"1a2ae7d222e-d253-28ba2","request_digest":"f968c372ce1de7c99baf1d40ee9ce4c6103877af1e11df4ac7fcda7a43b02f88","exit_code":-15,"complete":True,"durable":True,"terminal_confirmed":True,"stdout_eof":True,"stderr_eof":True,"timed_out":False,"cancelled":True}
V13_FILES = {
    "AUDIO_FIXTURE_BEFORE.rs":{"bytes":18372,"sha256":"fd26e6539faaa7ff23116e4a585a62021750a373ab500e0623a9b6683c486644"},
    "commands/compile_real_worker_host.argv.json":{"bytes":550,"sha256":"f16c221eea9d631a1f0869c5bf0acb8b4ded6c15600f05167e5bc53fd6c64c24"},
    "commands/compile_real_worker_host.stderr.bin":{"bytes":0,"sha256":"e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"},
    "commands/compile_real_worker_host.stdin.bin":{"bytes":0,"sha256":"e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"},
    "commands/six_explicit_profile_tests.argv.json":{"bytes":551,"sha256":"e7b80691280a6edd1100c67bacd44b5445f19ad3a616605089c4b022253ad441"},
    "commands/six_explicit_profile_tests.receipt.json":{"bytes":17314,"sha256":"41427626f5c8197383763c3ada8a15ab0dc40b8dcb7360de0897c027d931910a"},
    "commands/six_explicit_profile_tests.stderr.bin":{"bytes":796,"sha256":"22352b6835a1fe988e398c0c85aa44f457fb0591b787e545ff4a53fa4090e65b"},
    "commands/six_explicit_profile_tests.stdin.bin":{"bytes":0,"sha256":"e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"},
    "commands/six_explicit_profile_tests.stdout.bin":{"bytes":680,"sha256":"795f87ab54ebe9cd9d3c3617ef80a2437e66a2d49735a0236f2f1b1edb7ad0ca"},
    "PATCHED_TREE_MANIFEST.json":{"bytes":1782434,"sha256":"9722fa942810e83d1297474ab2b87359d876594a6129d2d63c793f6472bd4b48"},
    "commands/compile_real_worker_host.stdout.bin":{"bytes":1566811,"sha256":"0990ebde3572dd87a8605fcc34001ccd29c2ca84d25828fa3fde51e149fb890e"},
}
V13_TREE = V13_FILES["PATCHED_TREE_MANIFEST.json"]
V13_ABSENT = ("RESULT.json","OUTPUT_MANIFEST.json","commands/compile_real_worker_host.receipt.json")


def retained_v13_cancelled(authority, deadline):
    # H closure is a Root status observation, not a missing producer/child receipt.
    slot = ("retained_v13_cancelled_after" if "retained_v13_cancelled_before" in INPUTS
            else "retained_v13_cancelled_before")
    require(slot not in INPUTS, "two_v13_cancelled_observation_passes")
    output = RETAINED_V13/"validation_run_v1"
    row = {"root":str(RETAINED_V13),"actual_H":V13_H,"complete":False,
           "observations":{},"absent":{},"facts":None,"active":None,"first_error":None}
    INPUTS[slot] = row
    try:
        require(authority["retained_v13_H"] == V13_H and
                type(authority["retained_v13_H"]["exit_code"]) is int and
                authority["retained_v13_outputs"] == V13_FILES and
                authority["retained_v13_absent"] == list(V13_ABSENT),
                "exact_cancelled_v13_root_status_and_observed_files")
        if slot.endswith("_after"):
            require(INPUTS["retained_v13_cancelled_before"]["complete"],
                    "complete_v13_cancelled_before")
        data = {}
        for name, wanted in V13_FILES.items():
            row["active"] = name
            path = output/name
            found, raw, observed = read_file(path,deadline,wanted["bytes"],keep=True)
            row["observations"][str(path)] = {"pin":found,"metadata":observed}
            require(found == wanted, "same_observed_cancelled_file:"+name)
            data[name] = raw
        row["active"] = None
        for name in V13_ABSENT:
            row["absent"][name] = not os.path.lexists(output/name)
            require(row["absent"][name], "v13_producer_or_compile_receipt_still_absent:"+name)
        profile = json.loads(data["commands/six_explicit_profile_tests.receipt.json"])
        profile_argv = json.loads(data["commands/six_explicit_profile_tests.argv.json"])
        compile_argv = json.loads(data["commands/compile_real_worker_host.argv.json"])
        require(profile["returncode"] == 0 and type(profile["returncode"]) is int and
                all(profile[k] is True for k in
                    ("started","passed","wait_returned","waitpid_ECHILD","process_group_absent")) and
                profile["first_error"] is None and profile["cleanup_error"] is None and
                profile["eof"] == {"stdout":True,"stderr":True} and
                profile["argv"] == profile_argv["argv"] and
                profile["original_owner_sha256"] ==
                    "205aab0a1bb7bc97a74d7fbe0b697b44dfa362ccdd93753c34758139ab609391",
                "v13_only_six_profile_command_has_actual_closed_receipt")
        for stream in ("stdout","stderr"):
            pin = V13_FILES["commands/six_explicit_profile_tests."+stream+".bin"]
            require(profile["observed_bytes"][stream] == profile["retained_log_bytes"][stream] == pin["bytes"] and
                    profile["observed_sha256"][stream] == pin["sha256"],
                    "v13_profile_streams_match_receipt")
        from worker_checks import PROFILE_NAMES
        lines = data["commands/six_explicit_profile_tests.stdout.bin"].decode("utf-8","strict").splitlines()
        names = [line[5:-7] for line in lines if line.startswith("test ") and line.endswith(" ... ok")]
        require(len(names) == 6 and sorted(names) == sorted(PROFILE_NAMES) and
                "test result: ok. 6 passed; 0 failed; 0 ignored; 0 measured; 187 filtered out; finished in 0.02s" in lines,
                "original_v13_six_names_not_new_forty")
        require(profile_argv["cwd"] == compile_argv["cwd"] == str(TREE/"codex-rs") and
                profile_argv["stdin_bytes"] == compile_argv["stdin_bytes"] == 0 and
                compile_argv["argv"] == [
                    "/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/bin/cargo",
                    "test","--locked","--offline","-p","codex-hepta-infer-worker-host",
                    "--test","generation_execution","--lib","--no-run","--profile","ci-test",
                    "--target","x86_64-unknown-linux-gnu","-j","2","--message-format=json"],
                "v13_partial_compile_is_original_default_feature_command")
        counts = {"compiler-artifact":0,"build-script-executed":0,"compiler-message":0}
        rows = data["commands/compile_real_worker_host.stdout.bin"].decode("utf-8","strict").splitlines()
        require(len(rows) == 1380, "v13_saved_partial_compile_record_count")
        for encoded in rows:
            check_time(deadline)
            value = json.loads(encoded)
            require(value["reason"] in counts, "v13_no_build_finished_or_other_record")
            counts[value["reason"]] += 1
            if value["reason"] == "compiler-message":
                require(value["message"]["level"] == "warning", "v13_saved_diagnostic_not_error")
        require(counts == {"compiler-artifact":1174,"build-script-executed":104,"compiler-message":102},
                "same_v13_partial_cargo_observation")
        tree = json.loads(data["PATCHED_TREE_MANIFEST.json"])
        require(len(tree) == 10461 and sum(x["bytes"] for x in tree.values()) == 110392201 and
                tree["codex-rs/hepta-infer-worker-host/src/audio_text_completion_tests.rs"] ==
                    {"mode":"100644","bytes":18646,"sha256":"33dbe5c9076fa16e79e6cc05206579064a48eeb524b08f1cdb435468f9bb745d"},
                "v13_saved_tree_has_installed_fixture_not_a_new_host_tree_check")
        row["facts"] = {"observed_profile_passed":6,"new_forty_credit":0,
            "compile_records":counts,"compile_build_finished":False,"compile_success":False,
            "compile_receipt_present":False,"compile_process_group_absent":None,
            "compile_wait_or_pipe_EOF_proved":False,"producer_RESULT_or_manifest_present":False,
            "historical_source_before_after_available":False,"tree_files":10461,"tree_bytes":110392201,
            "current_tree_still_requires_full_read":True,"sender_of_cancellation":None,
            "global_writer_absence_proved":False,"past_six_not_counted_as_current":True}
        require(len(json.dumps(row,sort_keys=True,separators=(",",":")).encode()) <= 16384,
                "compact_v13_observation_not_embedded_raw_files")
        row["complete"] = True
        return row
    except BaseException as exc:
        row["first_error"] = {"type":type(exc).__name__,"message":str(exc)}
        raise


RETAINED_V14 = Path("/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v14")
V14_H = {"job_id":"1a2aeb55947-d253-29212","request_digest":"c9ee7a47842ded3519533807aea6c70b8997de89a4771d15bf8c8c9587a508cc","exit_code":-15,"complete":True,"durable":True,"terminal_confirmed":True,"stdout_eof":True,"stderr_eof":True,"timed_out":False,"cancelled":True}
V14_CAUSE = {"publication":"96f08eb8e41982e34d567b293fdb1e94cecf1549","unit":"hepta-runtime-job-1a2aeb55947-d253-29212.service","invocation":"eeb7cdaa0d754e69a48503c5587fa489","unit_result":"oom-kill","memory_peak_bytes":4294967296,"memory_swap_peak_bytes":0,"journal":{"blob":"4de806f105bfc962edb6d3f80a5f2964e822ae30","bytes":7552,"sha256":"00d06692d02b7aa8509afba9c78462d6dec27516eb19edef51c380d05ec7db9b","records":5},"exact_signal_sender_directly_observed":False}
V14_FILES = {
    "PATCHED_TREE_MANIFEST.json":{"bytes":1782434,"sha256":"9722fa942810e83d1297474ab2b87359d876594a6129d2d63c793f6472bd4b48"},
    "commands/compile_real_worker_host.argv.json":{"bytes":550,"sha256":"f16c221eea9d631a1f0869c5bf0acb8b4ded6c15600f05167e5bc53fd6c64c24"},
    "commands/compile_real_worker_host.stderr.bin":{"bytes":0,"sha256":"e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"},
    "commands/compile_real_worker_host.stdin.bin":{"bytes":0,"sha256":"e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"},
    "commands/compile_real_worker_host.stdout.bin":{"bytes":1566811,"sha256":"4d5ae2e1f094dd463a19a41e6e1a1c652bde07bf99d68b15aa2bad21ce0686af"},
    "commands/six_explicit_profile_tests.argv.json":{"bytes":551,"sha256":"e7b80691280a6edd1100c67bacd44b5445f19ad3a616605089c4b022253ad441"},
    "commands/six_explicit_profile_tests.receipt.json":{"bytes":18188,"sha256":"ccc5a314060064ccd88e71df5bcb46b1ea474cf6d99f2595b9a6fdf90f1c6f34"},
    "commands/six_explicit_profile_tests.stderr.bin":{"bytes":796,"sha256":"c357a229f4cf6cc841239cca3d421a61e155198fbf14268a9084f008ac1a9016"},
    "commands/six_explicit_profile_tests.stdin.bin":{"bytes":0,"sha256":"e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"},
    "commands/six_explicit_profile_tests.stdout.bin":{"bytes":680,"sha256":"795f87ab54ebe9cd9d3c3617ef80a2437e66a2d49735a0236f2f1b1edb7ad0ca"},
}
V14_ABSENT = ("RESULT.json","OUTPUT_MANIFEST.json","commands/compile_real_worker_host.receipt.json")


def retained_v14_oom(authority, deadline):
    slot = ("retained_v14_oom_after" if "retained_v14_oom_before" in INPUTS
            else "retained_v14_oom_before")
    require(slot not in INPUTS, "two_v14_oom_observation_passes")
    output = RETAINED_V14/"validation_run_v1"
    row = {"root":str(RETAINED_V14),"actual_H":V14_H,"complete":False,
           "observations":{},"absent":{},"facts":None,"active":None,"first_error":None}
    INPUTS[slot] = row
    try:
        require(authority["retained_v14_H"] == V14_H and
                type(authority["retained_v14_H"]["exit_code"]) is int and
                authority["retained_v14_outputs"] == V14_FILES and
                authority["retained_v14_absent"] == list(V14_ABSENT) and
                authority["retained_v14_published_cause"] == V14_CAUSE,
                "exact_oom_v14_root_status_and_observed_files")
        require(INPUTS["retained_v13_cancelled_before"]["complete"] and
                V14_FILES["PATCHED_TREE_MANIFEST.json"] == V13_TREE,
                "same_v14_manifest_as_verified_v13_tree")
        if slot.endswith("_after"):
            require(INPUTS["retained_v14_oom_before"]["complete"], "complete_v14_oom_before")
        data = {}
        for name, wanted in V14_FILES.items():
            row["active"] = name
            path = output/name
            found, raw, observed = read_file(path,deadline,wanted["bytes"],keep=True)
            row["observations"][str(path)] = {"pin":found,"metadata":observed}
            require(found == wanted, "same_observed_oom_file:"+name)
            data[name] = raw
        row["active"] = None
        for name in V14_ABSENT:
            row["absent"][name] = not os.path.lexists(output/name)
            require(row["absent"][name], "v14_producer_or_compile_receipt_still_absent:"+name)
        profile = json.loads(data["commands/six_explicit_profile_tests.receipt.json"])
        profile_argv = json.loads(data["commands/six_explicit_profile_tests.argv.json"])
        compile_argv = json.loads(data["commands/compile_real_worker_host.argv.json"])
        require(profile["returncode"] == 0 and type(profile["returncode"]) is int and
                all(profile[k] is True for k in
                    ("started","passed","wait_returned","waitpid_ECHILD","process_group_absent")) and
                profile["first_error"] is None and profile["cleanup_error"] is None and
                profile["eof"] == {"stdout":True,"stderr":True} and
                profile["argv"] == profile_argv["argv"] and
                profile["original_owner_sha256"] ==
                    "205aab0a1bb7bc97a74d7fbe0b697b44dfa362ccdd93753c34758139ab609391",
                "v14_only_six_profile_command_has_actual_closed_receipt")
        for stream in ("stdout","stderr"):
            pin = V14_FILES["commands/six_explicit_profile_tests."+stream+".bin"]
            require(profile["observed_bytes"][stream] == profile["retained_log_bytes"][stream] == pin["bytes"] and
                    profile["observed_sha256"][stream] == pin["sha256"], "v14_profile_streams_match_receipt")
        from worker_checks import PROFILE_NAMES
        lines = data["commands/six_explicit_profile_tests.stdout.bin"].decode("utf-8","strict").splitlines()
        names = [line[5:-7] for line in lines if line.startswith("test ") and line.endswith(" ... ok")]
        require(len(names) == 6 and sorted(names) == sorted(PROFILE_NAMES) and
                "test result: ok. 6 passed; 0 failed; 0 ignored; 0 measured; 187 filtered out; finished in 0.02s" in lines,
                "original_v14_six_names_not_new_forty")
        require(profile_argv["cwd"] == compile_argv["cwd"] == str(TREE/"codex-rs") and
                profile_argv["stdin_bytes"] == compile_argv["stdin_bytes"] == 0 and
                compile_argv["argv"] == [
                    "/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/bin/cargo",
                    "test","--locked","--offline","-p","codex-hepta-infer-worker-host",
                    "--test","generation_execution","--lib","--no-run","--profile","ci-test",
                    "--target","x86_64-unknown-linux-gnu","-j","2","--message-format=json"],
                "v14_historical_parallel_argv_is_not_rewritten")
        counts = {"compiler-artifact":0,"build-script-executed":0,"compiler-message":0}
        rows = data["commands/compile_real_worker_host.stdout.bin"].decode("utf-8","strict").splitlines()
        require(len(rows) == 1380, "v14_saved_partial_compile_record_count")
        for encoded in rows:
            check_time(deadline)
            value = json.loads(encoded)
            require(value["reason"] in counts, "v14_no_build_finished_or_other_record")
            counts[value["reason"]] += 1
            if value["reason"] == "compiler-message":
                require(value["message"]["level"] == "warning", "v14_saved_diagnostic_not_error")
        require(counts == {"compiler-artifact":1174,"build-script-executed":104,"compiler-message":102},
                "same_v14_partial_cargo_observation")
        row["facts"] = {"observed_profile_passed":6,"new_forty_credit":0,
            "compile_records":counts,"compile_build_finished":False,"compile_success":False,
            "compile_receipt_present":False,"compile_process_group_absent":None,
            "compile_wait_or_pipe_EOF_proved":False,"producer_RESULT_or_manifest_present":False,
            "historical_source_before_after_available":False,"tree_files":10461,"tree_bytes":110392201,
            "current_tree_still_requires_full_read":True,"published_cause":V14_CAUSE,
            "global_writer_absence_proved":False,"past_six_not_counted_as_current":True}
        require(len(json.dumps(row,sort_keys=True,separators=(",",":")).encode()) <= 16384,
                "compact_v14_observation_not_embedded_raw_files")
        row["complete"] = True
        return row
    except BaseException as exc:
        row["first_error"] = {"type":type(exc).__name__,"message":str(exc)}
        raise


RETAINED_V15 = Path("/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v15")
V15_H = {"job_id":"1a2aed8650a-d253-29549","request_digest":"6f1dba61d2fef0b42e3c3660aec298175a087cc819e26d93d3c27f941183d6af","exit_code":-15,"complete":True,"durable":True,"terminal_confirmed":True,"stdout_eof":True,"stderr_eof":True,"timed_out":False,"cancelled":True}
V15_CAUSE = {"publication":"0dd5f6a946e04bcb8c2742ed9db13a82039739cb","unit":"hepta-runtime-job-1a2aed8650a-d253-29549.service","invocation":"a6e6ac47d0384cca8cb1471f5e93cac7","unit_result":"oom-kill","memory_peak_bytes":4294967296,"memory_swap_peak_bytes":0,"journal":{"blob":"f7d590964486fa6876003e4378e7390c29d197dd","bytes":7562,"sha256":"c078256d4de82473d1e093813972d8983bcffd120e4f1cf8028b65c52c1aacd8","records":5},"precise_killed_crate":None,"all_compiler_process_groups_absent":None}
V15_FILES = {
    "PATCHED_TREE_MANIFEST.json":{"bytes":1782434,"sha256":"9722fa942810e83d1297474ab2b87359d876594a6129d2d63c793f6472bd4b48"},
    "commands/compile_real_worker_host.argv.json":{"bytes":550,"sha256":"c2e4a5eec6d99398e67f3697581998b8ad1335056eb9cde9f4784d3a859ba22a"},
    "commands/compile_real_worker_host.stderr.bin":{"bytes":0,"sha256":"e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"},
    "commands/compile_real_worker_host.stdin.bin":{"bytes":0,"sha256":"e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"},
    "commands/compile_real_worker_host.stdout.bin":{"bytes":1566811,"sha256":"d526fa02405683765c5f7bcc2e849c7ef9e4c0f992b054f202d1659a26aa414c"},
    "commands/six_explicit_profile_tests.argv.json":{"bytes":551,"sha256":"530e2ab1e1cd0968c683bc01cd0c47940eb6021d6e061d6a73f2634a806d6508"},
    "commands/six_explicit_profile_tests.receipt.json":{"bytes":19049,"sha256":"95f48b1e1f9532f9920bc74bb43fb26542cf82b30e8508b25ac8eb91438d500e"},
    "commands/six_explicit_profile_tests.stderr.bin":{"bytes":796,"sha256":"3fbc82d7f68dbd237a77dc4ab09a7a4a1cf89417769ea10f01396b008eb5ba1d"},
    "commands/six_explicit_profile_tests.stdin.bin":{"bytes":0,"sha256":"e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"},
    "commands/six_explicit_profile_tests.stdout.bin":{"bytes":680,"sha256":"c0d27bda2ccb190b292de6c751dd387ffb1094deb8858bb1083e5050ebc19a2f"},
}
V15_ABSENT = ("RESULT.json","OUTPUT_MANIFEST.json","commands/compile_real_worker_host.receipt.json")


def retained_v15_oom(authority, deadline):
    slot = ("retained_v15_oom_after" if "retained_v15_oom_before" in INPUTS
            else "retained_v15_oom_before")
    require(slot not in INPUTS, "two_v15_oom_observation_passes")
    output = RETAINED_V15/"validation_run_v1"
    row = {"root":str(RETAINED_V15),"actual_H":V15_H,"complete":False,
           "observations":{},"absent":{},"facts":None,"active":None,"first_error":None}
    INPUTS[slot] = row
    try:
        require(authority["retained_v15_H"] == V15_H and
                type(authority["retained_v15_H"]["exit_code"]) is int and
                authority["retained_v15_outputs"] == V15_FILES and
                authority["retained_v15_absent"] == list(V15_ABSENT) and
                authority["retained_v15_published_cause"] == V15_CAUSE,
                "exact_oom_v15_root_status_and_observed_files")
        require(INPUTS["retained_v14_oom_before"]["complete"] and
                V15_FILES["PATCHED_TREE_MANIFEST.json"] == V14_FILES["PATCHED_TREE_MANIFEST.json"],
                "same_v15_manifest_as_verified_v14_tree")
        if slot.endswith("_after"):
            require(INPUTS["retained_v15_oom_before"]["complete"], "complete_v15_oom_before")
        data = {}
        for name, wanted in V15_FILES.items():
            row["active"] = name
            path = output/name
            found, raw, observed = read_file(path,deadline,wanted["bytes"],keep=True)
            row["observations"][str(path)] = {"pin":found,"metadata":observed}
            require(found == wanted, "same_observed_oom_file:"+name)
            data[name] = raw
        row["active"] = None
        for name in V15_ABSENT:
            row["absent"][name] = not os.path.lexists(output/name)
            require(row["absent"][name], "v15_producer_or_compile_receipt_still_absent:"+name)
        profile = json.loads(data["commands/six_explicit_profile_tests.receipt.json"])
        profile_argv = json.loads(data["commands/six_explicit_profile_tests.argv.json"])
        compile_argv = json.loads(data["commands/compile_real_worker_host.argv.json"])
        require(profile["returncode"] == 0 and type(profile["returncode"]) is int and
                all(profile[k] is True for k in
                    ("started","passed","wait_returned","waitpid_ECHILD","process_group_absent")) and
                profile["first_error"] is None and profile["cleanup_error"] is None and
                profile["eof"] == {"stdout":True,"stderr":True} and
                profile["argv"] == profile_argv["argv"] and
                profile["original_owner_sha256"] ==
                    "205aab0a1bb7bc97a74d7fbe0b697b44dfa362ccdd93753c34758139ab609391",
                "v15_only_six_profile_command_has_actual_closed_receipt")
        for stream in ("stdout","stderr"):
            pin = V15_FILES["commands/six_explicit_profile_tests."+stream+".bin"]
            require(profile["observed_bytes"][stream] == profile["retained_log_bytes"][stream] == pin["bytes"] and
                    profile["observed_sha256"][stream] == pin["sha256"], "v15_profile_streams_match_receipt")
        from worker_checks import PROFILE_NAMES
        lines = data["commands/six_explicit_profile_tests.stdout.bin"].decode("utf-8","strict").splitlines()
        names = [line[5:-7] for line in lines if line.startswith("test ") and line.endswith(" ... ok")]
        require(len(names) == 6 and sorted(names) == sorted(PROFILE_NAMES) and
                "test result: ok. 6 passed; 0 failed; 0 ignored; 0 measured; 187 filtered out; finished in 0.04s" in lines,
                "original_v15_six_names_not_new_forty")
        require(profile_argv["cwd"] == compile_argv["cwd"] == str(TREE/"codex-rs") and
                profile_argv["stdin_bytes"] == compile_argv["stdin_bytes"] == 0 and
                compile_argv["argv"] == [
                    "/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/bin/cargo",
                    "test","--locked","--offline","-p","codex-hepta-infer-worker-host",
                    "--test","generation_execution","--lib","--no-run","--profile","ci-test",
                    "--target","x86_64-unknown-linux-gnu","-j","1","--message-format=json"],
                "v15_historical_serial_argv_is_not_rewritten")
        counts = {"compiler-artifact":0,"build-script-executed":0,"compiler-message":0}
        rows = data["commands/compile_real_worker_host.stdout.bin"].decode("utf-8","strict").splitlines()
        require(len(rows) == 1380, "v15_saved_partial_compile_record_count")
        for encoded in rows:
            check_time(deadline)
            value = json.loads(encoded)
            require(value["reason"] in counts, "v15_no_build_finished_or_other_record")
            counts[value["reason"]] += 1
            if value["reason"] == "compiler-message":
                require(value["message"]["level"] == "warning", "v15_saved_diagnostic_not_error")
        require(counts == {"compiler-artifact":1174,"build-script-executed":104,"compiler-message":102},
                "same_v15_partial_cargo_observation")
        row["facts"] = {"observed_profile_passed":6,"new_forty_credit":0,
            "compile_records":counts,"compile_build_finished":False,"compile_success":None,
            "compile_receipt_present":False,"compile_process_group_absent":None,
            "compile_wait_or_pipe_EOF_proved":False,"producer_RESULT_or_manifest_present":False,
            "historical_source_before_after_available":False,"tree_files":10461,"tree_bytes":110392201,
            "current_tree_still_requires_full_read":True,"published_cause":V15_CAUSE,
            "global_writer_absence_proved":False,"past_six_not_counted_as_current":True}
        require(len(json.dumps(row,sort_keys=True,separators=(",",":")).encode()) <= 16384,
                "compact_v15_observation_not_embedded_raw_files")
        row["complete"] = True
        return row
    except BaseException as exc:
        row["first_error"] = {"type":type(exc).__name__,"message":str(exc)}
        raise
