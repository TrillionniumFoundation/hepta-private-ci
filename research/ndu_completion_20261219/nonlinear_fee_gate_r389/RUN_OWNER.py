"""Create-only owner for eight mappings of the accepted nonlinear saved RESULT."""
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

ROOT = Path(__file__).resolve().parent
CAP = 64 << 20
INPUT_CAP = 2 << 20
RESULT_CAP = 2 << 20
INPUT_NAMES = (
    "inputs/NONLINEAR_RESULT.original.json",
    "inputs/ROOT_SAVED_JOIN.original.json",
    "inputs/SAVED_FIXED8_INPUT.json",
)



IO_ERRORS = []


def describe(error, where):
    return {"where": where, "class": type(error).__name__, "message": str(error)[:2048]}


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
            (resource.RLIMIT_CPU, (120, 150)),
            (resource.RLIMIT_AS, (512 << 20, 512 << 20)),
            (resource.RLIMIT_FSIZE, (CAP, CAP)),
            (resource.RLIMIT_NOFILE, (64, 64)),
            (resource.RLIMIT_CORE, (0, 0))):
        resource.setrlimit(kind, values)
    allowed = sorted(os.sched_getaffinity(0))
    os.sched_setaffinity(0, {allowed[0]})
    os.nice(max(0, 15 - os.getpriority(os.PRIO_PROCESS, 0)))
    for signum in (signal.SIGTERM, signal.SIGXCPU, signal.SIGALRM):
        signal.signal(signum, stopped)
    signal.alarm(180)
    freeze_raw, freeze_pin = read_pin(ROOT / "RUN_FREEZE.json", 65536)
    if freeze_pin["sha256"] != sys.argv[1]:
        raise ValueError("frozen request changed")
    freeze = json.loads(freeze_raw)
    if str(ROOT) != freeze["execution_root"]:
        raise ValueError("frozen execution root changed")
    if freeze["operation_key"] != "ndu-nonlinear-fee-gate-saved8-282018-r388-v1":
        raise ValueError("operation identity")
    entries = freeze["files"]
    if type(entries) is not dict or not 1 <= len(entries) <= 24:
        raise ValueError("frozen file count")
    input_entries = freeze["inputs"]
    if type(input_entries) is not dict or set(input_entries) != set(INPUT_NAMES):
        raise ValueError("three complete frozen saved inputs required")
    if set(entries) & set(input_entries):
        raise ValueError("separate frozen source and input names")
    for name in (*entries, *input_entries):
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
    input_before = {}
    for name in INPUT_NAMES:
        input_before[name] = read_pin(ROOT / name, INPUT_CAP)[1]
    if input_before != input_entries:
        raise ValueError("saved input bytes changed")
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
        "inputs_before": input_before,
        "environment": environment, "scope": "ACCEPTED_NONLINEAR_SAVED8_EXACT_GATE_MAPPING_ONLY"})
    report, primary, secondary, after = {}, None, [], {}
    input_after, input_used = {}, {}

    def read_used_input(name):
        raw, observed = read_pin(ROOT / name, INPUT_CAP)
        input_used[name] = observed
        if observed != input_entries[name]:
            raise ValueError("saved input changed at numerical entry: " + name)
        return raw

    began = time.monotonic_ns()
    try:
        sys.path.insert(0, str(ROOT / "source"))
        from qualify_saved_fee_gate8 import run_saved_fixed8
        from nonlinear_fee_gate_saved import integer, reject_number, unique_object
        raw = read_used_input(INPUT_NAMES[0])
        accepted_join = read_used_input(INPUT_NAMES[1])
        contract_raw = read_used_input(INPUT_NAMES[2])
        contract = json.loads(contract_raw, parse_float=reject_number,
                              parse_constant=reject_number, parse_int=integer,
                              object_pairs_hook=unique_object)
        run_saved_fixed8(raw, accepted_join, contract, report)
        if report.get("status") != "PASS":
            raise ValueError("qualification did not complete")
    except BaseException as error:
        primary = {"class": type(error).__name__, "message": str(error)[:8192]}
    finally:
        try:
            for name in entries:
                after[name] = read_pin(ROOT / name, 1 << 20)[1]
            for name in INPUT_NAMES:
                input_after[name] = read_pin(ROOT / name, INPUT_CAP)[1]
            _, executable_after = read_pin(interpreter, 32 << 20)
            if after != before or read_pin(ROOT / "RUN_FREEZE.json", 65536)[1] != freeze_pin:
                raise ValueError("source or freeze changed after actual")
            if input_after != input_before:
                raise ValueError("saved inputs changed after actual")
            if executable_after != executable_before:
                raise ValueError("interpreter changed after actual")
        except BaseException as error:
            observed = {"class": type(error).__name__, "message": str(error)[:8192]}
            if primary is None:
                primary = observed
            else:
                secondary.append(observed)
    elapsed = time.monotonic_ns() - began
    result = {
        "schema": "hepta.nonlinear-fee-gate.saved8.local-actual.v1",
        "status": (report.get("status") if primary is None and not IO_ERRORS else "FAILED"),
        "operation_key": freeze["operation_key"], "first_error": primary,
        "secondary_errors": secondary + IO_ERRORS, "environment": environment,
        "sources_before": before, "sources_after": after,
        "inputs_before": input_before, "inputs_used": input_used,
        "inputs_after": input_after,
        "interpreter_before": executable_before,
        "interpreter_after": locals().get("executable_after"),
        "elapsed_ns": str(elapsed), "qualification": report,
        "actual_generator_admitted": False, "HIA_execution": False,
        "new_model_calls": 0, "provider_calls": 0, "new_H_calls": 0,
        "new_risk_calls": 0, "new_isqrt_calls": 0, "old_qualification_calls": 0,
        "scope": "SAVED8_FROZEN_MODEL_GAIN_TO_UNEXECUTED_NDU_GATE_WORKLOAD",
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
                  "entered": report.get("entered"),
                  "returned": report.get("returned"),
                  "mapping_summary": report.get("summary")})
    return 0 if status == "PASS" else (2 if status == "INCONCLUSIVE" else 1)


if __name__ == "__main__":
    try:
        code = main()
    except BaseException as error:
        emit_summary({"status": "FAILED", "complete_result_retained": False,
                      "owner_error": describe(error, "owner_outer"), "io_errors": IO_ERRORS})
        code = 1
    raise SystemExit(code)
