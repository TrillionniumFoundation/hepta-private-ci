"""One actual C01 using retained v16 artifacts and the original process Owner."""
from pathlib import Path
from hashlib import sha256
import importlib
import json
import os
import stat
import sys
import time

ROOT = Path("/home/qian-qi/.cache/ndu-worker-v16-borrow-hostdeps-282018167c22-v1")
SOURCE = ROOT / "source_v1"
OUTPUT = ROOT / "probe_run_v1"
AUTH_PATH = ROOT / "transport_v1/AUTH.json"
OLD_SOURCE = Path("/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v16/source_v1")
OLD_OUTPUT = Path("/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v16/validation_run_v1")
TREE = Path("/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v6/checkout_v1")
TARGET = Path("/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v6/target_v1")
CACHE = Path("/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v6/dependency_run_v1/cargo_home")
PROFILE = Path("/home/qian-qi/.cache/ndu-worker-compiler-profile-diagnostic-282018167c22-v1/diagnostic_run_v1/CURRENT_PROFILE_1.json")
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
WORK, FINAL = START + 100, START + 110
bio = checks = build_profile = None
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
    aggregate_limit = 16 * 1024 ** 2
    last_completed_ns = None
    last_completed_source = None

    def __init__(self):
        self.samples = []

    def sample(self, root, deadline, strict=False):
        need(Path(root) == OUTPUT and OUTPUT.resolve(strict=True) == OUTPUT, "probe_disk_root")
        need(len(self.samples) < 16, "finite_probe_disk_samples")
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
                need(count <= 16 and total <= self.aggregate_limit, "probe_output_disk_bound")
        self.last_completed_ns = time.monotonic_ns()
        self.last_completed_source = {"root": str(OUTPUT), "complete": True,
            "completed_ns": self.last_completed_ns, "bytes": total, "files": count}
        self.samples.append(dict(self.last_completed_source))
        return total

    def report(self):
        return {"scope": "only new diagnostic output; no Cargo or old target writes requested",
                "samples": self.samples, "aggregate_limit": self.aggregate_limit}

def main():
    global bio, checks, build_profile, OUTPUT_CREATED, LAST_RESULT
    OUTPUT.mkdir(mode=0o700)
    OUTPUT_CREATED = True
    result = {"schema": "hepta.worker-v16.C01-hostdeps-probe.v1", "passed": False,
        "first_error": None, "cleanup_errors": [], "C01_passed": False,
        "old_v16_passed": False, "whole40_passed": False, "Cargo_calls": 0,
        "expected_rustc_calls": 1, "inputs_before": {}, "inputs_after": {},
        "library_before": {}, "library_after": {}, "compiler_snapshots": {},
        "commands": [], "rmeta": None}
    LAST_RESULT = result
    before_raw = {}
    expected_inputs = dict(EXTERNAL)
    artifacts = expected_profile = authority = freeze = None
    meter = OutputMeter()
    try:
        need(sys.executable == "/usr/bin/python3.14" and len(sys.argv) == 5 and
            sys.argv[1] == "--source-freeze-sha256" and sys.argv[3] == "--authority-sha256" and
            all(len(x) == 64 and set(x) <= set("0123456789abcdef") for x in (sys.argv[2], sys.argv[4])),
            "fixed_probe_python_and_two_pins")
        freeze_raw = boot_read(SOURCE / "SOURCE_FREEZE.json")
        auth_raw = boot_read(AUTH_PATH)
        need(sha256(freeze_raw).hexdigest() == sys.argv[2] and
             sha256(auth_raw).hexdigest() == sys.argv[4], "Root_fixed_freeze_and_authority")
        freeze, authority = json.loads(freeze_raw), json.loads(auth_raw)
        paths = {"root": str(ROOT), "source_root": str(SOURCE),
                 "output_root": str(OUTPUT), "authority": str(AUTH_PATH)}
        need(freeze["schema"] == "hepta.worker-v16.C01-probe-freeze.v1" and
             freeze["paths"] == paths and freeze["external_files"] == EXTERNAL and
             set(freeze["files"]) == {"run_C01_probe.py"}, "exact_small_freeze")
        need(authority == {"schema": "hepta.worker-v16.C01-probe-authority.v1",
             "approved": True, "source_freeze_sha256": sys.argv[2], "paths": paths,
             "parent_result": EXTERNAL[str(OLD_OUTPUT / "RESULT.json")],
             "single_C01_only": True, "Cargo_allowed": False,
             "limits": {"H_seconds": 120, "memory_bytes": 1073741824, "cpu_percent": 100,
                        "work_seconds": 100, "final_seconds": 110, "rustc_seconds": 30,
                        "stdout_bytes": 1048576, "stderr_bytes": 1048576}},
             "exact_single_probe_authority")
        need(Path(__file__).resolve() == SOURCE / "run_C01_probe.py", "fixed_entry_location")
        boot_read(Path(__file__), freeze["files"]["run_C01_probe.py"])
        for name in ("byte_inputs.py", "build_profile.py", "worker_checks.py", "owned_command.py"):
            boot_read(OLD_SOURCE / name, EXTERNAL[str(OLD_SOURCE / name)])
        sys.path.insert(0, str(OLD_SOURCE))
        bio = importlib.import_module("byte_inputs")
        checks = importlib.import_module("worker_checks")
        build_profile = importlib.import_module("build_profile")
        for name in ("byte_inputs", "build_profile", "worker_checks", "owned_command"):
            need(Path(sys.modules[name].__file__).resolve() == OLD_SOURCE / (name + ".py"),
                 "fixed_import_origin:" + name)
        need(bio.SOURCE == OLD_SOURCE and not checks.OBSERVED and not checks.RESERVATIONS,
             "original_reader_source_and_fresh_command_history")
        bio.READ_CAP, bio.WRITE_CAP, bio.METADATA_LIMIT = 2 * 1024 ** 3, 8 * 1024 ** 2, 2 * 1024 ** 2
        for path, pin in EXTERNAL.items():
            raw, metadata = pinned(Path(path), pin, WORK)
            before_raw[path] = raw
            result["inputs_before"][path] = {"pin": pin, "metadata": metadata}
        parent = json.loads(before_raw[str(OLD_OUTPUT / "RESULT.json")])
        need(parent["schema"] == "ndu.worker.joint-original17-audio23.root-joined-epoch.v16" and
             parent["passed"] is False and parent["passed_cases"] == 6 and
             parent["source_freeze_sha256"] == "05cf7d6e04b14f260f218ac55e836541e074cfa67e3c1837d923dbe433c2016e" and
             parent["source_before"] == parent["source_after"] and
             parent["cleanup_errors"] == parent["python_cleanup"] == [] and
             parent["phases"] == {"admission": "completed", "warm": "completed",
                "profile": "completed", "compile": "completed", "borrow": "incomplete",
                "runtime": "not_run", "memory": "not_run", "audio": "not_run"},
             "exact_saved_v16_failure_projection")
        need([x["name"] for x in parent["commands"]] ==
             ["six_explicit_profile_tests", "compile_real_worker_host", "C01"],
             "same_saved_three_attempts")
        compiled, failed = parent["commands"][1], parent["commands"][2]
        receipt = compiled["receipt"]
        need(compiled["complete"] is True and receipt["returncode"] == 0 and
             all(receipt[k] is True for k in ("passed", "started", "wait_returned",
                 "waitpid_ECHILD", "process_group_absent")) and
             receipt["eof"] == {"stdout": True, "stderr": True} and
             receipt["first_error"] is receipt["cleanup_error"] is None and
             failed["complete"] is False and failed["receipt"]["returncode"] == 1,
             "saved_real_compile_success_and_C01_failure")
        stderr_path = OLD_OUTPUT / "commands/C01.stderr.bin"
        stderr_pin = failed["stderr_pin"]
        need(set(stderr_pin) == {"bytes", "sha256"} and type(stderr_pin["bytes"]) is int and
             0 < stderr_pin["bytes"] <= 1024 ** 2, "bounded_original_C01_diagnostics")
        stderr_raw, stderr_metadata = pinned(stderr_path, stderr_pin, WORK)
        expected_inputs[str(stderr_path)] = stderr_pin
        before_raw[str(stderr_path)] = stderr_raw
        result["inputs_before"][str(stderr_path)] = {"pin": stderr_pin, "metadata": stderr_metadata}
        old_diagnostics = [json.loads(line) for line in stderr_raw.splitlines()]
        old_codes = [row["code"]["code"] for row in old_diagnostics
                     if row.get("level") == "error" and row.get("code") is not None]
        need("E0463" in old_codes, "retained_actual_missing_crate_diagnostic")
        result["parent"] = {"result": EXTERNAL[str(OLD_OUTPUT / "RESULT.json")],
            "first_error": parent["first_error"], "passed_cases": parent["passed_cases"],
            "phases": parent["phases"], "compile_receipt_pin": compiled["receipt_pin"],
            "old_C01_receipt_pin": failed["receipt_pin"],
            "old_C01_stderr_pin": stderr_pin, "old_C01_error_codes": old_codes,
            "old_C01_first_error": failed["receipt"]["first_error"]}
        expected_profile = json.loads(before_raw[str(PROFILE)])
        epoch = parent["host_runtime_epoch"]
        need(epoch["admitted"] is True and epoch["first_error"] is None and
             all(epoch["snapshots"][phase]["returned"] is True and
                 epoch["snapshots"][phase]["equal_expected"] is True and
                 epoch["snapshots"][phase]["profile"] == expected_profile
                 for phase in ("before", "after")), "same_v16_approved_compiler_epoch")
        current = build_profile.snapshot(WORK)
        result["compiler_snapshots"]["before"] = put("COMPILER_BEFORE.json", current)
        need(current == expected_profile, "complete_current_compiler_profile_before")
        target_deps, host_deps = TARGET / "x86_64-unknown-linux-gnu/ci-test/deps", TARGET / "ci-test/deps"
        for directory in (target_deps, host_deps):
            need(directory.resolve(strict=True) == directory and directory.is_dir(),
                 "fixed_existing_canonical_dependency_directory")
        artifacts = parent["artifacts"]["libraries"]
        need(set(artifacts) == set(LIBRARIES) and
             parent["artifacts"]["dependency_directory"] == str(target_deps),
             "same_two_original_rlib_records")
        for name, fixed in LIBRARIES.items():
            row = artifacts[name]
            path, package = target_deps / fixed["file"], TREE / "codex-rs" / fixed["crate"]
            pin = {k: fixed[k] for k in ("bytes", "sha256")}
            cargo = row["compiler_artifact"]
            need(row["path"] == str(path) and row["pin"] == pin and
                 cargo["reason"] == "compiler-artifact" and
                 cargo["manifest_path"] == str(package / "Cargo.toml") and
                 cargo["target"]["name"] == name and cargo["target"]["kind"] == ["lib"] and
                 cargo["target"]["src_path"] == str(package / "src/lib.rs") and
                 cargo["profile"]["test"] is False and str(path) in cargo["filenames"],
                 "same_actual_crate_record:" + name)
            actual, _, metadata = bio.read_file(path, WORK, fixed["bytes"])
            result["library_before"][name] = {"path": str(path), "pin": actual, "metadata": metadata}
            need(actual == pin, "same_actual_rlib_bytes:" + name)
        toolchain = Path(expected_profile["toolchain"])
        original = [str(toolchain / "bin/rustc"), "--edition=2024", "--crate-type=lib",
            "--emit=metadata", "--error-format=json", "--target", "x86_64-unknown-linux-gnu",
            "--crate-name", "worker_borrow_c01", str(OLD_SOURCE / "borrow_ok.rs"),
            "-o", str(OLD_OUTPUT / "C01/case.rmeta"), "-L", "dependency=" + str(target_deps)]
        for name in sorted(artifacts):
            original.extend(["--extern", name + "=" + artifacts[name]["path"]])
        need(failed["argv"] == failed["receipt"]["argv"] == original,
             "same_complete_old_C01_arguments")
        for name in ("commands", "tmp", "C01"):
            (OUTPUT / name).mkdir(mode=0o700)
        argv = list(original)
        argv[argv.index("-o") + 1] = str(OUTPUT / "C01/case.rmeta")
        position = argv.index("--extern")
        argv[position:position] = ["-L", "dependency=" + str(host_deps)]
        result["controlled_delta"] = {"old_argv": original, "new_argv": argv,
            "only_changes": ["new create-only -o", "fixed host -L dependency"],
            "target_deps": str(target_deps), "host_deps": str(host_deps)}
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
        streams, observed = checks.command(argv, TREE / "codex-rs", env, OUTPUT / "commands",
            "C01", WORK, 30, 1024 ** 2, meter)
        need(streams["stdout"] == b"", "original_positive_rustc_stdout_empty")
        result["diagnostics"] = checks.diagnostics(streams["stderr"], OLD_SOURCE / "borrow_ok.rs", None)
        result["rmeta"] = checks.artifact_pin(OUTPUT / "C01/case.rmeta", OUTPUT, WORK)
        need(len(checks.OBSERVED) == 1 and observed["complete"] is True, "one_closed_C01_only")
        result["C01_passed"] = True
    except BaseException as exc:
        result["first_error"] = {"type": type(exc).__name__, "message": str(exc)}
    def close_check(name, fn):
        try:
            fn()
        except BaseException as exc:
            error = {"phase": name, "type": type(exc).__name__, "message": str(exc)}
            result["cleanup_errors"].append(error)
            result["first_error"] = result["first_error"] or error
    if bio is not None:
        if expected_profile is not None:
            def compiler_after():
                observed = build_profile.snapshot(FINAL)
                result["compiler_snapshots"]["after"] = put("COMPILER_AFTER.json", observed)
                need(observed == expected_profile, "complete_current_compiler_profile_after")
            close_check("compiler_after", compiler_after)
        for path in result["inputs_before"]:
            def input_after(path=path):
                raw, metadata = pinned(Path(path), expected_inputs[path], FINAL)
                result["inputs_after"][path] = {"pin": digest(raw), "metadata": metadata}
                need(raw == before_raw[path] and result["inputs_after"][path] ==
                     result["inputs_before"][path], "fixed_input_before_after")
            close_check("input:" + path, input_after)
        for name, before in result["library_before"].items():
            def library_after(name=name, before=before):
                pin, _, metadata = bio.read_file(before["path"], FINAL, before["pin"]["bytes"])
                row = {"path": before["path"], "pin": pin, "metadata": metadata}
                result["library_after"][name] = row
                need(row == before, "rlib_before_after")
            close_check("library:" + name, library_after)
        close_check("python_cleanup", lambda: need(not bio.CLEANUP, "no_python_cleanup_error"))
    if freeze is not None and authority is not None:
        def source_after():
            need(sha256(boot_read(SOURCE / "SOURCE_FREEZE.json", deadline=FINAL)).hexdigest() ==
                 sys.argv[2] and sha256(boot_read(AUTH_PATH, deadline=FINAL)).hexdigest() == sys.argv[4],
                 "same_freeze_authority_after")
            boot_read(Path(__file__), freeze["files"]["run_C01_probe.py"], FINAL)
        close_check("source_after", source_after)
    result["commands"] = [] if checks is None else checks.OBSERVED
    result["owned_stdout_read_reservations"] = [] if checks is None else checks.RESERVATIONS
    result["actual_owner_attempts"] = len(result["commands"])
    result["actual_started_count"] = (None if any(c["receipt"] is None for c in result["commands"])
        else sum(c["receipt"]["started"] is True for c in result["commands"]))
    result["python_cleanup"] = [] if bio is None else list(bio.CLEANUP)
    result["IO_before_result"] = None if bio is None else dict(bio.IO)
    result["bootstrap_IO"] = BOOT
    result["disk"] = meter.report()
    result["passed"] = result["C01_passed"] and result["first_error"] is None
    result["wall_ns_before_result"] = int((time.monotonic() - START) * 1000000000)
    pin = put("RESULT.json", result)
    if bio is not None:
        need(bio.file_identity(OUTPUT / "RESULT.json", FINAL, 2 * 1024 ** 2) == pin,
             "whole_result_readback")
        meter.sample(OUTPUT, FINAL, strict=True)
        rows = {}
        def walk_error(exc):
            raise exc
        for directory, _, files in os.walk(OUTPUT, followlinks=False, onerror=walk_error):
            for name in files:
                path = Path(directory) / name
                rows[path.relative_to(OUTPUT).as_posix()] = bio.file_identity(path, FINAL, 16 * 1024 ** 2)
        manifest = put("OUTPUT_MANIFEST.json", {"files": rows})
        need(bio.file_identity(OUTPUT / "OUTPUT_MANIFEST.json", FINAL, 2 * 1024 ** 2) == manifest,
             "manifest_full_readback")
        meter.sample(OUTPUT, FINAL, strict=True)
    print(json.dumps({"passed": result["passed"], "C01_passed": result["C01_passed"],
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
