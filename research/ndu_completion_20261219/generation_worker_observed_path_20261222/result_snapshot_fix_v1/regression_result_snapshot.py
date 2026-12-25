"""Five real-file finish regressions; no Cargo, acquisition, model, or child process."""
import time
START = time.monotonic()
from hashlib import sha256
from pathlib import Path
import json
import os
import stat
import sys
import types
from contextlib import redirect_stdout
from io import StringIO

PARENT = Path("/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v1/source_v1")
OUTPUT = Path("/home/qian-qi/.cache/ndu-generation-worker-result-snapshot-fix-282018167c22-v1/fixture_run_v1")
PIN = {"bytes": 12055, "sha256": "272d811d2505d3ada67039c1618fd24707f5f5c4ffa90f27907ff0270c6a92a6"}
PARENT_ENTRY_PIN = {"bytes": 4247, "sha256": "00f98bba2a35f70b119cf33b22977bc2906162814d571fa32820e9cb0d7ac082"}
FREEZE_SHA = "2406b6a6d89381e1f4e5ee899ecc146fb8928552263b152f399abbfc18614070"
REPORT = {"schema": "ndu.worker.result-snapshot-regression.v1", "passed": False,
    "first_error": None, "cleanup_errors": [], "source_after_equal": False,
    "cases": [{"name": n, "status": "not_run"} for n in
        ("old_tuple_secondary_failure", "fixed_nested_tuple_success",
         "fixed_primary_failure_preserved", "same_json_changed_bytes_rejected",
         "nonfinite_prewrite_failure_preserved")],
    "new_GETs": 0, "child_processes": 0, "models": 0,
    "result_payloads_are_synthetic": True, "old_active_source_modified": False}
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


def one_case(index, mod, bio):
    row = REPORT["cases"][index]
    row["status"] = "started"
    root = OUTPUT / ("case_" + str(index))
    root.mkdir(mode=0o700)
    anchor = root / "metadata_anchor.bin"
    bio.write_new(anchor, b"actual-stat-fixture")
    identity = bio.stamp(anchor.lstat())
    primary = None if index < 2 else {
        "type": "RuntimeError", "message": "fixture_original_disk_failure"}
    value = {"schema": "ndu.worker.synthetic-result-fixture.v1",
        "passed": index < 2, "passed_cases": 0, "first_error": primary,
        "phases": {"compile": "not_run" if index < 2 else "incomplete",
                   "borrow": "not_run", "runtime": "not_run"},
        "disk_accounting": {"new_license_identity": {"link": identity}},
        "nested": ({"items": (None, True, -1, ("u", "v"))},),
        "neural_backend_calls": 0, "actual_Rust_tests": 0}
    if index == 4:
        value["nonfinite_fixture"] = float("nan")
    original_metadata, original_output = mod.inputs.metadata, mod.inputs.OUTPUT
    original_written = mod.inputs.META_WRITTEN
    hook = {"result_writes": 0, "replacement_bytes": 0}
    def metadata(path, payload):
        returned = original_metadata(path, payload)
        if Path(path).name == "RESULT.json":
            hook["result_writes"] += 1
            if index == 3:
                raw = bio.raw_file(path, DEADLINE, 16384)
                replacement = root / "changed_bytes.bin"
                bio.write_new(replacement, raw + b" ")
                os.replace(replacement, path)
                hook["replacement_bytes"] = len(raw) + 1
        return returned
    before = dict(bio.IO)
    printed = StringIO()
    try:
        mod.inputs.OUTPUT, mod.inputs.META_WRITTEN = root, 0
        mod.inputs.metadata = metadata
        with redirect_stdout(printed):
            code = mod.finish(value, DEADLINE, None)
    finally:
        mod.inputs.metadata, mod.inputs.OUTPUT = original_metadata, original_output
        mod.inputs.META_WRITTEN = original_written
    stdout = printed.getvalue()
    need(len(stdout.encode("utf-8")) <= 4096 and len(stdout.splitlines()) == 1,
         "one_bounded_finish_summary")
    summary = json.loads(stdout)
    result_path, failure_path = root / "RESULT.json", root / "FINALIZATION_FAILED.json"
    raw = bio.raw_file(result_path, DEADLINE, 16384) if result_path.exists() else None
    saved = None if raw is None else json.loads(raw)
    late = json.loads(bio.raw_file(failure_path, DEADLINE, 16384)) if failure_path.exists() else None
    need(isinstance(value["disk_accounting"]["new_license_identity"]["link"], tuple) and
         isinstance(value["nested"], tuple), "input_not_mutated_to_json_lists")
    need(code == (0 if index == 1 else 1), "expected_finish_exit")
    if index < 4:
        normalized = json.loads(json.dumps(value, sort_keys=True, separators=(",", ":")))
        expected = (json.dumps(normalized, sort_keys=True, separators=(",", ":")) + "\n").encode()
        need(saved == normalized and saved["disk_accounting"]["new_license_identity"]["link"] ==
             list(identity) and saved["nested"][0]["items"] == [None, True, -1, ["u", "v"]],
             "all_nested_json_values_preserved")
        need(hook["result_writes"] == 1, "one_create_only_result_write")
        if index == 3:
            need(raw == expected + b" " and raw != expected, "json_equal_byte_change")
        else:
            need(raw == expected, "whole_exact_result_bytes")
    if index in (0, 3):
        need(late is not None and late["late_error"] ==
             {"type": "RuntimeError", "message": "whole_result_readback"},
             "expected_readback_rejection")
        need(late["first_error"] == (primary or late["late_error"]), "original_primary_not_replaced")
        need(not (root / "OUTPUT_MANIFEST.json").exists(), "no_manifest_after_readback_failure")
    elif index == 4:
        need(raw is None and late is not None and late["late_error"]["type"] == "ValueError" and
             late["first_error"] == primary and hook["result_writes"] == 0,
             "strict_json_failure_before_result_write")
        need(not (root / "OUTPUT_MANIFEST.json").exists(), "no_manifest_before_result")
    else:
        need(late is None and saved["first_error"] == primary and
             saved["phases"]["borrow"] == saved["phases"]["runtime"] == "not_run",
             "original_failure_and_unrun_phases_preserved")
        manifest = json.loads(bio.raw_file(root / "OUTPUT_MANIFEST.json", DEADLINE, 16384))
        need(set(manifest["files"]) == {"metadata_anchor.bin", "RESULT.json"} and
             manifest["files"]["RESULT.json"] == {"bytes": len(raw), "sha256": sha256(raw).hexdigest()},
             "actual_output_manifest_binds_whole_result")
        need(summary["passed"] is (index == 1) and summary["first_error"] == primary,
             "summary_uses_frozen_result")
    row.update(status="passed", production_returncode=code, hook=hook,
               stdout=summary, finalization_failure=late,
               result=None if raw is None else {"bytes": len(raw), "sha256": sha256(raw).hexdigest()},
               IO_delta={k: bio.IO[k] - before[k] for k in before})


def main():
    OUTPUT.mkdir(mode=0o700)
    bio = boot = binding = content = None
    candidate_path = Path(__file__).resolve().parent / "worker_build.py"
    try:
        need(Path(sys.executable).resolve() == Path("/usr/bin/python3.14"), "fixed_interpreter")
        boot = load_raw("finish_regression_parent_boot", PARENT / "run_stage.py",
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
        candidate = boot.load_exact("worker_build_finish_snapshot_fix", candidate_path, raw)
        need(not sys.modules["worker_checks"].RESERVATIONS, "no_fixture_commands")
        one_case(0, sys.modules["worker_build"], bio)
        for index in range(1, 5):
            one_case(index, candidate, bio)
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
