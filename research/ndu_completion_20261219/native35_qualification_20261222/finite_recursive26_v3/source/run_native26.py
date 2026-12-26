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
SOURCE = ROOT / "finite_recursive26_source_v3"
PARENT_SOURCE = ROOT / "source_cli6_v7"
UNIT_SOURCE = ROOT / "source_v5"
UNIT_OUTPUT = ROOT / "unit29_v5"
CLI_OUTPUT = ROOT / "cli6_v7"
CACHE_FAILURE_OUTPUT = ROOT / "cli6_v6"
SHORT_TMP = Path("/home/qian-qi/.cache/n35c6-282018167c22-v2")
RETAINED_SHORT_TMP = Path("/home/qian-qi/.cache/n35c6-282018167c22-v1")
OLD_SOURCE = Path("/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v16/source_v1")
TREE = Path("/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v6/checkout_v1")
TARGET = Path("/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v6/target_v1")
CACHE = Path("/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v6/dependency_run_v1/cargo_home")
PROFILE = Path("/home/qian-qi/.cache/ndu-worker-compiler-profile-diagnostic-282018167c22-v1/diagnostic_run_v1/CURRENT_PROFILE_1.json")
V16_OUTPUT = OLD_SOURCE.parent / "validation_run_v1"
C01_OUTPUT = Path("/home/qian-qi/.cache/ndu-worker-v16-borrow-hostdeps-282018167c22-v1/probe_run_v1")
REMAINING_OUTPUT = Path("/home/qian-qi/.cache/ndu-worker-v16-remaining33-282018167c22-v1/run_v1")
PRIOR = Path("/home/qian-qi/.cache/ndu-generation-owner-rust-build-282018167c22-v5/build_run_v1/RESULT.json")
UNIT_FREEZE_PIN = {"bytes":5977,"sha256":"c6bdbc3a4edde8864c4da9d4cf143db28a3677d503c45a66d9ad4c0133795dd7"}
PARENT_FREEZE_PIN = {"bytes":8016,"sha256":"b08b1c7ac4cf07bf6e2f13aaec4d2e180f95736c2c4897fd731bade01af86972"}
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
    },
    "/home/qian-qi/.cache/ndu-native35-qualification-282018167c22-v1/source_cli6_v7/owned_command.py": {
        "bytes": 11465,
        "sha256": "ff34751cdaea344b186b7df44b94710aa2dbce6ac16ee36c59aa3b46b28cfb0d"
    },
    "/home/qian-qi/.cache/ndu-native35-qualification-282018167c22-v1/source_cli6_v7/native35_disk.py": {
        "bytes": 22888,
        "sha256": "30d5e754b7df68ed3f7e8e1adf640246ab41f9725327e50981824ad8c7c0b486"
    },
    "/home/qian-qi/.cache/ndu-native35-qualification-282018167c22-v1/source_cli6_v7/native35_proc.py": {
        "bytes": 10139,
        "sha256": "8dae83824fa108e7151044d662dfba22ca81a49446760d08f40fcc69c6636f89"
    },
    "/home/qian-qi/.cache/ndu-native35-qualification-282018167c22-v1/source_cli6_v7/native35_tests.py": {
        "bytes": 20637,
        "sha256": "ff6be5bb1d304f81621c6165d8c5bbc180f66722252964c81eb137a321d22803"
    },
    "/home/qian-qi/.cache/ndu-native35-qualification-282018167c22-v1/source_cli6_v7/TEST_PLAN.json": {
        "bytes": 28565,
        "sha256": "d0fc218e2079300200d21121052532f828b6816b757871a148fa8400cd5b3862"
    },
    "/home/qian-qi/.cache/ndu-native35-qualification-282018167c22-v1/source_cli6_v7/SOURCE_FREEZE.json": {
        "bytes": 8016,
        "sha256": "b08b1c7ac4cf07bf6e2f13aaec4d2e180f95736c2c4897fd731bade01af86972"
    },
    "/home/qian-qi/.cache/ndu-native35-qualification-282018167c22-v1/source_cli6_v7/native_cli6.py": {
        "bytes": 13541,
        "sha256": "85a66fa133ed28adc1276af25f0590ab98388996013ad40454988e1528391b2b"
    },
    "/home/qian-qi/.cache/ndu-native35-qualification-282018167c22-v1/cli6_v6/RESULT.json": {
        "bytes": 49350,
        "sha256": "817aa1b86c3fa98d51b856ad7c5f806bc934b89af9f52f102061987bd9035fa8"
    },
    "/home/qian-qi/.cache/ndu-native35-qualification-282018167c22-v1/cli6_v6/COMPILER_BEFORE.json": {
        "bytes": 64682,
        "sha256": "76838ac4a887583ed26d785d22e16ccd753a23a59ba40fd8c6b860de63116ee4"
    },
    "/home/qian-qi/.cache/ndu-native35-qualification-282018167c22-v1/cli6_v6/COMPILER_AFTER.json": {
        "bytes": 64682,
        "sha256": "76838ac4a887583ed26d785d22e16ccd753a23a59ba40fd8c6b860de63116ee4"
    },
    "/home/qian-qi/.cache/ndu-native35-qualification-282018167c22-v1/cli6_v6/OUTPUT_MANIFEST.json": {
        "bytes": 527,
        "sha256": "c54c6106935ac28c55754ed96eaab950e60ab2b1d7fc20a1565d62123256802d"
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
OUTPUT = ROOT / "finite_recursive26_run_v3"
AUTH_PATH = ROOT / "transport_finite_recursive26_v3/AUTH.json"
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


def retained_cli6_cache_failure(raw, profile, cache_manifest):
    failed = json.loads(raw[str(CACHE_FAILURE_OUTPUT / "RESULT.json")])
    manifest = json.loads(raw[str(CACHE_FAILURE_OUTPUT / "OUTPUT_MANIFEST.json")])
    need(failed["schema"] == "hepta.native35.stage.v1" and failed["stage"] == "cli6" and
         failed["passed"] is False and failed["passed_cases"] == 0 and
         failed["source_freeze_sha256"] == "41c01dcf0b3c0923f900070d3476a4a8e0af9766036adfd9a2919f005f2dd0bf" and
         failed["first_error"] == {"type": "RuntimeError", "message": "single_new_cache_file"} and
         failed["Cargo_calls"] == failed["actual_owner_attempts"] == failed["actual_started_count"] == 0 and
         failed["commands"] == [] and failed["source_before"] == failed["source_after"] and
         failed["inputs_before"] == failed["inputs_after"] and failed["python_cleanup"] == [] and
         failed["phases"] == {"admission": "incomplete", "install": "not_run",
                              "compile": "not_run", "tests": "not_run"} and
         failed["cleanup_errors"] == [{"phase": "owned_cache_after", "type": "RuntimeError",
                                      "message": "new_cache_first_pass_complete"}],
         "retained_cli6_v6_zero_Owner_cache_admission_failure")
    expected = {name: EXTERNAL[str(CACHE_FAILURE_OUTPUT / name)]
                for name in ("RESULT.json", "COMPILER_BEFORE.json", "COMPILER_AFTER.json")}
    need(manifest["files"] == expected and
         manifest["metadata_bytes_before_manifest"] == manifest["output_bytes_before_manifest"] == 178714,
         "retained_cli6_v6_complete_three_payload_manifest")
    for side in ("before", "after"):
        name = "COMPILER_" + side.upper() + ".json"
        need(failed["compiler_snapshots"][side] == expected[name] == EXTERNAL[str(PROFILE)] and
             json.loads(raw[str(CACHE_FAILURE_OUTPUT / name)]) == profile,
             "retained_cli6_v6_compiler_full_bytes")
    first, last = failed["cache_snapshots"]
    need(first["complete"] is False and first["bytes"] == 266708 and len(first["files"]) == 3 and
         all(row["pin"] == cache_manifest["files"][rel] for rel, row in first["files"].items()) and
         last == {"complete": False, "files": {}, "bytes": 0},
         "retained_cli6_v6_partial_cache_not_completed")
    short = failed["short_tmp"]
    need(short["created"] is True and short["path"] == str(RETAINED_SHORT_TMP) and
         short["identity"] == list(disk.RETAINED_CLI6_SHORT_IDENTITY) and
         len(short["observations"]) == 2 and
         [r["label"] for r in short["observations"]] == ["created_empty", "final_empty"] and
         all(r["complete"] is True and r["first_error"] is None and not r["remaining_entries"]
             and r["metadata_before"] == r["metadata_after"] for r in short["observations"]),
         "retained_cli6_v6_created_empty_short_root")
    return {"result": expected["RESULT.json"], "manifest":
        EXTERNAL[str(CACHE_FAILURE_OUTPUT / "OUTPUT_MANIFEST.json")],
        "passed": False, "passed_cases": 0, "Cargo_calls": 0, "Owner_calls": 0,
        "first_error": failed["first_error"], "cleanup_errors": failed["cleanup_errors"],
        "cache_prefix": first, "short_root_identity": short["identity"],
        "failed_pack_metadata_saved": False, "current_nlink_not_backfilled": True,
        "original_H": {"job_id": "1a2b00cf71e-d253-2b20f",
            "request_digest": "80a00bd50fd8a10949b7e834e45b3a090e033bbbde227ceff37ddebc88fb1e58",
            "exit_code": 1, "historical_failure_preserved": True}}


def cache_recovery_binding(binding, cache_manifest, raw, evidence):
    need(type(binding) is dict and set(binding) ==
         {"inventory", "repair", "publication_commit", "root_reviewed_success"} and
         binding["root_reviewed_success"] is True and
         type(binding["publication_commit"]) is str and len(binding["publication_commit"]) == 40 and
         set(binding["publication_commit"]) <= set("0123456789abcdef"),
         "Root_reviewed_actual_cache_recovery_required")
    documents, seen = {}, set(raw)
    for role in ("inventory", "repair"):
        row = binding[role]
        need(type(row) is dict and set(row) == {"path", "pin", "H"} and
             type(row["path"]) is str and len(row["path"]) <= 4096 and
             Path(row["path"]).is_absolute() and row["path"] not in seen and
             Path(row["path"]) != SOURCE and
             not any(Path(row["path"]).is_relative_to(p) for p in (SOURCE, OUTPUT, TREE, CACHE,
                                                                  SHORT_TMP, RETAINED_SHORT_TMP)),
             "two_distinct_readonly_recovery_evidence_paths")
        closed_h(row["H"])
        seen.add(row["path"])
        documents[role] = json.loads(evidence(Path(row["path"]), row["pin"]))
        need(type(documents[role]) is dict, "recovery_original_JSON_object")
    inventory = documents["inventory"]
    need(inventory["schema"] == "hepta.native35.cache2268.inventory.v1" and
         inventory["inventory_complete"] is True and inventory["first_error"] is None and
         inventory["errors"] == [] and len(inventory["files"]) == 2278 and
         inventory["manifest_projection"] == {"source": str(V16_OUTPUT / "RESULT.json"),
             "field": "new_cache_checks[-1].files", "manifest_files": 2268,
             "manifest_bytes": 343508292, "extra_fixed_aliases": 10, "alias_bytes": 77310790,
             "all_distinct_names": 2278, "all_payload_bytes": 420819082},
         "actual_complete_original_2268_plus_ten_alias_inventory")
    pairs = json.loads(raw[str(OLD_SOURCE / "CACHE_LINK_PAIRS.json")])["pairs"]
    expected = dict(cache_manifest["files"])
    expected.update((p["alias"], p["pin"]) for p in pairs)
    observed = {}
    for row in inventory["files"]:
        name = row["relative"]
        need(name in expected and name not in observed and row["expected_pin"] == row["actual_pin"] ==
             expected[name] and row["stable"] is row["pin_matches"] is row["final_metadata_equal"] is True,
             "complete_inventory_all_original_content_pins")
        observed[name] = row["actual_pin"]
    need(observed == expected, "complete_inventory_exact_names")
    # Root binds the successful repair's full original bytes and closed H. Its future
    # schema is not invented here; the unchanged live cache guard is still mandatory.
    return {"binding": binding, "inventory_complete": True,
        "inventory_original_cache_gate": inventory["cache_original_gate_passes_now"],
        "inventory_fixed_pair_integrity": inventory["fixed_pair_integrity_now"],
        "repair_full_original_pin_bound": True, "repair_schema_semantics":
            "Root reviewed actual success; no invented machine parser for a future schema",
        "live_original_guard_still_required": True}


def admit_native35(authorization, evidence, raw, profile, cache_manifest):
    need(type(authorization) is dict and set(authorization) == {"unit29", "cli6"},
         "two_concrete_Native35_actuals_required")
    unit_auth, cli_auth = authorization["unit29"], authorization["cli6"]
    need(type(unit_auth) is dict and set(unit_auth) == {"result", "tree", "H"} and
         type(cli_auth) is dict and set(cli_auth) == {"result", "H"},
         "Native35_actual_slots_complete")
    unit_freeze = json.loads(raw[str(UNIT_SOURCE / "SOURCE_FREEZE.json")])
    cli_freeze = json.loads(raw[str(PARENT_SOURCE / "SOURCE_FREEZE.json")])
    common = {"root": str(ROOT), "tree": str(TREE), "target": str(TARGET), "cache": str(CACHE)}
    need(unit_freeze["roots"] == {**common, "source_root": str(UNIT_SOURCE)} and
         cli_freeze["roots"] == {**common, "source_root": str(PARENT_SOURCE), "short_tmp": str(SHORT_TMP),
              "retained_short_tmp": str(RETAINED_SHORT_TMP)},
         "distinct_fixed_unit29_and_CLI6_runtime_roots")
    original_parents = {name: EXTERNAL[str(path / "RESULT.json")] for name, path in
        (("v16", V16_OUTPUT), ("C01", C01_OUTPUT), ("remaining33", REMAINING_OUTPUT),
         ("native29_v3", ROOT / "unit29_v3"))}
    accepted = {}
    for stage, directory, auth, count, command_count, source, prior_freeze, freeze_pin in (
        ("unit29", UNIT_OUTPUT, unit_auth, 29, 9, UNIT_SOURCE, unit_freeze, UNIT_FREEZE_PIN),
        ("cli6", CLI_OUTPUT, cli_auth, 6, 8, PARENT_SOURCE, cli_freeze, PARENT_FREEZE_PIN)):
        closed_h(auth["H"])
        row = json.loads(evidence(directory / "RESULT.json", auth["result"]))
        need(row["schema"] == "hepta.native35.stage.v1" and row["stage"] == stage and
             row["passed"] is True and row["passed_cases"] == count and
             row["expected_cases"] == count and row["expected_commands"] == command_count and
             row["first_error"] is None and row["cleanup_errors"] == row["python_cleanup"] == [] and
             row["source_before"] == row["source_after"] and row["inputs_before"] == row["inputs_after"] and
             row["source_freeze_sha256"] == freeze_pin["sha256"] and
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
        required_sources = {**{str(source / n): p for n, p in prior_freeze["files"].items()},
                            str(source / "SOURCE_FREEZE.json"): freeze_pin}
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
        commands = (["compile_native35_three_lib_tests"] + [
            name + suffix for name in groups for suffix in ("_list", "_run")] if stage == "unit29" else
            [name + "_list" for name in groups] + [
                name + "_exact_" + str(i + 1) for name, g in groups.items() for i in range(g["count"])])
        need([c["name"] for c in row["commands"]] == commands and len(commands) == command_count,
             "exact_preceding_owner_command_inventory")
        for command in row["commands"]:
            need(command["expected_exit"] == 0, "preceding_expected_success")
            closed_command(command)
        if stage == "cli6":
            need(row["CLI_successor"] == "hepta.native35.cli6-short-tmp-exact.v1" and
                 seen["mode"] == "two-inventories-six-independent-exact-processes" and
                 seen["expected_commands"] == commands, "new_CLI6_successor_not_old_group_processes")
            by_name = {c["name"]: c for c in row["commands"]}
            for name, group in groups.items():
                executable = row["artifacts"][group["package"]]["path"]
                actual = seen["groups"][name]
                need(actual["list_command"] == by_name[name + "_list"] and
                     by_name[name + "_list"]["argv"] ==
                     [executable, group["prefix"], "--list", "--color", "never"],
                     "same_two_exact_inventory_commands")
                expected_runs = []
                for i, test_name in enumerate(group["names"], 1):
                    item = by_name[name + "_exact_" + str(i)]
                    need(item["argv"] == [executable, test_name, "--exact", "--test-threads=1",
                         "--color", "never", "--format", "pretty"], "six_independent_exact_test_argv")
                    expected_runs.append(item)
                need(actual["run_commands"] == expected_runs, "same_six_original_Owner_run_receipts")
            short = row["short_tmp"]
            expected_labels = ["created_empty"] + [
                command + suffix for command in commands[2:] for suffix in ("_before", "_after")] + ["final_empty"]
            need(short["created"] is True and short["path"] == str(SHORT_TMP) and
                 short["mkdir_attempts"] == 1 and len(short["identity"]) == 5 and
                 [x["label"] for x in short["observations"]] == expected_labels and
                 all(x["complete"] is True and x["remaining_entries"] == [] and
                     x["first_error"] is None and x["metadata_before"] == x["metadata_after"]
                     for x in short["observations"]), "original_CLI6_short_namespace_closed_empty")
            retained = row["retained_cli6_v5"]
            need(retained["passed"] is False and retained["passed_cases"] == 0 and
                 retained["failed_cases"] == retained["unattempted_cases"] == 3 and
                 retained["result"] == {"bytes":1383931,
                     "sha256":"c671ac9b88a7feed1d1327760da50d0e350a50dbefb0fc928f8224dbe2cbde23"} and
                 retained["startup_error_before_wiremock_Drop_observed"] is None,
                 "failed_CLI6_v5_remains_failed")
            failed_v6 = retained_cli6_cache_failure(raw, profile, cache_manifest)
            need(row["retained_cli6_v6"] == failed_v6, "failed_CLI6_v6_remains_failed")
            recovery = cache_recovery_binding(row["cache_recovery"]["binding"], cache_manifest, raw, evidence)
            need(row["cache_recovery"] == recovery, "same_closed_actual_cache_recovery_consumed_by_CLI7")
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
        "source_freeze": UNIT_FREEZE_PIN if stage == "unit29" else PARENT_FREEZE_PIN,
        "actual_command_count": len(accepted[stage]["commands"])} for stage in accepted}
    summary["cli6"]["retained_cli6_v6"] = cli["retained_cli6_v6"]
    summary["cli6"]["cache_recovery"] = cli["cache_recovery"]
    return tree, unit["artifacts"], summary, cli["short_tmp"]["identity"]


def closed_short_tmp(expected_identity, row, deadline):
    bio.check_time(deadline)
    row.update(path=str(SHORT_TMP), complete=False, entries=[], lstat_attempts=0, scandir_attempts=0)
    row["lstat_attempts"] += 1
    before = SHORT_TMP.lstat()
    row["metadata_before"] = list(bio.stamp(before))
    identity = [before.st_dev, before.st_ino, before.st_mode, before.st_uid, before.st_gid]
    need(SHORT_TMP.resolve(strict=True) == SHORT_TMP and stat.S_ISDIR(before.st_mode) and
         stat.S_IMODE(before.st_mode) == 0o700 and before.st_uid == os.getuid() == os.geteuid() == 1000 and
         before.st_gid == os.getegid() and identity == expected_identity,
         "same_closed_CLI_short_directory_identity")
    row["scandir_attempts"] += 1
    scan, primary = os.scandir(SHORT_TMP), None
    try:
        for entry in scan:
            row["entries"].append(entry.name)
            raise RuntimeError("closed_CLI_short_directory_not_empty")
    except BaseException as exc:
        primary = exc
        raise
    finally:
        bio.close_one(scan, primary)
    row["lstat_attempts"] += 1
    row["metadata_after"] = list(bio.stamp(SHORT_TMP.lstat()))
    need(row["metadata_before"] == row["metadata_after"], "stable_closed_CLI_short_directory")
    row["complete"] = True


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
        "disk_policy": "hepta.native35.remaining-growth-free-reserve.v1", "Owner_successor_pin": None,
        "closed_CLI_short_tmp_before": {}, "closed_CLI_short_tmp_after": {}}
    LAST_RESULT = result
    expected_inputs, before_raw = dict(EXTERNAL), {}
    expected_profile = freeze = authority = cache_manifest = current_tree = meter = None
    default_artifacts = short_identity = None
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
                 "target": str(TARGET), "cache": str(CACHE), "short_tmp": str(SHORT_TMP),
                 "retained_short_tmp": str(RETAINED_SHORT_TMP)}
        paths = {**roots, "output_root": str(OUTPUT), "authority": str(AUTH_PATH),
                 "parent_source": str(PARENT_SOURCE), "unit_parent_source": str(UNIT_SOURCE),
                 "unit29": str(UNIT_OUTPUT), "cli6": str(CLI_OUTPUT)}
        parents = {name: EXTERNAL[str(path / "RESULT.json")] for name, path in
                   (("v16", V16_OUTPUT), ("C01", C01_OUTPUT), ("remaining33", REMAINING_OUTPUT),
                    ("native29_v3", ROOT / "unit29_v3"))}
        need(freeze["schema"] == "hepta.native26.source-freeze.v1" and
             freeze["roots"] == roots and freeze["external_files"] == EXTERNAL and
             set(freeze["files"]) == RUNTIME_NAMES, "complete_fixed_native26_source_closure")
        need(set(authority) == {"schema", "approved", "source_freeze_sha256", "stage", "paths",
             "parents", "Native35_actual", "Cargo_allowed", "source_overlay_allowed", "limits"} and
             authority["schema"] == "hepta.native26.authority.v1" and authority["approved"] is True and
             authority["source_freeze_sha256"] == sys.argv[4] and authority["stage"] == STAGE and
             authority["paths"] == paths and authority["parents"] == parents and
             authority["Cargo_allowed"] is True and authority["source_overlay_allowed"] is True and
             authority["limits"] == limits(), "exact_native26_authority")
        need(Path(__file__).resolve() == SOURCE / "run_native26.py", "fixed_entry_location")
        for name, pin in freeze["files"].items():
            boot_read(SOURCE / name, pin)
        for directory, names in ((OLD_SOURCE, OLD_MODULES), (PARENT_SOURCE, PARENT_MODULES)):
            for name in names:
                boot_read(directory / (name + ".py"), EXTERNAL[str(directory / (name + ".py"))])
        sys.path[:0] = [str(SOURCE), str(PARENT_SOURCE), str(OLD_SOURCE)]
        loaded = {name: importlib.import_module(name) for name in OLD_MODULES + PARENT_MODULES + NEW_MODULES}
        for name in OLD_MODULES + PARENT_MODULES + NEW_MODULES:
            directory = (OLD_SOURCE if name in OLD_MODULES else
                         PARENT_SOURCE if name in PARENT_MODULES else SOURCE)
            need(Path(loaded[name].__file__).resolve() == directory / (name + ".py"),
                 "fixed_runtime_import:" + name)
        bio, checks, build_profile = loaded["byte_inputs"], loaded["worker_checks"], loaded["build_profile"]
        inputs, install, tests = loaded["worker_inputs"], loaded["native26_install"], loaded["native26_tests"]
        disk, proc, parent_tests = loaded["native35_disk"], loaded["native35_proc"], loaded["native35_tests"]
        need(checks.run is loaded["owned_command"].run and
             disk.FREE_RESERVE == 2 * 1024 ** 3 and disk.FREE_INTERVAL_NS == 1000000000 and
             disk.FREE_SAMPLE_CAP == 4096 and disk.SHORT_TMP_ROOT == SHORT_TMP and
             disk.ACTIVE_ROOTS == {"warm_v6": TREE.parent, "new_native35": ROOT, "cli_short_tmp": SHORT_TMP},
             "fixed_optional_free_monitor_and_closed_short_namespace")
        need(disk.RETAINED_CLI6_SHORT_ROOT == RETAINED_SHORT_TMP and
             disk.RETAINED_ROOTS["retained_cli6_v6_short_tmp"] == RETAINED_SHORT_TMP and
             len(disk.RETAINED_ROOTS) == 19 and len(disk.ACTIVE_ROOTS) == 3,
             "exact_twenty_three_counted_roots")
        result["Owner_successor_pin"] = EXTERNAL[str(PARENT_SOURCE / "owned_command.py")]
        need(bio.SOURCE == OLD_SOURCE and inputs.TREE == TREE and inputs.CACHE == CACHE and
             disk.RUN_ROOT == ROOT and not install.STATE["started"] and
             tests.STATE["stage"] is None and parent_tests.STATE["stage"] is None and
             not checks.OBSERVED and not checks.RESERVATIONS and
             not inputs.CACHE_PASSES and bio.READ_CAP == 8 * 1024 ** 3 and
             bio.READ_CALL_CAP == 200000 and bio.WRITE_CAP == 1024 ** 3,
             "fixed_original_io_and_explicit_current_paths")
        result["source_before"] = dict(BOOT_SEEN)
        for path, pin in EXTERNAL.items():
            evidence(Path(path), pin)
        expected_profile = json.loads(before_raw[str(PROFILE)])
        parent, _, cache_manifest = saved_parents(before_raw, expected_profile)
        result["parents"] = {"pins": parents, "old_v16_passed": False,
            "separate_observed_case_counts": [6, 1, 33], "old_compile_receipt": parent["commands"][1]["receipt_pin"],
            "remaining33_separate_actual": True}
        current_tree, default_artifacts, summary, short_identity = admit_native35(
            authority["Native35_actual"], evidence, before_raw, expected_profile, cache_manifest)
        result["Native35_parent"] = summary
        closed_short_tmp(short_identity, result["closed_CLI_short_tmp_before"], WORK)
        proc.UNITS += ("hepta-runtime-job-1a2af8d6cf7-d253-2a541.service",)
        proc.ROOTS += (ROOT / "unit29_v3",)
        proc.UNITS += tuple("hepta-runtime-job-" + authority["Native35_actual"][stage]["H"]["job_id"] +
                            ".service" for stage in ("unit29", "cli6"))
        proc.ROOTS += (UNIT_OUTPUT, CLI_OUTPUT, SHORT_TMP, ROOT / "cli6_v5",
                       CACHE_FAILURE_OUTPUT, RETAINED_SHORT_TMP)
        proc.UNITS += ("hepta-runtime-job-1a2afd8a2ca-d253-2ad64.service",
                       "hepta-runtime-job-1a2b00cf71e-d253-2b20f.service")
        recovery = summary["cli6"]["cache_recovery"]["binding"]
        proc.UNITS += tuple("hepta-runtime-job-" + recovery[role]["H"]["job_id"] +
                            ".service" for role in ("inventory", "repair"))
        prior = json.loads(before_raw[str(PRIOR)])
        need(prior["passed"] is True and prior["first_error"] is None and
             prior["source_tree_before"] == prior["source_tree_after"], "fixed_original_disk_link_source")
        link = json.loads(json.loads(before_raw[str(OLD_SOURCE / "ORIGINAL_BUILD_AUTH.json")])[
            "inspection_stdout_utf8"])["links"][0]["metadata_before"]
        meter = disk.WorkerDisk(link, prior["lineage"]["license_target_metadata"], FINAL)
        result["source_freeze_sha256"], result["authority_pin"] = sys.argv[4], digest(auth_raw)
        current = build_profile.snapshot(WORK)
        result["compiler_snapshots"]["before"] = put("COMPILER_BEFORE.json", current)
        need(current == expected_profile, "complete_current_compiler_profile_before")
        inputs.cache_snapshot(cache_manifest, WORK)
        need(len(inputs.CACHE_PASSES[-1]["files"]) == 2268 and
             inputs.CACHE_PASSES[-1]["bytes"] == 343508292, "same_owned_cache_inventory")
        for name in ("commands", "tmp"):
            (OUTPUT / name).mkdir(mode=0o700)
        mapping = json.loads(bio.raw_file(SOURCE / "SOURCE_TARGET_MAP.json", WORK, 65536))
        bundle = json.loads(bio.raw_file(SOURCE / "SOURCE_CANDIDATES.json", WORK, 2 * 1024 ** 2))
        original_plan = json.loads(bio.raw_file(SOURCE / "TEST_PLAN.json", WORK, 65536))
        plan = json.loads(bio.raw_file(SOURCE / "EXECUTION_PLAN.json", WORK, 65536))
        need(original_plan["crate_package"] == tests.PACKAGE and
             original_plan["feature"] == tests.FEATURE and
             original_plan["discovery"]["prefix"] == tests.PREFIX and
             original_plan["discovery"]["required_count"] == 26 and
             original_plan["discovery"]["required_exact_set"] == tests.NAMES and
             original_plan["new_dependencies"] == [] and original_plan["cargo_lock_change"] is False,
             "original_exact_26_Rust_tests_and_default_off_feature")
        need(plan["schema"] == "hepta.native26.execution-plan.v1" and plan["stage"] == STAGE and
             plan["paths"] == paths and plan["limits"] == limits() and
             plan["parent_freeze"] == PARENT_FREEZE_PIN and plan["unit_parent_freeze"] == UNIT_FREEZE_PIN and
             plan["expected_names"] == tests.NAMES and
             plan["expected_cases"] == 26 and plan["expected_commands"] == 3 and
             plan["tree_before"] == {"files": 10494, "bytes": 110737433} and
             plan["tree_after"] == {"files": 10502, "bytes": 110811945},
             "complete_fixed_native26_execution_plan")
        result["default_artifacts_before"] = original_artifact_observation(default_artifacts, WORK)
        proc.observe("before_warm", WORK)
        meter.sample(meter.assets, WORK, strict=True)
        result["headroom_admission"] = meter.admit_headroom(WORK)
        result["phases"][phase], phase = "completed", "install"
        result["phases"][phase] = "started"
        current_tree = install.apply(TREE, OUTPUT, current_tree, mapping, bundle, WORK)
        result["source_tree_manifest"] = put("SOURCE_TREE.json", current_tree)
        result["phases"][phase], phase = "completed", "compile"
        result["phases"][phase] = "started"
        proc.observe("before_compile", WORK)
        env = environment(expected_profile)
        toolchain = Path(expected_profile["toolchain"])
        argv = [str(toolchain / "bin/cargo"), "test", "--locked", "--offline",
                "-p", tests.PACKAGE, "--lib", "--no-run", "--features", tests.FEATURE,
                "--profile", "ci-test", "--target", "x86_64-unknown-linux-gnu", "-j", "1",
                "--message-format=json"]
        need(argv[1:] == plan["commands"][0]["argv"][1:] and
             plan["commands"][0]["name"] == "compile_finite_recursive26_lib_test",
             "exact_single_opt_in_Cargo_command")
        result["Cargo_calls"] = 1
        streams, _ = checks.command(argv, TREE / "codex-rs", env, OUTPUT / "commands",
            "compile_finite_recursive26_lib_test", WORK, 1500, 16 * 1024 ** 2, meter)
        result["artifact"] = tests.select_feature_lib_test(streams["stdout"], TREE, TARGET, WORK)
        need(result["artifact"]["path"] not in {a["path"] for a in default_artifacts.values()},
             "new_feature_artifact_distinct_from_three_default_artifacts")
        result["phases"][phase], phase = "completed", "tests"
        result["phases"][phase] = "started"
        tests.run_stage(result["artifact"], TREE, TARGET, OUTPUT, env, WORK, FINAL, meter)
        expected_names = ["compile_finite_recursive26_lib_test", "finite_recursive26_list", "finite_recursive26_run"]
        need([c["name"] for c in checks.OBSERVED] == expected_names and
             [c["name"] for c in plan["commands"]] == expected_names and
             len(checks.OBSERVED) == 3, "only_three_fixed_original_owner_commands")
        for command in checks.OBSERVED:
            need(command["expected_exit"] == 0, "only_expected_success_commands")
            closed_command(command)
        result["phases"][phase], phase = "completed", None
        result["passed"] = True
    except BaseException as exc:
        result["first_error"] = {"type": type(exc).__name__, "message": str(exc)}
        if phase is not None:
            result["phases"][phase] = "incomplete"

    def close_check(name, fn):
        try:
            fn()
        except BaseException as exc:
            error = {"phase": name, "type": type(exc).__name__, "message": str(exc)}
            result["cleanup_errors"].append(error)
            result["first_error"] = result["first_error"] or error
            result["passed"] = False
    if bio is not None:
        if short_identity is not None and result["closed_CLI_short_tmp_before"].get("complete"):
            def short_after():
                closed_short_tmp(short_identity, result["closed_CLI_short_tmp_after"], FINAL)
                need(result["closed_CLI_short_tmp_after"]["metadata_after"] ==
                     result["closed_CLI_short_tmp_before"]["metadata_before"],
                     "unused_CLI_short_directory_unchanged_during_Native26")
            close_check("closed_CLI_short_directory_after", short_after)
        if default_artifacts is not None and result["default_artifacts_before"]:
            def defaults_after():
                result["default_artifacts_after"] = original_artifact_observation(default_artifacts, FINAL)
                need(result["default_artifacts_after"] == result["default_artifacts_before"],
                     "three_original_default_artifacts_unchanged_after_feature_compile")
            close_check("default_artifacts_after", defaults_after)
        if result["artifact"] is not None and tests is not None:
            def feature_after():
                result["feature_artifact_after"] = tests._artifact(result["artifact"], TREE, TARGET, FINAL)
            close_check("feature_artifact_after", feature_after)
        if current_tree is not None:
            def tree_after():
                bio.tree_identities(TREE, current_tree, FINAL)
                result["tree_after_complete"] = True
            close_check("complete_installed_tree_after", tree_after)
        if cache_manifest is not None and inputs.CACHE_PASSES:
            close_check("owned_cache_after", lambda: inputs.cache_snapshot(cache_manifest, FINAL))
        if expected_profile is not None:
            def compiler_after():
                current = build_profile.snapshot(FINAL)
                result["compiler_snapshots"]["after"] = put("COMPILER_AFTER.json", current)
                need(current == expected_profile, "complete_current_compiler_profile_after")
            close_check("compiler_after", compiler_after)
        for path, before in result["inputs_before"].items():
            def input_after(path=path, before=before):
                raw, metadata = pinned(Path(path), expected_inputs[path], FINAL)
                result["inputs_after"][path] = {"pin": digest(raw), "metadata": metadata}
                need(raw == before_raw[path] and result["inputs_after"][path] == before,
                     "same_complete_static_input_after")
            close_check("input:" + path, input_after)
        for path, before in result["source_before"].items():
            def source_after(path=path, before=before):
                raw, metadata = pinned(Path(path), before["pin"], FINAL)
                result["source_after"][path] = {"pin": digest(raw), "metadata": metadata}
                need(result["source_after"][path] == before, "same_source_and_authority_after")
            close_check("source:" + path, source_after)
        if meter is not None:
            close_check("complete_disk_after", lambda: meter.sample(meter.assets, FINAL, strict=True))
        close_check("python_cleanup", lambda: need(not bio.CLEANUP, "no_python_cleanup_error"))
    result["commands"] = [] if checks is None else checks.OBSERVED
    result["owned_stdout_read_reservations"] = [] if checks is None else checks.RESERVATIONS
    result["cache_snapshots"] = [] if inputs is None else inputs.CACHE_PASSES
    result["install"] = None if install is None else install.STATE
    result["original_overlay_replayed"] = False
    result["feature"] = None if tests is None else tests.FEATURE
    result["tests"] = None if tests is None else tests.STATE
    result["process_observations"] = [] if proc is None else proc.OBSERVATIONS
    result["disk"] = None if meter is None else meter.report()
    result["passed_cases"] = (0 if tests is None else
        sum(len(g["passed_names"]) for g in tests.STATE["groups"].values()))
    result["passed"] = (result["passed"] and result["first_error"] is None and
        result["passed_cases"] == result["expected_cases"] and result["tree_after_complete"] is True)
    result["actual_owner_attempts"] = len(result["commands"])
    result["actual_started_count"] = (None if any(c["receipt"] is None for c in result["commands"])
        else sum(c["receipt"]["started"] is True for c in result["commands"]))
    result["python_cleanup"] = [] if bio is None else list(bio.CLEANUP)
    result["IO_before_result"] = None if bio is None else dict(bio.IO)
    result["bootstrap_IO"] = dict(BOOT)
    result["wall_ns_before_result"] = int((time.monotonic() - START) * 1000000000)
    serialized = (json.dumps(result, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()
    snapshot = json.loads(serialized)
    LAST_RESULT = snapshot
    pin = put("RESULT.json", snapshot)
    if bio is not None:
        returned = bio.raw_file(OUTPUT / "RESULT.json", FINAL, 8 * 1024 ** 2)
        need(returned == serialized and json.loads(returned) == snapshot and digest(returned) == pin,
             "complete_result_bytes_and_JSON_snapshot")
        rows, metadata_bytes, payload_bytes = {}, 0, 0
        def walk_error(exc):
            raise exc
        for directory, dirs, files in os.walk(OUTPUT, followlinks=False, onerror=walk_error):
            need(not any((Path(directory) / n).is_symlink() for n in dirs), "no_output_directory_link")
            for name in sorted(files):
                path = Path(directory) / name
                item = bio.file_identity(path, FINAL, 512 * 1024 ** 2)
                rows[path.relative_to(OUTPUT).as_posix()] = item
                payload_bytes += item["bytes"]
                metadata_bytes += item["bytes"] if name.endswith(".json") else 0
                need(len(rows) <= 256 and payload_bytes <= 1024 ** 3 and
                     metadata_bytes <= 8 * 1024 ** 2, "complete_output_inventory_bounds")
        manifest = put("OUTPUT_MANIFEST.json", {"files": rows, "IO_before_manifest": dict(bio.IO),
            "metadata_bytes_before_manifest": metadata_bytes,
            "output_bytes_before_manifest": payload_bytes})
        need(bio.file_identity(OUTPUT / "OUTPUT_MANIFEST.json", FINAL, 8 * 1024 ** 2) == manifest and
             metadata_bytes + manifest["bytes"] <= 8 * 1024 ** 2 and
             payload_bytes + manifest["bytes"] <= 1024 ** 3, "manifest_readback_and_total_limits")
        if meter is not None:
            meter.sample(meter.assets, FINAL, strict=True)
    print(json.dumps({"passed": snapshot["passed"], "stage": STAGE,
        "passed_cases": snapshot["passed_cases"], "result": pin,
        "first_error": snapshot["first_error"]}, sort_keys=True), flush=True)
    return 0 if snapshot["passed"] else 1

if __name__ == "__main__":
    try:
        code = main()
    except BaseException as exc:
        late = {"type": type(exc).__name__, "message": str(exc)}
        failure = {"passed": False, "output_root_preserved": OUTPUT_CREATED,
            "first_error": (LAST_RESULT or {}).get("first_error") or late, "late_error": late}
        if OUTPUT_CREATED:
            try:
                put("FINALIZATION_FAILED.json", failure)
            except BaseException:
                pass
        print(json.dumps(failure, sort_keys=True), flush=True)
        code = 1
    raise SystemExit(code)
