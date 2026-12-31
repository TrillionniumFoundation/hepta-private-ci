"""Frozen exact-rational qualification. SOURCE_ONLY until independently dispatched."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
import time
import traceback
import types
from fractions import Fraction


MAX_FILE = 2 << 20
COOPERATIVE_SECONDS = 10


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def identity(st):
    return [st.st_dev, st.st_ino, st.st_mode, st.st_uid, st.st_gid,
            st.st_nlink, st.st_size, st.st_mtime_ns, st.st_ctime_ns]


def describe(exc):
    result = {"type": type(exc).__name__, "message": None, "traceback": None,
              "format_errors": []}
    for field, operation in (("message", lambda: str(exc)),
                             ("traceback", lambda: "".join(traceback.format_exception(exc)))):
        try:
            result[field] = operation()
        except BaseException as formatting:
            result["format_errors"].append({"field": field, "type": type(formatting).__name__})
    return result


def read_fixed(path, expected):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    primary = None
    try:
        before = os.fstat(fd)
        if not stat.S_ISREG(before.st_mode) or before.st_size > MAX_FILE:
            raise ValueError("bounded regular source required")
        data = bytearray()
        while True:
            part = os.read(fd, min(65536, MAX_FILE + 1 - len(data)))
            if not part:
                break
            data.extend(part)
            if len(data) > MAX_FILE:
                raise ValueError("source byte limit")
        after = os.fstat(fd)
        if identity(before) != identity(after) or pin(data) != expected:
            raise ValueError("source identity mismatch")
        return bytes(data), {**expected, "metadata": identity(before)}
    except BaseException as exc:
        primary = exc
        raise
    finally:
        try:
            os.close(fd)
        except BaseException as closing:
            if primary is None:
                raise
            primary.add_note("source close also failed: " + type(closing).__name__)


def write_new(path, raw, errors):
    if len(raw) > MAX_FILE:
        raise ValueError("result byte limit")
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    primary = None
    try:
        offset = 0
        while offset != len(raw):
            count = os.write(fd, raw[offset:])
            if count <= 0 or count > len(raw) - offset:
                raise OSError("invalid write progress")
            offset += count
        os.fsync(fd)
    except BaseException as exc:
        primary = exc
        raise
    finally:
        try:
            os.close(fd)
        except BaseException as closing:
            errors.append({"stage": "result-close", "error": describe(closing)})
            if primary is None:
                raise


def normalize(value):
    if type(value) is Fraction:
        return str(value)
    if value is None or type(value) in (str, bool, int):
        return value
    if type(value) in (tuple, list):
        return [normalize(v) for v in value]
    if type(value) is dict and all(type(k) is str for k in value):
        return {k: normalize(v) for k, v in value.items()}
    raise TypeError("unexpected returned type")


def dump(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"),
                       ensure_ascii=False, allow_nan=False) + "\n").encode()


def load_verified(name, source, filename):
    module = types.ModuleType(name)
    module.__file__ = str(filename)
    exec(compile(source, str(filename), "exec"), module.__dict__)
    return module


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--freeze-sha256", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    output = args.output.resolve()
    output.mkdir(mode=0o700, parents=False, exist_ok=False)
    start = time.monotonic()
    result = {"schema": "ndu.r372.tail-budget.independent-qualification.v1",
              "complete": False, "all_passed": False, "source_before": {},
              "source_after": {}, "cases": [], "errors": [], "cleanup": [],
              "counts": {"entries": 0, "returned": 0, "expected_rejections": 0,
                         "passed": 0, "failed": 0},
              "nonlinear_function_evaluations": 0, "models": 0, "native": 0,
              "uniform_semantics_qualified": False, "budget_termination_qualified": False,
              "v12_executed": False}
    verified = {}
    try:
        freeze_path = root / "SOURCE_FREEZE.json"
        freeze_bytes = freeze_path.read_bytes()
        if len(freeze_bytes) > 65536 or hashlib.sha256(freeze_bytes).hexdigest() != args.freeze_sha256:
            raise ValueError("freeze pin mismatch")
        _, freeze_identity = read_fixed(freeze_path, pin(freeze_bytes))
        verified["SOURCE_FREEZE.json"] = freeze_bytes
        result["source_before"]["SOURCE_FREEZE.json"] = freeze_identity
        freeze = json.loads(freeze_bytes)
        if freeze["candidate_executions_at_freeze"] != 0 or freeze["fixed_menu"] != {"total": 28, "valid": 16, "reject": 12}:
            raise ValueError("fixed menu contract mismatch")
        for relative, expected in freeze["files"].items():
            parts = Path(relative).parts
            if Path(relative).is_absolute() or any(p in (".", "..") for p in parts):
                raise ValueError("source relative path")
            raw, observed = read_fixed(root / relative, expected)
            verified[relative] = raw
            result["source_before"][relative] = observed
        candidate = load_verified("tail_v11_frozen", verified["source/budget_envelope.py"], root / "source/budget_envelope.py")
        fixture = load_verified("tail_v11_fixtures", verified["qualification/cases_v11.py"], root / "qualification/cases_v11.py")
        cases = fixture.fixed_cases()
        if len(cases) != 28 or sum("reject" in c for c in cases) != 12 or len({c["name"] for c in cases}) != 28:
            raise ValueError("fixture cardinality")
        allowed = {"h_profile_box", "continue_value_box", "budget_boxes", "sufficient_tail_mass"}
        for case in cases:
            if time.monotonic() - start > COOPERATIVE_SECONDS:
                raise TimeoutError("cooperative qualification deadline")
            if case["function"] not in allowed:
                raise ValueError("fixed function contract")
            row = {"name": case["name"], "function": case["function"],
                   "expected": case.get("expected"), "expected_rejection": case.get("reject"),
                   "actual": None, "error": None, "passed": False,
                   "input_pin": pin(dump(case["args"]))}
            if case["name"] == "X11_reject_horizon_4097":
                row["input"] = {"stage_count": 4097, "identical_stage": case["args"][0][0],
                                "terminal": case["args"][1], "full_input_reconstructible_from_fixture": True}
            else:
                row["input"] = case["args"]
            result["cases"].append(row)
            result["counts"]["entries"] += 1
            try:
                row["actual"] = normalize(getattr(candidate, case["function"])(*case["args"]))
                result["counts"]["returned"] += 1
                row["passed"] = "reject" not in case and row["actual"] == case["expected"]
            except BaseException as exc:
                row["error"] = describe(exc)
                row["passed"] = ("reject" in case and type(exc).__name__ == case["reject"]["type"]
                                 and row["error"]["message"] == case["reject"]["message"]
                                 and not row["error"]["format_errors"])
                if row["passed"]:
                    result["counts"]["expected_rejections"] += 1
            result["counts"]["passed" if row["passed"] else "failed"] += 1
        result["complete"] = result["counts"]["entries"] == 28
    except BaseException as exc:
        result["errors"].append({"stage": "qualification", "error": describe(exc)})
    finally:
        for relative, raw in verified.items():
            try:
                _, observed = read_fixed(root / relative, pin(raw))
                result["source_after"][relative] = observed
                if observed != result["source_before"][relative]:
                    raise ValueError("source metadata changed")
            except BaseException as exc:
                result["cleanup"].append({"stage": "source-after", "path": relative, "error": describe(exc)})
    result["all_passed"] = (result["complete"] and not result["errors"] and not result["cleanup"]
                            and result["counts"] == {"entries": 28, "returned": 16,
                            "expected_rejections": 12, "passed": 28, "failed": 0})
    result["elapsed_seconds"] = time.monotonic() - start
    final_errors = []
    result_pin = None
    try:
        raw = dump(result)
        write_new(output / "RESULT.json", raw, final_errors)
        result_pin = pin(raw)
    except BaseException as exc:
        final_errors.append({"stage": "RESULT-write", "error": describe(exc)})
    receipt = {"schema": "ndu.r372.tail-budget.final-receipt.v1", "result": result_pin,
               "all_passed": result["all_passed"] and not final_errors, "final_errors": final_errors,
               "result_does_not_include_its_own_write": True,
               "stdout_completion_requires_external_capture": True}
    receipt_pin = None
    try:
        raw = dump(receipt)
        write_new(output / "FINAL.json", raw, final_errors)
        receipt_pin = pin(raw)
    except BaseException as exc:
        final_errors.append({"stage": "FINAL-write", "error": describe(exc)})
    try:
        sys.stdout.write(dump({"result": result_pin, "final": receipt_pin,
                               "complete": receipt["all_passed"] and not final_errors,
                               "final_errors": final_errors}).decode())
        sys.stdout.flush()
    except BaseException:
        return 1
    return 0 if receipt["all_passed"] and not final_errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
