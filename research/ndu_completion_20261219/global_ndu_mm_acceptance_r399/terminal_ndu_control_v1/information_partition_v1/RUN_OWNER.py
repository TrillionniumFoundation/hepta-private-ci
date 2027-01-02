"""Single-process bounded owner; this file does not launch itself on import."""
import argparse
import dataclasses
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import stat
import sys
import time
import types
from fractions import Fraction

KEY = "ndu-information-partition-282018-r399-v1"
MODULES = ("finite_terminal_control", "finite_terminal_reference", "information_partition",
           "information_oracle", "qualify_information_partition")
RUN_FILES = ("RUN_OWNER.py",) + tuple(name + ".py" for name in MODULES)
MIB = 1 << 20
CAPS = {"cpu_soft_seconds": 10, "cpu_hard_seconds": 15,
        "address_space_bytes": 512 * MIB, "work_alarm_seconds": 40,
        "total_wall_seconds": 45, "per_file_bytes": 16 * MIB,
        "all_output_bytes": 64 * MIB, "minimum_free_bytes": 128 * MIB,
        "open_files": 64}
STATE = {"phase": "WORKING", "signals": [], "first_error": None, "secondary_errors": []}


class StopRequested(BaseException):
    pass


def error_record(error):
    return {"type": type(error).__name__, "message": str(error)}


def latch(error, phase):
    row = {"phase": phase, **error_record(error)}
    if STATE["first_error"] is None:
        STATE["first_error"] = row
    else:
        STATE["secondary_errors"].append(row)


def stop(signum, _frame):
    STATE["signals"].append({"signal": signum, "phase": STATE["phase"]})
    if STATE["phase"] == "WORKING":
        raise StopRequested("bounded owner signal " + str(signum))
    os._exit(128 + signum)


def stat_identity(s):
    return {k: getattr(s, "st_" + k) for k in
            ("dev", "ino", "mode", "uid", "gid", "nlink", "size", "mtime_ns", "ctime_ns")}


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def read_exact(path, expected, cap, row):
    row.update({"path": str(path), "status": "ENTERED"})
    fd = None
    primary = None
    chunks = []
    total = 0
    digest = hashlib.sha256()
    try:
        initial = os.lstat(path)
        row["before"] = stat_identity(initial)
        if not stat.S_ISREG(initial.st_mode) or initial.st_size > cap:
            raise ValueError("bounded regular input required")
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
        if stat_identity(os.fstat(fd)) != row["before"]:
            raise ValueError("input open identity")
        while True:
            block = os.read(fd, min(65536, cap + 1 - total))
            if not block:
                break
            chunks.append(block)
            total += len(block)
            digest.update(block)
            row["observed_prefix"] = {"bytes": total, "sha256": digest.hexdigest()}
            if total > cap:
                raise ValueError("input byte cap")
        raw = b"".join(chunks)
        row["actual"] = pin(raw)
        row["after_fd"] = stat_identity(os.fstat(fd))
        row["after_path"] = stat_identity(os.lstat(path))
        if total != initial.st_size or row["after_fd"] != row["before"] or row["after_path"] != row["before"]:
            raise ValueError("input identity or EOF changed")
        if expected is not None and any(row["actual"][k] != v for k, v in expected.items()):
            if len(raw) <= 262144:
                row["mismatching_original_bytes"] = raw
            raise ValueError("input pin mismatch")
        row["status"] = "READ_RETURNED"
    except BaseException as error:
        primary = error
        row["first_error"] = error_record(error)
    finally:
        if fd is not None:
            try:
                os.close(fd)
            except BaseException as error:
                row.setdefault("close_errors", []).append(error_record(error))
                if primary is None:
                    primary = error
    if primary is not None:
        raise primary
    return raw


def plain(value, depth=0):
    if depth > 64:
        raise ValueError("retained nesting bound")
    if value is None or type(value) in (str, bool):
        return value
    if type(value) is int:
        return value if abs(value) <= (1 << 53) - 1 else {"integer_hex": hex(value)}
    if type(value) is Fraction:
        return {"numerator_hex": hex(value.numerator), "denominator_hex": hex(value.denominator)}
    if type(value) is bytes:
        return {"bytes_hex": value.hex(), **pin(value)}
    if dataclasses.is_dataclass(value) and not isinstance(value, type):
        return {"dataclass": type(value).__module__ + "." + type(value).__qualname__,
                "fields": {f.name: plain(getattr(value, f.name), depth + 1)
                           for f in dataclasses.fields(value)}}
    if type(value) in (tuple, list):
        return [plain(x, depth + 1) for x in value]
    if type(value) is dict:
        if all(type(k) is str for k in value):
            return {k: plain(v, depth + 1) for k, v in value.items()}
        if all(type(k) is int for k in value):
            return {"integer_keyed_mapping": [[k, plain(v, depth + 1)] for k, v in value.items()]}
        raise TypeError("unsupported mixed retained mapping")
    raise TypeError("unsupported retained type " + type(value).__name__)


def write_json(root, name, value, ledger):
    row = {"name": name, "status": "ENTERED", "bytes": 0,
           "sha256": hashlib.sha256(b"").hexdigest()}
    ledger[name] = row
    fd = dfd = None
    primary = None
    digest = hashlib.sha256()

    def put(block):
        if row["bytes"] + len(block) > CAPS["per_file_bytes"]:
            raise ValueError("single output cap")
        if sum(r["bytes"] for r in ledger.values()) + len(block) > CAPS["all_output_bytes"]:
            raise ValueError("total output cap")
        offset = 0
        while offset < len(block):
            written = os.write(fd, block[offset:])
            if written <= 0:
                raise OSError("nonpositive output write")
            digest.update(block[offset:offset + written])
            offset += written
            row["bytes"] += written
            row["sha256"] = digest.hexdigest()
    try:
        payload = plain(value)
        fd = os.open(root / name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        row["file_created"] = True
        encoder = json.JSONEncoder(sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False)
        pending, size = [], 0
        for token in encoder.iterencode(payload):
            block = token.encode("ascii")
            pending.append(block)
            size += len(block)
            if size >= 65536:
                put(b"".join(pending))
                pending, size = [], 0
        if pending:
            put(b"".join(pending))
        put(b"\n")
        os.fsync(fd)
        row["file_fsynced"] = True
    except BaseException as error:
        primary = error
        row["first_error"] = error_record(error)
    finally:
        if fd is not None:
            try:
                os.close(fd)
                row["file_closed"] = True
            except BaseException as error:
                row.setdefault("close_errors", []).append(error_record(error))
                if primary is None:
                    primary = error
        try:
            dfd = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
            os.fsync(dfd)
            row["parent_fsynced"] = True
        except BaseException as error:
            row.setdefault("directory_errors", []).append(error_record(error))
            if primary is None:
                primary = error
        finally:
            if dfd is not None:
                try:
                    os.close(dfd)
                    row["parent_closed"] = True
                except BaseException as error:
                    row.setdefault("directory_errors", []).append(error_record(error))
                    if primary is None:
                        primary = error
    row["status"] = ("DURABLE_COMPLETE" if primary is None else
                     "FAILED_PREFIX_RETAINED" if row.get("file_created") else
                     "FAILED_BEFORE_CONFIRMED_CREATE")
    if primary is not None:
        raise primary
    return row


def stdout_json(value):
    raw = json.dumps(plain(value), sort_keys=True, separators=(",", ":")).encode("ascii") + b"\n"
    if len(raw) > 8192:
        raise ValueError("stdout summary cap")
    offset = 0
    while offset < len(raw):
        count = os.write(1, raw[offset:])
        if count <= 0:
            raise OSError("stdout short write")
        offset += count


def apply_limits(report):
    resource.setrlimit(resource.RLIMIT_CPU, (10, 15))
    resource.setrlimit(resource.RLIMIT_AS, (512 * MIB, 512 * MIB))
    resource.setrlimit(resource.RLIMIT_FSIZE, (16 * MIB, 16 * MIB))
    resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
    allowed = sorted(os.sched_getaffinity(0))
    if not allowed:
        raise ValueError("empty CPU affinity")
    os.sched_setaffinity(0, {allowed[0]})
    old_nice = os.getpriority(os.PRIO_PROCESS, 0)
    if old_nice < 15:
        os.nice(15 - old_nice)
    report["resources"] = {"allowed_cpus_before": allowed,
                           "selected_cpu": allowed[0],
                           "affinity_after": sorted(os.sched_getaffinity(0)),
                           "nice": os.getpriority(os.PRIO_PROCESS, 0),
                           "caps": CAPS}


def json_read(raw):
    def reject_number(_value):
        raise ValueError("floating or nonfinite JSON rejected")
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError("duplicate JSON key")
            result[key] = value
        return result
    return json.loads(raw, parse_float=reject_number, parse_constant=reject_number,
                      object_pairs_hook=pairs)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--freeze", required=True)
    parser.add_argument("--freeze-sha256", required=True)
    args = parser.parse_args()
    started = time.monotonic_ns()
    report = {"schema": "hepta.information-partition.owner.v1", "key": KEY,
              "status": "ENTERED", "before": {}, "use": {}, "after": {},
              "work": {}, "project_modules_entered": 0, "project_modules_returned": 0,
              "task_entered": 0, "task_returned": 0}
    ledger, checks, root = {}, [], None
    for number in (signal.SIGALRM, signal.SIGTERM, signal.SIGXCPU):
        signal.signal(number, stop)
    signal.setitimer(signal.ITIMER_REAL, CAPS["work_alarm_seconds"])
    try:
        apply_limits(report)
        if sys.platform != "linux" or sys.implementation.name != "cpython" or sys.version_info[:2] != (3, 12):
            raise ValueError("declared Linux CPython3.12 runtime required")
        if not sys.flags.isolated or not sys.dont_write_bytecode:
            raise ValueError("isolated no-bytecode invocation required")
        expected_root = Path("/home/agent") / KEY
        free = os.statvfs(expected_root.parent)
        report["free_bytes_before"] = free.f_bavail * free.f_frsize
        if report["free_bytes_before"] < CAPS["minimum_free_bytes"]:
            raise ValueError("free-space admission floor")
        os.mkdir(expected_root, 0o700)
        root = expected_root
        directory_row = {"path": str(root), "created": True}
        report["execution_directory"] = directory_row
        dfd, directory_error = None, None
        try:
            dfd = os.open(root.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
            os.fsync(dfd)
            directory_row["parent_fsynced"] = True
        except BaseException as error:
            directory_error = error
            directory_row["first_error"] = error_record(error)
        finally:
            if dfd is not None:
                try:
                    os.close(dfd)
                    directory_row["parent_closed"] = True
                except BaseException as error:
                    directory_row["close_error"] = error_record(error)
                    if directory_error is None:
                        directory_error = error
        if directory_error is not None:
            raise directory_error
        freeze_path = Path(args.freeze)
        row = {}
        report["before"]["freeze"] = row
        freeze_raw = read_exact(freeze_path, {"sha256": args.freeze_sha256}, 65536, row)
        freeze = json_read(freeze_raw)
        if freeze["schema"] != "hepta.information-partition.freeze.v1" or freeze["key"] != KEY:
            raise ValueError("freeze identity")
        if freeze["caps"] != CAPS:
            raise ValueError("frozen resources changed")
        source_root = Path(freeze["source_root"])
        if source_root != Path(__file__).resolve().parent or source_root != source_root.resolve():
            raise ValueError("source root identity")
        if tuple(s["name"] for s in freeze["sources"]) != RUN_FILES:
            raise ValueError("source closure identity")
        if freeze["input"]["name"] != "INFORMATION_INPUTS.json":
            raise ValueError("fixed input identity")
        if freeze["execution_root"] != str(expected_root):
            raise ValueError("create-only execution root identity")
        interpreter = Path(sys.executable).resolve(strict=True)
        if str(interpreter) != freeze["interpreter"]["path"] or sys.version != freeze["interpreter"]["version"]:
            raise ValueError("interpreter path/version")
        checks.append(("freeze", freeze_path, pin(freeze_raw), 65536))
        checks.append(("interpreter", interpreter, freeze["interpreter"]["pin"], 32 * MIB))
        for item in freeze["sources"]:
            checks.append(("source:" + item["name"], source_root / item["name"], item["pin"], 262144))
        checks.append(("input", source_root / "INFORMATION_INPUTS.json", freeze["input"]["pin"], 65536))
        for label, path, expected, cap in checks[1:]:
            observed = {}
            report["before"][label] = observed
            read_exact(path, expected, cap, observed)
        if any(name in sys.modules for name in MODULES):
            raise ValueError("project modules must be fresh")
        write_json(root, "START.json",
                   {"key": KEY, "status": "ADMITTED_START", "before": report["before"],
                    "resources": report["resources"], "freeze_pin": pin(freeze_raw)}, ledger)
        source_pins = {s["name"]: s["pin"] for s in freeze["sources"]}
        for name in MODULES:
            observed = {}
            report["use"][name] = observed
            path = source_root / (name + ".py")
            raw = read_exact(path, source_pins[path.name], 262144, observed)
            module = types.ModuleType(name)
            module.__file__ = str(path)
            module.__package__ = ""
            sys.modules[name] = module
            code = compile(raw, str(path), "exec", dont_inherit=True, optimize=0)
            report["project_modules_entered"] += 1
            exec(code, module.__dict__)
            report["project_modules_returned"] += 1
        observed = {}
        report["use"]["input"] = observed
        inputs_raw = read_exact(source_root / "INFORMATION_INPUTS.json", freeze["input"]["pin"], 65536, observed)
        inputs = json_read(inputs_raw)
        report["task_entered"] += 1
        returned = sys.modules[MODULES[-1]].qualify(inputs, report["work"])
        report["task_returned"] += 1
        report["returned_summary"] = returned
        required = (7, 3, 4, 10, 9, 1, 26, 0, 0, 0, 0, 26, 8)
        actual = tuple(report["work"][key] for key in
                       ("constructor_attempts", "constructor_returns", "admission_refusals",
                        "oracle_attempts", "oracle_returns", "work_refusals",
                        "policy_evaluations_returned", "old_solve_calls", "old_bellman_calls",
                        "root_calls", "model_calls", "reference_moment_calls", "reference_center_calls"))
        if (actual != required or report["work"]["status"] != "COMPLETE" or
                report["work"]["first_error"] is not None or report["work"]["secondary_errors"] or
                not report["work"]["checks"] or
                not all(c["passed"] for c in report["work"]["checks"])):
            raise ValueError("fixed information comparison completion contract")
    except BaseException as error:
        scientific = report["work"].get("first_error")
        if scientific is not None and STATE["first_error"] is None:
            STATE["first_error"] = {"phase": "qualification", **scientific}
            if error_record(error) != scientific:
                latch(error, "owner")
        else:
            latch(error, "owner")
    finally:
        STATE["phase"] = "RETAINING"
        remaining = CAPS["total_wall_seconds"] - (time.monotonic_ns() - started) / 1000000000
        signal.setitimer(signal.ITIMER_REAL, max(0.001, remaining))
        for label, path, expected, cap in checks:
            observed = {}
            report["after"][label] = observed
            try:
                read_exact(path, expected, cap, observed)
                before = report["before"].get(label)
                if before is None or before.get("before") != observed["before"]:
                    raise ValueError("before/after identity mismatch " + label)
            except BaseException as error:
                latch(error, "after:" + label)
        report.update({"status": "PASS" if STATE["first_error"] is None else "FAILED",
                       "first_error": STATE["first_error"], "secondary_errors": STATE["secondary_errors"],
                       "signals": STATE["signals"], "elapsed_ns_before_retention": time.monotonic_ns() - started,
                       "retention_before_result": dict(ledger)})
        if root is not None:
            try:
                write_json(root, "RESULT.json", report, ledger)
            except BaseException as error:
                latch(error, "RESULT_retention")
                try:
                    write_json(root, "FAILURE.json",
                               {"key": KEY, "first_error": STATE["first_error"],
                                "secondary_errors": STATE["secondary_errors"], "outputs": dict(ledger)}, ledger)
                except BaseException as nested:
                    latch(nested, "failure_retention")
            try:
                write_json(root, "FINISH.json",
                           {"key": KEY, "status": "PASS" if STATE["first_error"] is None else "FAILED",
                            "first_error": STATE["first_error"], "secondary_errors": STATE["secondary_errors"],
                            "signals": STATE["signals"], "outputs": dict(ledger),
                            "elapsed_ns": time.monotonic_ns() - started}, ledger)
            except BaseException as error:
                latch(error, "FINISH_retention")
    STATE["phase"] = "EXITING"
    accepted = (STATE["first_error"] is None and not STATE["signals"] and
                report["project_modules_returned"] == 5 and report["task_returned"] == 1 and
                ledger.get("RESULT.json", {}).get("status") == "DURABLE_COMPLETE" and
                ledger.get("FINISH.json", {}).get("status") == "DURABLE_COMPLETE")
    try:
        stdout_json({"key": KEY, "accepted": accepted, "first_error": STATE["first_error"],
                     "outputs": {k: {"bytes": v["bytes"], "sha256": v["sha256"], "status": v["status"]}
                                 for k, v in ledger.items()},
                     "elapsed_ns": time.monotonic_ns() - started})
    except BaseException as error:
        latch(error, "stdout")
        accepted = False
        if root is not None:
            try:
                write_json(root, "EXIT_FAILURE.json",
                           {"key": KEY, "status": "FAILED", "first_error": STATE["first_error"],
                            "secondary_errors": STATE["secondary_errors"], "signals": STATE["signals"],
                            "outputs": dict(ledger), "elapsed_ns": time.monotonic_ns() - started}, ledger)
            except BaseException as nested:
                latch(nested, "exit_failure_retention")
        try:
            errors_raw = json.dumps(plain({"first_error": STATE["first_error"],
                                          "secondary_errors": STATE["secondary_errors"]}),
                                    sort_keys=True, separators=(",", ":")).encode("ascii")
            fallback = {"key": KEY, "accepted": False, "complete_error_document": pin(errors_raw),
                        "error_document_saved": ledger.get("EXIT_FAILURE.json", {}).get("status") == "DURABLE_COMPLETE",
                        "error_preview": errors_raw[:2048].decode("ascii"),
                        "preview_complete": len(errors_raw) <= 2048}
            raw = json.dumps(fallback, sort_keys=True, separators=(",", ":")).encode("ascii") + b"\n"
            if len(raw) > 8192:
                raise ValueError("stderr fallback cap")
            offset = 0
            while offset < len(raw):
                count = os.write(2, raw[offset:])
                if count <= 0:
                    raise OSError("stderr fallback short write")
                offset += count
        except BaseException as nested:
            latch(nested, "stderr_fallback")
    return 0 if accepted and STATE["first_error"] is None and not STATE["signals"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
