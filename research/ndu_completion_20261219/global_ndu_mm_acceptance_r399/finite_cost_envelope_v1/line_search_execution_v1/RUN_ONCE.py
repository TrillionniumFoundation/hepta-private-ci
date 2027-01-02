"""Single local bounded execution of only the new affine line-search tests."""

from dataclasses import fields, is_dataclass
from fractions import Fraction
from hashlib import sha256
import json
import os
from pathlib import Path
import resource
import signal
import stat
import sys
import time
import traceback
from types import ModuleType
import unittest

RUN_ID = "ndu-affine-line-search15-282018-r399-v1"
OUTPUT = Path("/home/agent") / RUN_ID
SOURCE_NAMES = (
    "finite_cost_envelope.py", "affine_simplex.py", "affine_line_search.py",
    "test_affine_line_search.py", "RUN_ONCE.py")
MODULES = tuple(name[:-3] for name in SOURCE_NAMES[:-1])
FILE_CAP = 8 * 1024 * 1024
TOTAL_CAP = 32 * 1024 * 1024


def exact(value):
    if type(value) is Fraction:
        return {"fraction": [str(value.numerator), str(value.denominator)]}
    if value is None or type(value) in (str, int, bool):
        return value
    if type(value) is float:
        return {"rejected_python_type": "float", "repr": repr(value)}
    if type(value) in (list, tuple):
        return [exact(item) for item in value]
    if type(value) is dict and all(type(key) is str for key in value):
        return {key: exact(item) for key, item in value.items()}
    if is_dataclass(value) and not isinstance(value, type):
        return {"dataclass": type(value).__module__ + "." + type(value).__qualname__,
                "fields": {field.name: exact(getattr(value, field.name))
                           for field in fields(value)}}
    raise TypeError("unsupported retained type: " + type(value).__name__)


def read_pinned(path, expected, cap):
    descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    primary = None
    try:
        before = os.fstat(descriptor)
        if not stat.S_ISREG(before.st_mode) or before.st_size > cap:
            raise ValueError("nonregular or oversized pinned input")
        raw = bytearray()
        while True:
            part = os.read(descriptor, min(65536, cap + 1 - len(raw)))
            if not part:
                break
            raw.extend(part)
            if len(raw) > cap:
                raise ValueError("pinned input exceeds complete-read cap")
        after = os.fstat(descriptor)
        if (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns) != (
                after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns):
            raise ValueError("pinned input changed during read")
        data = bytes(raw)
        observed = {"bytes": len(data), "sha256": sha256(data).hexdigest()}
        if expected is not None and observed != expected:
            raise ValueError("pinned input content mismatch: " + str(path))
        return data, observed
    except BaseException as error:
        primary = error
        raise
    finally:
        try:
            os.close(descriptor)
        except BaseException as error:
            if primary is None:
                raise
            primary.add_note("close secondary: " + type(error).__name__ + ": " + str(error))


def write_json(path, value):
    data = (json.dumps(exact(value), sort_keys=True, separators=(",", ":"),
                       ensure_ascii=True, allow_nan=False) + "\n").encode()
    if len(data) > FILE_CAP:
        raise ValueError("complete JSON exceeds file cap")
    used = sum(item.stat().st_size for item in path.parent.iterdir())
    if used + len(data) > TOTAL_CAP:
        raise ValueError("complete JSON would exceed total output cap")
    with path.open("xb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    return {"bytes": len(data), "sha256": sha256(data).hexdigest()}


def failure(error, phase):
    return {"phase": phase, "type": type(error).__name__, "message": str(error),
            "traceback": "".join(traceback.format_exception(error))}


def latch(report, error, phase):
    detail = failure(error, phase)
    if report["first_error"] is None:
        report["first_error"] = detail
    else:
        report["secondary_errors"].append(detail)
    report["status"] = "FAILED_PREFIX_RETAINED"


def alarm_handler(_signum, _frame):
    raise TimeoutError("line-search test work wall limit")


def main():
    signal.signal(signal.SIGALRM, alarm_handler)
    signal.alarm(5)
    source_root = Path(__file__).resolve().parent
    manifest_path = source_root / "EXECUTION_FREEZE.json"
    manifest_raw, _ = read_pinned(manifest_path, None, 65536)
    freeze = json.loads(manifest_raw)
    if freeze["run_identity"] != RUN_ID or freeze["output_root"] != str(OUTPUT):
        raise ValueError("wrong execution identity")
    if set(freeze["sources"]) != set(SOURCE_NAMES):
        raise ValueError("wrong complete source set")
    python_path = str(Path(sys.executable).resolve())
    if python_path != freeze["python"]["path"] or sys.version != freeze["python"]["version"]:
        raise ValueError("interpreter identity differs")
    python_pin = {key: freeze["python"][key] for key in ("bytes", "sha256")}
    _, interpreter_before = read_pinned(python_path, python_pin, 64 * 1024 * 1024)
    originals, sources_before = {}, {}
    for name in SOURCE_NAMES:
        originals[name], sources_before[name] = read_pinned(
            source_root / name, freeze["sources"][name], 65536)
    if os.statvfs(OUTPUT.parent).f_bavail * os.statvfs(OUTPUT.parent).f_frsize < 64 * 1024 * 1024:
        raise ValueError("execution free-space floor not met")
    OUTPUT.mkdir(mode=0o700)
    os.chdir(OUTPUT)
    allowed = os.sched_getaffinity(0)
    os.sched_setaffinity(0, {min(allowed)})
    resource.setrlimit(resource.RLIMIT_CPU, (10, 15))
    resource.setrlimit(resource.RLIMIT_AS, (256 * 1024 * 1024,) * 2)
    resource.setrlimit(resource.RLIMIT_FSIZE, (FILE_CAP,) * 2)
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    report = {"schema": "hepta.affine-line-search-tests.actual.v1", "run_identity": RUN_ID,
              "status": "STARTED", "first_error": None, "secondary_errors": [],
              "work": {}, "source_before": sources_before, "source_used": {},
              "source_after": {}, "interpreter_before": interpreter_before,
              "interpreter_after": None, "candidate_module_imports": 0,
              "freeze": freeze, "freeze_sha256": sha256(manifest_raw).hexdigest(),
              "model_calls": 0, "provider_calls": 0, "h_calls": 0, "hia_calls": 0,
              "old_qualification_replays": 0}
    write_json(OUTPUT / "START.json", {
        "run_identity": RUN_ID, "source_before": sources_before,
        "interpreter_before": interpreter_before, "freeze": freeze,
        "affinity": sorted(os.sched_getaffinity(0)), "cpu": [10, 15],
        "address_space": 256 * 1024 * 1024, "work_wall_seconds": 30,
        "retention_grace_seconds": 5, "file_cap": FILE_CAP, "total_cap": TOTAL_CAP})
    start = time.monotonic_ns()
    saved_out, saved_err = os.dup(1), os.dup(2)
    out = (OUTPUT / "stdout.bin").open("xb", buffering=0)
    err = (OUTPUT / "stderr.bin").open("xb", buffering=0)
    phase = "IMPORT"
    signal.signal(signal.SIGALRM, alarm_handler)
    signal.alarm(30)
    try:
        os.dup2(out.fileno(), 1)
        os.dup2(err.fileno(), 2)
        for name in MODULES:
            if name in sys.modules:
                raise ValueError("candidate module already imported: " + name)
            path = source_root / (name + ".py")
            module = ModuleType(name)
            module.__file__ = str(path)
            sys.modules[name] = module
            report["source_used"][name + ".py"] = sources_before[name + ".py"]
            exec(compile(originals[name + ".py"], str(path), "exec"), module.__dict__)
            report["candidate_module_imports"] += 1
        phase = "NEW_TESTS"
        suite = sys.modules["test_affine_line_search"].make_suite(report["work"])
        result = unittest.TextTestRunner(stream=sys.stderr, verbosity=2, failfast=True).run(suite)
        report["unittest"] = {
            "tests_run": result.testsRun,
            "failures": [(test.id(), text) for test, text in result.failures],
            "errors": [(test.id(), text) for test, text in result.errors],
            "skipped": [(test.id(), text) for test, text in result.skipped],
            "successful": result.wasSuccessful()}
        if not result.wasSuccessful():
            raise AssertionError("new line-search unittest failure")
        work = report["work"]
        counts = (work["calls_entered"], work["calls_returned"], work["expected_refusals"],
                  work["references_completed"], result.testsRun)
        if counts != (15, 12, 3, 12, 15):
            raise AssertionError("new fixed test entry/return counts differ")
        report["total_checked_operations"] = sum(
            row["journal"]["total_checked_operations"] for row in work["calls"])
        report["total_root_calls"] = sum(row["journal"]["total_root_calls"] for row in work["calls"])
        if (report["total_checked_operations"], report["total_root_calls"]) != (1607, 15):
            raise AssertionError("new fixed arithmetic/root counts differ")
        report["status"] = "PASS_NEW_AFFINE_LINE_SEARCH_TESTS"
    except BaseException as error:
        latch(report, error, phase)
    finally:
        signal.alarm(0)
        signal.signal(signal.SIGALRM, signal.SIG_DFL)
        signal.alarm(5)
        for label, stream in (("stdout", sys.stdout), ("stderr", sys.stderr)):
            try:
                stream.flush()
            except BaseException as error:
                latch(report, error, label + "_flush")
        for descriptor, saved in ((1, saved_out), (2, saved_err)):
            try:
                os.dup2(saved, descriptor)
            except BaseException as error:
                latch(report, error, "restore_descriptor:" + str(descriptor))
            try:
                os.close(saved)
            except BaseException as error:
                latch(report, error, "close_saved_descriptor:" + str(descriptor))
        for label, stream in (("stdout", out), ("stderr", err)):
            try:
                os.fsync(stream.fileno())
            except BaseException as error:
                latch(report, error, label + "_fsync")
            try:
                stream.close()
            except BaseException as error:
                latch(report, error, label + "_close")
        report["elapsed_ns"] = time.monotonic_ns() - start
        for name in SOURCE_NAMES:
            try:
                _, report["source_after"][name] = read_pinned(
                    source_root / name, freeze["sources"][name], 65536)
            except BaseException as error:
                latch(report, error, "source_after:" + name)
        try:
            _, report["interpreter_after"] = read_pinned(python_path, python_pin, 64 * 1024 * 1024)
        except BaseException as error:
            latch(report, error, "interpreter_after")
        for name in ("stdout.bin", "stderr.bin"):
            try:
                info = (OUTPUT / name).stat()
                if info.st_size > FILE_CAP:
                    raise ValueError("stream exceeds whole-file cap")
                data = (OUTPUT / name).read_bytes()
                report[name] = {"bytes": len(data), "sha256": sha256(data).hexdigest(),
                                "complete_file": True}
            except BaseException as error:
                latch(report, error, "stream_read:" + name)
        result_pin = None
        try:
            result_pin = write_json(OUTPUT / "RESULT.json", report)
        except BaseException as error:
            latch(report, error, "result_write")
            try:
                write_json(OUTPUT / "RETENTION_FAILURE.json", report)
            except BaseException as secondary:
                latch(report, secondary, "retention_failure_write")
        try:
            write_json(OUTPUT / "FINISH.json", {
                "run_identity": RUN_ID, "status": report["status"], "result": result_pin,
                "elapsed_ns": report["elapsed_ns"],
                "first_error": report["first_error"], "secondary_errors": report["secondary_errors"]})
        except BaseException as error:
            latch(report, error, "finish_write")
    try:
        print(json.dumps({"run_identity": RUN_ID, "status": report["status"],
                          "result": result_pin}, sort_keys=True), flush=True)
    except BaseException as error:
        latch(report, error, "summary_stdout")
    if report["status"] != "PASS_NEW_AFFINE_LINE_SEARCH_TESTS":
        try:
            write_json(OUTPUT / "EXIT_FAILURE.json", {
                "run_identity": RUN_ID, "status": report["status"], "result": result_pin,
                "first_error": report["first_error"], "secondary_errors": report["secondary_errors"]})
        except BaseException as error:
            try:
                sys.stderr.write("exit retention failed: " + type(error).__name__ + "\n")
                sys.stderr.flush()
            except BaseException:
                pass
        signal.alarm(0)
        return 1
    signal.alarm(0)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
