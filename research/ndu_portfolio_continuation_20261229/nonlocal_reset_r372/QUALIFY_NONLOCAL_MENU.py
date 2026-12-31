"""Execute only the frozen finite nonlocal consistency menu, once per output directory."""
import argparse
from fractions import Fraction as F
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
import time
import traceback
import types

CAP = 4 * 1024 * 1024
sys.dont_write_bytecode = True


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def encode(value):
    if isinstance(value, F):
        return str(value)
    if isinstance(value, dict):
        return {key: encode(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [encode(item) for item in value]
    return value


def read_regular(path):
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_size > CAP:
        raise ValueError("ordinary single-link file within 4 MiB required")
    raw = path.read_bytes()
    if len(raw) != info.st_size:
        raise OSError("source changed during read")
    return raw


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--freeze-sha256", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--execute-frozen-menu", action="store_true")
    args = parser.parse_args()
    base, output = Path(__file__).resolve().parent, Path(args.output).absolute()
    began = time.monotonic()
    work = {"risk_started": 0, "risk_returned": 0, "risk_qualified": 0,
            "closed_started": 0, "closed_returned": 0, "closed_qualified": 0,
            "negative_started": 0, "negative_completed": 0,
            "solver_sqrt_started": 0, "closed_sqrt_started": 0,
            "completed_risk_bisections": 0, "completed_bracket_expansions": 0,
            "closed_root_bisections": 0, "current_case": None, "stage": "preflight",
            "partial_risk_solver_work_unknown": False, "partial_closed_work_unknown": False}
    record = {"schema": "ndu.r372.nonlocal-reset.finite-result.v1", "complete": False,
              "passed": False, "checks": [], "risk_rows": [], "closed_rows": [], "work": work,
              "errors": [], "integrity_errors": [], "final_errors": [],
              "native_model_training_calls": 0, "outer_h_calls": 0,
              "normal_provider_qualification": False, "physical_hcsn_first_passage_qualified": False,
              "scope": "finite external-intensity operator consistency and closed Hamiltonian"}
    tracked, output_ready = {}, False

    def check(name, condition):
        record["checks"].append({"name": name, "passed": bool(condition)})
        if not condition:
            raise AssertionError(name)
        if name.startswith("negative:"):
            work["negative_completed"] += 1
            work["current_case"] = None

    def failure(phase, exc):
        return {"phase": phase, "type": type(exc).__name__, "message": str(exc)[:2048],
                "traceback": traceback.format_exc()[:8192]}

    def read(path, expected):
        key = str(path)
        tracked[key] = {"expected": expected, "before": None}
        raw = read_regular(path)
        actual = pin(raw)
        tracked[key]["before"] = actual
        if not all(actual[k] == v for k, v in expected.items()):
            raise ValueError("source identity mismatch: " + key)
        return raw

    try:
        if not args.execute_frozen_menu or not sys.flags.isolated or not sys.flags.no_site or sys.flags.optimize:
            raise ValueError("explicit frozen menu and isolated nonoptimized Python required")
        output.mkdir(mode=0o700, exist_ok=False)
        output_ready = True
        freeze = json.loads(read(base / "SOURCE_FREEZE.json", {"sha256": args.freeze_sha256}))
        sources = {}
        for name, expected in freeze["files"].items():
            if Path(name).name != name:
                raise ValueError("flat frozen source names required")
            sources[name] = read(base / name, expected)
        menu = json.loads(sources["MENU_SPEC.json"])
        if pin(sources["probability_interval_v2.py"]) != menu["original_v2_solver"]:
            raise ValueError("original v2 solver changed")
        modules = {}
        for name in ("probability_interval_v2", "jump_hamiltonian", "nonlocal_checks"):
            module = types.ModuleType(name)
            sys.modules[name] = module
            exec(compile(sources[name + ".py"], str(base / (name + ".py")), "exec"), module.__dict__)
            modules[name] = module
        solver, closed, checks = (modules[name] for name in (
            "probability_interval_v2", "jump_hamiltonian", "nonlocal_checks"))
        original_sqrt = solver.sqrt_interval

        def counted_solver_sqrt(*values, **options):
            work["solver_sqrt_started"] += 1
            return original_sqrt(*values, **options)

        def closed_sqrt_started():
            work["closed_sqrt_started"] += 1

        solver.sqrt_interval = counted_solver_sqrt
        record["instrumentation"] = "v2 sqrt wrapper counts calls without changing arguments or returned intervals"
        selected_cases = checks.cases(menu)
        if len(selected_cases) != menu["planned_work"]["risk_calls"]:
            raise ValueError("frozen risk menu size mismatch")
        for case in selected_cases:
            work["stage"], work["current_case"] = "risk", case["id"]
            row = {"case": case, "returned": False, "qualified": False}
            record["risk_rows"].append(row)
            work["risk_started"] += 1
            work["partial_risk_solver_work_unknown"] = True
            result = solver.solve(case["p"], case["values"], case["beta"], case["delta"],
                                  **menu["solver_parameters"])
            work["risk_returned"] += 1
            work["partial_risk_solver_work_unknown"] = False
            row.update(returned=True, result=result)
            work["completed_risk_bisections"] += result["iterations"]
            work["completed_bracket_expansions"] += result["bracket_expansions"]
            row["derived_checks"] = checks.finite_row(case, result, check)
            row["qualified"] = True
            work["risk_qualified"] += 1
            work["current_case"] = None
        for case in menu["closed_cases"]:
            work["stage"], work["current_case"] = "closed", case["id"]
            row = {"case": case, "returned": False, "qualified": False}
            record["closed_rows"].append(row)
            work["closed_started"] += 1
            work["partial_closed_work_unknown"] = True
            result = closed.evaluate(case["z"], case["lambdas"], case["jumps"], case["beta"],
                                     sqrt_bits=menu["closed_sqrt_bits"], before_sqrt=closed_sqrt_started)
            work["closed_returned"] += 1
            work["partial_closed_work_unknown"] = False
            row.update(returned=True, result=result)
            work["closed_root_bisections"] += result["root_bisections"]
            checks.closed_row(case, result, check)
            row["qualified"] = True
            work["closed_qualified"] += 1
            work["current_case"] = None
        work["stage"] = "negative"

        def negative_started(name):
            work["negative_started"] += 1
            work["current_case"] = name

        checks.negative_cases(check, before_case=negative_started)
        plan = menu["planned_work"]
        actual_counts = (work["risk_started"], work["risk_returned"], work["risk_qualified"],
                         work["closed_started"], work["closed_returned"], work["closed_qualified"],
                         work["negative_started"], work["negative_completed"],
                         work["solver_sqrt_started"], work["closed_sqrt_started"],
                         work["closed_root_bisections"], len(record["checks"]))
        expected_counts = (plan["risk_calls"],) * 3 + (plan["closed_calls"],) * 3 + (
            plan["negative_contracts"], plan["negative_contracts"], plan["solver_sqrt_enclosures"],
            plan["closed_sqrt_enclosures"], plan["closed_root_bisections"], plan["mathematical_checks"])
        if actual_counts != expected_counts:
            raise ValueError("frozen work/check totals mismatch: " + str(actual_counts))
        if work["partial_risk_solver_work_unknown"] or work["partial_closed_work_unknown"]:
            raise ValueError("partial scientific work remains unclosed")
        work["stage"], work["current_case"] = "complete", None
        record["complete"] = True
    except BaseException as exc:
        record["errors"].append(failure("main", exc))
    finally:
        for name, item in tracked.items():
            try:
                item["after"] = pin(read_regular(Path(name)))
                if item["before"] is None or item["before"] != item["after"]:
                    record["integrity_errors"].append({"path": name, "type": "SourceChangedOrUnverified"})
            except BaseException as exc:
                record["integrity_errors"].append(failure("identity:" + name, exc))
    record["source_inputs"] = tracked
    record["elapsed_seconds"] = time.monotonic() - began
    record["passed"] = record["complete"] and not record["errors"] and not record["integrity_errors"]
    seal = None
    try:
        if not output_ready:
            raise OSError("fresh output unavailable")
        raw = (json.dumps(encode(record), ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode()
        if len(raw) > CAP:
            raise ValueError("finite result exceeds 4 MiB")
        path = output / "RESULT.json"
        with path.open("xb") as handle:
            if handle.write(raw) != len(raw):
                raise OSError("partial result write")
            handle.flush()
            os.fsync(handle.fileno())
        if read_regular(path) != raw:
            raise OSError("full result readback failed")
        seal = pin(raw)
    except BaseException as exc:
        record["final_errors"].append(failure("final", exc))
    summary = {"passed": record["passed"] and seal is not None, "checks": len(record["checks"]),
               "work": work, "result": seal}
    for field in ("errors", "integrity_errors", "final_errors"):
        summary[field] = [{k: v for k, v in e.items() if k != "traceback"} for e in record[field]][:8]
    try:
        print(json.dumps(summary, sort_keys=True), flush=True)
    except BaseException:
        return 2
    return 0 if summary["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
