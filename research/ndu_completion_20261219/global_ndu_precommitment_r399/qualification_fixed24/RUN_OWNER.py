"""Create-only bounded owner for one global-NDU embedding qualification."""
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
MODULES = ("joint_moment_state", "global_ndu_embedding", "embedding_reference", "qualify_global_embedding")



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
            (resource.RLIMIT_CPU, (10, 15)),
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
    signal.alarm(30)
    freeze_raw, freeze_pin = read_pin(ROOT / "RUN_FREEZE.json", 65536)
    if freeze_pin["sha256"] != sys.argv[1]:
        raise ValueError("frozen request changed")
    freeze = json.loads(freeze_raw)
    if str(ROOT) != freeze["execution_root"]:
        raise ValueError("frozen execution root changed")
    if freeze["operation_key"] != "ndu-global-embedding24-282018-r399-ai395-v1":
        raise ValueError("operation identity")
    entries = freeze["files"]
    if type(entries) is not dict or not 1 <= len(entries) <= 24:
        raise ValueError("frozen file count")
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
        "environment": environment, "scope": "GLOBAL_NDU_EMBEDDING_DECLARED_TERMINAL_LAWS_ONLY"})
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
        returned = module_objects["qualify_global_embedding"].qualify(report)
        calls_returned += 1
        if returned is not report or report.get("status") != "PASS":
            raise ValueError("qualification did not complete")
        if (len(report["calls"]), report["calls_entered"], report["calls_returned"],
                report["expected_refusals"]) != (24, 24, 12, 12):
            raise ValueError("fixed qualification counts changed")
        if (len(report["references"]), report["reference_entered"], report["reference_returned"],
                report["reference_atomic_rows"], report["checked_operations"],
                report["maximum_fraction_bits"]) != (15, 15, 15, 12, 274, 259):
            raise ValueError("fixed embedding reference or arithmetic counts changed")
        if tuple(sum(row["kind"] == kind for row in report["calls"])
                 for kind in ("embedding", "grid")) != (16, 8):
            raise ValueError("fixed embedding public function counts changed")
        if any(report[key] is not False for key in (
                "actual_terminal_law_admitted", "policy_activation",
                "global_training_optimum_claimed")):
            raise ValueError("unexpected physical-law or policy admission")
        if (report["first_error"] is not None or report["current_case"] is not None or
                report["current_reference"] is not None or report["secondary_errors"]):
            raise ValueError("unfinished qualification prefix")
        if any(report[k] != 0 for k in ("h_calls", "model_calls", "provider_calls", "hia_calls", "old_qualification_replays",
                                      "candidate_sqrt_calls", "reference_sqrt_calls")):
            raise ValueError("unexpected external call")
    except BaseException as error:
        primary = describe(error, "qualification")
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
        "schema": "hepta.global-embedding.fixed24.native-actual.v1",
        "status": ("PASS" if primary is None and not secondary and not IO_ERRORS and
                   imports_entered == imports_returned == 4 and calls_entered == calls_returned == 1 and
                   report.get("status") == "PASS" else "FAILED"),
        "operation_key": freeze["operation_key"], "first_error": primary,
        "secondary_errors": secondary + IO_ERRORS, "environment": environment,
        "sources_before": before, "sources_used": source_used, "sources_after": after,
        "interpreter_before": executable_before,
        "interpreter_after": locals().get("executable_after"),
        "elapsed_ns": str(elapsed), "qualification": report,
        "module_imports_entered": imports_entered, "module_imports_returned": imports_returned,
        "qualifier_entered": calls_entered, "qualifier_returned": calls_returned,
        "h_service_calls": 0, "old_qualification_replays": 0,
        "physical_fee_calibration_established": False, "global_model_optimum_claimed": False,
        "actual_generator_admitted": False, "HIA_execution": False,
        "new_model_calls": 0, "provider_calls": 0,
        "scope": "GLOBAL_NDU_EMBEDDING_AND_PARAMETER_GRID_CONDITIONAL_ARITHMETIC_ONLY",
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
                  "candidate_entered": report.get("calls_entered"),
                  "candidate_returned": report.get("calls_returned"),
                  "expected_refusals": report.get("expected_refusals"),
                  "reference_entered": report.get("reference_entered"),
                  "reference_returned": report.get("reference_returned"),
                  "reference_atomic_rows": report.get("reference_atomic_rows"),
                  "checked_operations": report.get("checked_operations"),
                  "maximum_fraction_bits": report.get("maximum_fraction_bits"),
                  "real_encoder_calibrated": False})
    return 0 if status == "PASS" else (2 if status == "INCONCLUSIVE" else 1)


if __name__ == "__main__":
    try:
        code = main()
    except BaseException as error:
        emit_summary({"status": "FAILED", "complete_result_retained": False,
                      "owner_error": describe(error, "owner_outer"), "io_errors": IO_ERRORS})
        code = 1
    raise SystemExit(code)
