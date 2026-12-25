"""Fixed three-case byte-copy regression; no dependency acquisition or child process."""
import time
START = time.monotonic()
from hashlib import sha256
from pathlib import Path
import json
import os
import stat
import sys
import types

PARENT = Path("/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v1/source_v1")
OUTPUT = Path("/home/qian-qi/.cache/ndu-generation-worker-copy-budget-fix-282018167c22-v1/fixture_run_v1")
PIN = {"bytes": 15096, "sha256": "69acb30518528d2f2423e0a6a899bc7f5a33e720331e24f08510ab17cfd80a9b"}
PARENT_ENTRY_PIN = {"bytes": 4247, "sha256": "00f98bba2a35f70b119cf33b22977bc2906162814d571fa32820e9cb0d7ac082"}
FREEZE_SHA = "2406b6a6d89381e1f4e5ee899ecc146fb8928552263b152f399abbfc18614070"
REPORT = {"schema": "ndu.worker.copy-remaining-regression.v1", "passed": False,
    "first_error": None, "cleanup_errors": [], "source_after_equal": False,
    "cases": [{"name": n, "status": "not_run"} for n in
        ("old_replacement_counterexample", "fixed_replacement_rejects_before_copy", "fixed_stable_copy")],
    "new_GETs": 0, "child_processes": 0, "models": 0,
    "remaining_bytes_is_synthetic": True, "old_active_source_modified": False}
SEED_READ = {"calls": 0, "returned_bytes": 0}
DEADLINE, FINAL = START + 20, START + 27


def need(ok, label):
    if not ok:
        raise RuntimeError(label)


def load_raw(name, path, raw):
    mod = types.ModuleType(name)
    mod.__file__ = str(path)
    sys.modules[name] = mod
    exec(compile(raw, str(path), "exec"), mod.__dict__)
    return mod


def seed_read(path):
    need(time.monotonic() < DEADLINE and path.resolve(strict=True) == path, "seed_path")
    st = path.lstat()
    stamp = lambda x: (x.st_dev, x.st_ino, x.st_mode, x.st_uid, x.st_gid, x.st_nlink,
                       x.st_size, x.st_mtime_ns, x.st_ctime_ns)
    need(stat.S_ISREG(st.st_mode) and st.st_nlink == 1 and st.st_size == 4247, "seed_size")
    stream = os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW), "rb")
    primary = None
    try:
        need(stamp(os.fstat(stream.fileno())) == stamp(st), "seed_opened")
        SEED_READ["calls"] += 1
        raw = stream.read(4248)
        SEED_READ["returned_bytes"] += len(raw)
        need({"bytes": len(raw), "sha256": sha256(raw).hexdigest()} == PARENT_ENTRY_PIN and
             stamp(os.fstat(stream.fileno())) == stamp(st), "seed_full_bytes")
    except BaseException as exc:
        primary = exc
        raise
    finally:
        try:
            stream.close()
        except BaseException as exc:
            REPORT["cleanup_errors"].append({"type": type(exc).__name__, "message": str(exc)})
            if primary is None:
                raise
    need(stamp(path.lstat()) == stamp(st), "seed_after")
    return raw


def one_case(index, mod, bio, replacement, expected_error, expected_limit, expected_copy):
    row = REPORT["cases"][index]
    row["status"] = "started"
    root = OUTPUT / ("case_" + str(index))
    root.mkdir(mode=0o700)
    source, dest = root / "source.bin", root / "copied.bin"
    bio.write_new(source, b"abcd")
    mod.STATE["payload_bytes"] = 384 * 1024 ** 2 - 4
    before = dict(bio.IO)
    original_reader = mod.read_file
    hook = {"calls": 0, "limit": None, "fixture_replacement_write_bytes": 0}
    def replace_then_real_read(path, deadline, limit, **kwargs):
        hook["calls"] += 1
        hook["limit"] = limit
        if replacement:
            p = root / "replacement.bin"
            bio.write_new(p, b"abcdefgh")
            hook["fixture_replacement_write_bytes"] = 8
            os.replace(p, source)
        return original_reader(path, deadline, limit, **kwargs)
    mod.read_file = replace_then_real_read
    actual_error, returned = None, None
    try:
        returned = mod.copy_file({"source": str(source), "source_single_link": True,
            "bytes": 4, "sha256": sha256(b"abcd").hexdigest()}, dest, DEADLINE)
    except BaseException as exc:
        actual_error = {"type": type(exc).__name__, "message": str(exc)}
    finally:
        mod.read_file = original_reader
    delta = {k: bio.IO[k] - before[k] for k in before}
    copy_written = delta["write_bytes"] - hook["fixture_replacement_write_bytes"]
    row.update(error=actual_error, returned=returned, hook=hook, IO_delta=delta,
               copy_written_bytes=copy_written, remaining_bytes=4)
    raw = bio.raw_file(dest, DEADLINE, 16)
    row["destination"] = {"bytes": len(raw), "sha256": sha256(raw).hexdigest()}
    wanted = None if expected_error is None else {"type": "RuntimeError", "message": expected_error}
    need(actual_error == wanted and hook["calls"] == 1 and hook["limit"] == expected_limit,
         "fixed_error_and_real_reader_limit")
    need(copy_written == expected_copy and len(raw) == expected_copy, "actual_copy_bytes")
    if index == 0:
        need(raw == b"abcdefgh" and delta["read_bytes"] == 8, "old_defect_positive_control")
    elif index == 1:
        need(raw == b"" and delta["read_bytes"] == 0 and delta["read_calls"] == 0,
             "reject_before_real_payload_read_or_copy")
    else:
        need(raw == b"abcd" and returned == {"bytes": 4, "sha256": sha256(raw).hexdigest()},
             "fixed_normal_copy_still_succeeds")
    row["status"] = "passed"


def main():
    OUTPUT.mkdir(mode=0o700)
    bio = boot = binding = content = None
    candidate_path = Path(__file__).resolve().parent / "worker_dependencies.py"
    try:
        need(Path(sys.executable).resolve() == Path("/usr/bin/python3.14"), "fixed_interpreter")
        boot = load_raw("copy_regression_parent_boot", PARENT / "run_stage.py",
                        seed_read(PARENT / "run_stage.py"))
        raw = boot.boot_read(PARENT / "SOURCE_FREEZE.json", 1048576)
        need(sha256(raw).hexdigest() == FREEZE_SHA, "parent_freeze")
        binding, content = json.loads(raw), {}
        for name, pin in binding["files"].items():
            need(name and "/" not in name and (PARENT / name).parent == PARENT, "flat_source")
            data = boot.boot_read(PARENT / name, 1048576)
            need({"bytes": len(data), "sha256": sha256(data).hexdigest()} == pin, "parent_payload_pin")
            content[name] = data
        for name in ("byte_inputs", "owned_command", "prepare_cache", "build_profile", "cargo_disk",
                     "owned_cache", "worker_inputs", "worker_disk", "worker_checks",
                     "worker_dependencies", "worker_build"):
            boot.load_exact(name, PARENT / (name + ".py"), content[name + ".py"])
        bio = sys.modules["byte_inputs"]
        bio.READ_CAP, bio.READ_CALL_CAP, bio.WRITE_CAP = 28 * 1024 ** 2, 1024, 128 * 1024
        need(bio.file_identity("/usr/bin/python3.14", DEADLINE) ==
             binding["external_files"]["/usr/bin/python3.14"], "fixed_interpreter_bytes")
        actual, raw, _ = bio.read_file(candidate_path, DEADLINE, 65536, keep=True)
        need(actual == PIN, "fixed_candidate_bytes")
        candidate = boot.load_exact("worker_dependencies_copy_fix", candidate_path, raw)
        one_case(0, sys.modules["worker_dependencies"], bio, True,
                 "complete_copy_source_pin", 64 * 1024 ** 2, 8)
        one_case(1, candidate, bio, True, "file_size_bound", 4, 0)
        one_case(2, candidate, bio, False, None, 4, 4)
        REPORT["passed"] = True
    except BaseException as exc:
        REPORT["first_error"] = {"type": type(exc).__name__, "message": str(exc)}
    try:
        need(bio is not None and binding is not None, "fixture_loader_completed")
        for name, pin in binding["files"].items():
            need(bio.file_identity(PARENT / name, FINAL) == pin, "original_source_after")
        need(bio.file_identity(PARENT / "SOURCE_FREEZE.json", FINAL)["sha256"] == FREEZE_SHA and
             bio.file_identity(candidate_path, FINAL) == PIN and not bio.CLEANUP, "final_source_and_close")
        REPORT["source_after_equal"] = True
    except BaseException as exc:
        error = {"type": type(exc).__name__, "message": str(exc)}
        REPORT["cleanup_errors"].append(error)
        REPORT["first_error"] = REPORT["first_error"] or error
        REPORT["passed"] = False
    REPORT.update(seed_read=SEED_READ, bootstrap=None if boot is None else boot.BOOT,
                  IO=None if bio is None else dict(bio.IO), candidate_pin=PIN,
                  elapsed_ns_before_result=int((time.monotonic() - START) * 1000000000))
    try:
        need(bio is not None and time.monotonic() < FINAL, "bounded_final_writer")
        raw = (json.dumps(REPORT, sort_keys=True, separators=(",", ":")) + "\n").encode()
        need(len(raw) <= 32768, "small_fixture_result")
        bio.write_new(OUTPUT / "RESULT.json", raw)
        need(bio.raw_file(OUTPUT / "RESULT.json", FINAL, 32768) == raw, "full_result_readback")
        print(json.dumps({"passed": REPORT["passed"], "cases": [r["status"] for r in REPORT["cases"]],
                          "result_sha256": sha256(raw).hexdigest()}, sort_keys=True), flush=True)
        need(time.monotonic() < FINAL, "final_deadline")
        return 0 if REPORT["passed"] else 1
    except BaseException as exc:
        if bio is not None:
            late = {"passed": False, "first_error": REPORT["first_error"],
                    "late_error": {"type": type(exc).__name__, "message": str(exc)}}
            try:
                bio.write_new(OUTPUT / "FINALIZATION_FAILED.json",
                              (json.dumps(late, sort_keys=True) + "\n").encode())
            except BaseException:
                pass
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
