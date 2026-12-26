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


def retained_cli7_failure(raw, unit, profile, authorization):
    failed = json.loads(raw[str(ARTIFACT_FAILURE_OUTPUT / "RESULT.json")])
    expected = {name: {k: row[k] for k in ("path", "pin")} for name, row in unit["artifacts"].items()}
    need(set(expected) == set(tests.PACKAGES) and len(expected) == 3, "three_original_unit29_packages")
    need(failed["schema"] == "hepta.native35.stage.v1" and failed["stage"] == "cli6" and
            failed["passed"] is False and failed["passed_cases"] == 0 and
            failed["source_freeze_sha256"] == "b08b1c7ac4cf07bf6e2f13aaec4d2e180f95736c2c4897fd731bade01af86972" and
            failed["Cargo_calls"] == failed["actual_owner_attempts"] == failed["actual_started_count"] == 0 and
            failed["commands"] == [] and failed["cleanup_errors"] == failed["python_cleanup"] == [] and
            failed["source_before"] == failed["source_after"] and
            failed["inputs_before"] == failed["inputs_after"] and failed["tree_after_complete"] is True and
            failed["unit29_parent"] == authorization and failed["artifacts"] == unit["artifacts"] and
            failed["phases"] == {"admission": "completed", "install": "not_run",
                                 "compile": "not_run", "tests": "incomplete"},
            "retained_cli7_zero_commands_missing_artifact_failure")
    first_path = expected["codex-hepta-infer-core"]["path"]
    error = {"type": "FileNotFoundError",
             "message": "[Errno 2] No such file or directory: '" + first_path + "'"}
    need(failed["first_error"] == failed["tests"]["first_error"] == error,
            "retained_cli7_exact_first_missing_artifact")
    seen = failed["tests"]
    need(seen["passed"] is False and seen["passed_cases"] == 0 and
            set(seen["groups"]) == {"worker_original_cli3", "worker_concrete_cli3"} and
            seen["artifact_before"] == seen["artifact_after"] == {} and
            seen["CLI_before"] is seen["CLI_after"] is None and
            [row["artifact"] for row in seen["after_errors"]] == list(expected),
            "retained_cli7_no_inventory_or_case_started")
    for row in seen["after_errors"]:
        need(row == {"artifact": row["artifact"], "type": "FileNotFoundError",
                "message": "[Errno 2] No such file or directory: '" +
                           expected[row["artifact"]]["path"] + "'"},
                "retained_cli7_three_exact_missing_paths")
    for group in seen["groups"].values():
        need(group["list_status"] == group["run_status"] == "not_run" and
                group["listed_names"] == group["actual_names"] == group["passed_names"] == [] and
                all(state == "not_run" for state in group["cases"].values()),
                "retained_cli7_all_case_states_not_run")
    need(len(failed["cache_snapshots"]) == 2 and
            failed["cache_snapshots"][0] == failed["cache_snapshots"][1] and
            all(row["complete"] is True and row["bytes"] == 343508292 and len(row["files"]) == 2268
                for row in failed["cache_snapshots"]),
            "retained_cli7_complete_equal_cache")
    expected_profile = {"bytes": 64682,
        "sha256": "76838ac4a887583ed26d785d22e16ccd753a23a59ba40fd8c6b860de63116ee4"}
    need(failed["compiler_snapshots"] == {"before": expected_profile, "after": expected_profile},
            "retained_cli7_same_compiler_profile_pins")
    short = failed["short_tmp"]
    need(short["path"] == "/home/qian-qi/.cache/n35c6-282018167c22-v2" and short["created"] is True and
            short["identity"] == list(disk.RETAINED_CLI7_SHORT_IDENTITY) and
            [row["label"] for row in short["observations"]] == ["created_empty", "final_empty"] and
            all(row["complete"] is True and row["remaining_entries"] == [] and row["first_error"] is None
                for row in short["observations"]), "retained_cli7_original_short_root")
    manifest = json.loads(raw[str(ARTIFACT_FAILURE_OUTPUT / "OUTPUT_MANIFEST.json")])
    payloads = {name: EXTERNAL[str(ARTIFACT_FAILURE_OUTPUT / name)] for name in
                ("RESULT.json", "COMPILER_BEFORE.json", "COMPILER_AFTER.json")}
    need(manifest["files"] == payloads and manifest["metadata_bytes_before_manifest"] ==
         manifest["output_bytes_before_manifest"] == 1420852,
         "retained_cli7_full_three_payload_manifest")
    for side in ("before", "after"):
        name = "COMPILER_" + side.upper() + ".json"
        need(json.loads(raw[str(ARTIFACT_FAILURE_OUTPUT / name)]) == profile and
             failed["compiler_snapshots"][side] == payloads[name],
             "retained_cli7_original_full_compiler_snapshots")
    return {"result": payloads["RESULT.json"],
        "manifest": EXTERNAL[str(ARTIFACT_FAILURE_OUTPUT / "OUTPUT_MANIFEST.json")],
        "H": {"job_id": "1a2b0602144-d253-2bb46",
              "request_digest": "ac50ee4ea842247dc63e56bf5988c79b1c178021a563b855fc9a947d2ec4a400",
              "exit_code": 1, "complete": True, "durable": True, "terminal_confirmed": True,
              "stdout_eof": True, "stderr_eof": True},
        "passed": False, "passed_cases": 0, "Cargo_calls": 0, "Owner_calls": 0,
        "first_error": failed["first_error"], "all_three_missing_at_that_run": True,
        "full_guard_before_after_equal": True, "short_root_identity": short["identity"],
        "current_artifact_presence_not_inferred": True, "old_failure_changed": False}

def artifact_recovery_binding(binding, state, unit, authorization, profile, retained, evidence,
                              cache_binding, cache_manifest, raw):
    need(type(binding) is dict and set(binding) == {"result", "manifest", "authority", "H",
         "root_review", "publication_commit", "root_reviewed_success"} and
         binding["root_reviewed_success"] is True and
         type(binding["publication_commit"]) is str and len(binding["publication_commit"]) == 40 and
         set(binding["publication_commit"]) <= set("0123456789abcdef"),
         "Root_reviewed_actual_artifact_recovery_binding")
    closed_h(binding["H"])
    state["binding"] = binding
    authority_raw = evidence(RECOVERY_AUTH, binding["authority"])
    approved = json.loads(authority_raw)
    need(approved["schema"] == "hepta.native35.artifact-recovery-authority.v1" and
         approved["approved"] is True and approved["stage"] == "recover" and
         approved["source_freeze_sha256"] == "a793070066b705690463eb369dba9ea9d7aa598356d997ecf8a12b4fdfbb5189" and
         approved["unit29"] == authorization and approved["cache_recovery"] == cache_binding and
         approved["retained_cli7"] == {"result": retained["result"], "H": retained["H"]} and
         approved["Cargo_allowed"] is True and approved["source_overlay_allowed"] is False and
         approved["paths"]["root"] == str(ROOT) and approved["paths"]["tree"] == str(TREE) and
         approved["paths"]["target"] == str(TARGET) and approved["paths"]["cache"] == str(CACHE) and
         approved["paths"]["source_root"] == str(RECOVERY_SOURCE) and
         approved["paths"]["output_root"] == str(RECOVERY_OUTPUT) and
         approved["paths"]["authority"] == str(RECOVERY_AUTH) and
         approved["paths"]["short_tmp"] == str(RETAINED_CLI7_SHORT_TMP) and
         approved["paths"]["retained_short_tmp"] == str(RETAINED_SHORT_TMP) and
         approved["paths"]["original_Cargo_tmp"] == str(UNIT_OUTPUT / "tmp") and
         approved["temporary_write_scope"] == {"path": str(UNIT_OUTPUT / "tmp"),
             "writer": "one_original_Cargo_command", "existing_empty_before_after": True,
             "mkdir_unlink_rmtree_by_runner": False, "old_unit29_entire_root_readonly": False},
         "original_recovery_owner_authority_and_only_old_tmp_scope")
    recovery_limits = dict(limits())
    recovery_limits.update(H_seconds=1800, work_seconds=1680, final_seconds=1760)
    need(approved["limits"] == recovery_limits, "unchanged_original_recovery_caps")
    manifest = json.loads(evidence(RECOVERY_OUTPUT / "OUTPUT_MANIFEST.json", binding["manifest"]))
    command_name = "compile_native35_three_lib_tests"
    command_prefix = "commands/" + command_name
    names = {"RESULT.json", "COMPILER_BEFORE.json", "COMPILER_AFTER.json"} | {
        command_prefix + suffix for suffix in (".argv.json", ".stdin.bin", ".stdout.bin",
                                               ".stderr.bin", ".receipt.json")}
    need(set(manifest["files"]) == names and manifest["files"]["RESULT.json"] == binding["result"],
         "complete_fixed_eight_recovery_payloads")
    documents = {}
    for name in sorted(names):
        documents[name] = evidence(RECOVERY_OUTPUT / name, manifest["files"][name])
        state["files_read"].append({"relative": name, "pin": manifest["files"][name]})
    need(manifest["output_bytes_before_manifest"] ==
         sum(pin["bytes"] for pin in manifest["files"].values()) and
         manifest["metadata_bytes_before_manifest"] ==
         sum(pin["bytes"] for name, pin in manifest["files"].items() if name.endswith(".json")),
         "recovery_manifest_exact_full_inventory_totals")
    recovered = json.loads(documents["RESULT.json"])
    need(recovered["schema"] == "hepta.native35.original-artifact-recovery.v1" and
         recovered["stage"] == "recover" and recovered["passed"] is True and
         recovered["first_error"] is None and recovered["cleanup_errors"] == recovered["python_cleanup"] == [] and
         recovered["passed_cases"] == recovered["expected_cases"] == 0 and
         recovered["Cargo_calls"] == recovered["actual_owner_attempts"] ==
             recovered["actual_started_count"] == recovered["expected_commands"] == 1 and
         recovered["phases"] == {k: "completed" for k in ("admission", "compile", "artifact_identity")} and
         recovered["inputs_before"] == recovered["inputs_after"] and
         recovered["source_before"] == recovered["source_after"] and
         recovered["tree_after_complete"] is True and recovered["source_tree_manifest"] == authorization["tree"] and
         recovered["unit29_parent"] == authorization and recovered["authority_pin"] == binding["authority"] and
         recovered["cache_recovery"]["binding"] == cache_binding and
         recovered["source_freeze_sha256"] == approved["source_freeze_sha256"] and
         recovered["source_writes"] == 0 and recovered["original_overlay_replayed"] is False and
         recovered["install"]["started"] is False and recovered["install"]["writes"] == [] and
         recovered["source_before"][str(RECOVERY_SOURCE / "SOURCE_FREEZE.json")]["pin"] ==
             EXTERNAL[str(RECOVERY_SOURCE / "SOURCE_FREEZE.json")] and
         recovered["Owner_successor_pin"] == unit["Owner_successor_pin"] and
         recovered["tests"]["stage"] is None and recovered["tests"]["groups"] == {},
         "actual_recovery_complete_zero_tests_original_sources_and_owner")
    need([c["name"] for c in recovered["commands"]] == [command_name],
         "one_original_closed_recovery_Cargo_command")
    command = recovered["commands"][0]
    closed_command(command)
    receipt = json.loads(documents[command_prefix + ".receipt.json"])
    argv = json.loads(documents[command_prefix + ".argv.json"])
    need(receipt == command["receipt"] and command["expected_exit"] == 0 and
         command["argv"] == receipt["argv"] == unit["commands"][0]["argv"] and
         argv == {"argv": command["argv"], "cwd": str(TREE / "codex-rs"),
             "environment_values_not_published": True, "stdin_bytes": 0,
             "stdin_sha256": sha256(b"").hexdigest()} and
         documents[command_prefix + ".stdin.bin"] == b"" and
         all(command[key + "_pin"] == manifest["files"][command_prefix + suffix]
             for key, suffix in (("receipt", ".receipt.json"), ("stdout", ".stdout.bin"),
                                 ("stderr", ".stderr.bin"))),
         "full_recovery_argv_streams_receipt_and_original_compile")
    expected_profile = EXTERNAL[str(PROFILE)]
    need(recovered["compiler_snapshots"] == {"before": expected_profile, "after": expected_profile} and
         all(json.loads(documents["COMPILER_" + side.upper() + ".json"]) == profile
             for side in ("before", "after")) and
         len(recovered["cache_snapshots"]) == 2 and
         all(row["complete"] is True and row["bytes"] == 343508292 and len(row["files"]) == 2268
             for row in recovered["cache_snapshots"]),
         "full_recovery_compiler_and_original_cache_before_after")
    pairs = {r["primary"] for r in json.loads(raw[str(OLD_SOURCE / "CACHE_LINK_PAIRS.json")])["pairs"]}
    need(len(pairs) == 10 and pairs <= set(cache_manifest["files"]),
         "same_ten_original_cache_primary_exceptions")
    before_cache, after_cache = recovered["cache_snapshots"]
    need(set(before_cache["files"]) == set(after_cache["files"]) == set(cache_manifest["files"]),
         "recovery_exact_original_2268_cache_names")
    for relative, pin in cache_manifest["files"].items():
        before, after = before_cache["files"][relative], after_cache["files"][relative]
        need(before["pin"] == after["pin"] == pin and
             (relative in pairs or before["metadata"] == after["metadata"]),
             "recovery_original_cache_pins_and_only_fixed_pair_metadata_exception")
    restored = recovered["artifact_recovery"]
    need(restored["restored_by_original_bytes"] is True and
         set(recovered["artifacts"]) == set(restored["expected_artifacts"]) ==
             set(restored["compiler_row_comparisons"]) ==
             set(restored["artifact_observations"]["after"]) == set(unit["artifacts"]),
         "exact_three_recovered_original_artifacts")
    for name, old in unit["artifacts"].items():
        actual = recovered["artifacts"][name]
        expected = {k: old[k] for k in ("path", "pin")}
        comparison, observed = restored["compiler_row_comparisons"][name], restored["artifact_observations"]["after"][name]
        left, right = dict(actual["compiler_artifact"]), dict(old["compiler_artifact"])
        new_fresh, old_fresh = left.pop("fresh"), right.pop("fresh")
        need(type(new_fresh) is bool and type(old_fresh) is bool and left == right and
             {k: actual[k] for k in ("path", "pin")} == expected == restored["expected_artifacts"][name] and
             comparison == {"path_equal": True, "pin_equal": True,
                 "compiler_row_equal_except_fresh": True, "old_fresh": old_fresh, "actual_fresh": new_fresh} and
             observed == {"path": old["path"], "expected": old["pin"], "present": True,
                 "actual": old["pin"], "matches": True, "error": None},
             "same_original_bytes_and_complete_compiler_row_except_observed_fresh")
    unit_manifest = json.loads(raw[str(UNIT_OUTPUT / "OUTPUT_MANIFEST.json")])["files"]
    old_files = restored["unit29_original_evidence"]
    need(len(old_files) == len(unit_manifest) == 50 and
         len({row["relative"] for row in old_files}) == 50 and
         {row["relative"]: row["pin"] for row in old_files} == unit_manifest,
         "recovery_preserved_all_fifty_original_unit29_evidence_pins")
    old_tmp = restored["old_tmp"]
    need(old_tmp["path"] == str(UNIT_OUTPUT / "tmp") and
         old_tmp["mkdir_calls"] == old_tmp["remove_calls"] == 0 and
         [r["label"] for r in old_tmp["observations"]] == ["before_compile", "after_compile"] and
         all(r["complete"] is True and r["entries"] == [] and r["first_error"] is None and
             r["metadata_before"] == r["metadata_after"] and
             r["metadata_before"][:5] == old_tmp["identity"] for r in old_tmp["observations"]) and
         recovered["retained_cli7"] == restored["retained_cli7"] and
         restored["retained_cli7"] == {"result": retained["result"], "H": retained["H"],
             "all_three_missing_at_that_run": True, "current_artifact_presence_not_inferred": True,
             "old_failure_changed": False}, "old_tmp_and_cli7_failure_retained_by_recovery")
    review = binding["root_review"]
    need(type(review) is dict and set(review) == {"path", "pin"} and
         type(review["path"]) is str and Path(review["path"]).is_absolute() and
         Path(review["path"]).name == "ROOT_REVIEW.json" and
         review["path"] not in {str(RECOVERY_AUTH), str(RECOVERY_OUTPUT / "OUTPUT_MANIFEST.json")} and
         review["path"] not in {str(RECOVERY_OUTPUT / name) for name in names} and
         ".." not in Path(review["path"]).parts and
         not any(Path(review["path"]).is_relative_to(p) for p in
                 (SOURCE, OUTPUT, TREE, CACHE, SHORT_TMP, RETAINED_SHORT_TMP, RETAINED_CLI7_SHORT_TMP)),
         "readonly_original_recovery_Root_review_path")
    need(type(json.loads(evidence(Path(review["path"]), review["pin"]))) is dict,
         "full_original_Root_review_JSON")
    state.update(admitted=True, restored_original_bytes=True, cases_run_by_recovery=0,
        original_cli7_failure_preserved=True, compiler_row_cache_flag_recorded=True,
        current_live_artifacts_still_required=True,
        root_review_semantics="Root approved actual full original review; its unknown schema is not fabricated")
    return state


def environment(profile):
    toolchain = Path(profile["toolchain"])
    env = {"PATH": str(toolchain / "bin") + ":/usr/bin:/bin", "LANG": "C.UTF-8",
        "LC_ALL": "C.UTF-8", "TMPDIR": str(SHORT_TMP), "CARGO_HOME": str(CACHE),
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
    return {"H_seconds": 1800 if STAGE == "unit29" else 600, "memory_bytes": 8589934592,
        "cpu_percent": 200, "work_seconds": 1680 if STAGE == "unit29" else 540,
        "final_seconds": 1760 if STAGE == "unit29" else 580, "compile_seconds": 1500,
        "list_seconds": 10, "unit_group_seconds": 60, "CLI_group_seconds": 180,
        "compile_stream_bytes_each": 16 * 1024 ** 2, "test_stream_bytes_each": 1024 ** 2,
        "artifact_bytes_each": 512 * 1024 ** 2, "artifact_bytes_total": 1024 ** 3,
        "read_bytes": 8 * 1024 ** 3, "read_calls": 200000, "write_bytes": 1024 ** 3,
        "metadata_bytes": 8 * 1024 ** 2, "output_bytes": 1024 ** 3, "output_files": 256,
        "disk_total_bytes": 20 * 1024 ** 3, "disk_active_bytes": 12 * 1024 ** 3,
        "disk_free_reserve_bytes": 2 * 1024 ** 3, "disk_free_interval_ns": 1000000000,
        "disk_free_sample_cap": 4096, "bootstrap_bytes": 2 * 1024 ** 2,
        "bootstrap_reads": 32}

def main():
    global bio, checks, build_profile, inputs, install, tests, disk, proc, cli, binding, OUTPUT_CREATED, LAST_RESULT
    need(STAGE == "cli6", "CLI6_only_no_Cargo_no_overlay_stage")
    OUTPUT.mkdir(mode=0o700)
    OUTPUT_CREATED = True
    result = {"schema": "hepta.native35.stage.v1", "stage": STAGE, "passed": False,
        "first_error": None, "cleanup_errors": [], "passed_cases": 0,
        "phases": {k: "not_run" for k in ("admission", "install", "compile", "tests")},
        "old_v16_passed": False, "old40_single_run_passed": False, "Cargo_calls": 0,
        "original40_rerun": False, "expected_cases": 29 if STAGE == "unit29" else 6,
        "expected_commands": 8, "inputs_before": {},
        "inputs_after": {}, "source_before": {}, "source_after": {},
        "compiler_snapshots": {}, "commands": [], "artifacts": None,
        "source_tree_manifest": None, "tree_after_complete": False,
        "CLI_AppServer_fixed_tests_passed": None, "headroom_admission": None,
        "disk_policy": "hepta.native35.remaining-growth-free-reserve.v1", "Owner_successor_pin": None,
        "CLI_successor": "hepta.native35.cli6-short-tmp-exact.v1", "retained_cli6_v5": None,
        "short_tmp": None, "retained_cli6_v6": None, "cache_recovery": None,
        "retained_cli6_v7": None, "artifact_recovery": None,
        "retained_cli6_v8": {"admitted": False, "files_read": []},
        "Owner_qualification": {"admitted": False, "files_read": []}, "Owner_runtime": None}
    LAST_RESULT = result
    expected_inputs, before_raw = dict(EXTERNAL), {}
    expected_profile = freeze = authority = cache_manifest = current_tree = meter = owner_proof = None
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
                 "retained_short_tmp": str(RETAINED_SHORT_TMP),
                 "retained_cli7_short_tmp": str(RETAINED_CLI7_SHORT_TMP),
                  "retained_cli8_short_tmp": str(RETAINED_CLI8_SHORT_TMP),
                 "artifact_recovery_output": str(RECOVERY_OUTPUT)}
        paths = {**roots, "output_root": str(OUTPUT), "authority": str(AUTH_PATH)}
        parents = {name: EXTERNAL[str(path / "RESULT.json")] for name, path in
                   (("v16", V16_OUTPUT), ("C01", C01_OUTPUT), ("remaining33", REMAINING_OUTPUT),
                    ("native29_v3", FAILED_OUTPUT))}
        need(freeze["schema"] == "hepta.native35.source-freeze.v1" and
             freeze["roots"] == roots and freeze["external_files"] == EXTERNAL and
             set(freeze["files"]) == RUNTIME_NAMES, "complete_fixed_native_source_closure")
        need(set(authority) == {"schema", "approved", "source_freeze_sha256", "stage", "paths",
             "parents", "unit29", "cache_recovery", "artifact_recovery", "owner_qualification",
             "Cargo_allowed", "source_overlay_allowed", "limits"} and
             authority["schema"] == "hepta.native35.cli6-single-process-authority.v1" and authority["approved"] is True and
             authority["source_freeze_sha256"] == sys.argv[4] and authority["stage"] == STAGE and
             authority["paths"] == paths and authority["parents"] == parents and
             authority["Cargo_allowed"] is (STAGE == "unit29") and
             authority["source_overlay_allowed"] is (STAGE == "unit29") and
             authority["limits"] == limits(), "exact_native35_authority")
        need(Path(__file__).resolve() == SOURCE / "run_native35.py", "fixed_entry_location")
        boot_payloads = {name: boot_read(SOURCE / name, pin) for name, pin in freeze["files"].items()}
        owner_proof = json.loads(boot_payloads["OWNER_QUALIFICATION.json"])
        need(owner_proof["schema"] == "hepta.native35.cli9-qualified-owner-evidence.v1" and
             authority["owner_qualification"] == {k: owner_proof["qualification"][k]
                 for k in ("result", "H", "publication_commit", "root_review_pin")},
             "Root_approved_same_actual_qualified_owner")
        closed_h(owner_proof["qualification"]["H"])
        runtime_pins = {row["path"]: {"bytes": row["size"], "sha256": row["sha256"]}
                        for row in owner_proof["runtime_files"]}
        need(len(runtime_pins) == 15 and len(owner_proof["before_import_paths"]) == 6,
             "fifteen_actual_runtime_pins_six_new_import_inputs")
        for path in owner_proof["before_import_paths"]:
            boot_read(Path(path), runtime_pins[path])
        for name in OLD_MODULES:
            boot_read(OLD_SOURCE / (name + ".py"), EXTERNAL[str(OLD_SOURCE / (name + ".py"))])
        sys.path[:0] = [str(SOURCE), str(OLD_SOURCE)]
        loaded = {name: importlib.import_module(name) for name in OLD_MODULES + NEW_MODULES}
        for name in OLD_MODULES + NEW_MODULES:
            root = OLD_SOURCE if name in OLD_MODULES else SOURCE
            need(Path(loaded[name].__file__).resolve() == root / (name + ".py"),
                 "fixed_runtime_import:" + name)
        bio, checks, build_profile = loaded["byte_inputs"], loaded["worker_checks"], loaded["build_profile"]
        inputs, install, tests = loaded["worker_inputs"], loaded["native35_install"], loaded["native35_tests"]
        disk, proc, cli = loaded["native35_disk"], loaded["native35_proc"], loaded["native_cli6"]
        binding = loaded["cli9_binding"]
        need(checks.run is loaded["owned_command"].run and
             disk.FREE_RESERVE == 2 * 1024 ** 3 and disk.FREE_INTERVAL_NS == 1000000000 and
             disk.FREE_SAMPLE_CAP == 4096 and disk.SHORT_TMP_ROOT == SHORT_TMP == cli.SHORT_TMP and
              disk.ACTIVE_ROOTS == {"warm_v6": TREE.parent, "new_native35": ROOT,
                                    "cli_short_tmp": SHORT_TMP},
              "fixed_optional_free_monitor_and_short_tmp_wiring")
        need(disk.RETAINED_CLI6_SHORT_ROOT == RETAINED_SHORT_TMP and
             disk.RETAINED_ROOTS["retained_cli6_v6_short_tmp"] == RETAINED_SHORT_TMP and
             disk.RETAINED_CLI7_SHORT_ROOT == RETAINED_CLI7_SHORT_TMP and
             disk.RETAINED_ROOTS["retained_cli6_v7_short_tmp"] == RETAINED_CLI7_SHORT_TMP and
             disk.RETAINED_CLI8_SHORT_ROOT == RETAINED_CLI8_SHORT_TMP and
             disk.RETAINED_ROOTS["retained_cli6_v8_short_tmp"] == RETAINED_CLI8_SHORT_TMP and
             len(disk.RETAINED_ROOTS) == 21 and len(disk.ACTIVE_ROOTS) == 3,
             "exact_twenty_five_counted_roots")
        result["Owner_successor_pin"] = freeze["files"]["owned_command.py"]
        need(bio.SOURCE == OLD_SOURCE and inputs.TREE == TREE and inputs.CACHE == CACHE and
             disk.RUN_ROOT == ROOT and install.FAILED_OUTPUT == FAILED_OUTPUT and
             not checks.OBSERVED and not checks.RESERVATIONS and
             not inputs.CACHE_PASSES and bio.READ_CAP == 8 * 1024 ** 3 and
             bio.READ_CALL_CAP == 200000 and bio.WRITE_CAP == 1024 ** 3,
             "fixed_original_io_and_explicit_current_paths")
        result["source_before"] = dict(BOOT_SEEN)
        for path, pin in EXTERNAL.items():
            evidence(Path(path), pin)
        binding.qualification(owner_proof, result["Owner_qualification"], evidence,
                              result["Owner_successor_pin"])
        result["Owner_runtime"] = {}
        binding.runtime_before(owner_proof, result["Owner_runtime"], evidence)
        result["Owner_runtime"]["mapping_before"] = binding.runtime_mapping(owner_proof, WORK)
        expected_profile = json.loads(before_raw[str(PROFILE)])
        parent, old_artifacts, cache_manifest = saved_parents(before_raw, expected_profile)
        result["parents"] = {"pins": parents, "old_v16_passed": False,
            "separate_observed_case_counts": [6, 1, 33], "old_compile_receipt": parent["commands"][1]["receipt_pin"],
            "remaining33_separate_actual": True}
        result["retained_cli6_v6"] = retained_cli6_cache_failure(before_raw, expected_profile, cache_manifest)
        result["cache_recovery"] = cache_recovery_binding(authority["cache_recovery"],
            cache_manifest, before_raw, evidence)
        failed = retained_native29_failure(before_raw, parents)
        result["retained_native29_v3"] = failed_summary(failed)
        install.bind_backups(failed, old_artifacts, WORK)
        proc.UNITS += ("hepta-runtime-job-1a2af8d6cf7-d253-2a541.service",)
        proc.ROOTS += (FAILED_OUTPUT, FAILED_CLI_OUTPUT, CACHE_FAILURE_OUTPUT,
                       ARTIFACT_FAILURE_OUTPUT, RECOVERY_OUTPUT, RETAINED_SHORT_TMP,
                        RETAINED_CLI7_SHORT_TMP, RETAINED_CLI8_OUTPUT, RETAINED_CLI8_SHORT_TMP,
                        Path(owner_proof["qualification"]["output"]), SHORT_TMP)
        proc.UNITS += ("hepta-runtime-job-1a2afd8a2ca-d253-2ad64.service",
                       "hepta-runtime-job-1a2b00cf71e-d253-2b20f.service",
                        "hepta-runtime-job-1a2b0602144-d253-2bb46.service",
                        "hepta-runtime-job-1a2b0955cde-d253-2c1b8.service",
                        "hepta-runtime-job-1a2b0bcf22a-d253-2c6de.service")
        proc.UNITS += tuple("hepta-runtime-job-" + authority["cache_recovery"][role]["H"]["job_id"] +
                            ".service" for role in ("inventory", "repair"))
        prior = json.loads(before_raw[str(PRIOR)])
        need(prior["passed"] is True and prior["first_error"] is None and
             prior["source_tree_before"] == prior["source_tree_after"], "fixed_original_disk_link_source")
        link = json.loads(json.loads(before_raw[str(OLD_SOURCE / "ORIGINAL_BUILD_AUTH.json")])[
            "inspection_stdout_utf8"])["links"][0]["metadata_before"]
        result["short_tmp"] = cli.TMP_STATE
        cli.prepare_tmp(WORK)
        meter = disk.WorkerDisk(link, prior["lineage"]["license_target_metadata"], FINAL)
        result["source_freeze_sha256"], result["authority_pin"] = sys.argv[4], digest(auth_raw)
        current = build_profile.snapshot(WORK)
        result["compiler_snapshots"]["before"] = put("COMPILER_BEFORE.json", current)
        need(current == expected_profile, "complete_current_compiler_profile_before")
        inputs.cache_snapshot(cache_manifest, WORK)
        need(len(inputs.CACHE_PASSES[-1]["files"]) == 2268 and
             inputs.CACHE_PASSES[-1]["bytes"] == 343508292, "same_owned_cache_inventory")
        for name in ("commands",):
            (OUTPUT / name).mkdir(mode=0o700)
        mapping = json.loads(bio.raw_file(SOURCE / "SOURCE_TARGET_MAP.json", WORK, 65536))
        bundle = json.loads(bio.raw_file(SOURCE / "SOURCE_CANDIDATES.json", WORK, 2 * 1024 ** 2))
        plan = json.loads(bio.raw_file(SOURCE / "TEST_PLAN.json", WORK, 65536))
        need(plan["total_cases"] == 35 and plan["groups"] == list(tests.GROUPS.values()) and
             plan["unit_stage"]["expected_cases"] == 29 and plan["CLI_stage"]["expected_cases"] == 6 and
              plan["CLI_stage"]["command_count"] == 8 and plan["CLI_stage"]["list_commands"] == 2 and
              plan["CLI_stage"]["run_commands"] == 6 and
              plan["CLI_stage"]["command_names"] == cli.expected_commands() and
              plan["CLI_stage"]["required_env"]["TMPDIR"] == str(SHORT_TMP),
             "fixed_stage_name_tables")

        if STAGE == "cli6":
            authorization = authority["unit29"]
            need(type(authorization) is dict and set(authorization) == {"result", "tree", "H"},
                 "unit29_actual_three_slots")
            closed_h(authorization["H"])
            unit = json.loads(evidence(UNIT_OUTPUT / "RESULT.json", authorization["result"]))
            need(unit["schema"] == "hepta.native35.stage.v1" and unit["stage"] == "unit29" and
                 unit["passed"] is True and unit["passed_cases"] == 29 and
                 unit["first_error"] is None and unit["cleanup_errors"] == unit["python_cleanup"] == [] and
                 unit["source_freeze_sha256"] == V5_FREEZE_SHA256 and
                 unit["inputs_before"] == unit["inputs_after"] and unit["source_before"] == unit["source_after"] and
                 unit["source_tree_manifest"] == authorization["tree"] and unit["tree_after_complete"] is True and
                 unit["tests"]["passed"] is True and unit["tests"]["passed_cases"] == 29 and
                 unit["tests"]["artifact_before"] == unit["tests"]["artifact_after"] and
                 unit["Cargo_calls"] == 1 and len(unit["commands"]) == 9 and
                 unit["parents"]["pins"] == parents, "same_successful_native_unit29_before_CLI")
            for command in unit["commands"]:
                closed_command(command)
            for side in ("before", "after"):
                raw = evidence(UNIT_OUTPUT / ("COMPILER_" + side.upper() + ".json"),
                               unit["compiler_snapshots"][side])
                need(json.loads(raw) == expected_profile, "same_unit29_full_compiler_epoch")
            current_tree = json.loads(evidence(UNIT_OUTPUT / "SOURCE_TREE.json", authorization["tree"]))
            need(len(current_tree) == 10494 and sum(r["bytes"] for r in current_tree.values()) == 110737433,
                 "same_installed_native_tree_count")
            for row in mapping["targets"]:
                need(current_tree[row["path"]] == {"mode": "100644",
                     **{k: row["candidate"][k] for k in ("bytes", "sha256")}},
                     "same_one_fixed_candidate_source_row")
            result["unit29_parent"] = authorization
            result["artifacts"] = unit["artifacts"]
            result["retained_cli6_v5"] = retained_cli6_failure(before_raw, unit, authorization)
            result["retained_cli6_v7"] = retained_cli7_failure(before_raw, unit, expected_profile, authorization)
            need(authority["cache_recovery"] ==
                 json.loads(before_raw[str(ARTIFACT_FAILURE_OUTPUT / "RESULT.json")])["cache_recovery"]["binding"],
                 "same_retained_cli7_actual_cache_repair_binding")
            result["artifact_recovery"] = {"admitted": False, "binding": authority["artifact_recovery"],
                                           "files_read": []}
            artifact_recovery_binding(authority["artifact_recovery"], result["artifact_recovery"], unit,
                authorization, expected_profile, result["retained_cli6_v7"], evidence,
                authority["cache_recovery"], cache_manifest, before_raw)
            binding.retained_cli8(owner_proof, result["retained_cli6_v8"], evidence, unit,
                authority, expected_profile, closed_command, disk.RETAINED_CLI8_SHORT_IDENTITY)
            proc.UNITS += ("hepta-runtime-job-" + authority["artifact_recovery"]["H"]["job_id"] + ".service",)
            proc.UNITS += ("hepta-runtime-job-" + authorization["H"]["job_id"] + ".service",)
        else:
            need(authority["unit29"] is None, "unit_stage_has_no_assumed_success")
        result["phases"][phase], phase = "completed", None
        proc.observe("before_warm", WORK)
        meter.sample(meter.assets, WORK, strict=True)
        result["headroom_admission"] = meter.admit_headroom(WORK)
        env = environment(expected_profile)

        if STAGE == "unit29":
            phase = "install"
            result["phases"][phase] = "started"
            expected_tree = json.loads(before_raw[str(FAILED_OUTPUT / "SOURCE_TREE.json")])
            current_tree = install.apply(TREE, OUTPUT, expected_tree, mapping, bundle, old_artifacts, WORK)
            result["source_tree_manifest"] = put("SOURCE_TREE.json", current_tree)
            result["phases"][phase], phase = "completed", "compile"
            result["phases"][phase] = "started"
            proc.observe("before_compile", WORK)
            toolchain = Path(expected_profile["toolchain"])
            argv = [str(toolchain / "bin/cargo"), "test", "--locked", "--offline",
                    "-p", "codex-hepta-infer-core", "-p", "codex-hepta-infer-worker-host",
                    "-p", "codex-hepta-ndu", "--lib", "--no-run", "--profile", "ci-test",
                    "--target", "x86_64-unknown-linux-gnu", "-j", "1", "--message-format=json"]
            need(argv[1:] == plan["compile"]["one_command"][1:], "exact_single_native_Cargo_command")
            result["Cargo_calls"] = 1
            streams, _ = checks.command(argv, TREE / "codex-rs", env, OUTPUT / "commands",
                "compile_native35_three_lib_tests", WORK, 1500, 16 * 1024 ** 2, meter)
            result["artifacts"] = tests.select_three_lib_tests(streams["stdout"], TREE, TARGET, WORK)
            result["phases"][phase], phase = "completed", None
        else:
            bio.tree_identities(TREE, current_tree, WORK)
            result["source_tree_manifest"] = authority["unit29"]["tree"]
            proc.observe("before_compile", WORK)
        phase = "tests"
        result["phases"][phase] = "started"
        cli.run(result["artifacts"], TREE, TARGET, OUTPUT, env, WORK, meter)
        expected_names = cli.expected_commands()
        need([c["name"] for c in checks.OBSERVED] == expected_names and
             len(expected_names) == result["expected_commands"] and
             all(c["complete"] is True for c in checks.OBSERVED), "only_fixed_stage_commands")
        for command in checks.OBSERVED:
            closed_command(command)
            sub = command["receipt"]["linux_subreaper"]
            need(sub["enabled_before_spawn"] is True and sub["restored"] is True and
                 sub["prior_flag"] == sub["restored_flag"] and
                 sub["phases"]["natural"]["complete"] is True and
                 sub["phases"]["cleanup"]["complete"] is True,
                 "all_eight_new_owner_processes_and_prior_flags_closed")
        result["phases"][phase], phase = "completed", None
        result["passed"] = True
        if STAGE == "cli6":
            result["CLI_AppServer_fixed_tests_passed"] = True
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
        if cli is not None and cli.TMP_STATE["created"]:
            close_check("short_owned_tmp_empty_after", lambda: cli.observe_tmp("final_empty", FINAL))
        if install is not None and install.STATE["artifact_backups"]:
            close_check("retained_four_old_artifact_backups_after", lambda: install.backups_after(FINAL))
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
        if binding is not None and result["Owner_runtime"] is not None:
            close_check("qualified_Owner_runtime_after", lambda: binding.runtime_after(
                owner_proof, result["Owner_runtime"], result["inputs_after"], FINAL))
        if meter is not None:
            close_check("complete_disk_after", lambda: meter.sample(meter.assets, FINAL, strict=True))
        close_check("python_cleanup", lambda: need(not bio.CLEANUP, "no_python_cleanup_error"))
    result["commands"] = [] if checks is None else checks.OBSERVED
    result["owned_stdout_read_reservations"] = [] if checks is None else checks.RESERVATIONS
    result["cache_snapshots"] = [] if inputs is None else inputs.CACHE_PASSES
    result["install"] = None if install is None else install.STATE
    result["original_overlay_replayed"] = False
    result["retained_native29_v3_passed"] = False
    result["tests"] = None if tests is None else tests.STATE
    result["process_observations"] = [] if proc is None else proc.OBSERVATIONS
    result["disk"] = None if meter is None else meter.report()
    result["passed_cases"] = (0 if tests is None else
        sum(len(g["passed_names"]) for g in tests.STATE["groups"].values()))
    result["passed"] = (result["passed"] and result["first_error"] is None and
        result["passed_cases"] == result["expected_cases"] and result["tree_after_complete"] is True)
    if STAGE == "cli6" and not result["passed"]:
        result["CLI_AppServer_fixed_tests_passed"] = None
    result["assertion_passed_cases"] = result["passed_cases"]
    result["fully_closed_exact_cases"] = sum(
        "_exact_" in c["name"] and c["complete"] is True and c["receipt"] is not None and
        c["receipt"]["passed"] is True and c["receipt"]["process_group_absent"] is True
        for c in result["commands"])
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
