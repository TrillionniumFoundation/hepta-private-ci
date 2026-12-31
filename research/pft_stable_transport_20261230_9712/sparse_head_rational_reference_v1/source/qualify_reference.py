"""Bounded one-child qualification operator; source preparation is not execution."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import stat
import subprocess
import sys
import time

BASE = Path(__file__).resolve().parent
HELPER_SHA = "68fb08f90bb11ba305aaaa8fdbe5a97405c7e351a927f03cb706cb5b55dcf8c2"
ROSTER = tuple(sorted((
    "rational_arithmetic.py", "rational_records.py", "probability_projection.py",
    "protected_recovery.py", "qualification_cases.py", "reference_qualification.py",
    "wire_process_cleanup_v2.py", "qualify_reference.py", "PROTOCOL_V1.json",
    "API_AND_SCOPE_V1_ZH.md")))
LIMITS = {"cpu_soft_seconds": 15, "cpu_hard_seconds": 16, "wall_seconds": 30,
          "cleanup_seconds": 5, "memory_mib": 256, "cpu_count": 1,
          "file_size_bytes": 1048576, "max_artifacts_bytes": 1048576}
EXPECTED = {"public_attempts": 33, "helper_attempts": 5, "returned": 17,
            "expected_rejections_observed": 21, "traced_entries": 37}


def read_bounded(path, cap, io):
    io["reads_attempted"] += 1
    fd = os.open(path, os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as stream:
        before = os.fstat(stream.fileno())
        if not stat.S_ISREG(before.st_mode) or before.st_size > cap:
            raise ValueError("Input is not a bounded regular file")
        try:
            raw = stream.read(cap + 1)
        except BaseException:
            io["failed_read_partial_bytes_unknown"] = True
            raise
        io["returned_read_bytes"] += len(raw)
        after = os.fstat(stream.fileno())
    signature = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
    if len(raw) > cap or signature(before) != signature(after):
        raise ValueError("Input exceeded cap or changed during read")
    io["reads_completed"] += 1
    return raw


def parse(raw):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("Duplicate JSON key")
            result[key] = value
        return result
    def bad_constant(value):
        raise ValueError("Nonfinite JSON")
    return json.loads(raw, object_pairs_hook=unique, parse_constant=bad_constant)


def identity(path, cap, io):
    raw = read_bounded(path, cap, io)
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def inventory(expected, io):
    observed, errors = {}, []
    for name in ROSTER:
        try:
            row = identity(BASE / name, 262144, io)
            observed[name] = row
            if row != expected[name]:
                raise ValueError("Frozen source identity differs")
        except BaseException as error:
            errors.append({"file": name, "type": type(error).__name__, "error": str(error)[:256]})
    return observed, errors


def child_limits(cpu):
    os.sched_setaffinity(0, {cpu})
    os.nice(15)
    resource.setrlimit(resource.RLIMIT_AS, (256 * 1024 * 1024,) * 2)
    resource.setrlimit(resource.RLIMIT_CPU, (15, 16))
    resource.setrlimit(resource.RLIMIT_FSIZE, (1048576,) * 2)
    resource.setrlimit(resource.RLIMIT_NOFILE, (128, 128))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))


def run_child(out, helper, receipt):
    process = None
    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    start = time.monotonic()
    receipt.update(spawn_attempted=0, spawn_returned=0, child_terminal_received=False,
                   wall_budget_exhausted=False, wait4_attempted=0, wait4_returned=0)
    try:
        cpus = sorted(os.sched_getaffinity(0))
        if not cpus:
            raise ValueError("No allowed CPU")
        cpu = cpus[0]
        receipt["selected_cpu"] = cpu
        command = [sys.executable, "-I", "-B", str(BASE / "reference_qualification.py"),
                   str(out / "CONTROLS.json")]
        receipt["command"] = command
        with (out / "child.stdout").open("xb") as stdout, (out / "child.stderr").open("xb") as stderr:
            receipt["spawn_attempted"] = 1
            process = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=stdout, stderr=stderr,
                                       cwd=out, env=dict(os.environ), start_new_session=True,
                                       preexec_fn=lambda: child_limits(cpu))
            receipt["spawn_returned"] = 1
            receipt["pid"] = process.pid
            deadline = start + 30
            while True:
                if time.monotonic() >= deadline:
                    receipt["wall_budget_exhausted"] = True
                    break
                receipt["wait4_attempted"] += 1
                waited = os.wait4(process.pid, os.WNOHANG)
                receipt["wait4_returned"] += 1
                if helper["observe_terminal"](process, receipt, waited, "ordinary_poll"):
                    break
                time.sleep(min(0.02, max(0.0, deadline - time.monotonic())))
    except BaseException as error:
        receipt["child_operator_error"] = {"type": type(error).__name__, "error": str(error)[:512]}
    finally:
        try:
            helper["cleanup_child"](process, receipt)
        except BaseException as error:
            receipt["cleanup_unhandled_error"] = {"type": type(error).__name__, "error": str(error)[:512]}
            receipt["terminal_unknown"] = not bool(receipt.get("child_terminal_received"))
        after = resource.getrusage(resource.RUSAGE_CHILDREN)
        helper["finalize_cost"](process, receipt, before, after, time.monotonic() - start)
        if process is None and receipt["spawn_attempted"]:
            receipt.update(terminal_unknown=True, complete_child_cost_available=False,
                           whole_child_tree_cpu_seconds=None, waited_process_peak_rss_kib=None)


def validate_controls(value):
    if value.get("schema") != "sparse-head-rational-reference-controls-v1" or value.get("passed") is not True:
        raise ValueError("Qualification did not pass")
    groups = value.get("groups")
    if type(groups) is not list or [x.get("group") for x in groups] != ["g" + str(i) for i in range(1, 9)] or any(x.get("passed") is not True for x in groups):
        raise ValueError("Eight group results required")
    counts = value.get("counts")
    if counts != EXPECTED or any(type(v) is not int for v in counts.values()):
        raise ValueError("Observed qualification call counts differ")
    if value.get("expected_counts_if_all_pass") != EXPECTED or value.get("oracle", {}).get("active_subsets") != 14:
        raise ValueError("Oracle or source call inventory differs")
    if value.get("observed_forbidden_modules") != []:
        raise ValueError("Unexpected scientific module import")
    guard = value.get("guard_observations", {})
    if guard != {"forbidden_import_attempts": 0, "process_or_network_attempts": 0, "npz_open_attempts": 0}:
        raise ValueError("Child boundary guard failed")
    if any(type(value.get(k)) is not int or value[k] != 0 for k in ("model_forwards", "real_npz_reads", "native_weights_constructed")):
        raise ValueError("Forbidden scientific work reported")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--freeze", required=True)
    parser.add_argument("--freeze-sha256", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    start_wall, start_cpu = time.monotonic(), time.process_time()
    io = {"reads_attempted": 0, "reads_completed": 0, "returned_read_bytes": 0,
          "failed_read_partial_bytes_unknown": False}
    out = Path(args.out).resolve()
    result = {"schema": "sparse-head-reference-operator-v1", "status": "failed",
              "limits": LIMITS, "child": {}, "source_before": {}, "source_after": {},
              "validation_errors": [], "io": io, "qualification_dispatches": 0}
    expected = None
    output_created = False
    try:
        if sys.platform != "linux" or out.parent != BASE or out == BASE:
            raise ValueError("Fresh direct child output directory on Linux required")
        out.mkdir(mode=0o700, exist_ok=False)
        output_created = True
        freeze_path = Path(args.freeze).resolve()
        if freeze_path != BASE / "SOURCE_FREEZE_V1.json":
            raise ValueError("Unexpected freeze pathname")
        raw = read_bounded(freeze_path, 131072, io)
        if hashlib.sha256(raw).hexdigest() != args.freeze_sha256:
            raise ValueError("Source freeze hash differs")
        freeze = parse(raw)
        if freeze.get("schema") != "sparse-head-rational-reference-source-freeze-v1":
            raise ValueError("Unknown freeze schema")
        expected = freeze["files"]
        if type(expected) is not dict or tuple(sorted(expected)) != ROSTER:
            raise ValueError("Frozen source roster differs")
        for row in expected.values():
            if type(row) is not dict or set(row) != {"bytes", "sha256"} or type(row["bytes"]) is not int or not 0 < row["bytes"] <= 262144:
                raise ValueError("Invalid source identity entry")
        result["freeze_identity"] = {"path": str(freeze_path), "bytes": len(raw), "sha256": args.freeze_sha256}
        result["source_before"], errors = inventory(expected, io)
        result["validation_errors"].extend(errors)
        if errors:
            raise ValueError("Frozen source preflight failed")
        interpreter = Path(sys.executable).resolve()
        actual_interpreter = {"path": str(interpreter), "version": sys.version,
                              **identity(interpreter, 64 * 1024 * 1024, io)}
        result["interpreter"] = actual_interpreter
        if actual_interpreter != freeze["interpreter"]:
            raise ValueError("Interpreter identity differs")
        protocol = parse(read_bounded(BASE / "PROTOCOL_V1.json", 65536, io))
        if protocol.get("limits") != LIMITS or protocol.get("expected_counts_if_all_pass") != EXPECTED:
            raise ValueError("Protocol limits or call roster differ")
        helper_raw = read_bounded(BASE / "wire_process_cleanup_v2.py", 65536, io)
        if hashlib.sha256(helper_raw).hexdigest() != HELPER_SHA:
            raise ValueError("Immutable cleanup helper differs")
        helper = {"__name__": "qualified_cleanup", "__file__": str(BASE / "wire_process_cleanup_v2.py")}
        exec(compile(helper_raw, helper["__file__"], "exec"), helper)
        run_child(out, helper, result["child"])
        result["qualification_dispatches"] = result["child"]["spawn_attempted"]
    except BaseException as error:
        result["validation_errors"].append({"stage": "operator", "type": type(error).__name__, "error": str(error)[:512]})
    finally:
        result["qualification_dispatches"] = result["child"].get("spawn_attempted", 0)
        if expected is not None:
            after, errors = inventory(expected, io)
            result["source_after"] = after
            result["validation_errors"].extend(errors)
            if after != result["source_before"]:
                result["validation_errors"].append({"stage": "source_after", "error": "Source inventory differs"})
    artifact_total = 0
    result["artifacts"] = {}
    if output_created:
        try:
            if {p.name for p in out.iterdir()} - {"CONTROLS.json", "child.stdout", "child.stderr"}:
                raise ValueError("Unexpected child artifact")
            controls_raw = None
            for name, cap in (("CONTROLS.json", 262144), ("child.stdout", 262144), ("child.stderr", 262144)):
                raw = read_bounded(out / name, cap, io)
                artifact_total += len(raw)
                result["artifacts"][name] = {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
                if name == "CONTROLS.json":
                    controls_raw = raw
            value = parse(controls_raw)
            validate_controls(value)
            result["controls_summary"] = {key: value[key] for key in ("groups", "counts", "oracle", "guard_observations")}
        except BaseException as error:
            result["validation_errors"].append({"stage": "artifacts", "type": type(error).__name__, "error": str(error)[:512]})
    child = result["child"]
    passed = (not result["validation_errors"] and child.get("child_terminal_received") is True and
              child.get("child_exit_code") == 0 and child.get("complete_child_cost_available") is True and
              not child.get("wall_budget_exhausted") and not child.get("child_operator_error"))
    result["status"] = "passed" if passed else "failed"
    result["operator_snapshot"] = {"wall_seconds": time.monotonic() - start_wall,
                                   "cpu_seconds": time.process_time() - start_cpu,
                                   "scope": "parent through validation, before receipt encoding/write; child wait4 cost separate"}
    raw = json.dumps(result, sort_keys=True, separators=(",", ":"), allow_nan=False).encode() + b"\n"
    if len(raw) > 262144 or artifact_total + len(raw) > 1048576:
        result["status"] = "failed"
        result["validation_errors"].append({"stage": "receipt", "error": "Total artifact budget exceeded"})
        raw = json.dumps(result, sort_keys=True, separators=(",", ":"), allow_nan=False).encode() + b"\n"
        passed = False
    try:
        if not output_created or len(raw) > 262144 or artifact_total + len(raw) > 1048576:
            raise ValueError("Receipt cannot be written within bound")
        with (out / "REFERENCE_OPERATOR_RECEIPT.json").open("xb") as stream:
            if stream.write(raw) != len(raw):
                raise OSError("Short operator receipt write")
    except BaseException as error:
        result["status"] = "failed"
        result["receipt_write_error"] = {"type": type(error).__name__, "error": str(error)[:256]}
        raw = json.dumps(result, sort_keys=True, separators=(",", ":"), allow_nan=False).encode() + b"\n"
        if len(raw) <= 262144:
            sys.stdout.buffer.write(raw)
            sys.stdout.buffer.flush()
        return 1
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
