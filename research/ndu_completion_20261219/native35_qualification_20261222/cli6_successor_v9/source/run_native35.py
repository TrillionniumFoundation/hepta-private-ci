"""CLI6-only successor: retained unit29, short owned TMPDIR, six exact Owner processes."""
from pathlib import Path
from hashlib import sha256
import importlib
import json
import os
import stat
import sys
import time

ROOT = Path("/home/qian-qi/.cache/ndu-native35-qualification-282018167c22-v1")
SOURCE = Path("/home/qian-qi/.cache/ndu-native35-qualification-282018167c22-v1/source_cli6_v9")
OLD_SOURCE = Path("/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v16/source_v1")
TREE = Path("/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v6/checkout_v1")
TARGET = Path("/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v6/target_v1")
CACHE = Path("/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v6/dependency_run_v1/cargo_home")
PROFILE = Path("/home/qian-qi/.cache/ndu-worker-compiler-profile-diagnostic-282018167c22-v1/diagnostic_run_v1/CURRENT_PROFILE_1.json")
UNIT_OUTPUT = ROOT / "unit29_v5"
CLI_OUTPUT = ROOT / "cli6_v9"
RETAINED_CLI8_OUTPUT = ROOT / "cli6_v8"
RETAINED_CLI8_SHORT_TMP = Path("/home/qian-qi/.cache/n35c6-282018167c22-v3")
ARTIFACT_FAILURE_OUTPUT = ROOT / "cli6_v7"
RECOVERY_SOURCE = ROOT / "source_artifact_recovery_v1"
RECOVERY_OUTPUT = ROOT / "artifact_recovery_v1"
RECOVERY_AUTH = ROOT / "transport_artifact_recovery_v1/AUTH.recover.json"
RETAINED_CLI7_SHORT_TMP = Path("/home/qian-qi/.cache/n35c6-282018167c22-v2")
CACHE_FAILURE_OUTPUT = ROOT / "cli6_v6"
RETAINED_SHORT_TMP = Path("/home/qian-qi/.cache/n35c6-282018167c22-v1")
FAILED_CLI_OUTPUT = ROOT / "cli6_v5"
V5_FREEZE_SHA256 = "c6bdbc3a4edde8864c4da9d4cf143db28a3677d503c45a66d9ad4c0133795dd7"
SHORT_TMP = Path("/home/qian-qi/.cache/n35c6-282018167c22-v4")
FAILED_OUTPUT = ROOT / "unit29_v3"
V16_OUTPUT = OLD_SOURCE.parent / "validation_run_v1"
C01_OUTPUT = Path("/home/qian-qi/.cache/ndu-worker-v16-borrow-hostdeps-282018167c22-v1/probe_run_v1")
REMAINING_OUTPUT = Path("/home/qian-qi/.cache/ndu-worker-v16-remaining33-282018167c22-v1/run_v1")
PRIOR = Path("/home/qian-qi/.cache/ndu-generation-owner-rust-build-282018167c22-v5/build_run_v1/RESULT.json")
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
    "/home/qian-qi/.cache/ndu-native35-qualification-282018167c22-v1/cli6_v5/RESULT.json": {"bytes":1383931,"sha256":"c671ac9b88a7feed1d1327760da50d0e350a50dbefb0fc928f8224dbe2cbde23"},
    "/home/qian-qi/.cache/ndu-native35-qualification-282018167c22-v1/cli6_v5/commands/worker_original_cli3_run.stdout.bin": {"bytes":3984,"sha256":"ddd259e50ee05968d9ac83143d26800d28418f03a489a371ccf5b06b56fcd271"},
    "/home/qian-qi/.cache/ndu-native35-qualification-282018167c22-v1/cli6_v5/commands/worker_original_cli3_run.receipt.json": {"bytes":25966,"sha256":"480ff6ca2813331b4f81f9ad7f7e5fa2ba041b669bb7f96ba2a82395af153e46"},
    "/home/qian-qi/.cache/ndu-native35-qualification-282018167c22-v1/cli6_v5/commands/worker_original_cli3_run.argv.json": {"bytes":654,"sha256":"caf3d210be724dfe6156692ac7bb372ae6cf8bb35a22cc83d0f16e4d5a523681"},
    "/home/qian-qi/.cache/ndu-native35-qualification-282018167c22-v1/cli6_v6/RESULT.json": {"bytes":49350,"sha256":"817aa1b86c3fa98d51b856ad7c5f806bc934b89af9f52f102061987bd9035fa8"},
    "/home/qian-qi/.cache/ndu-native35-qualification-282018167c22-v1/cli6_v6/COMPILER_BEFORE.json": {"bytes":64682,"sha256":"76838ac4a887583ed26d785d22e16ccd753a23a59ba40fd8c6b860de63116ee4"},
    "/home/qian-qi/.cache/ndu-native35-qualification-282018167c22-v1/cli6_v6/COMPILER_AFTER.json": {"bytes":64682,"sha256":"76838ac4a887583ed26d785d22e16ccd753a23a59ba40fd8c6b860de63116ee4"},
    "/home/qian-qi/.cache/ndu-native35-qualification-282018167c22-v1/cli6_v6/OUTPUT_MANIFEST.json": {"bytes":527,"sha256":"c54c6106935ac28c55754ed96eaab950e60ab2b1d7fc20a1565d62123256802d"},
    "/home/qian-qi/.cache/ndu-native35-qualification-282018167c22-v1/cli6_v7/RESULT.json": {"bytes":1291488,"sha256":"1291da2b391c675aa54820ca12b1c4f2f9e22ccb748c3517bfa2500f0f71a6bc"},
    "/home/qian-qi/.cache/ndu-native35-qualification-282018167c22-v1/cli6_v7/COMPILER_BEFORE.json": {"bytes":64682,"sha256":"76838ac4a887583ed26d785d22e16ccd753a23a59ba40fd8c6b860de63116ee4"},
    "/home/qian-qi/.cache/ndu-native35-qualification-282018167c22-v1/cli6_v7/COMPILER_AFTER.json": {"bytes":64682,"sha256":"76838ac4a887583ed26d785d22e16ccd753a23a59ba40fd8c6b860de63116ee4"},
    "/home/qian-qi/.cache/ndu-native35-qualification-282018167c22-v1/cli6_v7/OUTPUT_MANIFEST.json": {"bytes":533,"sha256":"03e05236d26c67ac1529170ec84f7870a8b0838663c2462dd453bbe6d5013f68"},
    "/home/qian-qi/.cache/ndu-native35-qualification-282018167c22-v1/unit29_v5/OUTPUT_MANIFEST.json": {"bytes":6759,"sha256":"75e0a4aba14579db9cea197100dc48989f265ee4936c31aa578567a54c7c2878"},
    "/home/qian-qi/.cache/ndu-native35-qualification-282018167c22-v1/source_artifact_recovery_v1/SOURCE_FREEZE.json": {"bytes":9339,"sha256":"a793070066b705690463eb369dba9ea9d7aa598356d997ecf8a12b4fdfbb5189"},
}
RUNTIME_NAMES = {"run_native35.py", "native35_install.py", "native35_tests.py", "native35_disk.py",
                 "native35_proc.py", "owned_command.py", "SOURCE_TARGET_MAP.json",
                 "SOURCE_CANDIDATES.json", "TEST_PLAN.json", "native_cli6.py",
                 "cli9_binding.py", "OWNER_QUALIFICATION.json"}
OLD_MODULES = ("byte_inputs", "build_profile", "worker_checks", "worker_inputs", "cargo_disk")
NEW_MODULES = ("owned_command", "native35_install", "native35_tests", "native35_disk", "native35_proc", "native_cli6", "cli9_binding")
START = time.monotonic()
STAGE = sys.argv[2] if len(sys.argv) == 7 and sys.argv[1] == "--stage" else ""
WORK = START + (1680 if STAGE == "unit29" else 540)
FINAL = START + (1760 if STAGE == "unit29" else 580)
OUTPUT = UNIT_OUTPUT if STAGE == "unit29" else CLI_OUTPUT
AUTH_PATH = ROOT / "transport_cli6_v9" / ("AUTH." + STAGE + ".json")
BOOT = {"read_bytes": 0, "read_calls": 0, "write_bytes": 0}
BOOT_SEEN = {}
META_WRITTEN = 0
OUTPUT_CREATED = False
LAST_RESULT = None
bio = checks = build_profile = inputs = install = tests = disk = proc = cli = binding = None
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
                                  "stdout_eof", "stderr_eof")), "closed_actual_parent_H")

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

def retained_native29_failure(raw, parents):
    failed = json.loads(raw[str(FAILED_OUTPUT / "RESULT.json")])
    tree = json.loads(raw[str(FAILED_OUTPUT / "SOURCE_TREE.json")])
    need(failed["schema"] == "hepta.native35.stage.v1" and failed["stage"] == "unit29" and
         failed["passed"] is False and failed["passed_cases"] == 0 and
         failed["source_freeze_sha256"] ==
             "b90254ac61a4fb1d60d4a20be7744d4dfd4dca36f5cb0f91c10a9ef6efffe1a9" and
         failed["source_before"] == failed["source_after"] and
         failed["inputs_before"] == failed["inputs_after"] and
         failed["cleanup_errors"] == failed["python_cleanup"] == [] and
         failed["phases"] == {"admission": "completed", "install": "completed",
                              "compile": "incomplete", "tests": "not_run"} and
         failed["Cargo_calls"] == failed["actual_owner_attempts"] == 1 and
         failed["parents"]["pins"] == {k: v for k, v in parents.items() if k != "native29_v3"} and
         failed["source_tree_manifest"] == EXTERNAL[str(FAILED_OUTPUT / "SOURCE_TREE.json")] and
         failed["tree_after_complete"] is True and
         len(tree) == 10494 and sum(r["bytes"] for r in tree.values()) == 110737394,
         "actual_native29_v3_failed_compile_and_installed_tree")
    need(failed["install"]["complete"] is failed["install"]["before_complete"] is True and
         failed["install"]["first_error"] is None and len(failed["install"]["writes"]) == 54 and
         sum(r["pin"]["bytes"] for r in failed["install"]["writes"]) == 719819 and
         all(tree[r["path"]] == {"mode": "100644", **r["pin"]}
             for r in failed["install"]["writes"]), "retained_v3_complete_54_write_install")
    need(len(failed["commands"]) == 1 and
         failed["commands"][0]["name"] == "compile_native35_three_lib_tests",
         "one_actual_failed_native_Cargo")
    command = failed["commands"][0]
    receipt = command["receipt"]
    need(command["complete"] is False and command["expected_exit"] == 0 and
         command["validation_error"] == {"type": "RuntimeError", "message": "actual_expected_exit"} and
         receipt["returncode"] == 101 and
         receipt["passed"] is False and
         all(receipt[k] is True for k in
             ("started", "wait_returned", "waitpid_ECHILD", "process_group_absent")) and
         receipt["eof"] == {"stdout": True, "stderr": True} and receipt["cleanup_error"] is None and
         receipt["first_error"] == {"type": "RuntimeError", "message": "child_exit_nonzero"} and
         failed["first_error"] == {"type": "RuntimeError", "message": "actual_expected_exit"},
         "retained_compile_101_original_owner_closed")
    need(all(failed["compiler_snapshots"][side] == EXTERNAL[str(PROFILE)]
             for side in ("before", "after")),
         "retained_same_full_compiler_profile_pins")
    return failed


def failed_summary(failed):
    command = failed["commands"][0]
    return {"result": EXTERNAL[str(FAILED_OUTPUT / "RESULT.json")],
        "source_tree": EXTERNAL[str(FAILED_OUTPUT / "SOURCE_TREE.json")],
        "source_freeze_sha256": failed["source_freeze_sha256"], "passed": False,
        "passed_cases": 0, "phases": failed["phases"], "first_error": failed["first_error"],
        "install_writes": len(failed["install"]["writes"]), "compile_returncode": 101,
        "receipt": command["receipt_pin"], "stdout": command["stdout_pin"],
        "stderr": command["stderr_pin"], "original_unit":
            "hepta-runtime-job-1a2af8d6cf7-d253-2a541.service",
        "complete_current_tree_and_backup_rechecks_required": True}


def retained_cli6_failure(raw, unit, authorization):
    failed = json.loads(raw[str(FAILED_CLI_OUTPUT / "RESULT.json")])
    need(failed["schema"] == "hepta.native35.stage.v1" and failed["stage"] == "cli6" and
         failed["passed"] is False and failed["passed_cases"] == 0 and
         failed["first_error"] == {"type": "RuntimeError", "message": "actual_expected_exit"} and
         failed["source_freeze_sha256"] == V5_FREEZE_SHA256 and
         failed["inputs_before"] == failed["inputs_after"] and
         failed["source_before"] == failed["source_after"] and
         failed["cleanup_errors"] == failed["python_cleanup"] == [] and
         failed["phases"] == {"admission": "completed", "install": "not_run",
                              "compile": "not_run", "tests": "incomplete"} and
         failed["Cargo_calls"] == 0 and failed["actual_owner_attempts"] == 2 and
         failed["unit29_parent"] == authorization and failed["artifacts"] == unit["artifacts"] and
         failed["source_tree_manifest"] == authorization["tree"] and failed["tree_after_complete"] is True and
         failed["CLI_AppServer_fixed_tests_passed"] is None,
         "retained_actual_cli6_v5_failure_without_source_or_compiler_mutation")
    seen = failed["tests"]
    expected = tests.GROUPS["worker_original_cli3"]["names"]
    need(seen["stage"] == "cli6" and seen["passed"] is False and seen["after_errors"] == [] and
         set(seen["groups"]) == {"worker_original_cli3"} and
         seen["artifact_before"] == seen["artifact_after"] == unit["tests"]["artifact_after"] and
         seen["CLI_before"] == seen["CLI_after"] ==
             {k: tests.CLI[k] for k in ("bytes", "sha256")},
         "same_failed_cli6_artifacts_and_exact_cli")
    group = seen["groups"]["worker_original_cli3"]
    need(group["list_status"] == "completed" and group["run_status"] == "incomplete" and
         sorted(group["listed_names"]) == sorted(expected) and
         sorted(group["actual_names"]) == sorted(expected) and not group["passed_names"] and
         group["cases"] == {n: "failed" for n in expected} and
         [c["name"] for c in failed["commands"]] ==
             ["worker_original_cli3_list", "worker_original_cli3_run"],
         "original_three_failed_and_other_three_unattempted")
    closed_command(failed["commands"][0])
    command = failed["commands"][1]
    receipt = json.loads(raw[str(FAILED_CLI_OUTPUT / "commands/worker_original_cli3_run.receipt.json")])
    argv = json.loads(raw[str(FAILED_CLI_OUTPUT / "commands/worker_original_cli3_run.argv.json")])
    need(command["complete"] is False and command["expected_exit"] == 0 and
         command["validation_error"] == {"type": "RuntimeError", "message": "actual_expected_exit"} and
         receipt == command["receipt"] and receipt["returncode"] == 101 and receipt["passed"] is False and
         receipt["first_error"] == {"type": "RuntimeError", "message": "child_exit_nonzero"} and
         receipt["cleanup_error"] is None and
         all(receipt[k] is True for k in
             ("started", "wait_returned", "waitpid_ECHILD", "process_group_absent")) and
         receipt["eof"] == {"stdout": True, "stderr": True} and
         command["receipt_pin"] == EXTERNAL[str(FAILED_CLI_OUTPUT /
             "commands/worker_original_cli3_run.receipt.json")] and
         command["stdout_pin"] == EXTERNAL[str(FAILED_CLI_OUTPUT /
             "commands/worker_original_cli3_run.stdout.bin")] and
         argv["argv"] == command["argv"] == receipt["argv"] and
         argv["cwd"] == str(TREE / "codex-rs/hepta-infer-worker-host"),
         "retained_cli6_101_full_stream_pins_and_original_owner_closure")
    need(all(failed["compiler_snapshots"][side] == EXTERNAL[str(PROFILE)]
             for side in ("before", "after")), "retained_cli6_full_compiler_epoch")
    return {"result": EXTERNAL[str(FAILED_CLI_OUTPUT / "RESULT.json")], "passed": False,
        "passed_cases": 0, "failed_cases": 3, "unattempted_cases": 3,
        "source_freeze_sha256": V5_FREEZE_SHA256, "first_error": failed["first_error"],
        "phases": failed["phases"], "source_and_input_before_after_equal": True,
        "Cargo_calls": 0, "actual_owner_attempts": 2, "run_returncode": 101,
        "run_receipt": command["receipt_pin"], "run_stdout": command["stdout_pin"],
        "run_argv": EXTERNAL[str(FAILED_CLI_OUTPUT / "commands/worker_original_cli3_run.argv.json")],
        "full_three_artifact_and_CLI_pins_unchanged": True,
        "startup_error_before_wiremock_Drop_observed": None,
        "original_H": {"job_id": "1a2afd8a2ca-d253-2ad64",
            "request_digest": "a4600a2b7421116e87fc3b43aaeb8e06e2e4b8012a530802aaf87e4d4562b07c",
            "exit_code": 1, "historical_failure_preserved": True}}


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
