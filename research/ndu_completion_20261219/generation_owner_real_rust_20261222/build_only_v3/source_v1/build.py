"""Compile the unchanged real workspace selection, then execute exactly eight new tests."""
from pathlib import Path
from hashlib import sha256
import json
import os
import re
import shutil
import sys
import time

from byte_inputs import (ROOT, SOURCE, PYTHON, require, check_time, raw_file, pinned_json,
    source_identities, file_identity, tree_identities, write_json, IO, CLEANUP)
from owned_command import run
from cargo_disk import CargoDisk
import owned_cache
import resume_admission
import prepare_cache
import build_profile

TREE = ROOT / "checkout_v1"
MAT = ROOT / "materialization_v1"
BUILD_ROOT = Path("/home/qian-qi/.cache/ndu-generation-owner-rust-build-282018167c22-v3")
OUTPUT = BUILD_ROOT / "build_run_v1"
AUTH = BUILD_ROOT / "transport_v1/BUILD_AUTH.json"
FILTER = "generation_completion::execution_evidence::tests::"


def finish(output, result, deadline):
    try:
        check_time(deadline)
        write_json(output / "PRE_RESULT.json", result)
        result["pre_result_pin"] = file_identity(output / "PRE_RESULT.json", deadline)
        result["IO_before_result"] = dict(IO)
        write_json(output / "RESULT.json", result)
        raw = raw_file(output / "RESULT.json", deadline)
        require(json.loads(raw) == result, "final_result_full_readback")
        check_time(deadline)
        print(json.dumps({"passed": result["passed"], "result": str(output / "RESULT.json"),
            "bytes": len(raw), "sha256": sha256(raw).hexdigest(),
            "first_error": result.get("first_error")}, sort_keys=True), flush=True)
        check_time(deadline)
        return 0 if result["passed"] else 1
    except BaseException as exc:
        failure = {"first_error": result.get("first_error") or
                   {"type": type(exc).__name__, "message": str(exc)},
                   "late_error": {"type": type(exc).__name__, "message": str(exc)},
                   "prior_result_preserved": True, "actual_success": False}
        try:
            write_json(output / "FINALIZATION_FAILED.json", failure)
            print(json.dumps(failure, sort_keys=True), flush=True)
        except BaseException:
            pass
        return 1


def no_ancestor_config():
    observed = []
    for directory in TREE.parents:
        for suffix in (".cargo/config", ".cargo/config.toml"):
            path = directory / suffix
            require(not os.path.lexists(path), "external_ancestor_cargo_config:" + str(path))
            observed.append(str(path))
    return observed


def main(binding, start, freeze_sha, auth_sha):
    deadline, final_deadline = start + 540, start + 580
    OUTPUT.mkdir(mode=0o700)
    result = {"schema": "ndu.owner.real-crate-eight-tests.build-only-v3", "passed": False,
        "first_error": None, "source_freeze_sha256": freeze_sha,
        "bootstrap_IO": binding["_bootstrap_IO"],
        "planned_tests": 8, "planned_neural_backend_calls": 0, "physical_decoder_calls": 0,
        "physical_MAC_evidence": False, "counterfactual_coverage": False,
        "prior_Python_40_is_Rust_qualification": False}
    before = mat = expected = compiler = cache = auth_pin = binary_pin = executable = None
    meter = prior = None
    active_phase = None
    result["phases"] = {n: "not_run" for n in ("nucleo_tree", "rustc_version", "cargo_version", "compile", "tests")}
    try:
        require(Path(sys.executable).resolve() == PYTHON and re.fullmatch("[0-9a-f]{64}", auth_sha),
                "fixed_python_and_actual_auth")
        before = source_identities(binding, deadline)
        auth_pin = file_identity(AUTH, deadline, 1048576)
        require(auth_pin["sha256"] == auth_sha, "root_actual_build_authority_pin")
        auth = pinned_json(AUTH, auth_pin, deadline)
        prior, link_metadata, target_metadata, lineage = resume_admission.admit(auth, freeze_sha, deadline)
        result["lineage"] = lineage
        meter = CargoDisk(link_metadata, target_metadata, deadline)
        mat = pinned_json(MAT / "RESULT.json", prior["materialization_result"], deadline)
        require(mat["passed"] is True and mat["first_error"] is None and
                mat["source_freeze_sha256"] == resume_admission.OLD_FREEZE and mat["tree_root"] == str(TREE)
                and mat["source_before"] == mat["source_after"] and
                mat["compilers_started"] == mat["tests_started"] == mat["dependency_downloads"] == 0,
                "completed_byte_materialization")
        require(not os.path.lexists(MAT / "FINALIZATION_FAILED.json"), "no_materialization_late_failure")
        expected = pinned_json(MAT / "PATCHED_TREE_MANIFEST.json", mat["artifacts"]["PATCHED_TREE_MANIFEST.json"], deadline)
        compiler = pinned_json(MAT / "COMPILER_PROFILE.json", mat["artifacts"]["COMPILER_PROFILE.json"], deadline)
        cache = pinned_json(MAT / "CACHE_MANIFEST.json", mat["artifacts"]["CACHE_MANIFEST.json"], deadline)
        result["source_tree_before"] = tree_identities(TREE, expected, deadline)
        require(build_profile.snapshot(deadline) == compiler, "exact_preflight_compiler_profile")
        owned_cache.check_original_copies(cache, deadline)
        result["external_ancestor_configs_absent"] = no_ancestor_config()
        require(file_identity(ROOT / "empty_git_config", deadline) ==
                {"bytes": 0, "sha256": sha256(b"").hexdigest()}, "fixed_empty_git_config")
        require(shutil.disk_usage(ROOT).free >= 4 * 1024 ** 3, "build_free_bytes")
        meter.sample(prepare_cache.ASSETS, deadline, strict=True)
        logs, target, temp = OUTPUT / "commands", prepare_cache.ASSETS / "target_v3", OUTPUT / "tmp"
        for path in (logs, target, temp):
            path.mkdir(mode=0o700)
        toolchain = Path(compiler["toolchain"])
        env = {"PATH": str(toolchain / "bin") + ":/usr/bin:/bin", "LANG": "C.UTF-8",
            "LC_ALL": "C.UTF-8", "TMPDIR": str(temp), "CARGO_HOME": str(prepare_cache.CACHE),
            "CARGO_TARGET_DIR": str(target), "CARGO_NET_OFFLINE": "true",
            "CARGO_TERM_COLOR": "never", "CARGO_INCREMENTAL": "0", "RUST_BACKTRACE": "0",
            "RUSTC": str(toolchain / "bin/rustc"), "RUSTDOC": str(toolchain / "bin/rustdoc"),
            "CC": "/usr/bin/x86_64-linux-gnu-gcc-13", "AR": "/usr/bin/x86_64-linux-gnu-ar",
            "CARGO_TARGET_X86_64_UNKNOWN_LINUX_GNU_LINKER": "/usr/bin/x86_64-linux-gnu-gcc-13",
            "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": str(ROOT / "empty_git_config"),
            "GIT_TERMINAL_PROMPT": "0", "GIT_NO_LAZY_FETCH": "1"}
        active_phase = "nucleo_tree"
        result["phases"][active_phase] = "started"
        provenance = run(resume_admission.tree_argv(), TREE, env, logs, "nucleo_license_tree",
                         deadline, 65536, stderr_limit=65536)
        result["nucleo_tree"] = {"rows": resume_admission.tree_gate(provenance["stdout"]),
                                "receipt": provenance["receipt"]}
        result["phases"][active_phase], active_phase = "completed", None
        for phase, exe in (("rustc_version", "rustc"), ("cargo_version", "cargo")):
            active_phase = phase
            result["phases"][phase] = "started"
            observed = run([str(toolchain / "bin" / exe), "--version", "--verbose"],
                TREE / "codex-rs", env, logs, phase, deadline, 65536, stderr_limit=65536)
            text = observed["stdout"].decode("ascii", "strict")
            require(text.splitlines()[0].split()[:2] == [exe, "1.96.0"], "actual_toolchain_release")
            if exe == "rustc":
                require("host: x86_64-unknown-linux-gnu" in text.splitlines() and
                        "release: 1.96.0" in text.splitlines(), "actual_rustc_host_release")
            result[phase] = {"stdout": text, "receipt": observed["receipt"]}
            result["phases"][phase] = "completed"
            active_phase = None
        argv = [str(toolchain / "bin/cargo"), "test", "--locked", "--offline",
                "-p", "codex-hepta-ndu", "--lib", "--no-run", "--profile", "ci-test",
                "--target", "x86_64-unknown-linux-gnu", "-j", "2", "--message-format=json"]
        active_phase = "compile"
        result["phases"][active_phase] = "started"
        built = run(argv, TREE / "codex-rs", env, logs, "compile_real_crate", deadline,
                    16 * 1024 ** 2, disk_root=prepare_cache.ASSETS, disk_limit=2 * 1024 ** 3,
                    stderr_limit=16 * 1024 ** 2, disk_measure=meter)
        result["compile_receipt"] = built["receipt"]
        result["phases"]["compile"] = "completed"
        active_phase = None
        artifacts, finished = [], []
        for line in built["stdout"].splitlines():
            record = json.loads(line)
            if record.get("reason") == "build-finished":
                finished.append(record)
            if record.get("reason") == "compiler-artifact" and record.get("executable") is not None:
                target_record = record["target"]
                if target_record["name"] == "codex_hepta_ndu":
                    require(target_record["src_path"] == str(TREE / "codex-rs/hepta-ndu/src/lib.rs")
                            and target_record["kind"] == ["lib"] and record["profile"]["test"] is True,
                            "real_crate_artifact_identity")
                    artifacts.append(record)
        require(len(artifacts) == 1 and len(finished) == 1 and finished[0]["success"] is True,
                "one_successful_real_test_artifact")
        executable = Path(artifacts[0]["executable"])
        require(executable.resolve(strict=True) == executable and executable.is_relative_to(target),
                "owned_real_test_executable")
        binary_pin = file_identity(executable, deadline)
        result["test_executable"] = {"path": str(executable), "pin": binary_pin,
                                     "compiler_artifact": artifacts[0]}
        tree_identities(TREE, expected, deadline)
        active_phase = "tests"
        result["phases"][active_phase] = "started"
        tested = run([str(executable), FILTER, "--test-threads=1", "--color", "never", "--format", "pretty"],
                     TREE / "codex-rs/hepta-ndu", env, logs, "eight_owner_tests", deadline,
                     4 * 1024 ** 2, disk_root=prepare_cache.ASSETS, disk_limit=2 * 1024 ** 3,
                     stderr_limit=4 * 1024 ** 2, disk_measure=meter)
        result["tests_receipt"] = tested["receipt"]
        result["phases"]["tests"] = "completed"
        active_phase = None
        plan = json.loads(raw_file(Path(binding["candidate_root"]) / "CASE_PLAN.json", deadline))
        names = [FILTER + row["name"] for row in plan["cases"]]
        output = tested["stdout"].decode("utf-8", "strict")
        actual = re.findall(r"^test (\S+) \.\.\. ok$", output, flags=re.MULTILINE)
        require(len(actual) == 8 and sorted(actual) == sorted(names), "exact_eight_names_passed")
        require(len(re.findall(r"^running 8 tests$", output, flags=re.MULTILINE)) == 1 and
                len(re.findall(r"^test result: ok\. 8 passed; 0 failed; 0 ignored; 0 measured; "
                               r"[0-9]+ filtered out; finished in [0-9.]+s$", output,
                               flags=re.MULTILINE)) == 1, "complete_eight_test_summary")
        result["actual_tests"] = [{"name": name, "passed": True} for name in actual]
        result["static_fixture_scope"] = plan["static_successful_run_counts"]
        result["passed"] = True
    except BaseException as exc:
        result["first_error"] = {"type": type(exc).__name__, "message": str(exc)}
        if active_phase is not None:
            result["phases"][active_phase] = "incomplete"
    try:
        result["source_after"] = source_identities(binding, final_deadline)
        require(before is not None and before == result["source_after"], "source_before_after")
        if expected is not None:
            result["source_tree_after"] = tree_identities(TREE, expected, final_deadline)
            require(result.get("source_tree_before") == result["source_tree_after"], "whole_original_tree_unchanged")
        if compiler is not None:
            require(build_profile.snapshot(final_deadline) == compiler, "compiler_profile_after")
        if cache is not None:
            owned_cache.check_original_copies(cache, final_deadline)
        if auth_pin is not None:
            require(file_identity(AUTH, final_deadline) == auth_pin, "actual_authority_unchanged")
        if mat is not None:
            require(file_identity(MAT / "RESULT.json", final_deadline) == prior["materialization_result"],
                    "materialization_result_unchanged")
        if executable is not None and binary_pin is not None:
            require(file_identity(executable, final_deadline) == binary_pin, "executed_binary_unchanged")
        no_ancestor_config()
        require(file_identity(ROOT / "empty_git_config", final_deadline) ==
                {"bytes": 0, "sha256": sha256(b"").hexdigest()}, "empty_git_config_after")
        require(not CLEANUP, "no_python_cleanup_error")
        if meter is not None:
            require(meter.sample(prepare_cache.ASSETS, final_deadline, strict=True) <= 2 * 1024 ** 3,
                    "final_cache_plus_old_and_new_target_bytes")
    except BaseException as exc:
        error = {"type": type(exc).__name__, "message": str(exc)}
        result["first_error"] = result["first_error"] or error
        result["final_error"] = error
        result["passed"] = False
    result["owned_cache_checks"] = list(owned_cache.CHECKS)
    result["disk_accounting"] = None if meter is None else meter.report()
    result["materialization_replayed"] = False
    result.update({"source_before": before, "IO": dict(IO), "cleanup_errors": list(CLEANUP),
                   "wall_ns_before_result": int((time.monotonic() - start) * 1000000000)})
    return finish(OUTPUT, result, final_deadline)
