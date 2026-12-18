"""Single immutable-source verification; retains all observed rows on failure."""
import argparse
import copy
import hashlib
import json
import platform
import re
import sys
import time
import traceback
from datetime import datetime, timezone
from pathlib import Path

import mpmath as mp
import numpy as np
import scipy

from oracle import central_gradient, complex_gradient, integral, mp_inputs, value
from sensitivities import PARAMETERS, Params, Value, full_gradient, remainder_ratios


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-commit", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    if not re.fullmatch(r"[0-9a-f]{40}", args.source_commit):
        parser.error("an immutable published commit is required")
    here = Path(__file__).resolve().parent
    protocol = json.loads((here / "PROTOCOL.json").read_text())
    source_records = {}
    for name in ("sensitivities.py", "oracle.py", "verify.py", "PROTOCOL.json"):
        data = (here / name).read_bytes()
        blob = hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()
        source_records[name] = {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest(), "git_blob": blob}
        if name in protocol["source_git_blobs"] and blob != protocol["source_git_blobs"][name]:
            raise RuntimeError("frozen source mismatch: " + name)
    dependency = (here / protocol["dependency"]["path"]).read_bytes()
    if hashlib.sha256(dependency).hexdigest() != protocol["dependency"]["sha256"]:
        raise RuntimeError("fixed reference dependency changed")
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=False)
    started, cpu = time.perf_counter(), time.process_time()
    attempt = {"source_commit": args.source_commit, "started_utc": datetime.now(timezone.utc).isoformat(), "source": source_records, "dependency": protocol["dependency"], "python": platform.python_version(), "packages": {"numpy": np.__version__, "scipy": scipy.__version__, "mpmath": mp.__version__}, "expected_checks": protocol["expected_checks"]}
    (out / "ATTEMPT.json").write_text(json.dumps(attempt, indent=2) + "\n")
    rows, operators, fatal = [], {}, None
    case_file = (out / "CASES.jsonl").open("x")
    operator_file = (out / "OPERATORS.jsonl").open("x")

    def record(name, actual, expected, tolerance, **extra):
        error = abs(float(actual) - float(expected))
        row = {"id": name, "actual": float(actual), "expected": float(expected), "absolute_error": error, "tolerance": tolerance, "passed": bool(error <= tolerance), **extra}
        rows.append(row)
        case_file.write(json.dumps(row, allow_nan=False) + "\n")
        case_file.flush()

    def flag(name, passed, **extra):
        row = {"id": name, "passed": bool(passed), **extra}
        rows.append(row)
        case_file.write(json.dumps(row, allow_nan=False) + "\n")
        case_file.flush()

    def raw_case(spec):
        return {"p": {**protocol["base_p"], **spec["p"]}, **copy.deepcopy(protocol["values"][spec["values"]])}

    try:
        mp.mp.dps = protocol["numerics"]["oracle_decimal_digits"]
        complex_step = mp.mpf(protocol["numerics"]["complex_step"])
        tol = protocol["numerics"]["gradient_abs_tolerance"]
        for spec in protocol["cases"]:
            raw = raw_case(spec)
            actual = full_gradient(Params(**raw["p"]), Value(**raw["hit"]), Value(**raw["timeout"]))
            operator_file.write(json.dumps({"id": spec["id"], "inputs": raw, "operator": actual}, allow_nan=False) + "\n")
            operator_file.flush()
            if actual["active_cap"] != spec["active"]:
                raise AssertionError("pre-registered active cap changed")
            oracle_raw = mp_inputs(raw)
            independent_value = value(oracle_raw, spec["active"])
            record(spec["id"] + ".value", actual["ce"], independent_value, protocol["numerics"]["value_abs_tolerance"])
            for coordinate in PARAMETERS:
                independent = complex_gradient(oracle_raw, spec["active"], coordinate, complex_step)
                record(spec["id"] + ".gradient." + coordinate, actual["gradient"][coordinate], independent, tol, oracle="mp80 full-value complex step")
            record(spec["id"] + ".raw_mass", actual["raw_mass"], 1, protocol["numerics"]["raw_mass_gate"])
            record(spec["id"] + ".raw_mass_gradient", max(abs(v) for v in actual["raw_mass_gradient"].values()), 0, protocol["numerics"]["raw_mass_gradient_gate"])
            operators[spec["id"]] = (raw, actual, oracle_raw, spec["active"])
            print(json.dumps({"completed_case": spec["id"], "checks": len(rows)}), flush=True)

        raw, actual, oracle_raw, active = operators["rich_positive_budget"]
        for coordinate in protocol["central_coordinates"]:
            independent = central_gradient(oracle_raw, active, coordinate, mp.mpf(protocol["numerics"]["central_step"]))
            record("central." + coordinate, actual["gradient"][coordinate], independent, tol, oracle="mp80 full-value symmetric difference")

        _, actual, oracle_raw, active = operators["rich_zero_risk"]
        mean, second = integral(oracle_raw, active, 1), integral(oracle_raw, active, 2)
        record("zero_risk.independent_variance", actual["gradient"]["p.rho"], -(second - mean**2) / 2, tol)
        for case_id in ("constant_positive_critical", "constant_negative_supercritical"):
            gradient = operators[case_id][1]["gradient"]
            record(case_id + ".translation", gradient["p.x"] + gradient["p.b"], 0, 3e-8)
            record(case_id + ".cash_shift", gradient["hit.bias"] + gradient["timeout.bias"], 1, 3e-8)
        actual = operators["constant_positive_critical"][1]
        omission = abs(actual["gradient"]["p.mu"] - actual["payoff_path_contribution"]["p.mu"])
        flag("law_omission_detected", omission > 1e-3, absolute_gradient_omission=omission, threshold=1e-3)

        raw = raw_case(protocol["cases"][0])
        for rejection in protocol["rejection_cases"]:
            bad = copy.deepcopy(raw)
            bad[rejection["side"]][rejection["field"]] = rejection["value"]
            try:
                full_gradient(Params(**bad["p"]), Value(**bad["hit"]), Value(**bad["timeout"]))
            except (ValueError, ArithmeticError) as exc:
                flag("reject." + rejection["id"], True, exception=type(exc).__name__, message=str(exc))
            else:
                flag("reject." + rejection["id"], False)

        switch = copy.deepcopy(operators["constant_positive_critical"][0])
        switch["p"].update(H=1.5, c_U=0.2)
        exact = mp_inputs(switch)
        step = mp.mpf(protocol["numerics"]["switch_step"])
        left, right = copy.deepcopy(exact), copy.deepcopy(exact)
        left["p"]["B"] -= step
        right["p"]["B"] += step
        at_switch = value(exact, "deadline")
        left_slope = (at_switch - value(left, "budget")) / step
        right_slope = (value(right, "deadline") - at_switch) / step
        same_cap_budget = copy.deepcopy(switch)
        same_cap_budget["p"]["H"] = 1.6
        budget_gradient = full_gradient(Params(**same_cap_budget["p"]), Value(**same_cap_budget["hit"]), Value(**same_cap_budget["timeout"]))["gradient"]["p.B"]
        record("cap_switch.left_budget", budget_gradient, left_slope, protocol["numerics"]["switch_tolerance"])
        record("cap_switch.right_deadline", right_slope, 0, protocol["numerics"]["switch_tolerance"])
        flag("cap_switch.distinct_one_sided", abs(left_slope - right_slope) > mp.mpf("1e-3"), left=float(left_slope), right=float(right_slope))

        for h in protocol["helper_h"]:
            mh = mp.mpf(h)
            expected = mp.mpf("0.5") if h == 0 else (mh * mp.exp(mh) - mp.expm1(mh)) / mh**2
            record("helper.B." + str(h), remainder_ratios(h, 0)[0], expected, 1e-12 * (1 + abs(float(expected))))
        for a in protocol["helper_a"]:
            ma = mp.mpf(a)
            expected = mp.mpf("0.5") if a == 0 else (mp.log1p(ma) - ma / (1 + ma)) / ma**2
            derivative = -mp.mpf(2) / 3 if a == 0 else (1 / (1 + ma)**2 - 2 * expected) / ma
            _, actual, actual_derivative = remainder_ratios(0, a)
            record("helper.L." + str(a), actual, expected, 1e-12 * (1 + abs(float(expected))))
            record("helper.dL." + str(a), actual_derivative, derivative, 1e-12 * (1 + abs(float(derivative))))
    except Exception as exc:
        fatal = {"type": type(exc).__name__, "message": str(exc), "traceback": traceback.format_exc()}
    finally:
        case_file.close()
        operator_file.close()
        failures = [row["id"] for row in rows if not row["passed"]]
        unique = len({row["id"] for row in rows}) == len(rows)
        success = fatal is None and not failures and unique and len(rows) == protocol["expected_checks"]
        result = {"passed": success, "checks": len(rows), "expected_checks": protocol["expected_checks"], "unique_ids": unique, "failures": failures, "fatal": fatal, "wall_seconds": time.perf_counter() - started, "cpu_seconds": time.process_time() - cpu, "completed_utc": datetime.now(timezone.utc).isoformat(), "max_gradient_error": max((row["absolute_error"] for row in rows if ".gradient." in row["id"]), default=None), "max_value_error": max((row["absolute_error"] for row in rows if row["id"].endswith(".value")), default=None), "scope": "single finite-budget atomic CE full-law gradients; no training or real generator"}
        (out / "RESULT.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
        print(json.dumps(result, allow_nan=False), flush=True)
    return 0 if success else 1


if __name__ == "__main__":
    sys.exit(main())
