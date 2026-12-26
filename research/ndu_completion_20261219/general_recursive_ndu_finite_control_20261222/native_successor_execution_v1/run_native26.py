"""Original bounded Owner: accept closed Native35, append fixed opt-in sources, compile/list/run26."""
from pathlib import Path
from hashlib import sha256
import importlib
import json
import os
import stat
import sys
import time

ROOT = Path("/home/qian-qi/.cache/ndu-native35-qualification-282018167c22-v1")
SOURCE = ROOT / "finite_recursive26_source_v1"
PARENT_SOURCE = ROOT / "source_v5"
UNIT_OUTPUT = ROOT / "unit29_v5"
CLI_OUTPUT = ROOT / "cli6_v5"
OLD_SOURCE = Path("/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v16/source_v1")
TREE = Path("/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v6/checkout_v1")
TARGET = Path("/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v6/target_v1")
CACHE = Path("/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v6/dependency_run_v1/cargo_home")
PROFILE = Path("/home/qian-qi/.cache/ndu-worker-compiler-profile-diagnostic-282018167c22-v1/diagnostic_run_v1/CURRENT_PROFILE_1.json")
V16_OUTPUT = OLD_SOURCE.parent / "validation_run_v1"
C01_OUTPUT = Path("/home/qian-qi/.cache/ndu-worker-v16-borrow-hostdeps-282018167c22-v1/probe_run_v1")
REMAINING_OUTPUT = Path("/home/qian-qi/.cache/ndu-worker-v16-remaining33-282018167c22-v1/run_v1")
PRIOR = Path("/home/qian-qi/.cache/ndu-generation-owner-rust-build-282018167c22-v5/build_run_v1/RESULT.json")
PARENT_FREEZE_PIN = {"bytes":5977,"sha256":"c6bdbc3a4edde8864c4da9d4cf143db28a3677d503c45a66d9ad4c0133795dd7"}
EXTERNAL = {
    "/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v16/source_v1/byte_inputs.py": {
        "bytes": 9535,
        "sha256": "f7ff52c473a76eec30cf4257b710239d45bb812e130544c3ecc0606e4583e757"
    },
    "/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v16/source_v1/build_profile.py": {
        "bytes": 1778,
        "sha256": "a07a42939ba5567781128bdc78e203e4fb4a9544d0966b24521e2f2b2b38515e"
    },
    "/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v16/source_v1/worker_checks.py": {
        "bytes": 15909,
        "sha256": "0cebf7d0c59fdc612c4f9961044eeb140657eb3ba4f1832f64427535589534d1"
    },
    "/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v16/source_v1/owned_command.py": {
        "bytes": 10535,
        "sha256": "3c367989a3344b7870ff00065ca9ae222977f16e5e3ffac1fce3787bf2302c1e"
    },
    "/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v16/source_v1/worker_inputs.py": {
        "bytes": 74347,
        "sha256": "f09b86c5bb9860e64a0da44023495d819b3b772957c2d1dedaefd8d5e9e62b61"
    },
    "/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v16/source_v1/cargo_disk.py": {
        "bytes": 8957,
        "sha256": "0c42b58ba2c369619dcccf9f3d77616c62b10f0b1ce48e16e798326b9490d2eb"
    },
    "/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v16/source_v1/TOOL_PLAN.json": {
        "bytes": 13780,
        "sha256": "208aaae1a26fe569cfcc4760d8608958a13c2c426e58e59d22ada812c2cc6473"
    },
    "/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v16/source_v1/CACHE_LINK_PAIRS.json": {
        "bytes": 6302,
        "sha256": "d0286372e5ae848d68ae12ee8c8604b171b2f6beeea8fd0aff70ec6294f8af1a"
    },
    "/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v16/source_v1/ORIGINAL_BUILD_AUTH.json": {
        "bytes": 7029,
        "sha256": "5a72778a96e12846c6eef8e186bad7c5e907d00b66ef8322359668057abd7ac7"
    },
    "/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v16/validation_run_v1/RESULT.json": {
        "bytes": 4740814,
        "sha256": "e8c7ec7dd7b4eaa25925ef20bb49185c666533bb4c809aaf38f6641b0bd24348"
    },
    "/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v16/validation_run_v1/PATCHED_TREE_MANIFEST.json": {
        "bytes": 1782434,
        "sha256": "9722fa942810e83d1297474ab2b87359d876594a6129d2d63c793f6472bd4b48"
    },
    "/home/qian-qi/.cache/ndu-worker-v16-remaining33-282018167c22-v1/run_v1/RESULT.json": {
        "bytes": 80837,
        "sha256": "806ca74676d4fd1ddc9f216e8cd9abbc1529a7f43522215d7b3ef9814ec315a6"
    },
    "/home/qian-qi/.cache/ndu-worker-v16-borrow-hostdeps-282018167c22-v1/probe_run_v1/RESULT.json": {
        "bytes": 16384,
        "sha256": "9b658423a7f2043e8e403f1a51008c921b9536f6f5038525930f1a7f381c04d8"
    },
    "/home/qian-qi/.cache/ndu-worker-compiler-profile-diagnostic-282018167c22-v1/diagnostic_run_v1/CURRENT_PROFILE_1.json": {
        "bytes": 64682,
        "sha256": "76838ac4a887583ed26d785d22e16ccd753a23a59ba40fd8c6b860de63116ee4"
    },
    "/home/qian-qi/.cache/ndu-generation-owner-rust-build-282018167c22-v5/build_run_v1/RESULT.json": {
        "bytes": 6025693,
        "sha256": "fd2e634383493b093d08a1d05bd1315740102445738d65adc7763eb1db2e2bdd"
    },
    "/home/qian-qi/.cache/ndu-generation-owner-rust-build-282018167c22-v2/empty_git_config": {
        "bytes": 0,
        "sha256": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
    },
    "/home/qian-qi/.cache/ndu-native35-qualification-282018167c22-v1/unit29_v3/RESULT.json": {
        "bytes": 1299038,
        "sha256": "7cb64657a23f91ed972d8d90987e0510084a275d2cf38f8bb4f168b9f9d53f80"
    },
    "/home/qian-qi/.cache/ndu-native35-qualification-282018167c22-v1/unit29_v3/SOURCE_TREE.json": {
        "bytes": 1788354,
        "sha256": "37d0a16d92bdd721b94019d41443c37407d188c51b548f34c37c5320493a951f"
    },
    "/home/qian-qi/.cache/ndu-native35-qualification-282018167c22-v1/source_v5/owned_command.py": {
        "bytes": 11465,
        "sha256": "ff34751cdaea344b186b7df44b94710aa2dbce6ac16ee36c59aa3b46b28cfb0d"
    },
    "/home/qian-qi/.cache/ndu-native35-qualification-282018167c22-v1/source_v5/native35_disk.py": {
        "bytes": 20891,
        "sha256": "b8f810d17ccfb992163f155819ec53774a3fddf8612a1c9159426ff5c601f2b0"
    },
    "/home/qian-qi/.cache/ndu-native35-qualification-282018167c22-v1/source_v5/native35_proc.py": {
        "bytes": 10139,
        "sha256": "8dae83824fa108e7151044d662dfba22ca81a49446760d08f40fcc69c6636f89"
    },
    "/home/qian-qi/.cache/ndu-native35-qualification-282018167c22-v1/source_v5/native35_tests.py": {
        "bytes": 20637,
        "sha256": "ff6be5bb1d304f81621c6165d8c5bbc180f66722252964c81eb137a321d22803"
    },
    "/home/qian-qi/.cache/ndu-native35-qualification-282018167c22-v1/source_v5/TEST_PLAN.json": {
        "bytes": 22319,
        "sha256": "56fad42ba0dcbce101d484402963094a3e54f9cb223273d284f0b6faa2413022"
    },
    "/home/qian-qi/.cache/ndu-native35-qualification-282018167c22-v1/source_v5/SOURCE_FREEZE.json": {
        "bytes": 5977,
        "sha256": "c6bdbc3a4edde8864c4da9d4cf143db28a3677d503c45a66d9ad4c0133795dd7"
    }
}
RUNTIME_NAMES = {"run_native26.py", "native26_install.py", "native26_tests.py",
                 "SOURCE_TARGET_MAP.json", "SOURCE_CANDIDATES.json", "TEST_PLAN.json", "EXECUTION_PLAN.json"}
OLD_MODULES = ("byte_inputs", "build_profile", "worker_checks", "worker_inputs", "cargo_disk")
PARENT_MODULES = ("owned_command", "native35_disk", "native35_proc", "native35_tests")
NEW_MODULES = ("native26_install", "native26_tests")
START = time.monotonic()
STAGE = sys.argv[2] if len(sys.argv) == 7 and sys.argv[1] == "--stage" else ""
WORK, FINAL = START + 1680, START + 1760
OUTPUT = ROOT / "finite_recursive26_run_v1"
AUTH_PATH = ROOT / "transport_finite_recursive26_v1/AUTH.json"
BOOT = {"read_bytes": 0, "read_calls": 0, "write_bytes": 0}
BOOT_SEEN = {}
META_WRITTEN = 0
OUTPUT_CREATED = False
LAST_RESULT = None
bio = checks = build_profile = inputs = install = tests = disk = proc = parent_tests = None

def need(ok, rule):
    if not ok:
        raise RuntimeError(rule)

def digest(raw):
    return {"bytes": len(raw), "sha256": sha256(raw).hexdigest()}

def boot_stamp(st):
    return (st.st_dev, st.st_ino, st.st_mode, st.st_uid, st.st_gid,
            st.st_nlink, st.st_size, st.st_mtime_ns, st.st_ctime_ns)

def boot_read(path, expected=None, deadline=None):
    deadline = WORK if deadline is None else deadline
    need(time.monotonic() < deadline, "bootstrap_deadline")
    path = Path(path)
    before = path.lstat()
    cap = expected["bytes"] if expected is not None else 65536
    need(path.resolve(strict=True) == path and stat.S_ISREG(before.st_mode) and
         before.st_nlink == 1 and 0 <= before.st_size <= cap <= 2 * 1024 ** 2, "bootstrap_regular_bound")
    need(BOOT["read_bytes"] + before.st_size + 1 <= 2 * 1024 ** 2 and
         BOOT["read_calls"] < 32, "bootstrap_read_budget")
    BOOT["read_calls"] += 1
    with path.open("rb") as stream:
        need(boot_stamp(os.fstat(stream.fileno())) == boot_stamp(before), "bootstrap_open_identity")
        raw = stream.read(before.st_size + 1)
        BOOT["read_bytes"] += len(raw)
        need(boot_stamp(os.fstat(stream.fileno())) == boot_stamp(before), "bootstrap_open_after")
    need(boot_stamp(path.lstat()) == boot_stamp(before) and len(raw) == before.st_size, "bootstrap_complete")
    if expected is not None:
        need(digest(raw) == expected, "bootstrap_fixed_pin:" + path.name)
    BOOT_SEEN[str(path)] = {"pin": digest(raw), "metadata": list(boot_stamp(before))}
    return raw

def put(name, value):
    global META_WRITTEN
    raw = (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()
    need(len(raw) <= 8 * 1024 ** 2 - META_WRITTEN, "cumulative_new_metadata_limit")
    META_WRITTEN += len(raw)
    if bio is not None:
        bio.write_new(OUTPUT / name, raw)
    else:
        need(BOOT["write_bytes"] + len(raw) <= 2 * 1024 ** 2, "bootstrap_write_bound")
        with (OUTPUT / name).open("xb") as stream:
            count = stream.write(raw)
            BOOT["write_bytes"] += count
            need(count == len(raw), "bootstrap_complete_write")
            stream.flush()
            os.fsync(stream.fileno())
        fd = os.open(OUTPUT, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
    return digest(raw)

def pinned(path, expected, deadline):
    actual, raw, metadata = bio.read_file(path, deadline, expected["bytes"], keep=True)
    need(actual == expected, "fixed_input:" + str(path))
    return raw, metadata

def closed_command(command):
    receipt, expected = command["receipt"], command["expected_exit"]
    need(command["complete"] is True and expected in (0, 1) and
         receipt["returncode"] == expected and
         all(receipt[k] is True for k in ("started", "wait_returned", "waitpid_ECHILD", "process_group_absent")) and
         receipt["eof"] == {"stdout": True, "stderr": True} and receipt["cleanup_error"] is None and
         receipt["passed"] is (expected == 0) and
         receipt["first_error"] == (None if expected == 0 else
             {"type": "RuntimeError", "message": "child_exit_nonzero"}),
         "retained_original_owner_closed_command")

def closed_h(h):
    need(type(h) is dict and set(h) == {"job_id", "request_digest", "exit_code", "complete",
         "durable", "terminal_confirmed", "stdout_eof", "stderr_eof"} and
         type(h["job_id"]) is str and 0 < len(h["job_id"]) <= 128 and
         set(h["job_id"]) <= set("0123456789abcdef-") and
         type(h["request_digest"]) is str and len(h["request_digest"]) == 64 and
         set(h["request_digest"]) <= set("0123456789abcdef") and
         type(h["exit_code"]) is int and h["exit_code"] == 0 and
         all(h[k] is True for k in ("complete", "durable", "terminal_confirmed",
                                  "stdout_eof", "stderr_eof")), "closed_actual_unit29_H")

def saved_parents(raw, profile):
    parent = json.loads(raw[str(V16_OUTPUT / "RESULT.json")])
    probe = json.loads(raw[str(C01_OUTPUT / "RESULT.json")])
    remaining = json.loads(raw[str(REMAINING_OUTPUT / "RESULT.json")])
    need(parent["schema"] == "ndu.worker.joint-original17-audio23.root-joined-epoch.v16" and
         parent["passed"] is False and parent["passed_cases"] == 6 and
         parent["source_freeze_sha256"] == "05cf7d6e04b14f260f218ac55e836541e074cfa67e3c1837d923dbe433c2016e" and
         parent["source_before"] == parent["source_after"] and
         parent["cleanup_errors"] == parent["python_cleanup"] == [] and
         parent["phases"] == {"admission": "completed", "warm": "completed",
             "profile": "completed", "compile": "completed", "borrow": "incomplete",
             "runtime": "not_run", "memory": "not_run", "audio": "not_run"} and
         [c["name"] for c in parent["commands"]] ==
             ["six_explicit_profile_tests", "compile_real_worker_host", "C01"],
         "retained_actual_v16_failure_and_real_compile")
    for command in parent["commands"][:2]:
        closed_command(command)
    need(parent["host_runtime_epoch"]["admitted"] is True and
         parent["host_runtime_epoch"]["first_error"] is None and
         all(parent["host_runtime_epoch"]["snapshots"][k]["profile"] == profile and
             parent["host_runtime_epoch"]["snapshots"][k]["equal_expected"] is True
             for k in ("before", "after")), "same_saved_current_compiler_epoch")
    need(probe["passed"] is probe["C01_passed"] is True and
         probe["first_error"] is None and probe["cleanup_errors"] == probe["python_cleanup"] == [] and
         probe["Cargo_calls"] == 0 and probe["actual_owner_attempts"] == 1 and
         probe["inputs_before"] == probe["inputs_after"] and
         probe["library_before"] == probe["library_after"] and
         probe["parent"]["result"] == EXTERNAL[str(V16_OUTPUT / "RESULT.json")] and
         len(probe["commands"]) == 1 and probe["commands"][0]["name"] == "C01",
         "actual_separate_C01_pass")
    closed_command(probe["commands"][0])
    need(remaining["schema"] == "hepta.worker-v16.remaining33.v1" and
         remaining["passed"] is True and remaining["passed_cases"] == 33 and
         remaining["first_error"] is None and
         remaining["cleanup_errors"] == remaining["python_cleanup"] == [] and
         remaining["inputs_before"] == remaining["inputs_after"] and
         remaining["artifacts_before"] == remaining["artifacts_after"] and
         remaining["old_v16_passed"] is remaining["whole40_passed"] is False and
         remaining["Cargo_calls"] == remaining["C01_calls"] == 0 and
         remaining["C01_parent"]["result"] == EXTERNAL[str(C01_OUTPUT / "RESULT.json")] and
         remaining["retained_v16"]["result"] == EXTERNAL[str(V16_OUTPUT / "RESULT.json")] and
         [c["name"] for c in remaining["commands"]] == ["C02", "C03", "C04",
             "four_worker_host_paths", "three_worker_memory_tests", "audio_23_list", "audio_23_run"],
         "actual_remaining33_no_reclassification")
    for command in remaining["commands"]:
        closed_command(command)
    original = parent["artifacts"]
    artifacts = {"test": original["test"], "lib_test": original["lib_test"],
                 **original["libraries"]}
    need(set(artifacts) == {"test", "lib_test", "codex_hepta_infer_worker_host", "codex_hepta_ndu"},
         "four_real_parent_artifacts")
    for name, row in artifacts.items():
        path, record = Path(row["path"]), row["compiler_artifact"]
        need(path.parent == TARGET / "x86_64-unknown-linux-gnu/ci-test/deps" and
             record["reason"] == "compiler-artifact" and str(path) in record["filenames"] and
             row["path"] == remaining["artifacts_before"][name]["path"] and
             row["pin"] == remaining["artifacts_before"][name]["pin"],
             "same_executed_parent_artifacts")
    snapshots = parent["new_cache_checks"]
    need(len(snapshots) == 2 and all(s["complete"] is True and s["bytes"] == 343508292 and
         len(s["files"]) == 2268 for s in snapshots) and
         {k: r["pin"] for k, r in snapshots[0]["files"].items()} ==
         {k: r["pin"] for k, r in snapshots[1]["files"].items()}, "same_closed_owned_cache_content")
    return parent, artifacts, {"files": {k: r["pin"] for k, r in snapshots[-1]["files"].items()}}

def environment(profile):
    toolchain = Path(profile["toolchain"])
    env = {"PATH": str(toolchain / "bin") + ":/usr/bin:/bin", "LANG": "C.UTF-8",
        "LC_ALL": "C.UTF-8", "TMPDIR": str(OUTPUT / "tmp"), "CARGO_HOME": str(CACHE),
        "CARGO_TARGET_DIR": str(TARGET), "CARGO_NET_OFFLINE": "true", "CARGO_TERM_COLOR": "never",
        "CARGO_INCREMENTAL": "0", "RUST_BACKTRACE": "0", "RUSTC": str(toolchain / "bin/rustc"),
        "RUSTDOC": str(toolchain / "bin/rustdoc"), "CC": "/usr/bin/x86_64-linux-gnu-gcc-13",
        "AR": "/usr/bin/x86_64-linux-gnu-ar", "CARGO_TARGET_X86_64_UNKNOWN_LINUX_GNU_LINKER":
        "/usr/bin/x86_64-linux-gnu-gcc-13", "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_CONFIG_GLOBAL": str(bio.ROOT / "empty_git_config"), "GIT_TERMINAL_PROMPT": "0",
        "GIT_NO_LAZY_FETCH": "1"}
    if STAGE == "cli6":
        env["HEPTA_COGNITIVE_TEST_CODEX_EXE"] = tests.CLI["path"]
    return env


def limits():
    return {"H_seconds": 1800, "memory_bytes": 8589934592, "cpu_percent": 200,
        "work_seconds": 1680, "final_seconds": 1760, "compile_seconds": 1500,
        "list_seconds": 10, "unit_group_seconds": 60,
        "compile_stream_bytes_each": 16 * 1024 ** 2, "test_stream_bytes_each": 1024 ** 2,
        "artifact_bytes_each": 512 * 1024 ** 2, "artifact_bytes_total": 1024 ** 3,
        "read_bytes": 8 * 1024 ** 3, "read_calls": 200000, "write_bytes": 1024 ** 3,
        "metadata_bytes": 8 * 1024 ** 2, "output_bytes": 1024 ** 3, "output_files": 256,
        "disk_total_bytes": 20 * 1024 ** 3, "disk_active_bytes": 12 * 1024 ** 3,
        "disk_free_reserve_bytes": 2 * 1024 ** 3, "disk_free_interval_ns": 1000000000,
        "disk_free_sample_cap": 4096, "bootstrap_bytes": 2 * 1024 ** 2, "bootstrap_reads": 32}


def admit_native35(authorization, evidence, raw, profile, cache_manifest):
    need(type(authorization) is dict and set(authorization) == {"unit29", "cli6"},
         "two_concrete_Native35_actuals_required")
    unit_auth, cli_auth = authorization["unit29"], authorization["cli6"]
    need(type(unit_auth) is dict and set(unit_auth) == {"result", "tree", "H"} and
         type(cli_auth) is dict and set(cli_auth) == {"result", "H"},
         "Native35_actual_slots_complete")
    prior_freeze = json.loads(raw[str(PARENT_SOURCE / "SOURCE_FREEZE.json")])
    need(prior_freeze["roots"] == {"root": str(ROOT), "source_root": str(PARENT_SOURCE),
         "tree": str(TREE), "target": str(TARGET), "cache": str(CACHE)}, "same_parent_runtime_roots")
    original_parents = {name: EXTERNAL[str(path / "RESULT.json")] for name, path in
        (("v16", V16_OUTPUT), ("C01", C01_OUTPUT), ("remaining33", REMAINING_OUTPUT),
         ("native29_v3", ROOT / "unit29_v3"))}
    accepted = {}
    for stage, directory, auth, count, command_count in (
        ("unit29", UNIT_OUTPUT, unit_auth, 29, 9), ("cli6", CLI_OUTPUT, cli_auth, 6, 4)):
        closed_h(auth["H"])
        row = json.loads(evidence(directory / "RESULT.json", auth["result"]))
        need(row["schema"] == "hepta.native35.stage.v1" and row["stage"] == stage and
             row["passed"] is True and row["passed_cases"] == count and
             row["expected_cases"] == count and row["expected_commands"] == command_count and
             row["first_error"] is None and row["cleanup_errors"] == row["python_cleanup"] == [] and
             row["source_before"] == row["source_after"] and row["inputs_before"] == row["inputs_after"] and
             row["source_freeze_sha256"] == PARENT_FREEZE_PIN["sha256"] and
             row["parents"]["pins"] == original_parents and row["tree_after_complete"] is True and
             row["old_v16_passed"] is row["old40_single_run_passed"] is row["original40_rerun"] is False and
             row["Cargo_calls"] == (1 if stage == "unit29" else 0) and
             row["actual_owner_attempts"] == row["actual_started_count"] == command_count,
             "actual_complete_Native35_stage_not_a_template")
        phases = {"admission": "completed", "install": "completed" if stage == "unit29" else "not_run",
                  "compile": "completed" if stage == "unit29" else "not_run", "tests": "completed"}
        need(row["phases"] == phases and row["Owner_successor_pin"] ==
             EXTERNAL[str(PARENT_SOURCE / "owned_command.py")] and
             row["disk_policy"] == "hepta.native35.remaining-growth-free-reserve.v1" and
             row["headroom_admission"]["admitted"] is True, "same_accepted_parent_epoch_and_free_policy")
        required_sources = {**{str(PARENT_SOURCE / n): p for n, p in prior_freeze["files"].items()},
                            str(PARENT_SOURCE / "SOURCE_FREEZE.json"): PARENT_FREEZE_PIN}
        need(all(row["source_before"][p]["pin"] == pin for p, pin in required_sources.items()),
             "saved_parent_source_complete_fixed_pins")
        need(all(row["inputs_before"][p]["pin"] == pin for p, pin in prior_freeze["external_files"].items()),
             "saved_parent_all_external_pins")
        groups = {g["id"]: g for g in parent_tests.GROUPS.values() if g["stage"] == stage}
        seen = row["tests"]
        need(seen["stage"] == stage and seen["passed"] is True and seen["passed_cases"] == count and
             seen["first_error"] is None and seen["after_errors"] == [] and
             set(seen["groups"]) == set(groups) and
             seen["artifact_before"] == seen["artifact_after"], "all_parent_test_groups_complete")
        for name, expected in groups.items():
            actual = seen["groups"][name]
            need(actual["passed"] is True and
                 actual["list_status"] == actual["run_status"] == "completed" and
                 len(actual["listed_names"]) == len(actual["actual_names"]) == len(actual["passed_names"]) ==
                 expected["count"] and
                 sorted(actual["listed_names"]) == sorted(actual["actual_names"]) ==
                 sorted(actual["passed_names"]) == sorted(expected["names"]) and
                 actual["cases"] == {n: "passed" for n in expected["names"]},
                 "exact_preceding_test_names_no_empty_filter")
        commands = (["compile_native35_three_lib_tests"] if stage == "unit29" else []) + [
            name + suffix for name in groups for suffix in ("_list", "_run")]
        need([c["name"] for c in row["commands"]] == commands and len(commands) == command_count,
             "exact_preceding_owner_command_inventory")
        for command in row["commands"]:
            need(command["expected_exit"] == 0, "preceding_expected_success")
            closed_command(command)
        for side in ("before", "after"):
            snapshot = json.loads(evidence(directory / ("COMPILER_" + side.upper() + ".json"),
                                           row["compiler_snapshots"][side]))
            need(snapshot == profile, "same_preceding_complete_compiler_profile")
        passes = row["cache_snapshots"]
        need(len(passes) == 2 and all(p["complete"] is True and p["bytes"] == 343508292 and
             len(p["files"]) == 2268 and {n: v["pin"] for n, v in p["files"].items()} ==
             cache_manifest["files"] for p in passes), "same_preceding_complete_owned_cache")
        need(set(row["artifacts"]) == set(parent_tests.PACKAGES) and
             {p: a["pin"] for p, a in row["artifacts"].items()} == seen["artifact_before"],
             "three_original_default_artifacts_really_used")
        if stage == "cli6":
            need(row["CLI_AppServer_fixed_tests_passed"] is True and row["unit29_parent"] == unit_auth and
                 seen["CLI_before"] == seen["CLI_after"] ==
                 {k: parent_tests.CLI[k] for k in ("bytes", "sha256")}, "actual_CLI6_not_version_only")
        accepted[stage] = row
    unit, cli = accepted["unit29"], accepted["cli6"]
    need(unit["source_tree_manifest"] == cli["source_tree_manifest"] == unit_auth["tree"] and
         unit["artifacts"] == cli["artifacts"], "same_successful_tree_and_default_artifacts")
    tree = json.loads(evidence(UNIT_OUTPUT / "SOURCE_TREE.json", unit_auth["tree"]))
    need(len(tree) == 10494 and sum(p["bytes"] for p in tree.values()) == 110737433,
         "accepted_complete_after_fix_Native35_tree")
    summary = {stage: {"result": authorization[stage]["result"], "H": authorization[stage]["H"],
        "passed_cases": accepted[stage]["passed_cases"], "source_tree": accepted[stage]["source_tree_manifest"],
        "source_freeze": PARENT_FREEZE_PIN, "actual_command_count": len(accepted[stage]["commands"])}
        for stage in accepted}
    return tree, unit["artifacts"], summary


def original_artifact_observation(artifacts, deadline):
    need(set(artifacts) == set(parent_tests.PACKAGES) and
         all(type(a["pin"]["bytes"]) is int and 0 < a["pin"]["bytes"] <= 512 * 1024 ** 2
             for a in artifacts.values()) and
         sum(a["pin"]["bytes"] for a in artifacts.values()) <= 1024 ** 3,
         "three_previous_default_artifact_read_bound")
    seen = {}
    for package, artifact in artifacts.items():
        path = Path(artifact["path"])
        before = list(bio.stamp(path.lstat()))
        pin = parent_tests._artifact(artifact, package, TREE, TARGET, deadline)
        need(list(bio.stamp(path.lstat())) == before, "previous_default_artifact_stable_read")
        seen[package] = {"path": str(path), "pin": pin, "metadata": before}
    return seen

def main():
    global bio, checks, build_profile, inputs, install, tests, disk, proc, parent_tests
    global OUTPUT_CREATED, LAST_RESULT
    need(STAGE == "finite26", "explicit_finite_recursive26_stage")
    OUTPUT.mkdir(mode=0o700)
    OUTPUT_CREATED = True
    result = {"schema": "hepta.native26.stage.v1", "stage": STAGE, "passed": False,
        "first_error": None, "cleanup_errors": [], "passed_cases": 0,
        "phases": {k: "not_run" for k in ("admission", "install", "compile", "tests")},
        "old_v16_passed": False, "old40_single_run_passed": False,
        "original40_rerun": False, "Native35_rerun": False, "CLI_calls": 0, "Cargo_calls": 0,
        "expected_cases": 26, "expected_commands": 3, "inputs_before": {},
        "inputs_after": {}, "source_before": {}, "source_after": {},
        "compiler_snapshots": {}, "commands": [], "artifact": None,
        "default_artifacts_before": {}, "default_artifacts_after": {},
        "source_tree_manifest": None, "tree_after_complete": False, "headroom_admission": None,
        "disk_policy": "hepta.native35.remaining-growth-free-reserve.v1", "Owner_successor_pin": None}
    LAST_RESULT = result
    expected_inputs, before_raw = dict(EXTERNAL), {}
    expected_profile = freeze = authority = cache_manifest = current_tree = meter = None
    default_artifacts = None
    phase = None
    def evidence(path, pin):
        need(type(pin) is dict and set(pin) == {"bytes", "sha256"} and
             type(pin["bytes"]) is int and 0 <= pin["bytes"] <= 8 * 1024 ** 2 and
             type(pin["sha256"]) is str and len(pin["sha256"]) == 64 and
             set(pin["sha256"]) <= set("0123456789abcdef"), "fixed_evidence_pin")
        raw, metadata = pinned(path, pin, WORK)
        expected_inputs[str(path)], before_raw[str(path)] = pin, raw
        result["inputs_before"][str(path)] = {"pin": pin, "metadata": metadata}
        return raw
    try:
        phase = "admission"
        result["phases"][phase] = "started"
        need(sys.executable == "/usr/bin/python3.14" and len(sys.argv) == 7 and
             sys.argv[1] == "--stage" and sys.argv[3] == "--source-freeze-sha256" and
             sys.argv[5] == "--authority-sha256" and
             all(len(x) == 64 and set(x) <= set("0123456789abcdef") for x in (sys.argv[4], sys.argv[6])),
             "fixed_native_python_stage_and_pins")
        freeze_raw, auth_raw = boot_read(SOURCE / "SOURCE_FREEZE.json"), boot_read(AUTH_PATH)
        need(sha256(freeze_raw).hexdigest() == sys.argv[4] and
             sha256(auth_raw).hexdigest() == sys.argv[6], "Root_fixed_freeze_authority")
        freeze, authority = json.loads(freeze_raw), json.loads(auth_raw)
        roots = {"root": str(ROOT), "source_root": str(SOURCE), "tree": str(TREE),
                 "target": str(TARGET), "cache": str(CACHE)}
        paths = {**roots, "output_root": str(OUTPUT), "authority": str(AUTH_PATH),
                 "parent_source": str(PARENT_SOURCE), "unit29": str(UNIT_OUTPUT), "cli6": str(CLI_OUTPUT)}
        parents = {name: EXTERNAL[str(path / "RESULT.json")] for name, path in
                   (("v16", V16_OUTPUT), ("C01", C01_OUTPUT), ("remaining33", REMAINING_OUTPUT),
                    ("native29_v3", ROOT / "unit29_v3"))}
        need(freeze["schema"] == "hepta.native26.source-freeze.v1" and
             freeze["roots"] == roots and freeze["external_files"] == EXTERNAL and
             set(freeze["files"]) == RUNTIME_NAMES, "complete_fixed_native26_source_closure")
        need(set(authority) == {"schema", "approved", "source_freeze_sha256", "stage", "paths",
             "parents", "Native35_actual", "Cargo_allowed", "source_overlay_allowed", "limits"} and
             authority["schema"] == "hepta.native26.authority.v1" and authority["approved"] is True and
