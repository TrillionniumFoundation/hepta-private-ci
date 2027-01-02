"""Create-only bounded owner for one saved FP32 test NDU comparison."""
import hashlib
from fractions import Fraction
import json
import os
from pathlib import Path
import resource
import signal
import stat
import sys
import time
import types

ROOT = Path(__file__).resolve().parent
CAP = 64 << 20
RESULT_CAP = 8 << 20
MODULES = ("evaluate_saved_test_ndu", "saved_test_ndu_task")
INPUT_PATHS = {
    "producer_result": "inputs/RESULT.original.json",
    "producer_owner": "inputs/OWNER_RESULT.original.json",
    "producer_freeze": "inputs/SOURCE_FREEZE.original.json",
    "frozen_policy": "inputs/VALIDATION_POLICY.original.json",
    "science_stdout": "inputs/SCIENCE.stdout.original",
    "science_stderr": "inputs/SCIENCE.stderr.original",
    "normal_provenance": "inputs/NORMAL_PROVENANCE.original.json",
}
INPUTS = (*INPUT_PATHS.values(), "inputs/INPUT_CONTRACT.json")
REQUIRED = {"RUN_OWNER.py", "RUN_ONCE.py", *INPUTS,
            *("source/" + name + ".py" for name in MODULES)}



IO_ERRORS = []


def describe(error, where):
    raw = str(error).encode("utf-8", "backslashreplace")
    prefix = raw[:8192].decode("utf-8", "ignore").encode()
    return dict(where=where, error_class=type(error).__name__, message=prefix.decode(),
        message_utf8_bytes=len(raw), message_sha256=hashlib.sha256(raw).hexdigest(),
        retained_prefix_bytes=len(prefix), retained_complete=len(prefix)==len(raw),
        message_encoding="utf-8/backslashreplace")


def close_preserving(fd, first, where):
    if fd is not None:
        try:
            os.close(fd)
        except BaseException as error:
            if first is None:
                first = error
            else:
                try:
                    IO_ERRORS.append(describe(error, where))
                except BaseException:
                    pass
    return first


def sync_directory(path):
    fd, first = None, None
    try:
        fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        os.fsync(fd)
    except BaseException as error:
        first = error
    first = close_preserving(fd, first, "directory_close")
    if first is not None:
        raise first


def make_directory(path):
    os.mkdir(path, 0o700)
    sync_directory(path)
    sync_directory(path.parent)


def read_pin(path, cap):
    fd, first, chunks, count = None, None, [], 0
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
        before = os.fstat(fd)
        if not stat.S_ISREG(before.st_mode) or not 0 <= before.st_size <= cap:
            raise ValueError("bounded regular input")
        while count <= cap:
            block = os.read(fd, min(65536, cap + 1 - count))
            if not block:
                break
            chunks.append(block)
            count += len(block)
        fields = lambda s: (s.st_dev, s.st_ino, s.st_mode, s.st_nlink,
                            s.st_size, s.st_mtime_ns, s.st_ctime_ns)
        after = os.fstat(fd)
        if fields(before) != fields(after) or count != after.st_size or count > cap:
            raise ValueError("input changed or exceeded complete-read cap")
    except BaseException as error:
        first = error
    first = close_preserving(fd, first, "read_close")
    if first is not None:
        raise first
    raw = b"".join(chunks)
    return raw, {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def write_complete(fd, raw):
    remaining = memoryview(raw)
    while remaining:
        count = os.write(fd, remaining)
        if not 0 < count <= len(remaining):
            raise ValueError("invalid short write")
        remaining = remaining[count:]


def write_json(path, value, cap, default=None):
    raw = (json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True, allow_nan=False, default=default) + "\n").encode()
    if len(raw) > cap:
        raise ValueError("complete retained JSON exceeds fixed cap")
    fd, first = None, None
    try:
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        write_complete(fd, raw)
        os.fsync(fd)
    except BaseException as error:
        first = error
    first = close_preserving(fd, first, "write_close")
    if first is None:
        try:
            sync_directory(path.parent)
        except BaseException as error:
            first = error
    if first is not None:
        raise first
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def emit_summary(value):
    raw = (json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True, allow_nan=False) + "\n").encode()
    if len(raw) > 262144:
        raise ValueError("bounded terminal summary exceeded")
    write_complete(sys.stdout.fileno(), raw)


def exact_value(value):
    if type(value) is Fraction:
        return {"numerator_hex": hex(value.numerator), "denominator_hex": hex(value.denominator)}
    raise TypeError("unsupported retained value: " + type(value).__name__)


def write_new(path, value):
    return write_json(path, value, CAP, exact_value)


def stopped(signum, frame):
    raise RuntimeError("finite qualification signal " + str(signum))


def main():
    if len(sys.argv) != 2 or not (
            sys.flags.isolated and sys.flags.no_site and sys.flags.dont_write_bytecode):
        raise ValueError("expected exact freeze SHA and -I -S -B")
    for kind, values in (
            (resource.RLIMIT_CPU, (100, 110)),
            (resource.RLIMIT_AS, (256 << 20, 256 << 20)),
            (resource.RLIMIT_FSIZE, (CAP, CAP)),
            (resource.RLIMIT_NOFILE, (64, 64)),
            (resource.RLIMIT_CORE, (0, 0))):
        resource.setrlimit(kind, values)
    allowed = sorted(os.sched_getaffinity(0))
    os.sched_setaffinity(0, {allowed[0]})
    os.nice(max(0, 15 - os.getpriority(os.PRIO_PROCESS, 0)))
    for signum in (signal.SIGTERM, signal.SIGXCPU, signal.SIGALRM):
        signal.signal(signum, stopped)
    signal.alarm(120)
    freeze_raw, freeze_pin = read_pin(ROOT / "RUN_FREEZE.json", 65536)
    if freeze_pin["sha256"] != sys.argv[1]:
        raise ValueError("frozen request changed")
    freeze = json.loads(freeze_raw)
    if str(ROOT) != freeze["execution_root"]:
        raise ValueError("frozen execution root changed")
    if freeze["operation_key"] != "ndu-video-test-ndu34-282018-r399-v1":
        raise ValueError("operation identity")
    entries = freeze["files"]
    if type(entries) is not dict or set(entries) != REQUIRED:
        raise ValueError("exact source and input file set")
    if freeze["file_roles"] != {name: ("input" if name in INPUTS else "source") for name in entries}:
        raise ValueError("frozen file roles")
    for name in entries:
        relative = Path(name)
        if relative.is_absolute() or ".." in relative.parts or name != str(relative):
            raise ValueError("direct frozen relative path")
    interpreter = Path(sys.executable).resolve()
    if str(interpreter) != freeze["interpreter"]["path"]:
        raise ValueError("interpreter path changed")
    _, executable_before = read_pin(interpreter, 32 << 20)
    if executable_before != freeze["interpreter"]["pin"]:
        raise ValueError("interpreter whole bytes changed")
    before = {}
    for name in entries:
        before[name] = read_pin(ROOT / name, 1 << 20)[1]
    if before != entries:
        raise ValueError("source bytes changed")
    actual = ROOT / "actual_v1"
    make_directory(actual)
    environment = {
        "python": sys.version, "executable": str(interpreter),
        "affinity": sorted(os.sched_getaffinity(0)),
        "nice": os.getpriority(os.PRIO_PROCESS, 0),
        "limits": {name: list(resource.getrlimit(getattr(resource, name))) for name in
                   ("RLIMIT_CPU", "RLIMIT_AS", "RLIMIT_FSIZE", "RLIMIT_NOFILE", "RLIMIT_CORE")}}
    write_new(actual / "START.json", {
        "operation_key": freeze["operation_key"], "freeze": freeze_pin,
        "sources_before": before, "interpreter_before": executable_before,
        "environment": environment, "scope": "SAVED_FP32_TEST_34_ATOM_QUALITY_ONLY",
        "frozen_file_roles": freeze["file_roles"]})
    report, primary, secondary, after = {}, None, [], {}
    source_used, module_objects = {}, {}
    imports_entered = imports_returned = calls_entered = calls_returned = 0
    began = time.monotonic_ns()
    try:
        buffers = {}
        for name in entries:
            raw, observed = read_pin(ROOT / name, 1 << 20)
            source_used[name] = observed
            if observed != entries[name]:
                raise ValueError("source changed at use: " + name)
            buffers[name] = raw
        for name in MODULES:
            if name in sys.modules:
                raise ValueError("unexpected pre-existing qualification module: " + name)
            module = types.ModuleType(name)
            path = str(ROOT / "source" / (name + ".py"))
            module.__file__ = path
            sys.modules[name] = module
            module_objects[name] = module
            imports_entered += 1
            exec(compile(buffers["source/" + name + ".py"], path, "exec"), module.__dict__)
            imports_returned += 1
        calls_entered += 1
        returned = module_objects["saved_test_ndu_task"].run_saved_test(
            {role: buffers[path] for role, path in INPUT_PATHS.items()},
            json.loads(buffers["inputs/INPUT_CONTRACT.json"]), report)
        calls_returned += 1
        if returned is not report or report.get("status") != "COMPLETE":
            raise ValueError("saved test arithmetic did not complete")
        arithmetic = report["arithmetic"]
        if (len(report["input_identity"]), len(arithmetic["atoms"]),
                arithmetic["isqrt_entered"], arithmetic["isqrt_returned"]) != (7, 34, 2, 2):
            raise ValueError("fixed seven-input, 34-atom, two-root counts changed")
        if (report["producer_join"]["status"] != "COMPLETE_SAVED_PRODUCER_JOIN"
                or arithmetic["status"] != "COMPLETE"
                or set(arithmetic["values"]) != {"copy", "delivered"}
                or any(row["status"] != "COMPLETE" for row in arithmetic["atoms"])
                or any(row["status"] != "COMPLETE" for row in arithmetic["values"].values())):
            raise ValueError("incomplete saved producer or numerical prefix")
        if (report["first_error"] is not None or report["current_input"] is not None
                or arithmetic["first_error"] is not None
                or arithmetic["current_atom"] is not None or arithmetic["current_value"] is not None):
            raise ValueError("unfinished saved test prefix")
        if report["difference"]["classification"] not in (
                "POSITIVE", "NEGATIVE", "EXACT_ZERO", "INCONCLUSIVE"):
            raise ValueError("strict two-interval classification")
        if any(report[k] != 0 for k in ("h_calls", "model_calls", "optimizer_calls",
                "test_selection_calls", "new_test_forwards", "tensor_loads")):
            raise ValueError("unexpected external or old experiment call")
    except BaseException as error:
        primary = describe(error, "saved_video_calculation")
    finally:
        for name, module in module_objects.items():
            if sys.modules.get(name) is module:
                del sys.modules[name]
            else:
                secondary.append({"where": "module_cleanup", "name": name, "error": "identity changed"})
        try:
            for name in entries:
                after[name] = read_pin(ROOT / name, 1 << 20)[1]
            _, executable_after = read_pin(interpreter, 32 << 20)
            if after != before or read_pin(ROOT / "RUN_FREEZE.json", 65536)[1] != freeze_pin:
                raise ValueError("source or freeze changed after actual")
            if executable_after != executable_before:
                raise ValueError("interpreter changed after actual")
        except BaseException as error:
            observed = describe(error, "after_read")
            if primary is None:
                primary = observed
            else:
                secondary.append(observed)
    elapsed = time.monotonic_ns() - began
    result = {
        "schema": "hepta.video.test-ndu.saved-native-actual.v1",
        "objective_family": "global_terminal_empirical_quality",
        "H36_recursive_improvement_claimed": False,
        "status": ("PASS" if primary is None and not secondary and not IO_ERRORS and
                   imports_entered == imports_returned == 2 and calls_entered == calls_returned == 1 and
                   report.get("status") == "COMPLETE" else "FAILED"),
        "operation_key": freeze["operation_key"], "first_error": primary,
        "secondary_errors": secondary + IO_ERRORS, "environment": environment,
        "sources_before": before, "sources_used": source_used, "sources_after": after,
        "interpreter_before": executable_before,
        "interpreter_after": locals().get("executable_after"),
        "elapsed_ns": str(elapsed), "saved_calculation": report,
        "frozen_file_roles": freeze["file_roles"],
        "module_imports_entered": imports_entered, "module_imports_returned": imports_returned,
        "saved_task_entered": calls_entered, "saved_task_returned": calls_returned,
        "h_service_calls": 0, "old_qualification_replays": 0,
        "physical_fee_calibration_established": False, "global_model_optimum_claimed": False,
        "actual_generator_admitted": False, "HIA_execution": False,
        "new_model_calls": 0, "provider_calls": 0,
        "scope": "FROZEN_34_WINDOW_DELIVERED_TEST_EMPIRICAL_QUALITY_ONLY",
        "standard_library_closure_pinned": False}
    result_pin, retention_error = None, None
    try:
        result_pin = write_json(actual / "RESULT.json", result, RESULT_CAP, exact_value)
    except BaseException as error:
        retention_error = describe(error, "RESULT_retention")
        if primary is None:
            primary = retention_error
        else:
            secondary.append(retention_error)
    signal.alarm(0)
    status = result["status"] if result_pin is not None and retention_error is None else "FAILED"
    emit_summary({"status": status, "scientific_status": report.get("status"),
                  "result": result_pin, "complete_result_retained": result_pin is not None,
                  "first_error": primary, "retention_error": retention_error,
                  "secondary_errors": secondary + IO_ERRORS,
                  "isqrt_entered": report.get("arithmetic", {}).get("isqrt_entered"),
                  "isqrt_returned": report.get("arithmetic", {}).get("isqrt_returned"),
                  "classification": report.get("difference", {}).get("classification"),
                  "real_encoder_calibrated": False})
    return 0 if status == "PASS" else 1


if __name__ == "__main__":
    try:
        code = main()
    except BaseException as error:
        emit_summary({"status": "FAILED", "complete_result_retained": False,
                      "owner_error": describe(error, "owner_outer"), "io_errors": IO_ERRORS})
        code = 1
    raise SystemExit(code)
