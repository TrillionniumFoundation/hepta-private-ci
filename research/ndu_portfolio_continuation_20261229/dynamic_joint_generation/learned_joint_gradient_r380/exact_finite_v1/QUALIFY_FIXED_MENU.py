#!/usr/bin/env python3
"""Bounded exact-source qualification entry. No neural or provider interfaces."""
import argparse
from fractions import Fraction
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
import time
import traceback

FILE_CAP = 131072
TOTAL_CAP = 524288
RESULT_RESERVE = 131072
SOURCE_NAMES = {
    "rational_jet.py", "joint_fixture.py", "joint_adjoint.py", "fixed_checks.py",
    "QUALIFY_FIXED_MENU.py", "FIXED_MENU.json", "IMPLEMENTATION_CONTRACT_ZH.md",
    "FULL_THETA_JOINT_ADJOINT_ZH.md",
}
IO_ERRORS = []

def error(exc):
    return dict(type=type(exc).__name__, message=str(exc)[:2048],
                traceback=traceback.format_exc()[-12288:])

def close_preserving(fd, scope, primary):
    try:
        os.close(fd)
    except BaseException as exc:
        IO_ERRORS.append(dict(scope=scope, type=type(exc).__name__, message=str(exc)[:2048]))
        if primary is None:
            raise

def read(path, cap):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    primary = None
    try:
        before = os.fstat(fd)
        if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1 or before.st_size > cap:
            raise ValueError("bounded single-link regular source/artifact")
        chunks, used = [], 0
        while True:
            chunk = os.read(fd, min(65536, cap + 1 - used))
            if not chunk:
                break
            chunks.append(chunk)
            used += len(chunk)
            if used > cap:
                raise ValueError("file read cap")
        after = os.fstat(fd)
        attrs = ("st_dev", "st_ino", "st_mode", "st_nlink", "st_size", "st_mtime_ns", "st_ctime_ns")
        if any(getattr(before, a) != getattr(after, a) for a in attrs):
            raise ValueError("file changed while reading")
        return b"".join(chunks)
    except BaseException as exc:
        primary = exc
        raise
    finally:
        close_preserving(fd, str(path), primary)

def pin(data):
    return dict(bytes=len(data), sha256=hashlib.sha256(data).hexdigest())

def sources(root, freeze_sha):
    if {p.name for p in root.iterdir()} != SOURCE_NAMES | {"SOURCE_FREEZE.json"}:
        raise ValueError("frozen directory must contain exactly the declared nine files")
    raw = read(root / "SOURCE_FREEZE.json", FILE_CAP)
    if pin(raw)["sha256"] != freeze_sha:
        raise ValueError("predeclared freeze SHA256")
    freeze = json.loads(raw)
    if set(freeze["files"]) != SOURCE_NAMES:
        raise ValueError("complete source freeze names")
    out = {"SOURCE_FREEZE.json": pin(raw)}
    for name in sorted(SOURCE_NAMES):
        actual = pin(read(root / name, FILE_CAP))
        if actual != freeze["files"][name]:
            raise ValueError("source identity " + name)
        out[name] = actual
    return out

def jsonable(value):
    if isinstance(value, Fraction):
        return str(value.numerator) if value.denominator == 1 else str(value)
    if type(value).__name__ == "Jet":
        return dict(value=jsonable(value.value), derivative=jsonable(value.derivative))
    if isinstance(value, dict):
        return {str(k): jsonable(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [jsonable(x) for x in value]
    if value is None or isinstance(value, (str, bool, int, float)):
        return value
    raise TypeError("undeclared result object")

class Output:
    def __init__(self, root):
        self.root, self.used, self.attempts = root, 0, []
    def put(self, name, value, final=False):
        data = (json.dumps(jsonable(value), ensure_ascii=False, sort_keys=True,
                           separators=(",", ":"), allow_nan=False) + "\n").encode()
        if len(data) > FILE_CAP or self.used + len(data) > (TOTAL_CAP if final else TOTAL_CAP - RESULT_RESERVE):
            raise ValueError("artifact cap with final reserve")
        attempt = dict(name=name, expected=pin(data), completed=False)
        self.attempts.append(attempt)
        path = self.root / name
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        primary = None
        try:
            position = 0
            while position < len(data):
                count = os.write(fd, data[position:])
                if count <= 0:
                    raise OSError("zero artifact write")
                position += count
            os.fsync(fd)
        except BaseException as exc:
            primary = exc
            raise
        finally:
            close_preserving(fd, name, primary)
        if read(path, FILE_CAP) != data:
            raise ValueError("complete artifact readback")
        attempt["completed"] = True
        self.used += len(data)
        return pin(data)

class Checks:
    def __init__(self, deadline):
        self.deadline, self.rows = deadline, []
    def __call__(self, condition, label):
        if len(self.rows) >= 512:
            raise ArithmeticError("predicate cap")
        self.rows.append(dict(label=label, passed=bool(condition)))
        if time.monotonic() > self.deadline:
            raise TimeoutError("fixed ten-second soft deadline")
        if not condition:
            raise AssertionError(label)

def main():
    started = time.monotonic()
    report = dict(schema="ndu.learned-joint-adjoint.actual.v1", passed=False,
                  status="STARTED", primary_error=None, integrity_errors=[], final_write_error=None,
                  candidate_started=False, candidate_completed=False,
                  model_calls=0, H_root_calls=0, isqrt_calls=0, provider_calls=0,
                  fixed_policy=True, update_steps=0, nonlinear_H_qualified=False)
    root = Path(__file__).resolve().parent
    output = before = None
    work = None
    freeze_sha = None
    checks = Checks(started + 10)
    try:
        parser = argparse.ArgumentParser()
        parser.add_argument("--freeze-sha256", required=True)
        parser.add_argument("--output", required=True)
        args = parser.parse_args()
        freeze_sha = args.freeze_sha256
        destination = Path(args.output).resolve()
        if destination == root or root in destination.parents:
            raise ValueError("output outside frozen source")
        destination.mkdir(mode=0o700, parents=False, exist_ok=False)
        output = Output(destination)
        before = sources(root, freeze_sha)
        output.put("SOURCE_BEFORE.json", before)
        menu = json.loads(read(root / "FIXED_MENU.json", FILE_CAP))
        sys.path.insert(0, str(root))
        from rational_jet import Work
        from joint_fixture import build
        from joint_adjoint import primal, reverse
        from fixed_checks import run
        if time.monotonic() > checks.deadline:
            raise TimeoutError("source admission deadline")
        work = Work()
        report["candidate_started"] = True
        graph = build(work)
        report["full_primitive_graph"] = graph
        report["primitive_build_completed"] = True
        if tuple(menu["parameters"]) != graph["parameters"]:
            raise ValueError("fixed complete parameter order")
        report["primal_started"] = True
        values, records, primal_work = primal(graph)
        report.update(primal_completed=True, values=values, node_records=records, primal_work=primal_work)
        report["reverse_started"] = True
        back = reverse(graph, values, records)
        report.update(reverse_completed=True, reverse=back)
        report["independent_started"] = True
        independent = run(graph, values, records, back, work, menu, checks)
        report["independent_completed"] = True
        if len(checks.rows) != menu["expected_independent_predicates"]:
            raise ArithmeticError("predeclared exact predicate count")
        report.update(candidate_completed=True, values=values, node_records=records,
                      full_primitive_graph=graph, reverse=back, independent=independent,
                      primal_work=primal_work, jet_constructions=work.operations,
                      maximum_bits_in_jet_values_and_derivatives=work.maximum_bits)
    except BaseException as exc:
        report["primary_error"] = error(exc)
    finally:
        if before is not None:
            try:
                after = sources(root, freeze_sha)
                if after != before:
                    raise ValueError("sources changed")
                output.put("SOURCE_AFTER.json", after)
            except BaseException as exc:
                report["integrity_errors"].append(error(exc))
        if work is not None:
            report["jet_constructions"] = work.operations
            report["maximum_bits_in_jet_values_and_derivatives"] = work.maximum_bits
        report["uncompleted_arithmetic_work_not_inferred_zero"] = bool(
            report["candidate_started"] and not report["candidate_completed"])
        report["checks"] = checks.rows
        report["predicate_attempts"] = len(checks.rows)
        report["predicate_failures"] = sum(not r["passed"] for r in checks.rows)
        report["elapsed_seconds"] = time.monotonic() - started
        report["io_errors"] = IO_ERRORS
        report["passed"] = bool(report["candidate_completed"] and report["primary_error"] is None
                                and not report["integrity_errors"] and not IO_ERRORS
                                and report["elapsed_seconds"] <= 10)
        report["status"] = "COMPLETE_EXACT_FINITE_ADJOINT" if report["passed"] else "FAILED_OR_PARTIAL"
        report["artifact_attempts_before_final"] = [] if output is None else list(output.attempts)
        result_pin = None
        if output is not None:
            try:
                result_pin = output.put("RESULT.json", report, final=True)
            except BaseException as exc:
                report.update(passed=False, status="FAILED_FINAL_RETENTION", final_write_error=error(exc))
        summary = {k: report[k] for k in (
            "passed", "status", "candidate_started", "candidate_completed", "predicate_attempts",
            "predicate_failures", "primary_error", "integrity_errors", "final_write_error")}
        summary.update(result_pin=result_pin, io_errors=IO_ERRORS, output_owned=output is not None)
        print(json.dumps(summary, ensure_ascii=False, sort_keys=True, allow_nan=False), flush=True)
    return 0 if report["passed"] and result_pin is not None else 1

if __name__ == "__main__":
    raise SystemExit(main())
