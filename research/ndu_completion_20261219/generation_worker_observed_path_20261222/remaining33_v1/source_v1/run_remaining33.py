"""Original remaining33 only, using the successful C01 and unchanged v16 artifacts."""
from pathlib import Path
from hashlib import sha256
import importlib
import json
import os
import stat
import sys
import time

ROOT = Path("/home/qian-qi/.cache/ndu-worker-v16-remaining33-282018167c22-v1")
SOURCE = ROOT / "source_v1"
OUTPUT = ROOT / "run_v1"
AUTH_PATH = ROOT / "transport_v1/AUTH.json"
OLD_SOURCE = Path("/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v16/source_v1")
OLD_OUTPUT = Path("/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v16/validation_run_v1")
TREE = Path("/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v6/checkout_v1")
TARGET = Path("/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v6/target_v1")
CACHE = Path("/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v6/dependency_run_v1/cargo_home")
PROFILE = Path("/home/qian-qi/.cache/ndu-worker-compiler-profile-diagnostic-282018167c22-v1/diagnostic_run_v1/CURRENT_PROFILE_1.json")
PROBE_ROOT = Path("/home/qian-qi/.cache/ndu-worker-v16-borrow-hostdeps-282018167c22-v1")
PROBE_OUTPUT = PROBE_ROOT / "probe_run_v1"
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
    "/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v16/source_v1/TOOL_PLAN.json": {
        "bytes": 13780,
        "sha256": "208aaae1a26fe569cfcc4760d8608958a13c2c426e58e59d22ada812c2cc6473"
    },
    "/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v16/source_v1/borrow_ok.rs": {
        "bytes": 643,
        "sha256": "22aeb8d7e01c4580c2669efb17f887f1d7f2f8c6afb797ac3dbe91c7bb54eba0"
    },
    "/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v16/validation_run_v1/RESULT.json": {
        "bytes": 4740814,
        "sha256": "e8c7ec7dd7b4eaa25925ef20bb49185c666533bb4c809aaf38f6641b0bd24348"
    },
    "/home/qian-qi/.cache/ndu-worker-compiler-profile-diagnostic-282018167c22-v1/diagnostic_run_v1/CURRENT_PROFILE_1.json": {
        "bytes": 64682,
        "sha256": "76838ac4a887583ed26d785d22e16ccd753a23a59ba40fd8c6b860de63116ee4"
    },
    "/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v16/source_v1/audio_qualification.py": {
        "bytes": 8792,
        "sha256": "22fdce6f688b7e5b0dea1b9f9bbf0db8ccb9dd0851be78b6b902bf204934b058"
    },
    "/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v16/source_v1/borrow_mutation_rejected.rs": {
        "bytes": 302,
        "sha256": "af0b1497ddf5db869b8ed1904b6000fd1fef5a5719b10dc5a663ec4ce18b4064"
    },
    "/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v16/source_v1/borrow_escape_rejected.rs": {
        "bytes": 270,
        "sha256": "5e87a6e98d7c9c55dbe8a63ebdb617d91947af60258e1726a72234b870754439"
    },
    "/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v16/source_v1/event_write_rejected.rs": {
        "bytes": 234,
        "sha256": "eacde52bfa7eea172905e71c07be5acbc9e0d08d1031ce40a936231267560692"
    },
    "/home/qian-qi/.cache/ndu-worker-v16-borrow-hostdeps-282018167c22-v1/source_v1/run_C01_probe.py": {
        "bytes": 23825,
        "sha256": "a89ed7181bf981091934f98413fcc7b807d756b78dc2a59566d2ea907dc0d6c7"
    },
    "/home/qian-qi/.cache/ndu-worker-v16-borrow-hostdeps-282018167c22-v1/source_v1/SOURCE_FREEZE.json": {
        "bytes": 2512,
        "sha256": "83fc9f7896788a1e767e1ad545e40e40048e062982fa2ce54594bb48c5493aca"
    }
}
LIBRARIES = {
    "codex_hepta_infer_worker_host": {"bytes": 17602246,
        "sha256": "8447121998cb794266a35a23e38863b26636f2d2f631668119a19671a3c02851",
        "file": "libcodex_hepta_infer_worker_host-d523b23778789baf.rlib",
        "crate": "hepta-infer-worker-host"},
    "codex_hepta_ndu": {"bytes": 12950336,
        "sha256": "2e1a604c3407e1e0e9ba783d82a71536dfba543401b1a444f9c6266b63b7f83d",
        "file": "libcodex_hepta_ndu-125c057abfbe2d35.rlib", "crate": "hepta-ndu"},
}
BOOT = {"read_bytes": 0, "read_calls": 0, "write_bytes": 0}
START = time.monotonic()
WORK, FINAL = START + 540, START + 580
bio = checks = build_profile = audio = negative = None
OUTPUT_CREATED = False
LAST_RESULT = None


def need(ok, rule):
    if not ok:
        raise RuntimeError(rule)


def digest(raw):
    return {"bytes": len(raw), "sha256": sha256(raw).hexdigest()}


def boot_stamp(st):
    return (st.st_dev, st.st_ino, st.st_mode, st.st_uid, st.st_gid,
            st.st_nlink, st.st_size, st.st_mtime_ns, st.st_ctime_ns)


def boot_read(path, expected=None, deadline=WORK):
    need(time.monotonic() < deadline, "bootstrap_deadline")
    path = Path(path)
    before = path.lstat()
    need(path.resolve(strict=True) == path and stat.S_ISREG(before.st_mode) and
         before.st_nlink == 1 and 0 <= before.st_size <= 65536, "bootstrap_regular_bound")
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
    return raw


def put(name, value):
    raw = (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()
    need(len(raw) <= 2 * 1024 ** 2, "metadata_member_bound")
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


class OutputMeter:
    assets = OUTPUT
    aggregate_limit = 1024 ** 3
    last_completed_ns = None
    last_completed_source = None

    def __init__(self):
        self.samples = []

    def sample(self, root, deadline, strict=False):
        need(Path(root) == OUTPUT and OUTPUT.resolve(strict=True) == OUTPUT, "probe_disk_root")
        need(len(self.samples) < 64, "finite_probe_disk_samples")
        total = count = 0
        def walk_error(exc):
            raise exc
        for directory, dirs, files in os.walk(OUTPUT, followlinks=False, onerror=walk_error):
            bio.check_time(deadline)
            need(not any((Path(directory) / n).is_symlink() for n in dirs), "probe_no_dir_link")
            for name in files:
                path = Path(directory) / name
                st = path.lstat()
                need(stat.S_ISREG(st.st_mode) and st.st_nlink == 1, "probe_regular_output")
                total += st.st_size
                count += 1
                need(count <= 256 and total <= self.aggregate_limit, "probe_output_disk_bound")
        self.last_completed_ns = time.monotonic_ns()
        self.last_completed_source = {"root": str(OUTPUT), "complete": True,
            "completed_ns": self.last_completed_ns, "bytes": total, "files": count}
        self.samples.append(dict(self.last_completed_source))
        return total

    def report(self):
        return {"scope": "only new diagnostic output; no Cargo or old target writes requested",
                "samples": self.samples, "aggregate_limit": self.aggregate_limit}

def main():
    global bio, checks, build_profile, audio, negative, OUTPUT_CREATED, LAST_RESULT
    OUTPUT.mkdir(mode=0o700)
    OUTPUT_CREATED = True
    result = {"schema": "hepta.worker-v16.remaining33.v1", "passed": False,
        "first_error": None, "cleanup_errors": [], "passed_cases": 0,
        "phases": {k: "not_run" for k in ("admission", "negative_borrow", "runtime", "memory", "audio")},
        "old_v16_passed": False, "whole40_passed": False, "Cargo_calls": 0,
        "C01_calls": 0, "expected_commands": 7, "inputs_before": {}, "inputs_after": {},
        "artifacts_before": {}, "artifacts_after": {}, "compiler_snapshots": {}, "commands": []}
    LAST_RESULT = result
    before_raw, expected_inputs = {}, dict(EXTERNAL)
    expected_profile = authority = freeze = None
    phase = None
    meter = OutputMeter()
    def evidence(path, expected, limit):
        need(type(expected) is dict and set(expected) == {"bytes", "sha256"} and
             type(expected["bytes"]) is int and 0 < expected["bytes"] <= limit and
             type(expected["sha256"]) is str and len(expected["sha256"]) == 64 and
             set(expected["sha256"]) <= set("0123456789abcdef"), "fixed_evidence_pin")
        raw, metadata = pinned(path, expected, WORK)
        expected_inputs[str(path)], before_raw[str(path)] = expected, raw
        result["inputs_before"][str(path)] = {"pin": expected, "metadata": metadata}
        return raw
    try:
        phase = "admission"
        result["phases"][phase] = "started"
        need(sys.executable == "/usr/bin/python3.14" and len(sys.argv) == 5 and
             sys.argv[1] == "--source-freeze-sha256" and sys.argv[3] == "--authority-sha256" and
             all(len(x) == 64 and set(x) <= set("0123456789abcdef") for x in (sys.argv[2], sys.argv[4])),
             "fixed_stage_python_and_two_pins")
        freeze_raw, auth_raw = boot_read(SOURCE / "SOURCE_FREEZE.json"), boot_read(AUTH_PATH)
        need(sha256(freeze_raw).hexdigest() == sys.argv[2] and
             sha256(auth_raw).hexdigest() == sys.argv[4], "Root_fixed_freeze_authority")
        freeze, authority = json.loads(freeze_raw), json.loads(auth_raw)
        paths = {"root": str(ROOT), "source_root": str(SOURCE), "output_root": str(OUTPUT),
                 "authority": str(AUTH_PATH)}
        need(freeze["schema"] == "hepta.worker-v16.remaining33-freeze.v1" and
             freeze["paths"] == paths and freeze["external_files"] == EXTERNAL and
             set(freeze["files"]) == {"run_remaining33.py", "negative_borrow.py"},
             "exact_stage_source_roots")
        need(set(authority) == {"schema", "approved", "source_freeze_sha256", "paths",
             "parent_result", "C01", "Cargo_allowed", "limits"} and
             authority["schema"] == "hepta.worker-v16.remaining33-authority.v1" and
             authority["approved"] is True and authority["source_freeze_sha256"] == sys.argv[2] and
             authority["paths"] == paths and authority["Cargo_allowed"] is False and
             authority["parent_result"] == EXTERNAL[str(OLD_OUTPUT / "RESULT.json")] and
             authority["limits"] == {"H_seconds": 600, "memory_bytes": 8589934592,
                 "cpu_percent": 200, "work_seconds": 540, "final_seconds": 580,
                 "negative_rustc_seconds_each": 30, "runtime_seconds": 60, "memory_seconds": 60,
                 "audio_list_seconds": 10, "audio_run_seconds": 30,
                 "stdout_bytes_each": 1048576, "stderr_bytes_each": 1048576},
             "exact_remaining33_authority")
        authorization = authority["C01"]
        need(type(authorization) is dict and set(authorization) == {"result", "authority", "H"},
             "only_fixed_C01_parent_slots")
        h = authorization["H"]
        need(type(h) is dict and set(h) == {"job_id", "request_digest", "exit_code",
             "complete", "durable", "terminal_confirmed", "stdout_eof", "stderr_eof"} and
             type(h["job_id"]) is str and 0 < len(h["job_id"]) <= 128 and
             type(h["request_digest"]) is str and len(h["request_digest"]) == 64 and
             set(h["request_digest"]) <= set("0123456789abcdef") and
             type(h["exit_code"]) is int and h["exit_code"] == 0 and
             all(h[k] is True for k in ("complete", "durable", "terminal_confirmed",
                 "stdout_eof", "stderr_eof")), "actual_C01_closed_success_required")
        need(Path(__file__).resolve() == SOURCE / "run_remaining33.py", "fixed_entry_location")
        for name, pin in freeze["files"].items():
            boot_read(SOURCE / name, pin)
        for name in ("byte_inputs.py", "build_profile.py", "worker_checks.py", "owned_command.py",
                     "audio_qualification.py"):
            boot_read(OLD_SOURCE / name, EXTERNAL[str(OLD_SOURCE / name)])
        sys.path[:0] = [str(SOURCE), str(OLD_SOURCE)]
        bio = importlib.import_module("byte_inputs")
        checks = importlib.import_module("worker_checks")
        build_profile = importlib.import_module("build_profile")
        audio = importlib.import_module("audio_qualification")
        negative = importlib.import_module("negative_borrow")
        for name in ("byte_inputs", "build_profile", "worker_checks", "owned_command", "audio_qualification"):
            need(Path(sys.modules[name].__file__).resolve() == OLD_SOURCE / (name + ".py"),
                 "fixed_original_import:" + name)
        need(Path(negative.__file__).resolve() == SOURCE / "negative_borrow.py" and
             bio.SOURCE == OLD_SOURCE and not checks.OBSERVED and not checks.RESERVATIONS and
             not checks.BORROW_OBSERVED and not audio.OBSERVED["passed_expected_names"],
             "fresh_original_command_state")
        bio.WRITE_CAP, bio.METADATA_LIMIT = 8 * 1024 ** 2, 2 * 1024 ** 2
        need(bio.READ_CAP == 8 * 1024 ** 3, "unchanged_original_read_budget")
        for path, pin in EXTERNAL.items():
            evidence(Path(path), pin, 8 * 1024 ** 2)
        parent = json.loads(before_raw[str(OLD_OUTPUT / "RESULT.json")])
        need(parent["schema"] == "ndu.worker.joint-original17-audio23.root-joined-epoch.v16" and
             parent["passed"] is False and parent["passed_cases"] == 6 and
             parent["source_freeze_sha256"] == "05cf7d6e04b14f260f218ac55e836541e074cfa67e3c1837d923dbe433c2016e" and
             parent["source_before"] == parent["source_after"] and
             parent["cleanup_errors"] == parent["python_cleanup"] == [] and
             parent["phases"] == {"admission": "completed", "warm": "completed",
                 "profile": "completed", "compile": "completed", "borrow": "incomplete",
                 "runtime": "not_run", "memory": "not_run", "audio": "not_run"} and
             [x["name"] for x in parent["commands"]] ==
                 ["six_explicit_profile_tests", "compile_real_worker_host", "C01"],
             "exact_retained_v16_failure_not_success")
        compiled = parent["commands"][1]
        closed = compiled["receipt"]
        need(compiled["complete"] is True and closed["returncode"] == 0 and
             all(closed[k] is True for k in ("passed", "started", "wait_returned",
                 "waitpid_ECHILD", "process_group_absent")) and
             closed["eof"] == {"stdout": True, "stderr": True} and
             closed["first_error"] is closed["cleanup_error"] is None,
             "original_real_build_closed")
        expected_profile = json.loads(before_raw[str(PROFILE)])
        need(parent["host_runtime_epoch"]["admitted"] is True and
             parent["host_runtime_epoch"]["first_error"] is None and
             all(parent["host_runtime_epoch"]["snapshots"][k]["profile"] == expected_profile and
                 parent["host_runtime_epoch"]["snapshots"][k]["equal_expected"] is True
                 for k in ("before", "after")), "same_saved_current_compiler_epoch")
        probe = json.loads(evidence(PROBE_OUTPUT / "RESULT.json", authorization["result"], 2 * 1024 ** 2))
        probe_authority = json.loads(evidence(PROBE_ROOT / "transport_v1/AUTH.json",
                                             authorization["authority"], 65536))
        probe_source = PROBE_ROOT / "source_v1"
        probe_freeze = json.loads(before_raw[str(probe_source / "SOURCE_FREEZE.json")])
        need(probe_authority["approved"] is True and probe_authority["Cargo_allowed"] is False and
             probe_authority["single_C01_only"] is True and
             probe_authority["source_freeze_sha256"] == EXTERNAL[str(probe_source / "SOURCE_FREEZE.json")]["sha256"] and
             probe_authority["parent_result"] == EXTERNAL[str(OLD_OUTPUT / "RESULT.json")] and
             probe_freeze["files"]["run_C01_probe.py"] == EXTERNAL[str(probe_source / "run_C01_probe.py")],
             "C01_authority_and_fixed_source")
        need(probe["schema"] == "hepta.worker-v16.C01-hostdeps-probe.v1" and
             probe["passed"] is probe["C01_passed"] is True and
             probe["old_v16_passed"] is probe["whole40_passed"] is False and
             probe["first_error"] is None and probe["cleanup_errors"] == probe["python_cleanup"] == [] and
             probe["Cargo_calls"] == 0 and probe["actual_owner_attempts"] == probe["actual_started_count"] == 1 and
             probe["inputs_before"] == probe["inputs_after"] and
             probe["library_before"] == probe["library_after"] and
             probe["parent"]["result"] == EXTERNAL[str(OLD_OUTPUT / "RESULT.json")] and
             probe["parent"]["passed_cases"] == 6 and len(probe["commands"]) == 1,
             "actual_C01_complete_and_not_original40")
        pc = probe["commands"][0]
        need(pc["name"] == "C01" and pc["complete"] is True and pc["receipt"]["passed"] is True and
             pc["receipt"]["first_error"] is pc["receipt"]["cleanup_error"] is None and
             pc["receipt"]["returncode"] == 0 and
             all(pc["receipt"][k] is True for k in ("started", "wait_returned", "waitpid_ECHILD",
                 "process_group_absent")) and pc["receipt"]["eof"] == {"stdout": True, "stderr": True},
             "same_closed_C01_original_Owner")
        for phase_name in ("before", "after"):
            profile_name = "COMPILER_" + phase_name.upper() + ".json"
            raw = evidence(PROBE_OUTPUT / profile_name, probe["compiler_snapshots"][phase_name], 65536)
            need(json.loads(raw) == expected_profile, "C01_same_full_compiler_profile")
        evidence(PROBE_OUTPUT / "C01/case.rmeta", probe["rmeta"], 64 * 1024 ** 2)
        result["C01_parent"] = {"H": h, "result": authorization["result"],
            "authority": authorization["authority"], "receipt_pin": pc["receipt_pin"],
            "rmeta": probe["rmeta"], "is_separate_actual_from_v16": True}
        result["source_freeze_sha256"], result["authority_pin"] = sys.argv[2], digest(auth_raw)
        current = build_profile.snapshot(WORK)
        result["compiler_snapshots"]["before"] = put("COMPILER_BEFORE.json", current)
        need(current == expected_profile, "complete_compiler_profile_before")
        artifacts = parent["artifacts"]
        need(set(artifacts) == {"test", "lib_test", "libraries", "dependency_directory"} and
             set(artifacts["libraries"]) == set(LIBRARIES), "same_original_four_artifact_records")
        dependencies = TARGET / "x86_64-unknown-linux-gnu/ci-test/deps"
        need(artifacts["dependency_directory"] == str(dependencies), "fixed_target_dependencies")
        for directory in (dependencies, TARGET / "ci-test/deps"):
            need(directory.resolve(strict=True) == directory and directory.is_dir(),
                 "fixed_existing_dependency_directories")
        for name, row in [("test", artifacts["test"]), ("lib_test", artifacts["lib_test"]),
                          *artifacts["libraries"].items()]:
            path, cargo = Path(row["path"]), row["compiler_artifact"]
            pin = row["pin"]
            need(set(pin) == {"bytes", "sha256"} and type(pin["bytes"]) is int and
                 0 < pin["bytes"] <= 512 * 1024 ** 2 and
                 path.parent == dependencies and path.resolve(strict=True) == path and
                 cargo["reason"] == "compiler-artifact", "fixed_real_artifact_path")
            if name in LIBRARIES:
                fixed = LIBRARIES[name]
                package = TREE / "codex-rs" / fixed["crate"]
                need(path.name == fixed["file"] and pin == {k: fixed[k] for k in ("bytes", "sha256")} and
                     cargo["manifest_path"] == str(package / "Cargo.toml") and
                     cargo["target"]["name"] == name and cargo["target"]["kind"] == ["lib"] and
                     cargo["target"]["src_path"] == str(package / "src/lib.rs") and
                     cargo["profile"]["test"] is False and str(path) in cargo["filenames"] and
                     probe["library_before"][name]["pin"] == pin, "same_original_rlib")
            else:
                package = TREE / "codex-rs/hepta-infer-worker-host"
                lib = name == "lib_test"
                need(cargo["manifest_path"] == str(package / "Cargo.toml") and
                     cargo["target"]["name"] == ("codex_hepta_infer_worker_host" if lib else "generation_execution") and
                     cargo["target"]["kind"] == (["lib"] if lib else ["test"]) and
                     cargo["target"]["src_path"] == str(package / ("src/lib.rs" if lib else "tests/generation_execution.rs")) and
                     cargo["profile"]["test"] is True and cargo["executable"] == str(path),
                     "same_original_test_artifact")
            actual, _, metadata = bio.read_file(path, WORK, pin["bytes"])
            result["artifacts_before"][name] = {"path": str(path), "pin": actual, "metadata": metadata}
            need(actual == pin, "actual_saved_artifact_bytes:" + name)
        need(artifacts["test"]["path"] != artifacts["lib_test"]["path"], "separate_test_artifacts")
        result["retained_v16"] = {"result": EXTERNAL[str(OLD_OUTPUT / "RESULT.json")],
            "passed": False, "passed_cases": 6, "phases": parent["phases"],
            "compile_receipt_pin": compiled["receipt_pin"]}
        toolchain = Path(expected_profile["toolchain"])
        for name in ("commands", "tmp"):
            (OUTPUT / name).mkdir(mode=0o700)
        env = {"PATH": str(toolchain / "bin") + ":/usr/bin:/bin", "LANG": "C.UTF-8",
            "LC_ALL": "C.UTF-8", "TMPDIR": str(OUTPUT / "tmp"), "CARGO_HOME": str(CACHE),
            "CARGO_TARGET_DIR": str(TARGET), "CARGO_NET_OFFLINE": "true", "CARGO_TERM_COLOR": "never",
            "CARGO_INCREMENTAL": "0", "RUST_BACKTRACE": "0", "RUSTC": str(toolchain / "bin/rustc"),
            "RUSTDOC": str(toolchain / "bin/rustdoc"), "CC": "/usr/bin/x86_64-linux-gnu-gcc-13",
            "AR": "/usr/bin/x86_64-linux-gnu-ar", "CARGO_TARGET_X86_64_UNKNOWN_LINUX_GNU_LINKER":
            "/usr/bin/x86_64-linux-gnu-gcc-13", "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_CONFIG_GLOBAL": str(bio.ROOT / "empty_git_config"), "GIT_TERMINAL_PROMPT": "0",
            "GIT_NO_LAZY_FETCH": "1"}
        meter.sample(OUTPUT, WORK, strict=True)
        result["phases"][phase], phase = "completed", "negative_borrow"
        result["phases"][phase] = "started"
        result["negative_cases"] = negative.negative_borrow_checks(toolchain, OLD_SOURCE,
            TREE, TARGET, OUTPUT, env, artifacts, WORK, meter)
        result["phases"][phase], phase = "completed", "runtime"
        result["phases"][phase] = "started"
        result["runtime_cases"] = checks.runtime_tests(artifacts, TREE, OUTPUT, env, WORK, meter)
        result["phases"][phase], phase = "completed", "memory"
        result["phases"][phase] = "started"
        result["memory_cases"] = checks.memory_tests(artifacts, TREE, OUTPUT, env, WORK, meter)
        result["phases"][phase], phase = "completed", "audio"
        result["phases"][phase] = "started"
        result["audio_cases"] = audio.run_audio_tests(artifacts, TREE, OUTPUT, env, WORK, meter)
        need([c["name"] for c in checks.OBSERVED] ==
             ["C02", "C03", "C04", "four_worker_host_paths", "three_worker_memory_tests",
              "audio_23_list", "audio_23_run"] and all(c["complete"] is True for c in checks.OBSERVED),
             "seven_original_owner_commands_no_Cargo_or_C01")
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
        if expected_profile is not None:
            def compiler_after():
                current = build_profile.snapshot(FINAL)
                result["compiler_snapshots"]["after"] = put("COMPILER_AFTER.json", current)
                need(current == expected_profile, "complete_compiler_profile_after")
            close_check("compiler_after", compiler_after)
        for path in result["inputs_before"]:
            def input_after(path=path):
                raw, metadata = pinned(Path(path), expected_inputs[path], FINAL)
                result["inputs_after"][path] = {"pin": digest(raw), "metadata": metadata}
                need(raw == before_raw[path] and result["inputs_after"][path] ==
                     result["inputs_before"][path], "input_before_after")
            close_check("input:" + path, input_after)
        for name, before in result["artifacts_before"].items():
            def artifact_after(name=name, before=before):
                pin, _, metadata = bio.read_file(before["path"], FINAL, before["pin"]["bytes"])
                row = {"path": before["path"], "pin": pin, "metadata": metadata}
                result["artifacts_after"][name] = row
                need(row == before, "executed_artifact_before_after")
            close_check("artifact:" + name, artifact_after)
        close_check("python_cleanup", lambda: need(not bio.CLEANUP, "no_python_cleanup_error"))
    if freeze is not None and authority is not None:
        def source_after():
            need(sha256(boot_read(SOURCE / "SOURCE_FREEZE.json", deadline=FINAL)).hexdigest() ==
                 sys.argv[2] and sha256(boot_read(AUTH_PATH, deadline=FINAL)).hexdigest() == sys.argv[4],
                 "same_freeze_authority_after")
            for name, pin in freeze["files"].items():
                boot_read(SOURCE / name, pin, FINAL)
        close_check("source_after", source_after)
    result["commands"] = [] if checks is None else checks.OBSERVED
    result["owned_stdout_read_reservations"] = [] if checks is None else checks.RESERVATIONS
    result["negative_cases"] = [] if checks is None else checks.BORROW_OBSERVED
    result["runtime_cases"] = None if checks is None else checks.RUNTIME_OBSERVED
    result["memory_cases"] = None if checks is None else checks.MEMORY_OBSERVED
    result["audio_cases"] = None if audio is None else audio.OBSERVED
    counts = {"negative_borrow": sum(c["passed"] is True for c in result["negative_cases"]),
        "runtime": 0 if checks is None else len(checks.RUNTIME_OBSERVED["passed_expected_names"]),
        "memory": 0 if checks is None else len(checks.MEMORY_OBSERVED["passed_expected_names"]),
        "audio": 0 if audio is None else len(audio.OBSERVED["passed_expected_names"])}
    result["groups"] = {k: {"expected": n, "observed_passed": counts[k]}
        for k, n in (("negative_borrow", 3), ("runtime", 4), ("memory", 3), ("audio", 23))}
    result["passed_cases"] = sum(counts.values())
    result["passed"] = result["passed"] and result["first_error"] is None and result["passed_cases"] == 33
    result["actual_owner_attempts"] = len(result["commands"])
    result["actual_started_count"] = (None if any(c["receipt"] is None for c in result["commands"])
        else sum(c["receipt"]["started"] is True for c in result["commands"]))
    result["python_cleanup"] = [] if bio is None else list(bio.CLEANUP)
    result["IO_before_result"] = None if bio is None else dict(bio.IO)
    result["bootstrap_IO"], result["disk"] = BOOT, meter.report()
    result["wall_ns_before_result"] = int((time.monotonic() - START) * 1000000000)
    pin = put("RESULT.json", result)
    if bio is not None:
        need(bio.file_identity(OUTPUT / "RESULT.json", FINAL, 2 * 1024 ** 2) == pin, "whole_result_readback")
        meter.sample(OUTPUT, FINAL, strict=True)
        rows, meta = {}, 0
        def walk_error(exc):
            raise exc
        for directory, _, files in os.walk(OUTPUT, followlinks=False, onerror=walk_error):
            for name in files:
                path = Path(directory) / name
                item = bio.file_identity(path, FINAL, 1024 ** 3)
                rows[path.relative_to(OUTPUT).as_posix()] = item
                meta += item["bytes"] if name.endswith(".json") else 0
                need(len(rows) <= 256 and meta <= 8 * 1024 ** 2, "complete_output_inventory_bound")
        manifest = put("OUTPUT_MANIFEST.json", {"files": rows})
        need(bio.file_identity(OUTPUT / "OUTPUT_MANIFEST.json", FINAL, 2 * 1024 ** 2) == manifest and
             meta + manifest["bytes"] <= 8 * 1024 ** 2, "manifest_full_readback_and_cumulative_metadata")
        meter.sample(OUTPUT, FINAL, strict=True)
    print(json.dumps({"passed": result["passed"], "passed_cases": result["passed_cases"],
        "whole40_passed": False, "result": pin, "first_error": result["first_error"]},
        sort_keys=True), flush=True)
    return 0 if result["passed"] else 1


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
