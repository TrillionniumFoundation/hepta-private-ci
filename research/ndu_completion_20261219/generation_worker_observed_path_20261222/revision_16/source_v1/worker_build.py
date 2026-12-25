"""Fresh original40 at explicit 8 GiB; retain both 4 GiB OOM runs and original Owner."""
from pathlib import Path
from hashlib import sha256
import json
import os
import re
import shutil
import sys
import time
import byte_inputs as bio
from byte_inputs import (ROOT, SOURCE, PYTHON, require, check_time, file_identity,
    pinned_json, raw_file, source_identities, tree_identities, IO, CLEANUP)
import compiler_epoch
import owned_cache
import worker_checks as checks
import audio_qualification
import worker_inputs as inputs
from worker_disk import WorkerDisk, NEW_ROOT_LIMIT
import worker_cache_reuse
import worker_proc_observation
import warm_state
import compile_resources
import cache_repair_epoch


def inventory(deadline):
    rows, total, metadata_bytes = {}, 0, 0
    def walk_error(exc):
        raise exc

    for directory, dirs, files in os.walk(inputs.OUTPUT, followlinks=False, onerror=walk_error):
        require(not any((Path(directory) / n).is_symlink() for n in dirs), "no_output_dir_link")
        for name in sorted(files):
            check_time(deadline)
            path = Path(directory) / name
            rel = path.relative_to(inputs.OUTPUT).as_posix()
            pin = file_identity(path, deadline)
            rows[rel] = pin
            total += pin["bytes"]
            metadata_bytes += pin["bytes"] if rel.endswith(".json") else 0
            require(len(rows) <= 256 and total <= 1024 ** 3 and metadata_bytes <= 8 * 1024 ** 2,
                    "complete_output_count_bytes_metadata")
    return rows, total, metadata_bytes


def finish(result, deadline, meter):
    snapshot = None
    try:
        check_time(deadline)
        result["IO_before_result"] = dict(IO)
        result["owned_stdout_read_reservations"] = list(checks.RESERVATIONS)
        # Freeze the declared JSON representation before the create-only write.
        # Tuples in observed metadata become lists here, not in the comparison.
        serialized = (json.dumps(result, sort_keys=True, separators=(",", ":"),
                                 allow_nan=False) + "\n").encode("utf-8")
        require(len(serialized) <= inputs.META_BYTES - inputs.META_WRITTEN,
                "cumulative_new_metadata_limit")
        snapshot = json.loads(serialized)
        inputs.metadata(inputs.OUTPUT / "RESULT.json", snapshot)
        raw = raw_file(inputs.OUTPUT / "RESULT.json", deadline, 8 * 1024 ** 2)
        require(raw == serialized and json.loads(raw) == snapshot, "whole_result_readback")
        rows, _, _ = inventory(deadline)
        inputs.metadata(inputs.OUTPUT / "OUTPUT_MANIFEST.json", {"files": rows})
        final, total, meta = inventory(deadline)
        require(set(final) == set(rows) | {"OUTPUT_MANIFEST.json"} and
                all(final[k] == v for k, v in rows.items()), "complete_final_output_identity")
        if meter is not None:
            meter.sample(meter.assets, deadline, strict=True)
        print(json.dumps({"passed": snapshot["passed"], "cases": snapshot.get("passed_cases", 0),
            "files": len(final), "bytes": total, "metadata_bytes": meta,
            "result_bytes": len(raw), "result_sha256": sha256(raw).hexdigest(),
            "first_error": snapshot["first_error"], "IO_after_full_readback": dict(IO)}, sort_keys=True), flush=True)
        check_time(deadline)
        return 0 if snapshot["passed"] else 1
    except BaseException as exc:
        prior = result if snapshot is None else snapshot
        failure = {"passed": False, "prior_result_preserved": True,
                   "first_error": prior.get("first_error") or
                   {"type": type(exc).__name__, "message": str(exc)},
                   "late_error": {"type": type(exc).__name__, "message": str(exc)}}
        try:
            inputs.metadata(inputs.OUTPUT / "FINALIZATION_FAILED.json", failure)
            print(json.dumps(failure, sort_keys=True), flush=True)
        except BaseException:
            pass
        return 1


def main(binding, start, freeze_sha, auth_sha):
    deadline, final_deadline = start + 1680, start + 1760
    inputs.OUTPUT.mkdir(mode=0o700)
    result = {"schema": "ndu.worker.joint-original17-audio23.root-joined-epoch.v16", "passed": False,
        "first_error": None, "cleanup_errors": [], "source_freeze_sha256": freeze_sha,
        "bootstrap_IO": binding["_bootstrap_IO"], "passed_cases": 0,
        "phases": {k: "not_run" for k in ("admission", "warm", "profile", "compile", "borrow", "runtime", "memory", "audio")},
        "physical_MAC": False, "physical_decoder_completion": False, "complete_policy_law": False,
        "neural_backend_calls": 0, "prior_ndu_eight_tests_are_worker_host_qualification": False,
        "warm_parent_root": str(inputs.WARM_ROOT), "new_source_tree_copies": 0,
        "new_cache_copies": 0, "new_GETs": 0, "past_six_not_counted_as_current": True,
        "memory_limit_contract_bytes": 8 * 1024 ** 3}
    before = prior = compiler = old_cache = cache = expected = artifacts = auth_pin = meter = None
    phase = None
    try:
        phase = "admission"
        result["phases"][phase] = "started"
        require(Path(sys.executable).resolve() == PYTHON and re.fullmatch("[0-9a-f]{64}", auth_sha),
                "fixed_python_actual_authority")
        before = source_identities(binding, deadline)
        require(binding["schema"] == "ndu.worker.source-freeze.v16" and
                SOURCE == inputs.RUN_ROOT / "source_v1" and
                inputs.OUTPUT == inputs.RUN_ROOT / "validation_run_v1" and
                binding["root"] == str(inputs.RUN_ROOT) and
                binding["source_root"] == str(SOURCE) and
                binding["output_root"] == str(inputs.OUTPUT),
                "same_current_run_source_output_freeze_roots")
        authority_path = inputs.RUN_ROOT / "transport_v1/BUILD_AUTH.json"
        auth_pin = file_identity(authority_path, deadline, 1024 ** 2)
        require(auth_pin["sha256"] == auth_sha, "actual_authority_bytes")
        authority = pinned_json(authority_path, auth_pin, deadline)
        require(authority["schema"] == "ndu.worker.build.authorization.v16" and
                authority["source_freeze_sha256"] == freeze_sha, "current_source_authority")
        require(authority["current_paths"] == {
            "root": str(inputs.RUN_ROOT), "source_root": str(SOURCE),
            "output_root": str(inputs.OUTPUT), "authority": str(authority_path)},
            "same_current_authority_paths")
        require(binding["memory_max_bytes"] == authority["memory_max_bytes"] == 8 * 1024 ** 3,
                "current_explicit_eight_GiB_memory_contract")
        inputs.INPUTS["retained_v13_cancelled_before"] = inputs.retained_v13_cancelled(authority, deadline)
        inputs.INPUTS["retained_v14_oom_before"] = inputs.retained_v14_oom(authority, deadline)
        inputs.INPUTS["retained_v15_oom_before"] = inputs.retained_v15_oom(authority, deadline)
        inputs.INPUTS["retained_v12_failure_before"] = inputs.retained_v12_failure(authority, deadline)
        inputs.INPUTS["retained_v11_failure_before"] = inputs.retained_v11_failure(authority, deadline)
        cache_repair_epoch.retained_v9(authority, deadline)
        cache_repair_epoch.repair(authority, deadline)
        cache_repair_epoch.retained_v10(authority, deadline)
        cache_repair_epoch.rules_repair(authority, deadline)
        inputs.INPUTS["retained_v2_failure_before"] = inputs.retained_v2_failure(authority, deadline)
        inputs.INPUTS["retained_v3_failure_before"] = inputs.retained_v3_failure(authority, deadline)
        inputs.INPUTS["retained_v4_failure_before"] = inputs.retained_v4_failure(authority, deadline)
        inputs.INPUTS["retained_v5_failure_before"] = inputs.retained_v5_failure(authority, deadline)
        inputs.INPUTS["retained_v7_failure_before"] = inputs.retained_v7_failure(authority, deadline)
        inputs.INPUTS["retained_v8_failure_before"] = inputs.retained_v8_failure(authority, deadline)
        inputs.INPUTS["cadence_qualification_before"] = inputs.cadence_qualification(authority, deadline)
        prior, historical_compiler, old_cache = inputs.actual_parent(deadline)
        compiler = compiler_epoch.admit(historical_compiler, authority, deadline)
        compiler_epoch.check_current("before", compiler, deadline)
        owned_cache.check_owned_snapshot(old_cache, deadline)
        old_auth = json.loads(raw_file(SOURCE / "ORIGINAL_BUILD_AUTH.json", deadline))
        link = json.loads(old_auth["inspection_stdout_utf8"])["links"][0]["metadata_before"]
        meter = WorkerDisk(link, prior["lineage"]["license_target_metadata"], deadline)
        worker_proc_observation.observe("before_warm", deadline)
        meter.sample(meter.assets, deadline, strict=True)
        reserve = 8 * 1024 ** 2
        require(reserve <= meter.aggregate_limit - meter.last["aggregate_bytes"] and
                reserve <= NEW_ROOT_LIMIT - meter.last["active_build_bytes"],
                "bounded_new_metadata_disk_reservation")
        require(shutil.disk_usage(inputs.RUN_ROOT).free >= meter.minimum_free,
                "twelve_GiB_free_before_build")
        require(file_identity(ROOT / "empty_git_config", deadline) ==
                {"bytes": 0, "sha256": sha256(b"").hexdigest()}, "original_empty_git_config")
        result["phases"][phase], phase = "completed", "warm"
        result["phases"][phase] = "started"
        cache, expected = warm_state.admit(authority, prior, deadline)
        inputs.cache_snapshot(cache, deadline)
        expected = compile_resources.verify_installed(expected, deadline)
        meter.sample(meter.assets, deadline, strict=True)
        result["phases"][phase], phase = "completed", None
        logs, target, temp = inputs.OUTPUT / "commands", warm_state.ACTIVE_TARGET, inputs.OUTPUT / "tmp"
        require(target.resolve(strict=True) == target and target.is_dir(),
                "same_existing_canonical_target_no_copy")
        for path in (logs, temp):
            path.mkdir(mode=0o700)
        toolchain = Path(compiler["toolchain"])
        env = {"PATH": str(toolchain / "bin") + ":/usr/bin:/bin", "LANG": "C.UTF-8",
            "LC_ALL": "C.UTF-8", "TMPDIR": str(temp), "CARGO_HOME": str(inputs.CACHE),
            "CARGO_TARGET_DIR": str(target), "CARGO_NET_OFFLINE": "true",
            "CARGO_TERM_COLOR": "never", "CARGO_INCREMENTAL": "0", "RUST_BACKTRACE": "0",
            "RUSTC": str(toolchain / "bin/rustc"), "RUSTDOC": str(toolchain / "bin/rustdoc"),
            "CC": "/usr/bin/x86_64-linux-gnu-gcc-13", "AR": "/usr/bin/x86_64-linux-gnu-ar",
            "CARGO_TARGET_X86_64_UNKNOWN_LINUX_GNU_LINKER": "/usr/bin/x86_64-linux-gnu-gcc-13",
            "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": str(ROOT / "empty_git_config"),
            "GIT_TERMINAL_PROMPT": "0", "GIT_NO_LAZY_FETCH": "1"}
        argv = [str(toolchain / "bin/cargo"), "test", "--locked", "--offline",
            "-p", "codex-hepta-infer-worker-host", "--test", "generation_execution", "--lib",
            "--no-run", "--profile", "ci-test", "--target", "x86_64-unknown-linux-gnu",
            "-j", "1", "--message-format=json"]
        worker_proc_observation.observe("before_compile", deadline)
        compile_deadline = min(deadline, time.monotonic() + 1500)
        result["shared_compile_deadline_ns"] = int(compile_deadline * 1000000000)
        phase = "profile"
        result["phases"][phase] = "started"
        result["profile_cases"] = checks.profile_tests(toolchain, inputs.TREE, inputs.OUTPUT,
            env, compile_deadline, meter)
        result["phases"][phase], phase = "completed", "compile"
        result["phases"][phase] = "started"
        streams, _ = checks.command(argv, inputs.TREE / "codex-rs", env, logs,
            "compile_real_worker_host", compile_deadline, 1500, 16 * 1024 ** 2, meter)
        artifacts = checks.select_artifacts(streams["stdout"], inputs.TREE, target, deadline)
        result["artifacts"] = artifacts
        meter.sample(meter.assets, deadline, strict=False)
        result["phases"][phase], phase = "completed", "borrow"
        result["phases"][phase] = "started"
        result["borrow_cases"] = checks.borrow_checks(toolchain, SOURCE, inputs.TREE, target,
            inputs.OUTPUT, env, artifacts, deadline, meter)
        result["passed_cases"] = 10
        result["phases"][phase], phase = "completed", "runtime"
        result["phases"][phase] = "started"
        result["runtime_cases"] = checks.runtime_tests(artifacts, inputs.TREE, inputs.OUTPUT, env, deadline, meter)
        result["passed_cases"] = 14
        result["phases"][phase], phase = "completed", "memory"
        result["phases"][phase] = "started"
        result["memory_cases"] = checks.memory_tests(artifacts, inputs.TREE, inputs.OUTPUT, env, deadline, meter)
        result["phases"][phase], phase = "completed", "audio"
        result["phases"][phase] = "started"
        meter.sample(meter.assets, deadline, strict=False)
        result["audio_cases"] = audio_qualification.run_audio_tests(artifacts, inputs.TREE,
            inputs.OUTPUT, env, deadline, meter)
        result["phases"][phase], phase = "completed", None
        require(len(checks.OBSERVED) == 10 and all(c["complete"] is True for c in checks.OBSERVED),
                "ten_complete_existing_owner_commands")
        result["passed_cases"], result["passed"] = 40, True
    except BaseException as exc:
        result["first_error"] = {"type": type(exc).__name__, "message": str(exc)}
        if phase is not None:
            result["phases"][phase] = "incomplete"
    def close_check(name, callback):
        try:
            callback()
        except BaseException as exc:
            error = {"phase": name, "type": type(exc).__name__, "message": str(exc)}
            result["cleanup_errors"].append(error)
            result["first_error"] = result["first_error"] or error
            result["passed"] = False
    def sources_after():
        after = source_identities(binding, final_deadline)
        result["source_after"] = after
        require(before is not None and after == before, "source_before_after")
    close_check("source", sources_after)
    if "retained_v13_cancelled_before" in inputs.INPUTS:
        def v13_cancelled_after():
            after = inputs.retained_v13_cancelled(authority, final_deadline)
            require(after == inputs.INPUTS["retained_v13_cancelled_before"], "v13_cancelled_before_after")
        close_check("retained_v13_cancelled", v13_cancelled_after)
    if "retained_v14_oom_before" in inputs.INPUTS:
        def v14_oom_after():
            after = inputs.retained_v14_oom(authority, final_deadline)
            require(after == inputs.INPUTS["retained_v14_oom_before"], "v14_oom_before_after")
        close_check("retained_v14_oom", v14_oom_after)
    if "retained_v15_oom_before" in inputs.INPUTS:
        def v15_oom_after():
            after = inputs.retained_v15_oom(authority, final_deadline)
            require(after == inputs.INPUTS["retained_v15_oom_before"], "v15_oom_before_after")
        close_check("retained_v15_oom", v15_oom_after)
    if "retained_v12_failure_before" in inputs.INPUTS:
        def v12_failure_after():
            after = inputs.retained_v12_failure(authority, final_deadline)
            inputs.INPUTS["retained_v12_failure_after"] = after
            require(after == inputs.INPUTS["retained_v12_failure_before"], "v12_failure_before_after")
        close_check("retained_v12_failure", v12_failure_after)
    if "retained_v11_failure_before" in inputs.INPUTS:
        def v11_failure_after():
            after = inputs.retained_v11_failure(authority, final_deadline)
            inputs.INPUTS["retained_v11_failure_after"] = after
            require(after == inputs.INPUTS["retained_v11_failure_before"], "v11_failure_before_after")
        close_check("retained_v11_failure", v11_failure_after)
    if cache_repair_epoch.STATE["v9_passes"]:
        close_check("retained_v9_failure", lambda: cache_repair_epoch.retained_v9(authority, final_deadline))
    if cache_repair_epoch.STATE["repair_passes"]:
        close_check("actual_repair_and_current_six", lambda: cache_repair_epoch.repair(authority, final_deadline))
    if cache_repair_epoch.STATE["v10_passes"]:
        close_check("retained_v10_failure_and_observation", lambda: cache_repair_epoch.retained_v10(authority, final_deadline))
    if cache_repair_epoch.STATE["rules_passes"]:
        close_check("actual_rules_repair_and_current_six", lambda: cache_repair_epoch.rules_repair(authority, final_deadline))
    if "retained_v2_failure_before" in inputs.INPUTS:
        def failure_after():
            after = inputs.retained_v2_failure(authority, final_deadline)
            inputs.INPUTS["retained_v2_failure_after"] = after
            require(after == inputs.INPUTS["retained_v2_failure_before"], "v2_failure_before_after")
        close_check("retained_v2_failure", failure_after)
    if "retained_v3_failure_before" in inputs.INPUTS:
        def v3_failure_after():
            after = inputs.retained_v3_failure(authority, final_deadline)
            inputs.INPUTS["retained_v3_failure_after"] = after
            require(after == inputs.INPUTS["retained_v3_failure_before"], "v3_failure_before_after")
        close_check("retained_v3_failure", v3_failure_after)
    if "retained_v4_failure_before" in inputs.INPUTS:
        def v4_failure_after():
            after = inputs.retained_v4_failure(authority, final_deadline)
            inputs.INPUTS["retained_v4_failure_after"] = after
            require(after == inputs.INPUTS["retained_v4_failure_before"], "v4_failure_before_after")
        close_check("retained_v4_failure", v4_failure_after)
    if "retained_v5_failure_before" in inputs.INPUTS:
        def v5_failure_after():
            after = inputs.retained_v5_failure(authority, final_deadline)
            inputs.INPUTS["retained_v5_failure_after"] = after
            require(after == inputs.INPUTS["retained_v5_failure_before"], "v5_failure_before_after")
        close_check("retained_v5_failure", v5_failure_after)
    if "retained_v7_failure_before" in inputs.INPUTS:
        def v7_failure_after():
            after = inputs.retained_v7_failure(authority, final_deadline)
            inputs.INPUTS["retained_v7_failure_after"] = after
            require(after == inputs.INPUTS["retained_v7_failure_before"], "v7_failure_before_after")
        close_check("retained_v7_failure", v7_failure_after)
    if "retained_v8_failure_before" in inputs.INPUTS:
        def v8_failure_after():
            after = inputs.retained_v8_failure(authority, final_deadline)
            inputs.INPUTS["retained_v8_failure_after"] = after
            require(after == inputs.INPUTS["retained_v8_failure_before"], "v8_failure_before_after")
        close_check("retained_v8_failure", v8_failure_after)
    if "cadence_qualification_before" in inputs.INPUTS:
        def cadence_after():
            after = inputs.cadence_qualification(authority, final_deadline)
            inputs.INPUTS["cadence_qualification_after"] = after
            require(after == inputs.INPUTS["cadence_qualification_before"], "cadence_before_after")
        close_check("cadence_qualification", cadence_after)
    if prior is not None:
        close_check("original_tree", lambda: tree_identities(inputs.BASE_TREE, prior["source_tree_after"], final_deadline))
        close_check("prior_result", lambda: require(file_identity(inputs.PRIOR, final_deadline) == inputs.PRIOR_PIN, "old_result_unchanged"))
    if expected is not None:
        close_check("patched_tree", lambda: tree_identities(inputs.TREE, expected, final_deadline))
    if compile_resources.STATE["readback_completed"]:
        close_check("compile_resource", lambda: compile_resources.after(final_deadline))
    if compiler is not None:
        close_check("compiler", lambda: compiler_epoch.check_current("after", compiler, final_deadline))
    if old_cache is not None:
        close_check("old_cache", lambda: owned_cache.check_owned_snapshot(old_cache, final_deadline))
    if cache is not None:
        close_check("new_cache", lambda: inputs.cache_snapshot(cache, final_deadline))
        close_check("cache_reuse_manifest", lambda: require(
            file_identity(inputs.DEPS / "CACHE_MANIFEST.json", final_deadline) ==
            inputs.INPUTS["cache_reuse_manifest_pin"], "cache_reuse_manifest_after"))
    if warm_state.STATE["before_complete"]:
        close_check("warm_original_source_evidence", lambda: warm_state.after(final_deadline))
    if auth_pin is not None:
        close_check("authority", lambda: require(file_identity(authority_path, final_deadline) == auth_pin, "authority_after"))
    if artifacts is not None:
        for row in [artifacts["test"], artifacts["lib_test"], *artifacts["libraries"].values()]:
            close_check("artifact:" + row["path"], lambda row=row:
                        require(file_identity(row["path"], final_deadline) == row["pin"], "executed_artifact_after"))
    if meter is not None:
        close_check("disk", lambda: meter.sample(meter.assets, final_deadline, strict=True))
    close_check("python_cleanup", lambda: require(not CLEANUP, "no_python_cleanup_error"))
    result["borrow_cases"] = list(checks.BORROW_OBSERVED)
    result["runtime_cases"] = dict(checks.RUNTIME_OBSERVED)
    result["profile_cases"] = dict(checks.PROFILE_OBSERVED)
    result["memory_cases"] = dict(checks.MEMORY_OBSERVED)
    result["audio_cases"] = dict(audio_qualification.OBSERVED)
    original_count = (sum(c["passed"] for c in checks.BORROW_OBSERVED) +
        len(checks.RUNTIME_OBSERVED["passed_expected_names"]) +
        len(checks.PROFILE_OBSERVED["passed_expected_names"]) +
        len(checks.MEMORY_OBSERVED["passed_expected_names"]))
    audio_count = len(audio_qualification.OBSERVED["passed_expected_names"])
    result["groups"] = {"original17":{"expected":17,"observed_passed_cases":original_count},
                        "audio23":{"expected":23,"observed_passed_cases":audio_count}}
    result["passed_cases"] = original_count + audio_count
    result["current_old_process_observations"] = list(worker_proc_observation.OBSERVATIONS)
    result.update(source_before=before, inputs=inputs.INPUTS, commands=checks.OBSERVED,
        host_runtime_epoch=compiler_epoch.STATE,
        old_cache_checks=owned_cache.CHECKS, new_cache_checks=inputs.CACHE_PASSES,
        disk_accounting=None if meter is None else meter.report(), python_cleanup=list(CLEANUP),
        wall_ns_before_result=int((time.monotonic() - start) * 1000000000))
    return finish(result, final_deadline, meter)
