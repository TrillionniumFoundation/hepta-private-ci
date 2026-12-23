"""Single finite qualification; only stdlib is imported before source verification."""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import stat
import sys
import time
import traceback
from fractions import Fraction

PLAN = {
    "cases": 8, "mathematical_checks": 93, "case_checks": [16, 10, 12, 9, 9, 13, 14, 10],
    "journal_records": 118, "exact_tolerance": "0", "metric": "scalar G=1",
    "work": {"case_calls": 8, "implicit_nodes": 5, "polynomial_values": 12,
             "polynomial_gradients": 6, "polynomial_curvatures": 4, "quadratic_bound_calls": 9,
             "chebyshev_recurrence_updates": 64, "chebyshev_closed_levels": 66,
             "completion_paths": 4, "completion_event_checks": 12,
             "completion_admitted": 11, "completion_refused": 1,
             "endpoint_bound_calls": 2, "endpoint_corner_pairs": 8},
    "model_calls": 0, "random_draws": 0, "optimizer_updates": 0, "old_qualifications_rerun": False,
}
FILES = {"finite_examples.py", "qualify.py", "PROTOCOL_ZH.md", "SOURCE_BINDINGS.json",
         "references/THEORY_ZH.md", "references/SOURCE_BINDINGS.json"}


def identity(path, source=True):
    path = Path(path)
    before = path.stat()
    if path.is_symlink() or not stat.S_ISREG(before.st_mode) or (source and before.st_nlink != 1):
        raise ValueError("Nonregular or linked file: " + str(path))
    data = path.read_bytes()
    after = path.stat()
    fields = ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns", "st_nlink")
    if any(getattr(before, k) != getattr(after, k) for k in fields):
        raise ValueError("Changed while reading: " + str(path))
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def snapshot(root, freeze):
    if not (sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode and sys.flags.optimize == 0 and __debug__):
        raise ValueError("Require -I -S -B and optimize=0")
    if "sitecustomize" in sys.modules or "usercustomize" in sys.modules:
        raise ValueError("Unexpected customization")
    actual = set()
    for p in root.rglob("*"):
        if p.is_symlink():
            raise ValueError("Source link")
        if p.is_file():
            actual.add(p.relative_to(root).as_posix())
    if actual != FILES | {"SOURCE_FREEZE.json"} or set(freeze["files"]) != FILES:
        raise ValueError("Source closure")
    if freeze["schema"] != "hepta.recursive-shared-trust-step.freeze.v1" or freeze["plan"] != PLAN:
        raise ValueError("Freeze schema or plan")
    found = {name: identity(root / name) for name in sorted(FILES)}
    if found != freeze["files"]:
        raise ValueError("Frozen source identity")
    py = freeze["python"]
    binary = Path(sys.executable).resolve(strict=True)
    if list(sys.version_info[:3]) != py["version"] or str(binary) != py["resolved_path"]:
        raise ValueError("Interpreter version/path")
    runtime = identity(binary, source=False)
    if runtime != {"bytes": py["bytes"], "sha256": py["sha256"]}:
        raise ValueError("Interpreter bytes")
    fraction_path = Path(sys.modules["fractions"].__file__).resolve(strict=True)
    fp = freeze["fractions"]
    if str(fraction_path) != fp["resolved_path"] or identity(fraction_path, source=False) != {"bytes": fp["bytes"], "sha256": fp["sha256"]}:
        raise ValueError("Fraction module identity")
    return {"files": found, "freeze": identity(root / "SOURCE_FREEZE.json"), "python": runtime,
            "fractions": {"path": str(fraction_path), **identity(fraction_path, source=False)}}


def encode(value):
    if isinstance(value, Fraction):
        return {"numerator": str(value.numerator), "denominator": str(value.denominator)}
    if isinstance(value, dict):
        return {str(k): encode(v) for k, v in value.items()}
    if isinstance(value, (tuple, list)):
        return [encode(v) for v in value]
    return value


def write_json(path, value):
    with path.open("x", encoding="utf-8", newline="\n") as handle:
        json.dump(encode(value), handle, ensure_ascii=False, sort_keys=True, indent=2)
        handle.write("\n")
        handle.flush()
        os.fsync(handle.fileno())


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True)
    parser.add_argument("--freeze-sha256", required=True)
    parser.add_argument("--publication", required=True)
    args = parser.parse_args()
    root, out = Path(__file__).resolve().parent, Path(args.out)
    if not out.is_absolute() or root == out.resolve() or root in out.resolve().parents:
        raise ValueError("Output must be a new separate absolute directory")
    if len(args.publication) != 40 or any(c not in "0123456789abcdef" for c in args.publication):
        raise ValueError("Publication identity")
    out.mkdir(parents=False, exist_ok=False)
    wall, cpu = time.perf_counter_ns(), time.process_time_ns()
    result = {"passed": False, "publication": args.publication, "plan": PLAN}
    work, counts, current, rows, checked = {}, [], None, 0, 0
    timings = []
    try:
        freeze_path = root / "SOURCE_FREEZE.json"
        if identity(freeze_path)["sha256"] != args.freeze_sha256:
            raise ValueError("Requested freeze identity")
        freeze = json.loads(freeze_path.read_text(encoding="utf-8"))
        before = snapshot(root, freeze)
        write_json(out / "START.json", {"plan": PLAN, "identity": before, "publication": args.publication})
        spec = importlib.util.spec_from_file_location("trust_step_finite_examples", root / "finite_examples.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        if module.CASES != tuple("E" + str(i) for i in range(1, 9)):
            raise ValueError("Fixed cases")
        with (out / "records.jsonl").open("x", encoding="utf-8", newline="\n") as journal:
            def emit(kind, **data):
                nonlocal rows
                journal.write(json.dumps(encode({"type": kind, "case": current, **data}), sort_keys=True, allow_nan=False) + "\n")
                journal.flush()
                rows += 1
            for index, current in enumerate(module.CASES):
                emit("case_started", inputs=module.INPUTS[current])
                cw, cc = time.perf_counter_ns(), time.process_time_ns()
                values, tests = module.build_case(current, work)
                timings.append({"case": current, "fraction_wall_ns": time.perf_counter_ns()-cw,
                                "fraction_cpu_ns": time.process_time_ns()-cc})
                emit("case_values", values=values, work=dict(work))
                if len(tests) != PLAN["case_checks"][index] or len({t[0] for t in tests}) != len(tests):
                    raise ValueError("Case check inventory")
                audit_start = time.perf_counter_ns()
                for name, observed, expected in tests:
                    passed = observed == expected
                    checked += 1
                    emit("check", name=name, observed=observed, expected=expected, passed=passed)
                    if not passed:
                        raise AssertionError(current + "/" + name)
                counts.append(len(tests))
                timings[-1]["check_and_journal_wall_ns"] = time.perf_counter_ns()-audit_start
                emit("case_completed", checks=len(tests))
                os.fsync(journal.fileno())
            if counts != PLAN["case_checks"] or checked != PLAN["mathematical_checks"] or work != PLAN["work"]:
                raise ValueError("Final finite plan")
            current = None
            emit("plan_completed", cases=len(counts), mathematical_checks=checked, work=work)
            os.fsync(journal.fileno())
        if rows != PLAN["journal_records"]:
            raise ValueError("Journal count")
        after = snapshot(root, freeze)
        if before != after:
            raise ValueError("Source/runtime changed")
        result.update(passed=True, identity_before=before, identity_after=after)
    except BaseException as exc:
        failure = {"type": type(exc).__name__, "message": str(exc), "traceback": traceback.format_exc(),
                   "case": current, "completed_cases": len(counts), "checks_attempted": checked, "work": work}
        result["failure"] = failure
        write_json(out / "FAILED.json", failure)
    result.update(completed_cases=len(counts), mathematical_checks=checked, journal_records=rows, work=work,
                  per_case_timing=timings, elapsed_wall_ns=time.perf_counter_ns()-wall, elapsed_cpu_ns=time.process_time_ns()-cpu)
    write_json(out / "RESULT.json", result)
    members = {p.name: identity(p) for p in sorted(out.iterdir()) if p.is_file()}
    write_json(out / "MANIFEST.json", {"files": members, "excluded": ["MANIFEST.json"]})
    print(json.dumps({"passed": result["passed"], "cases": len(counts), "checks": checked, "records": rows}), flush=True)
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
