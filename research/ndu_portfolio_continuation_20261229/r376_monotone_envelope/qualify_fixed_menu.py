"""SOURCE_ONLY entry: python3 qualify_fixed_menu.py --out /new/path
No provider/model access. Run only after complete source review.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import time
import traceback

sys.dont_write_bytecode = True


def pin(path):
    data = path.read_bytes()
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    source = Path(__file__).resolve().parent
    output = Path(args.out)
    report = {"schema": "fixed-law-monotone-ndu-qualification-v1",
              "status": "STARTED", "execution_kind": "finite_rational_algebra_only",
              "provider_calls": 0, "model_calls": 0, "training_updates": 0,
              "risk_started": 0, "risk_completed": 0,
              "negative_started": 0, "negative_completed": 0,
              "current_case": None, "rows": [], "negative_rows": [],
              "linear_h_rows": [], "checks": 0, "failed_checks": [],
              "source_before": {}, "source_after": {},
              "primary_failure": None, "integrity_failures": [],
              "final_write_failure": None}
    expected_sources = {}
    output_created = False
    started = time.monotonic()
    try:
        output.mkdir(parents=False, exist_ok=False)
        output_created = True
        freeze_path = source / "SOURCE_FREEZE.json"
        freeze = json.loads(freeze_path.read_text(encoding="utf-8"))
        report["freeze_identity"] = pin(freeze_path)
        expected_sources = freeze["files"]
        for name, expected in expected_sources.items():
            if "/" in name or "\\" in name or name in (".", ".."):
                raise ValueError("invalid frozen source name")
            path = source / name
            if path.is_symlink() or not path.is_file():
                raise ValueError("source is not an ordinary file: " + name)
            actual = pin(path)
            report["source_before"][name] = actual
            if actual != expected:
                raise ValueError("source identity mismatch: " + name)
        menu = json.loads((source / "FIXED_MENU.json").read_text(encoding="utf-8"))
        if len(menu["cases"]) != 20 or len(menu["invalid"]) != 10 or menu["precision_bits"] != 112:
            raise ValueError("fixed menu cardinality/precision mismatch")
        from simplex_reference import solve, linear_h_interval
        from independent_checks import verify
        for case in menu["cases"]:
            report["current_case"] = case["id"]
            report["risk_started"] += 1
            row = solve(case["p"], case["y"], case["beta"], case["delta"],
                        case.get("bits", menu["precision_bits"]))
            report["risk_completed"] += 1
            retained = {"id": case["id"], "result": row, "audit": None}
            report["rows"].append(retained)
            audit = verify(case, row)
            retained["audit"] = audit
            report["checks"] += audit["checks"]
            report["failed_checks"].extend(case["id"] + ":" + label for label in audit["failures"])
            if audit["failures"]:
                raise ArithmeticError("fixed exact predicates failed: " + case["id"])
        for case in menu["invalid"]:
            report["current_case"] = case["id"]
            report["negative_started"] += 1
            rejected, error = False, None
            try:
                solve(case["p"], case["y"], case["beta"], case["delta"],
                      case.get("bits", menu["precision_bits"]))
            except ValueError as exc:
                rejected = True
                error = {"type": type(exc).__name__, "message": str(exc)}
            report["negative_rows"].append({"id": case["id"], "rejected": rejected, "error": error})
            report["negative_completed"] += 1
            report["checks"] += 1
            if not rejected:
                report["failed_checks"].append(case["id"] + ":required_rejection")
                raise ArithmeticError("invalid input was accepted")
        for index, case in enumerate(menu["linear_h_checks"]):
            report["current_case"] = "linear_h_" + str(index)
            actual = linear_h_interval(case["value_interval"], case["cost"],
                                       case["reward"], case["delta"], case["rho"])
            passed = actual == case["expected"]
            report["linear_h_rows"].append({"input": case, "actual": actual, "pass": passed})
            report["checks"] += 1
            if not passed:
                report["failed_checks"].append(report["current_case"])
                raise ArithmeticError("linear H contract failed")
        report["current_case"] = None
    except BaseException as exc:
        report["primary_failure"] = {"type": type(exc).__name__, "message": str(exc),
                                     "traceback": traceback.format_exc()}
    finally:
        for name, expected in expected_sources.items():
            try:
                path = source / name
                if path.is_symlink() or not path.is_file():
                    raise ValueError("source no longer ordinary")
                actual = pin(path)
                report["source_after"][name] = actual
                if actual != expected:
                    raise ValueError("source changed")
            except BaseException as exc:
                report["integrity_failures"].append({"path": name, "type": type(exc).__name__, "message": str(exc)})
        report["elapsed_seconds"] = time.monotonic() - started
        for target, key in (("isqrt_calls_in_completed_risk_results", "isqrt_calls"),
                            ("root_bisections_in_completed_results", "root_bisections")):
            values = [x["result"].get(key) if isinstance(x["result"], dict) else None for x in report["rows"]]
            report[target] = sum(values) if all(type(v) is int and v >= 0 for v in values) else None
        report["failed_partial_arithmetic_work_unknown"] = (
            report["risk_started"] != report["risk_completed"]
            or report["negative_started"] != report["negative_completed"]
            or any(not x["rejected"] for x in report["negative_rows"]))
        report["status"] = "PASS" if (
            report["primary_failure"] is None and not report["integrity_failures"]
            and not report["failed_checks"] and report["risk_completed"] == 20
            and report["negative_completed"] == 10 and len(report["linear_h_rows"]) == 2
        ) else "FAILED"
    try:
        if not output_created:
            raise RuntimeError("no new output directory was created")
        data = (json.dumps(report, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode()
        if len(data) > 4 * 1024 * 1024:
            raise RuntimeError("complete result exceeds fixed four MiB budget")
        result_path = output / "RESULT.json"
        with result_path.open("xb") as stream:
            stream.write(data)
            stream.flush()
        if result_path.read_bytes() != data:
            raise IOError("result full readback mismatch")
        footer = {"status": report["status"], "result": str(result_path),
                  "identity": pin(result_path), "checks": report["checks"],
                  "risk_completed": report["risk_completed"],
                  "negative_completed": report["negative_completed"]}
    except BaseException as exc:
        report["final_write_failure"] = {"type": type(exc).__name__, "message": str(exc),
                                        "traceback": traceback.format_exc()}
        footer = {"status": "FAILED_TO_RETAIN_COMPLETE_RESULT",
                  "primary_failure": report["primary_failure"],
                  "integrity_failures": report["integrity_failures"],
                  "final_write_failure": report["final_write_failure"],
                  "risk_started": report["risk_started"], "risk_completed": report["risk_completed"],
                  "current_case": report["current_case"],
                  "partial_result_file_may_exist": output_created}
        for key in ("primary_failure", "final_write_failure"):
            if footer[key]:
                footer[key] = {k: str(v)[:1800] for k, v in footer[key].items()}
        print(json.dumps(footer, ensure_ascii=False, sort_keys=True))
        return 1
    print(json.dumps(footer, ensure_ascii=False, sort_keys=True))
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
